import os
import re
import shutil
import sys

import master_ini as mi

from pathlib import Path


def compact_slots(location, master_path, removed):
    """Close the gap left by deleting slot `removed`: every slot above it moves down by one.

    Updates the master's $swapvar cycle, and in every mod .ini, switched-off mods included, the
    `$\\<namespace>\\swapvar == N` checks plus the matching `match_priority = N` lines,
    so the numbering stays 0,1,2,... and the manager can still find mods by priority.
    """
    text = mi.read_text(master_path)
    ns = mi.namespace(text)
    if not ns:
        print("⚠️ No namespace in master .ini; numbering left as is.")
        return
    slot_re = mi.slot_re(ns)
    prio_re = re.compile(r"^(\s*match_priority\s*=\s*)(\d+)", re.M | re.I)

    def shift(v):
        return v - 1 if v > removed else v

    listed = mi.slots(text)
    if listed is not None:
        new_text = mi.set_slots(text, {shift(v) for v in listed if v != removed})
        if new_text != text:
            mi.write_text(master_path, new_text)

    changed = 0
    master_norm = os.path.normcase(os.path.abspath(master_path))
    for root, dirs, files in os.walk(location):
        for name in files:
            low = name.lower()
            if not low.endswith(".ini") or low.startswith("disabled") or low == "desktop.ini":
                continue
            path = os.path.join(root, name)
            if os.path.normcase(os.path.abspath(path)) == master_norm:
                continue
            b = mi.read_text(path)
            slots = {int(v) for v in slot_re.findall(b)}
            if not slots or max(slots) <= removed:
                continue
            nb = slot_re.sub(lambda m: m.group(0)[:m.start(1) - m.start(0)] + str(shift(int(m.group(1)))), b)
            nb = prio_re.sub(
                lambda m: m.group(1) + str(shift(int(m.group(2))))
                if int(m.group(2)) in slots else m.group(0),
                nb,
            )
            if nb != b:
                mi.write_text(path, nb)
                changed += 1
    print(f"✅ Renumbered slots above {removed} (moved down by 1) in {changed} file(s).")


def get_master_ini_file(location):
    master = mi.find_master(location)
    if master:
        print(f"✅ Master .ini file found: {master}\n")
        return str(master)
    return None


def ask(prompt):
    print(prompt)
    try:
        return input().strip()
    except EOFError:
        return ""


def delete_mod(location, master_path, mod_dir, ns):
    """Delete one mod: its folder, its installer backup copy, its master entries and its slots; then renumber."""
    mod_dir = Path(mod_dir)
    if not mod_dir.is_dir():
        print(f"⚠️ Mod folder not found: {mod_dir}")
        return False
    if os.path.normcase(os.path.abspath(mod_dir)) == os.path.normcase(os.path.abspath(location)) \
            or os.path.normcase(os.path.abspath(mod_dir.parent)) != os.path.normcase(os.path.abspath(location)):
        print("⚠️ Refusing: that isn't a mod folder inside this character. Nothing was deleted.")
        return False
    slots = mi.mod_slots(mod_dir, ns)
    shown = ", ".join(map(str, sorted(slots))) if slots else "none"
    print(f"Mod: {mod_dir.name}  (slot {shown})")
    if ask("Do you want to delete this mod? (y/n): ").lower() != "y":
        print("✅ No changes were made!\n")
        return False
    twin = mi.backup_twin(mod_dir)
    try:
        shutil.rmtree(mod_dir)
    except OSError as e:
        print(f"❌ Failed to delete {mod_dir}: {e}")
        return False
    print(f"✅ Deleted mod folder: {mod_dir}")
    if twin:
        shutil.rmtree(twin, ignore_errors=True)
        print(f"✅ Deleted its installer backup: {twin.name}")
    text = mi.read_text(master_path)
    new = mi.remove_slots(mi.remove_mod_path(text, mod_dir.name), slots)
    if new != text:
        mi.write_text(master_path, new)
    for s in sorted(slots, reverse=True):
        try:
            compact_slots(location, master_path, s)
        except Exception as e:
            print(f"⚠️ Mod deleted, but renumbering failed: {e}")
    return True


def main():
    location = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    master = get_master_ini_file(location)
    if not master:
        print("❌ No merged master .ini ('; Merged Mod') found in this folder. Nothing was deleted.")
        sys.exit(1)
    if mi.randomizer_on(location):
        print("❌ The Randomizer is ON. Turn it off first, then delete the mod. Nothing was deleted.")
        sys.exit(1)
    ns = mi.namespace(mi.read_text(master))
    if not ns:
        print("❌ The master .ini has no namespace line, so slots can't be read. Nothing was deleted.")
        sys.exit(1)

    if "--mod" in sys.argv:
        i = sys.argv.index("--mod")
        target = sys.argv[i + 1] if i + 1 < len(sys.argv) else ""
        delete_mod(location, master, target, ns)
        return

    user_input = ask("Enter the Mod index to remove it (or '/' to quit): ")
    if user_input == "/":
        print("✅ No changes were made!")
        return
    if not user_input.isdigit():
        print("❌ Please enter a number. No changes were made.")
        return
    wanted = int(user_input)
    if wanted == 0:
        for mod_dir, _ in mi.top_mods(location, ns):
            if mod_dir.exists():
                delete_mod(location, master, mod_dir, ns)
        return
    users = [d for d, s in mi.top_mods(location, ns) if wanted in s]
    if not users:
        print(f"⚠️ No mod uses slot {wanted}. Nothing was deleted.")
        return
    if len(users) > 1:
        print(f"⚠️ Slot {wanted} is used by more than one mod: {', '.join(d.name for d in users)}.")
        print("Select the one you want on its card and use Delete mod. Nothing was deleted.")
        return
    delete_mod(location, master, users[0], ns)


if __name__ == "__main__":
    main()
