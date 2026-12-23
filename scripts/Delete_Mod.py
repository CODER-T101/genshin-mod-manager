import os
import re
import glob
import shutil
import sys

master = ""
deleted = False  # set by final() when a mod folder was actually removed


def compact_slots(location, master_path, removed):
    """Close the gap left by deleting slot `removed`: every slot above it moves down by one.

    Updates the master's $swapvar cycle, and in each enabled mod .ini the
    `$\\<namespace>\\swapvar == N` checks plus the matching `match_priority = N` lines,
    so the numbering stays 0,1,2,... and the manager can still find mods by priority.
    """
    with open(master_path, "rb") as f:
        mb = f.read()
    ns_m = re.search(rb"^\s*namespace\s*=\s*(\S+)", mb, re.M | re.I)
    if not ns_m:
        print("⚠️ No namespace in master .ini; numbering left as is.")
        return
    ns = ns_m.group(1)
    slot_re = re.compile(rb"(\$\\" + re.escape(ns) + rb"\\swapvar\s*==\s*)(\d+)", re.I)
    prio_re = re.compile(rb"^(\s*match_priority\s*=\s*)(\d+)", re.M | re.I)

    def shift(v):
        return v - 1 if v > removed else v

    # master cycle line
    cyc = re.search(rb"^(\$swapvar\s*=\s*)([\d,\s]+?)(\r?)$", mb, re.M)
    if cyc:
        vals = [int(x) for x in cyc.group(2).replace(b" ", b"").split(b",") if x]
        vals = sorted({shift(v) for v in vals if v != removed})
        new = ",".join(map(str, vals)).encode()
        mb = mb[:cyc.start(2)] + new + mb[cyc.end(2):]
        with open(master_path, "wb") as f:
            f.write(mb)

    changed = 0
    master_norm = os.path.normcase(os.path.abspath(master_path))
    for root, dirs, files in os.walk(location):
        dirs[:] = [d for d in dirs if not d.lower().startswith("disabled")]
        for name in files:
            low = name.lower()
            if not low.endswith(".ini") or low.startswith("disabled") or low == "desktop.ini":
                continue
            path = os.path.join(root, name)
            if os.path.normcase(os.path.abspath(path)) == master_norm:
                continue
            with open(path, "rb") as f:
                b = f.read()
            slots = {int(v) for _, v in slot_re.findall(b)}
            if not slots or max(slots) <= removed:
                continue
            nb = slot_re.sub(lambda m: m.group(1) + str(shift(int(m.group(2)))).encode(), b)
            nb = prio_re.sub(
                lambda m: m.group(1) + str(shift(int(m.group(2)))).encode()
                if int(m.group(2)) in slots else m.group(0),
                nb,
            )
            if nb != b:
                with open(path, "wb") as f:
                    f.write(nb)
                changed += 1
    print(f"✅ Renumbered slots above {removed} (moved down by 1) in {changed} file(s).")


def get_master_ini_file(location):
    try:
        ini_files = glob.glob(os.path.join(location, "*.ini"))
        ini_files = [
            file for file in ini_files
            if os.path.basename(file).lower() != "desktop.ini"
            and "disabled" not in os.path.basename(file).lower()
            and "icon" not in os.path.basename(file).lower()
        ]

        if not ini_files:
            raise FileNotFoundError("⚠️ No .ini file found in the script's folder.")

        for file in ini_files:
            with open(file, encoding="utf-8", errors="surrogateescape") as f:
                merge_content = f.readlines()

            for line in merge_content:
                if line.strip().lower().startswith("; merged mod"):
                    print(f"✅ Master .ini file found: {file}\n")
                    return file

    except Exception as e:
        print(f"❌ Error in get_master_ini_file: {e}")
        raise


def get_relative_path(file_path, base_dir):
    try:
        relative_path = os.path.relpath(file_path, base_dir).replace(os.sep, "\\")
        return relative_path
    except Exception as e:
        print(f"Error in get_relative_path: {e}")
        raise


