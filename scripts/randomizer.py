"""Pick one random skin per character.

  randomizer.py <mods folder>            randomize (run again to re-roll)
  randomizer.py <mods folder> restore    put everything back
  randomizer.py <mods folder> preview    show what would be picked, change nothing

Per character: the master ini is backed up once (randomizer_backup_<Master>.ini.txt), the picked mod stays
enabled and the other mod folders get a DISABLED_ prefix (names kept in randomizer_disabled.txt).
Mods you disabled yourself are never picked and never re-enabled.
Skins are dealt like a deck of cards: every skin comes up once before any repeats (randomizer_history.json).
"""
import json
import os
import random
import re
import shutil
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    import master_ini as mi
except ImportError:
    from scripts import master_ini as mi

BACKUP_PREFIX = "randomizer_backup_"
STATE_FILE = "randomizer_disabled.txt"       # folders the randomizer itself disabled, one name per line
HISTORY_FILE = "randomizer_history.json"     # in the mods folder: {character: [skins already shown]}
PREFIX = "DISABLED_"
WORKERS = 16                                 # characters handled at once; the time is mostly waiting on the disk / antivirus

NAMESPACE_RE = re.compile(r'^\s*namespace\s*=\s*(.+?)\s*$', re.I | re.M)
PRIORITY_RE = re.compile(r'^\s*match_priority\s*=\s*(\d+)', re.I | re.M)
CONSTANT_RE = re.compile(r'^([ \t]*global\s+persist\s+\$swapvar\s*=\s*)\d+', re.I | re.M)
KEYSWAP_RE = re.compile(r'^[ \t]*\[KeySwap\][^\n]*\n', re.I | re.M)
PRESENT_RE = re.compile(r'^[ \t]*\[Present\][^\n]*\n', re.I | re.M)
OPTIONS_RE = re.compile(r'^([ \t]*)\$swapvar\s*=\s*([\d, \t]+)', re.I | re.M)


def is_disabled(name):
    return name.lower().startswith("disabled")


def strip_disabled(name):
    return re.sub(r'^disabled[_-]?', '', name, flags=re.I)


def read_text(path):
    # newline='' + surrogateescape: every byte we do not touch is written back unchanged
    with open(path, 'r', encoding='utf-8', errors='surrogateescape', newline='') as f:
        return f.read()


