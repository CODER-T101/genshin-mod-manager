import os
import sys

mods_folder = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()

def disable_folders_in_current_dir(characters):
    """
    Disable all folders except those containing any of the character names.
    
    Args:
        characters: list of character names to skip (keep enabled)
    
    Returns:
        tuple: (renamed_any, found_characters)
    """
    try:
        found_characters = []
        renamed_any = False
        
        for item in os.listdir(mods_folder):
            item_path = os.path.join(mods_folder, item)

            # Only target folders
            if os.path.isdir(item_path):
                if not item.lower().startswith("disabled"):
                    # Check if any character name is in the folder name
                    should_skip = any(char in item.lower() for char in characters)
                    
                    if not should_skip:
                        # Disable this folder
                        new_name = "DISABLED" + item
                        new_path = os.path.join(mods_folder, new_name)
                        os.rename(item_path, new_path)
                        renamed_any = True
                    else:
                        # This folder contains a character to skip
                        found_characters.append(item)
                else:
                    print(f"Already disabled: {item}")
        
        return renamed_any, found_characters
    except Exception as e:
        print(f"Error 101: {e}")
        return False, found_characters

def remove_all_disabled_from_folders():
    """Remove DISABLED prefix from all folders"""
    try:
        for item in os.listdir(mods_folder):
            item_path = os.path.join(mods_folder, item)
            if os.path.isdir(item_path) and not os.path.islink(item_path):
                if item.startswith("DISABLED"):
                    new_name = os.path.join(mods_folder, item.replace("DISABLED", "", 1))
                    if new_name != item_path:
                        os.rename(item_path, new_name)
    except Exception as e:
        print(f"Error 102: {e}")

if __name__ == "__main__":
    # Get character names to skip (keep enabled)
    user_input = input("Enter the character(s) to skip (space-separated): ").strip()
    
    if not user_input:
        print("No characters specified. Disabling all folders...")
        characters = []
    else:
        # Convert to lowercase list for case-insensitive matching
        characters = [char.lower() for char in user_input.split()]
    
    print(f"\nSearching for: {', '.join(characters) if characters else 'None (disable all)'}")
    print(f"Mods folder: {mods_folder}\n")
    
    # First, remove all existing "DISABLED" prefixes
    print("Step 1: Enabling all folders...")
    remove_all_disabled_from_folders()

    # Then, disable folders as needed
    print("\nStep 2: Disabling folders (except specified characters)...")
    processed, found = disable_folders_in_current_dir(characters)
    
    if processed:
        if found:
            print("\n✅ Folders ENABLED (skipped) based on your input:\n")
            for folder in sorted(found):
                print(f"  • {folder}")
            print(f"\nTotal enabled: {len(found)} folder(s)")
            print("--------------------------------------\n")
        else:
            print("\n⚠️ No matching folders found. All folders are disabled.\n")
    else:
        print("\n✅ No folders needed to be disabled.\n")