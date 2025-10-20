import os
import shutil
import sys

# Source folder where images are located
source_folder = r"genshin_characters"

# Destination folder: same directory as this script
dest_root = mods_folder = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
print(f"destination: {dest_root}")
# Allowed image extensions
image_extensions = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

# Get list of existing folders (case-insensitive mapping)
existing_folders = {folder.lower(): folder for folder in os.listdir(dest_root) if os.path.isdir(os.path.join(dest_root, folder))}

# Process each image
for filename in os.listdir(source_folder):
    if filename.lower().endswith(image_extensions):
        # Full path to source image
        source_path = os.path.join(source_folder, filename)

        # Base name without extension
        base_name = os.path.splitext(filename)[0].lower()

        # Possible target folder names: exact or "disabled" prefix
        possible_folders = [base_name, f"disabled{base_name}"]

        copied = False
        for pf in possible_folders:
            if pf in existing_folders:
                dest_folder = os.path.join(dest_root, existing_folders[pf])
                dest_path = os.path.join(dest_folder, filename)
                shutil.copy2(source_path, dest_path)
                print(f"Copied {filename} to {dest_folder}")
                copied = True
                break

        if not copied:
            print(f"Skipping {filename}, no matching folder found")

print("Finished copying images to matching folders (including disabled ones).")
