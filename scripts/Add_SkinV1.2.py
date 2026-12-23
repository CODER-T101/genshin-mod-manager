# -*- coding: utf-8 -*-
import os
import glob
import shutil
import sys
import io

os.system("chcp 65001 >nul")

_encoding = getattr(sys.stdout, "encoding", None) or ""
if _encoding.lower() != "utf-8":
    try:
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    except Exception:
        # fallback: don't crash if sys.stdout.buffer isn't available
        pass

def parse_args():
    args = sys.argv[1:]
    return {
        "merge_all": "-all" in args
    }

def create_backup(file_path):
    try:
        # Generate the backup file path with "DISABLED" at the start of the filename
        base_name = os.path.basename(file_path)
        dir_name = os.path.dirname(file_path)
        backup_file_name = f"DISABLED_{base_name}"
        backup_file_path = os.path.join(dir_name, backup_file_name)

        if os.path.exists(backup_file_path):
            return backup_file_path
        
        # Make a backup of the original file
        shutil.copy(file_path, backup_file_path)
        return backup_file_path
    except Exception as e:
        print(f"Error in create_backup: {e}")
        raise

def get_master_ini_file():
    try:
        script_dir = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
        ini_files = glob.glob(os.path.join(script_dir, "*.ini"))
        
        ini_files = [file for file in ini_files if os.path.basename(file).lower() != "desktop.ini" and ('disabled' not in os.path.basename(file).lower() and 'icon' not in os.path.basename(file).lower())]

        if not ini_files:
            raise FileNotFoundError("No .ini file found in the script's folder.")
            
        for i,file in enumerate(ini_files):
            with open(file, encoding='utf-8', errors='surrogateescape') as f:
                merge_content = f.readlines()
            
            for line in merge_content:
                if line.strip().lower().replace(" ", "").startswith(';mergedmod'):
                    print(f"Master .ini file found: {ini_files[i]}\n")
                    return ini_files[i]

    except Exception as e:
        print(f"Error in get_master_ini_file: {e}")
        raise

def get_swapvar_and_namespace_from_master_ini(master_ini_path,n):
    try:
        swapvar_value = 0
        namespace = ""       
        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
            in_keyswap_section = False
            for line in f:
                line = line.strip()
                
                if line.strip().lower().startswith('[keyswap]'):
                    in_keyswap_section = True
                    continue

                if in_keyswap_section:
                    if "$swapvar" in line:
                        try:
                            # Get the existing swapvar values and determine the next available value
                            existing_values = line.split('=')[1].strip().split(',')
                            swapvar_value = max(map(int, existing_values)) + 1  # Find the max value and increment
                            if n == 1:
                                print(f"Found existing swapvar values: {existing_values}. Next swapvar will be: {swapvar_value}\n\n")
                            break
                        except ValueError:
                            print("Error in updating swapvar values")
                            pass
                    
                if "namespace" in line.lower():
                    parts = line.split('=')  # Corrected to split by '='
                    if len(parts) == 2:
                        namespace = parts[1].strip()
        
        return swapvar_value, namespace
    except Exception as e:
        print(f"Error in get_swapvar_and_namespace_from_master_ini: {e}")
        raise

def get_relative_path(file_path, base_dir):
    try:
        relative_path = os.path.relpath(file_path, base_dir).replace(os.sep, '\\')
        return relative_path
    except Exception as e:
        print(f"Error in get_relative_path: {e}")
        raise

