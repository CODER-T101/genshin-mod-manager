import os
import re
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
                    should_skip = any(char in _norm(item) for char in characters)
                    
                    if not should_skip:
                        # Disable this folder
                        new_name = "DISABLED" + item
                        new_path = os.path.join(mods_folder, new_name)
                        try:
                            os.rename(item_path, new_path)
                            renamed_any = True
                        except Exception as e:
                            print(f"Error 101 ({item}): {e}")
                    else:
                        # This folder contains a character to skip
                        found_characters.append(item)
                else:
                    print(f"Already disabled: {item}")
        
        return renamed_any, found_characters
    except Exception as e:
        print(f"Error 101: {e}")
        return False, found_characters

def _norm(text):
    """lowercase, without spaces/underscores/hyphens: "Hu Tao", "hu_tao" and "hutao" all match"""
    return re.sub(r"[\s_\-]+", "", text.lower())

def parse_characters(user_input):
    """Names separated by commas and/or spaces.
    With commas, a name may contain spaces ("hu tao, arataki itto"); without commas every word is a name.
    The old code split on spaces only, so "klee, keqing" searched for "klee," and Klee got disabled."""
    text = user_input.strip()
    parts = re.split(r"[,;]+", text) if re.search(r"[,;]", text) else text.split()
    names = []
    for part in parts:
        name = _norm(part)
        if name and name not in names:
            names.append(name)
    return names

def remove_all_disabled_from_folders():
    """Remove DISABLED prefix from all folders"""
    try:
        items = os.listdir(mods_folder)
    except Exception as e:
        print(f"Error 102: {e}")
        return
    for item in items:
        item_path = os.path.join(mods_folder, item)
        if os.path.isdir(item_path) and not os.path.islink(item_path) and item.startswith("DISABLED"):
            new_name = os.path.join(mods_folder, item[len("DISABLED"):])
            if os.path.exists(new_name):
                print(f"Skipped '{item}': '{os.path.basename(new_name)}' already exists")
                continue
            try:
                os.rename(item_path, new_name)
            except Exception as e:                   # keep going with the other folders
                print(f"Error 102 ({item}): {e}")

def safe_print(text):
    """Print text safely, handling encoding errors"""
    try:
        print(text)
        sys.stdout.flush()
    except (UnicodeEncodeError, OSError):
        # Fallback: encode to ASCII, replacing problematic characters
        try:
            safe_text = text.encode('ascii', errors='replace').decode('ascii')
            print(safe_text)
            sys.stdout.flush()
        except:
            # Last resort: just skip this output
            pass

if __name__ == "__main__":
    # Get character names to skip (keep enabled)
    print("Enter the character(s) to keep enabled (separate with spaces or commas):\n"
          "For Example: mavuika citlali xilonen   or   hu tao, klee, keqing")
    user_input = input()
    if not user_input:
        print("No characters specified. Disabling all folders...")
        characters = []
    else:
        characters = parse_characters(user_input)
    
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