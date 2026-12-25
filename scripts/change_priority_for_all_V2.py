"""Move one mod to another skin slot.

Updates the mod's slot checks ($\\<namespace>\\swapvar == N) and its matching match_priority lines, its installer
backup copy, the master's slot list and the slot pop-up, after checking that no other mod already uses the slot."""
import os
import re
import sys
from pathlib import Path

try:
    import master_ini as mi
    from slot_notice import ensure_slot_notice
except ImportError:
    from scripts import master_ini as mi
    from scripts.slot_notice import ensure_slot_notice

PRIO_RE = re.compile(r"^(\s*match_priority\s*=\s*)(\d+)", re.M | re.I)


def fail(msg):
    print(msg)
    sys.exit(1)


def renumber(folder, ns, old, new):
    rx = mi.slot_re(ns)
    changed = 0
    for root, dirs, files in os.walk(folder):
        for name in files:
            low = name.lower()
            if not low.endswith(".ini") or low == "desktop.ini" or mi.is_off(name):
                continue
            path = os.path.join(root, name)
            text = mi.read_text(path)
            if not any(int(n) == old for n in rx.findall(text)):
                continue
            out = rx.sub(lambda m: m.group(0)[:m.start(1) - m.start(0)] + str(new)
                         if int(m.group(1)) == old else m.group(0), text)
            out = PRIO_RE.sub(lambda m: m.group(1) + str(new) if int(m.group(2)) == old else m.group(0), out)
            if out != text:
                mi.write_text(path, out)
                changed += 1
    return changed


def main():
    print("Welcome!😊")
    folder = Path(os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd()))
    char = mi.char_dir_of(folder)
    if not char:
        fail("❌ Couldn't find the character's master .ini above this folder. Nothing was changed.")
    if os.path.normcase(str(folder)) == os.path.normcase(str(char)):
        fail("❌ Select one mod first: this changes one mod's slot, not the whole character. Nothing was changed.")
    top = char / folder.relative_to(char).parts[0]
    master = mi.find_master(char)
    text = mi.read_text(master)
    ns = mi.namespace(text)
    if not ns:
        fail("❌ The master .ini has no namespace line. Nothing was changed.")
    if mi.randomizer_on(char):
        fail("❌ The Randomizer is ON. Turn it off first. Nothing was changed.")
    current = mi.mod_slots(top, ns)
    if not current:
        fail(f"❌ {top.name} has no slot check, so it has no slot to change. Nothing was changed.")
    if len(current) > 1:
        fail(f"❌ {top.name} uses several slots ({', '.join(map(str, sorted(current)))}); "
             f"change them in its .ini by hand. Nothing was changed.")
    old = current.pop()
    print(f"Mod: {top.name}  (slot {old})")

    raw = input("Enter the priority Number : ").strip()
    if not raw.isdigit():
        fail("Please enter a number. Nothing was changed.")
    new = int(raw)
    if new == old:
        print(f"{top.name} is already in slot {new}. Nothing was changed.")
        return
    twin = mi.backup_twin(top)
    users = [d.name for d, s in mi.top_mods(char, ns) if new in s and d != top]
    if users:
        fail(f"❌ Slot {new} is already used by {', '.join(users)}. Pick a free number. Nothing was changed.")

    files = renumber(top, ns, old, new)
    if twin:
        renumber(twin, ns, old, new)
    if not mi.is_off(top.name):
        text = mi.add_slots(mi.remove_slots(text, [old]), [new])
        lines = text.splitlines(keepends=True)
        ensure_slot_notice(lines, new, str(master))
        mi.write_text(master, "".join(lines))
    print(f"\nPriority Number is changed to {new} successfully ({files} file(s), slot {old} → {new})\n")


if __name__ == "__main__":
    main()
