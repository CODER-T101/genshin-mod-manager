import os
import sys

from Disableini import parse_characters, _norm

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from character_info import _ALIASES
except ImportError:
    _ALIASES = {}

ALIASES = {_norm(a): _norm(t) for a, t in _ALIASES.items()}
mods_folder = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()


def is_off(name):
    return name.lower().startswith("disabled")


def match(name, folders):
    wanted = {name, ALIASES.get(name, name)}
    exact = [f for f in folders if _norm(f) in wanted]
    if exact:
        return exact
    return [f for f in folders if any(w in _norm(f) for w in wanted)]


def main():
    print("Enter the character(s) to disable (separate with spaces or commas):\n"
          "For Example: mavuika citlali xilonen   or   hu tao, klee, keqing   or   all")
    names = parse_characters(input())
    if not names:
        print("No characters specified. Nothing changed.")
        return

    folders = [f for f in os.listdir(mods_folder) if os.path.isdir(os.path.join(mods_folder, f))]
    on = [f for f in folders if not is_off(f)]
    off = [f[8:].lstrip("_- ") for f in folders if is_off(f)]

    picked, already, ambiguous, missing = [], [], {}, []
    if names == ["all"]:
        picked = list(on)
    else:
        for name in names:
            hits = match(name, on)
            if len(hits) == 1 or (hits and _norm(hits[0]) in {name, ALIASES.get(name, name)}):
                picked += [h for h in hits if h not in picked]
            elif hits:
                ambiguous[name] = hits
            elif match(name, off):
                already += [h for h in match(name, off) if h not in already]
            else:
                missing.append(name)

    done = []
    for folder in sorted(picked, key=str.lower):
        target = os.path.join(mods_folder, "DISABLED" + folder)
        if os.path.exists(target):
            print(f"Skipped {folder}: DISABLED{folder} already exists")
            continue
        try:
            os.rename(os.path.join(mods_folder, folder), target)
            done.append(folder)
        except OSError as e:
            print(f"Could not disable {folder}: {e.strerror or e}")

    if done:
        print("\nDisabled:")
        for folder in done:
            print(f"  • {folder}")
    if already:
        print(f"\nAlready disabled: {', '.join(sorted(already, key=str.lower))}")
    for name, hits in ambiguous.items():
        print(f"\n\"{name}\" matches {len(hits)} characters ({', '.join(sorted(hits, key=str.lower))}). "
              f"Type the full name.")
    if missing:
        print(f"\nNot found: {', '.join(missing)}")
    if not (done or already or ambiguous or missing):
        print("Nothing changed.")
    elif done:
        print("\nPress F10 in game or restart it to apply.")


if __name__ == "__main__":
    main()
