import os
import re
import sys

def remove_all_disabled_from_folders(path):
    try:
        items = os.listdir(path)
    except Exception as e:
        print(f"Error: {e}")
        return 0
    for item in items:
        item_path = os.path.join(path, item)
        # only a leading "DISABLED" (the old code also cut it out of the middle of names)
        if os.path.isdir(item_path) and not os.path.islink(item_path) and item.upper().startswith("DISABLED"):
            new_name = os.path.join(path, re.sub(r"^disabled[_\- ]?", "", item, flags=re.I))
            if os.path.exists(new_name):
                print(f"Skipped '{item}': '{os.path.basename(new_name)}' already exists")
                continue
            try:
                os.rename(item_path, new_name)
            except Exception as e:                   # one locked folder must not stop the others
                print(f"Could not enable '{item}': {e}")
    return 1

# Use the directory where the script is located
directory_path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
if remove_all_disabled_from_folders(directory_path):
    print("═══════════════════════════════════════════════════════════")
    print("     Enabled!")