def final(relative):
    print("Do you want to delete this mod? (y/n): ")
    # a = input(f"Do you want to delete {relative} (y/n): ")
    a = input()
    if a.lower() == "y":
        norm_path = os.path.normpath(relative.lstrip(".\\"))
        top = norm_path.split(os.sep)[0]
        parent_folder = os.path.join(location, top)          # absolute: never depends on the working directory
        if os.path.normcase(os.path.abspath(parent_folder)) == os.path.normcase(os.path.abspath(location)):
            print("⚠️ Refusing to delete the character folder itself.")
            return

        if os.path.isdir(parent_folder):
            try:
                shutil.rmtree(parent_folder)
                global deleted
                deleted = True
                print(f"✅ Deleted parent folder: {parent_folder}")
            except Exception as e:
                print(f"❌ Failed to delete {parent_folder}: {e}")
        else:
            print(f"⚠️ Parent folder not found: {parent_folder}")
        updated_content = []
        try:
            with open(master, "r", encoding="utf-8", errors="surrogateescape") as f:
                lines = f.readlines()

            for line in lines:
                line = line.replace((relative + ","), "").replace("  ", " ")
                line = line.replace(relative, "").replace("  ", " ")

                if line.strip().startswith("$swapvar ="):
                    numbers = [x.strip() for x in line.split("=")[1].split(",")]
                    numbers = [x for x in numbers if x != str(user_input)]
                    line = "$swapvar = " + ",".join(numbers) + "\n"

                updated_content.append(line)

            with open(master, "w", encoding="utf-8", errors="surrogateescape") as f:
                f.writelines(updated_content)

        except FileNotFoundError:
            print(f"⚠️ Error: File '{master}' not found.")
        except Exception as e:
            print(f"❌ Error processing file: {master}\nReason: {e}\n")
    else:
        print("✅ No changes were made!\n\n")


def change(ini_file_path, priority, location):
    try:
        with open(ini_file_path, "r", encoding="utf-8", errors="surrogateescape") as f:
            lines = f.readlines()

        for line in lines:
            if line.lower().startswith("match_priority ="):
                try:
                    value = int(line.split("=")[1].strip())
                    if priority == 0 or value == priority:
                        new_relative_path = get_relative_path(ini_file_path, location)
                        new_relative_path = ".\\" + new_relative_path
                        final(new_relative_path)
                        break
                except ValueError:
                    pass  # not a valid number
    except Exception as e:
        print(f"❌ Error processing file: {ini_file_path}\nReason: {e}\n")


def process(folder_path, priority, location):
    for root, dirs, files in os.walk(folder_path):
        # Skip disabled folders
        dirs[:] = [d for d in dirs if not d.lower().startswith("disabled")]
        for file in files:
            file_lower = file.lower()
            if (
                file_lower.endswith(".ini")
                and file_lower != "desktop.ini"
                and "icon" not in file_lower
                and not file_lower.startswith("disabled")
            ):
                ini_file_path = os.path.normpath(os.path.join(root, file))
                change(ini_file_path, priority, location)


if __name__ == "__main__":
    location = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.getcwd())
    master = get_master_ini_file(location)
    if not master:
        # Without the merged master INI the mod would be deleted but stay listed in it: stop before touching anything.
        print("❌ No merged master .ini ('; Merged Mod') found in this folder. Nothing was deleted.")
        sys.exit(1)
    if glob.glob(os.path.join(glob.escape(location), "randomizer_backup_*.ini.txt")):
        # Deleting renumbers the skins, but the Randomizer has most of them disabled and will restore the old master.
        print("❌ The Randomizer is ON. Turn it off first, then delete the mod. Nothing was deleted.")
        sys.exit(1)
    print("Enter the Mod index to remove it (or '/' to quit): ")
    user_input = input().strip()
    if user_input == "/":
        print("✅ No changes were made!")
    elif not user_input.isdigit():
        print("❌ Please enter a number. No changes were made.")
    else:
        a = int(user_input)
        process(location, a, location)
        if deleted and a > 0:
            try:
                compact_slots(location, master, a)
            except Exception as e:
                print(f"⚠️ Mod deleted, but renumbering failed: {e}")
