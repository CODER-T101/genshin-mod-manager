import os
import glob
import shutil
import sys

master = ""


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
            with open(file, encoding="utf-8") as f:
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
    a = input(f"Do you want to delete {relative} (y/n): ")
    if a.lower() == "y":
        norm_path = os.path.normpath(relative.lstrip(".\\"))
        parent_folder = norm_path.split(os.sep)[0]

        if os.path.isdir(parent_folder):
            try:
                shutil.rmtree(parent_folder)
                print(f"✅ Deleted parent folder: {parent_folder}")
            except Exception as e:
                print(f"❌ Failed to delete {parent_folder}: {e}")
        else:
            print(f"⚠️ Parent folder not found: {parent_folder}")
        updated_content = []
        try:
            with open(master, "r", encoding="utf-8") as f:
                lines = f.readlines()

            for line in lines:
                line = line.replace((".\\" + relative + ","), "").replace("  ", " ")
                line = line.replace(relative, "").replace("  ", " ")

                if line.strip().startswith("$swapvar ="):
                    numbers = [x.strip() for x in line.split("=")[1].split(",")]
                    numbers = [x for x in numbers if x != str(user_input)]
                    line = "$swapvar = " + ",".join(numbers) + "\n"

                updated_content.append(line)

            with open(master, "w", encoding="utf-8") as f:
                f.writelines(updated_content)

        except FileNotFoundError:
            print(f"⚠️ Error: File '{master}' not found.")
        except Exception as e:
            print(f"❌ Error processing file: {master}\nReason: {e}\n")
    else:
        print("✅ No changes were made!\n\n")


def change(ini_file_path, priority, location):
    try:
        with open(ini_file_path, "r", encoding="utf-8") as f:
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
    location = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    master = get_master_ini_file(location)
    user_input = input("Enter the Mod index to remove it (or '/' to quit): ").strip()
    if user_input == "/":
        print("✅ No changes were made!")
    else:
        a = int(user_input)
        process(location, a, location)
