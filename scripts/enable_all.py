import os
import sys

def remove_all_disabled_from_folders(path):
    try:
        for item in os.listdir(path):
            item_path = os.path.join(path, item)
            if os.path.isdir(item_path) and not os.path.islink(item_path):
                new_name = os.path.join(path, item.replace("DISABLED", ""))
                if new_name != item_path:  # Avoid renaming if the name remains unchanged
                    os.rename(item_path, new_name)
        return 1
    except Exception as e:
        print(f"Error: {e}")
        return 0 

# Use the directory where the script is located
directory_path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
if remove_all_disabled_from_folders(directory_path):
    print("═══════════════════════════════════════════════════════════")
    print("     Enabled!")