def is_merged_mod_ini(ini_file_path):
    # Check if the .ini file is a merged mod or a master ini.
    try:
        with open(ini_file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read().lower()
        has_merged = ";mergedmod" in content.strip().replace(" ","")
        has_namespace = "namespace" in content
        return (bool(has_merged), bool(has_namespace))
    except Exception as e:
        print(f"Error in is_merged_mod_ini: {e}")
        raise

def process_namespace_ini_files(path_key_value,namespace,namespace2):
    path_key_value = {key.strip().removeprefix('.\\'): value for key, value in path_key_value.items()}
    is_in_texture = False
    updated_content = []
    for key,value in path_key_value.items():
        key = os.path.normpath(key)
        with open(key, encoding="utf-8", errors="surrogateescape") as f:
            lines = f.readlines()
    
        for line in lines:
            if line.strip().lower().startswith('[textureoverride') or line.strip().lower().startswith('[shaderoverride'):
                is_in_texture = True
            
            if is_in_texture:
                if not line.split() or (line.strip().startswith('[') and 'textureoverride' not in line.lower()):
                    is_in_texture = False

            
            if is_in_texture and line.strip().lower().startswith('match_priority'):
                updated_content.append(f"match_priority = {value}\n")
                continue
            
            if is_in_texture and line.strip().startswith(f'if $\\{namespace2}\\swapvar') or line.strip().startswith(f'if $\\{namespace}\\swapvar'):
                updated_content.append(f"if $\\{namespace}\\swapvar == {value}\n")
                continue
                
            updated_content.append(line)           
        
        with open(key, 'w', encoding="utf-8", errors="surrogateescape") as f:  # overwrite, byte-for-byte safe
            f.writelines(updated_content)

        updated_content = []  # Clear the list for the next file

def merge_ini(master_ini_path, new_ini_path, mod_paths,namespace):
    # Read the content of the master INI file

    mod_paths_set = {os.path.normpath(path.strip()) for path in mod_paths}  # Normalize paths
    swapvar, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
    base_dir = os.path.dirname(master_ini_path)
    # Prepare to update content
    process_ini_file(new_ini_path, swapvar, master_ini_path , base_dir , namespace)
    for  paths in mod_paths_set:
        process_ini_file(paths, swapvar, master_ini_path , base_dir , namespace, 1 )
    
    return swapvar

def rename_file_with_disable(new_ini_path):
    directory, filename = os.path.split(new_ini_path)
    new_filename = f"DISABLED{filename}"
    new_file_path = os.path.join(directory, new_filename)
    os.rename(new_ini_path, new_file_path)
    return new_file_path

def merge_master_inis(master_ini_path, new_ini_path):
    # Backup both files before merging
    backup_master_ini = create_backup(master_ini_path)
    to_add_path = new_ini_path.replace(os.path.dirname(master_ini_path), "").lstrip("\\")
    to_add_path = os.path.normpath(os.path.dirname(to_add_path))


    with open(new_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
        new_ini_content = f.readlines()

    swapvar_value, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)

    mod_paths = []                      # stays empty if the file has no "; Merged Mod:" line
    for i,line in enumerate(new_ini_content):
        if line.strip().lower().replace(" ", "").startswith(';mergedmod'):
            paths = line.split(":", 1)[1].strip() if ":" in line else ""   # works with or without spaces
            mod_paths = [path.strip() for path in paths.split(",") if path.strip()]
            mod_paths = [os.path.join(".", to_add_path, path.lstrip(".\\")) for path in mod_paths]

    swapvar_value = merge_ini(master_ini_path,new_ini_path, mod_paths,namespace)
    # new_file_path = rename_file_with_disable(new_ini_path)
    return mod_paths, swapvar_value




def process_ini_file(new_ini_path, swapvar_value, master_ini_path, base_dir, namespace, merged = 0):
    try:

        backup_master_ini = create_backup(master_ini_path)
        backup_new_ini = create_backup(new_ini_path)

        if os.path.abspath(new_ini_path) == os.path.abspath(master_ini_path):
            return

        with open(new_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
            new_ini_content = f.readlines()

        updated_content = []
        Check_Empty_Lines = 0
        in_texture_override = False
        in_if_block = False
        match_priority_found = False
        if_block_found = False
        in_hash = False

        for i, line in enumerate(new_ini_content):
            stripped_line = line.strip()

            if in_texture_override and in_hash:
                if 'match_priority' in stripped_line:
                    match_priority_found = True
                    updated_content.append(f'match_priority = {swapvar_value}\n')
                    continue
                elif not match_priority_found:
                    updated_content.append(f'match_priority = {swapvar_value}\n')
                if f'if $\\{namespace}\\swapvar' in stripped_line or (f'if $\\' in stripped_line and '\\swapvar' in stripped_line):
                    if_block_found = True
                    if merged == 1:
                        updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                        updated_content.append(f'   {line}')
                    else:
                        updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                    in_hash = False
                    continue
                elif not if_block_found:
                    updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                    in_if_block = True
                    in_hash = False

            if merged == 1:
                if stripped_line.strip() == "" and in_texture_override:
                    continue
                elif stripped_line.strip().startswith('[') and in_texture_override:
                    in_texture_override = False
                    updated_content.append('endif\n\n')

            if stripped_line.strip().lower().startswith('[textureoverride') or stripped_line.strip().lower().startswith('[shaderoverride'):
                match_priority_found = False
                if_block_found = False
                if in_if_block:
                    if merged == 1:
                        updated_content.append('endif\nendif\n\n')
                    else:
                        updated_content.append('endif\n\n')
                    in_if_block = False
                in_texture_override = True
                updated_content.append(line)
                continue

            if in_texture_override and stripped_line.strip().startswith('hash ='):
                in_hash = True
                updated_content.append(line)
                continue

            if in_if_block:
                next_line = new_ini_content[i + 1].strip() if i + 1 < len(new_ini_content) else ''
                updated_content.append(f'    {line}')


                if not next_line and Check_Empty_Lines == 0:
                    next_lines = new_ini_content[i+1:i+6]  # Look ahead at the next 5 lines
                    for next_line in next_lines:
                        next_line = next_line.strip()
                        if next_line.strip().startswith("["):  # New section begins, don't close block
                            break
                        elif next_line:  # Content exists after the empty line
                            Check_Empty_Lines = 1  # Indicate there is content
                            break

                if next_line.strip().startswith('['):
                    if merged == 1:
                        updated_content.append('endif\nendif\n\n')
                    else:
                        updated_content.append('endif\n\n')
                    in_if_block = False
                    in_hash = False
                    in_texture_override = False
           
                continue

            updated_content.append(line)

        if in_if_block:
            if merged == 1:
                updated_content.append('endif\nendif\n\n')
            else:
                updated_content.append('endif\n\n')

        with open(new_ini_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.writelines(updated_content)

        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
            master_ini_content = f.readlines()

        in_keyswap_section = False
        in_merged_mod_section = False
        new_relative_path = get_relative_path(new_ini_path, base_dir)

        new_relative_path = ".\\" + new_relative_path  # Correct this line

        for i, line in enumerate(master_ini_content):
            stripped_line = line.strip()

            if stripped_line.strip().lower().startswith('[keyswap]'):
                in_keyswap_section = True
                continue

            if in_keyswap_section and '$swapvar' in stripped_line:
                existing_values = stripped_line.split('=')[1].strip().split(',')
                existing_values = list(map(str.strip, existing_values))
                if str(swapvar_value) not in existing_values:
                    existing_values.append(str(swapvar_value))
                master_ini_content[i] = f"$swapvar = {','.join(existing_values)}\n"
    
            if stripped_line.strip().lower().startswith('; merged mod:'):
                in_merged_mod_section = True
                parts = line.split(':')[1].strip().split(',')
                if new_relative_path not in parts:
                    parts.append(new_relative_path)
                    parts = [part.strip().lstrip('.\\') for part in parts]
                    master_ini_content[i] = "; Merged Mod: " + ', '.join([part.strip() if part.startswith(".\\") else (".\\" + part).strip() for part in parts]) + "\n"

        if not in_merged_mod_section:
            master_ini_content.append(f"; Merged Mod: {new_relative_path}\n")

        with open(master_ini_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.writelines(master_ini_content)
    
    except Exception as e:
        print(f"Error in process_ini_file: {e}")
        raise

def process_folder(folder_path, options):
    try:
        master_ini_path = get_master_ini_file()
        base_dir = os.path.dirname(master_ini_path)
        
        swapvar_value, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
        
        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
            master_ini_content = f.readlines()

        # Extract all already added relative paths from the "Merged Mod" section
        added_files = []
        x = 0
        for line in master_ini_content:
            if 'mergedmod:' in line.strip().replace(" ","").lower():
                parts = line.split(':')[1].strip().split(',')
                added_files.extend([part.strip() for part in parts])
        
        # Normalize paths for comparison
        added_files = [os.path.relpath(os.path.join(base_dir, f.strip('.\\')), start=base_dir) for f in added_files if f.strip()]

        '''for f in added_files:
            print(f"\nfiles: {f}\n")'''

        mod_folder_swapvar_map = {}  # Keeps track of mod folder to swapvar mapping
        merged_mods = []

        # First pass: identify merged mods
        for root, dirs, files in os.walk(folder_path):
            dirs[:] = [d for d in dirs if not d.strip().lower().startswith('disabled')]
            files[:] = [f for f in files if not f.strip().lower().startswith('disabled')]

            for file in files:
                if file.lower().endswith('.ini') and file.lower() != 'desktop.ini':
                    new_ini_path = os.path.normpath(os.path.join(root, file))

                    relative_path = os.path.relpath(new_ini_path, base_dir).replace("\\", "/")
                    relative_path_alt = os.path.relpath(new_ini_path, base_dir).replace("/", "\\")

                    if any(relative_path == added_file or relative_path_alt == added_file for added_file in added_files):
                        continue  # Skip files already handled by merged mods

                    if new_ini_path == master_ini_path:
                        continue

                    check_merge, merge_type = is_merged_mod_ini(new_ini_path)
                    if check_merge and merge_type:
                        merged_mods.append(new_ini_path)

        # Process merged mods first
        for merged_ini in merged_mods:
            print(f"Found merged mod INI: {merged_ini}")
            if options["merge_all"]:
                a = 'y'
            else:
                a = input(f"Do you want to merge this merged mod into {master_ini_path} (y/n)? ")
                x = 1

            if a.lower() in ('y', 'yes'):
                added_files.append(os.path.relpath(merged_ini, start=base_dir))
                merged_added, swapvar_new_value = merge_master_inis(master_ini_path, merged_ini)
                swapvar_value = swapvar_value + 1
                for i in merged_added:
                    i = i.strip('.\\')
                    added_files.append(i)
                print("\n")
            elif a.lower() == 'n':
                continue
            else:
                print("Invalid Input!")

        # Second pass: process remaining individual INIs
        for root, dirs, files in os.walk(folder_path):
            dirs[:] = [d for d in dirs if not d.strip().lower().startswith('disabled')]
            files[:] = [f for f in files if not f.strip().lower().startswith('disabled')]

            for file in files:
                if file.lower().endswith('.ini') and file.lower() != 'desktop.ini':
                    new_ini_path = os.path.normpath(os.path.join(root, file))
                    if new_ini_path == master_ini_path:
                        continue

                    relative_path = os.path.relpath(new_ini_path, base_dir).replace("\\", "/")
                    relative_path_alt = os.path.relpath(new_ini_path, base_dir).replace("/", "\\")

                    if any(relative_path == added_file or relative_path_alt == added_file for added_file in added_files):
                        continue  # Skip files already handled by merged mods

                    print(f"Found new .ini file: {os.path.relpath(new_ini_path, base_dir)}")
                    x = 1
                    if options["merge_all"]:
                        user_input = 'y'
                    else:
                        user_input = input("Do you want to add this ini to the master (y/n)? ")
                        print("\n")

                    if user_input.lower() in ('y', 'yes'):
                        relative_root = os.path.relpath(root, base_dir)
                        top_mod_folder = relative_root.split(os.sep)[0]
                        if top_mod_folder not in mod_folder_swapvar_map:
                            mod_folder_swapvar_map[top_mod_folder] = swapvar_value
                            swapvar_value += 1
                        current_swapvar = mod_folder_swapvar_map[top_mod_folder]

                        process_ini_file(new_ini_path, current_swapvar, master_ini_path, base_dir, namespace)

        return x

    except Exception as e:
        print(f"Error in process_folder: {e}")
        raise

if __name__ == "__main__":
    print("Welcome to ADD_SkinV1.2!😊")
    folder_path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    options = parse_args()
    if process_folder(folder_path, options) == 0:
        print("No ini file found!")
    print("Thanks for using this Tool!😊")
    if not options["merge_all"]:
        input("Press Enter to Exit...")