def write_text(path, text):
    """Write to a temp file, then swap it in: an interrupted run never leaves half a master ini."""
    tmp = Path(str(path) + ".tmp")
    with open(tmp, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(text)
    os.replace(tmp, path)


def find_master_ini(char_folder):
    return mi.find_master(char_folder)


def find_backup(char_folder):
    return next(iter(sorted(char_folder.glob(BACKUP_PREFIX + "*.ini.txt"))), None)


def read_state(char_folder):
    """Names the randomizer disabled, or None if there is no record."""
    try:
        return [l for l in (char_folder / STATE_FILE).read_text(encoding="utf-8").splitlines() if l.strip()]
    except FileNotFoundError:
        return None


def write_state(char_folder, names):
    write_text(char_folder / STATE_FILE, "".join(n + "\n" for n in dict.fromkeys(names)))


def mod_slot(mod_folder, namespace):
    """The skin number a mod folder answers to (its "$\\<namespace>\\swapvar == N" checks, subfolders included).
    match_priority is only a fallback: some mods carry extra values of their own (0, 1, 100...)."""
    slot_re = re.compile(r'\$\\' + re.escape(namespace) + r'\\swapvar\s*==\s*(\d+)', re.I)
    slots, priorities = Counter(), Counter()
    for root, dirs, files in os.walk(mod_folder):
        dirs[:] = [d for d in dirs if not is_disabled(d)]
        for name in files:
            if not name.lower().endswith(".ini") or is_disabled(name) or name.lower() == "desktop.ini":
                continue
            try:
                text = read_text(os.path.join(root, name))
            except OSError:
                continue
            slots.update(slot_re.findall(text))
            priorities.update(PRIORITY_RE.findall(text))
    found = slots or priorities
    return int(found.most_common(1)[0][0]) if found else None


def build_master(text, pick):
    """Master ini text locked to one skin, or None if the layout is not recognised."""
    keyswap = KEYSWAP_RE.search(text)
    options = OPTIONS_RE.search(text, keyswap.end()) if keyswap else None
    if not options:
        return None
    nl = "\r\n" if "\r\n" in text else "\n"
    # The original list stays as a comment
    text = (text[:options.start()] + "; " + options.group(0).strip() + nl +
            f"{options.group(1)}$swapvar = {pick}" + text[options.end():])
    text = CONSTANT_RE.sub(lambda m: m.group(1) + str(pick), text, count=1)
    # The game restores the last used number from d3dx_user.ini, which would beat the line above and show the
    # original skin (its mod is disabled now). So the pick is also enforced every frame.
    # Must sit before [KeySwap]: the installer rewrites $swapvar lines after it.
    if PRESENT_RE.search(text):
        lock = nl.join(["[CommandListRandomizerLock]", f"if $swapvar != {pick}",
                        f"    $swapvar = {pick}", "endif", "", ""])
        text = KEYSWAP_RE.sub(lambda m: lock + m.group(0), text, count=1)
        text = PRESENT_RE.sub(lambda m: m.group(0) + "run = CommandListRandomizerLock" + nl, text, count=1)
    return text


def choose(skins, shown):
    """skins: {number: name}. Deal without repeats; returns (number, updated shown list)."""
    names = set(skins.values())
    shown = [s for s in shown if s in names]
    fresh = [n for n, name in skins.items() if name not in shown]
    if not fresh:                                   # deck used up: start again, but not with the last skin
        last = shown[-1:]
        fresh = [n for n, name in skins.items() if name not in last] or list(skins)
        shown = []
    pick = random.choice(fresh)
    return pick, shown + [skins[pick]]


def randomize_character(char_folder, history, preview=False):
    """Returns (ok, message). ok is None when the character was skipped."""
    char_name = strip_disabled(char_folder.name)
    if is_disabled(char_folder.name) and not preview:
        target = char_folder.parent / char_name
        if target.exists():
            return None, f"skipped, {char_name} also exists as an enabled folder"
        char_folder.rename(target)
        char_folder = target

    master = find_master_ini(char_folder)
    if not master:
        return None, "skipped, no Master ini"
    backup = find_backup(char_folder)
    original = read_text(backup or master)          # a re-roll always starts from the original
    ns = NAMESPACE_RE.search(original)
    keyswap = KEYSWAP_RE.search(original)
    options = OPTIONS_RE.search(original, keyswap.end()) if keyswap else None
    if not ns or not options:
        return None, "skipped, Master ini has no namespace or skin list"
    allowed = {int(n) for n in re.findall(r'\d+', options.group(2))} - {0}

    ours = read_state(char_folder) or []
    folders = {}                                    # number -> [folders]
    for item in sorted(char_folder.iterdir()):
        if not item.is_dir() or (is_disabled(item.name) and item.name not in ours):
            continue
        slot = mod_slot(item, ns.group(1))
        if slot in allowed:
            folders.setdefault(slot, []).append(item)
    if not folders:
        return None, "skipped, no usable skins"

    skins = {n: strip_disabled(f[0].name) if f[0].name in ours else f[0].name for n, f in folders.items()}
    pick, shown = choose(skins, history.get(char_name, []))
    message = f"{pick} - {skins[pick]}  (1 of {len(skins)})"
    if preview:
        return True, message
    new_text = build_master(original, pick)
    if new_text is None:
        return None, "skipped, Master ini layout not recognised"

    if not backup:
        shutil.copy2(master, char_folder / f"{BACKUP_PREFIX}{master.name}.txt")
    # Picked skin first: if its folder is locked, nothing else has changed yet
    for folder in folders[pick]:
        if folder.name in ours:
            folder.rename(folder.with_name(strip_disabled(folder.name)))
            ours.remove(folder.name)
    write_state(char_folder, ours)
    write_text(master, new_text)
    history[char_name] = shown

    failed, todo = [], []
    for slot, items in folders.items():
        for folder in items:
            if slot == pick or is_disabled(folder.name):
                continue
            if folder.with_name(PREFIX + folder.name).exists():     # you already have a disabled copy with that name
                failed.append(folder.name)
            else:
                todo.append(folder)
    # Record all names once, before renaming: a crash halfway can still be undone (restore ignores missing names)
    write_state(char_folder, ours + [PREFIX + f.name for f in todo])
    locked = []
    for folder in todo:
        try:
            folder.rename(folder.with_name(PREFIX + folder.name))
        except OSError:
            locked.append(folder)
    if locked:
        failed += [f.name for f in locked]
        write_state(char_folder, ours + [PREFIX + f.name for f in todo if f not in locked])
    if failed:
        # harmless: the master only shows the picked number, these just still load
        message += f"  [left enabled, in use or a DISABLED_ copy exists: {', '.join(failed)}]"
    return True, message


def restore_character(char_folder):
    backup = find_backup(char_folder)
    recorded = read_state(char_folder)
    if not backup and recorded is None:
        return None, "nothing to restore"

    if recorded is None:        # randomized by an old version that kept no record
        recorded = [f.name for f in char_folder.iterdir() if f.is_dir() and is_disabled(f.name)]
    enabled, stuck = 0, []
    for name in dict.fromkeys(recorded):
        folder = char_folder / name
        if not folder.is_dir():
            continue
        target = folder.with_name(strip_disabled(name))
        try:
            if target.exists():
                raise FileExistsError
            folder.rename(target)
            enabled += 1
        except OSError:
            stuck.append(name)

    if backup:
        write_text(char_folder / backup.name[len(BACKUP_PREFIX):-len(".txt")], read_text(backup))
    if stuck:
        # keep the backup and the record: the toggle stays ON and the restore can be run again
        write_state(char_folder, stuck)
        return False, f"could not re-enable: {', '.join(stuck)} (close whatever uses them, then restore again)"
    if backup:
        backup.unlink()
    (char_folder / STATE_FILE).unlink(missing_ok=True)
    return True, f"restored, {enabled} mod(s) re-enabled"


def load_history(parent):
    try:
        data = json.loads((parent / HISTORY_FILE).read_text(encoding="utf-8"))
        return {k: v for k, v in data.items() if isinstance(v, list)}
    except (OSError, ValueError, AttributeError):
        return {}


def main():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    mode = sys.argv[2].lower() if len(sys.argv) > 2 else "randomize"
    if len(sys.argv) < 2 or mode not in ("randomize", "restore", "preview"):
        print(__doc__)
        return 1
    parent = Path(sys.argv[1])
    if not parent.is_dir():
        print(f"❌ Folder not found: {parent}")
        return 1

    print({"restore": "♻️ RANDOMIZER RESTORE", "preview": "👀 RANDOMIZER PREVIEW (nothing is changed)",
           "randomize": "🎲 RANDOMIZER"}[mode])
    history = load_history(parent)
    done, skipped, failed = 0, 0, 0

    def work(folder):
        try:
            if mode == "restore":
                return restore_character(folder)
            return randomize_character(folder, history, preview=mode == "preview")
        except Exception as e:                      # one broken character must not stop the rest
            return False, f"{type(e).__name__}: {e}"

    folders = sorted((f for f in parent.iterdir() if f.is_dir()), key=lambda f: f.name.lower())
    with ThreadPoolExecutor(WORKERS) as pool:       # characters are independent; results come back in order
        for folder, (ok, message) in zip(folders, pool.map(work, folders)):
            done, skipped, failed = done + (ok is True), skipped + (ok is None), failed + (ok is False)
            print(f"{'✅' if ok else '❌' if ok is False else '➖'} {strip_disabled(folder.name)}: {message}")
    if mode == "randomize":
        try:
            write_text(parent / HISTORY_FILE, json.dumps(history, ensure_ascii=False, indent=1))
        except OSError as e:
            print(f"⚠️ Could not save {HISTORY_FILE}: {e}")

    print(f"\n✨ {done} done, {skipped} skipped, {failed} failed")
    if mode != "preview" and done:
        print("Press F10 in game to load the change.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
