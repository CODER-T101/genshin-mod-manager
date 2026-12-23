import os
import re
import sys

def _set_number(line, value):
    """Replace only the number after the first '==' and keep the rest of the line (e.g. '&& $x', comments)."""
    return re.sub(r'(==\s*)-?\d+', lambda m: f"{m.group(1)}{value}", line, count=1)

def change(ini_file_path, swapvar_value):
    updated_content = []
    try:
        with open(ini_file_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
            lines = f.readlines()

            i = 0
            while i < len(lines):
                line = lines[i]
                if line.lower().startswith('match_priority ='):
                    updated_content.append(f"match_priority = {swapvar_value}\n")
                    i += 1
                    if i >= len(lines):
                        break
                    line = lines[i]
                    if line.lower().startswith('if $\\') and '==' in line:
                        updated_content.append(_set_number(line, swapvar_value))
                        i += 1
                elif line.startswith('if $\\') and '\\swapvar' in line and '==' in line:
                    updated_content.append(_set_number(line, swapvar_value))
                    i += 1
                else:
                    updated_content.append(line)
                    i += 1

        with open(ini_file_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.writelines(updated_content)

    except Exception as e:
        print(f"Error processing {ini_file_path}: {e}")


def process(folder_path, swapvar_value):
    for root, dirs, files in os.walk(folder_path):
        # Skip disabled directories
        dirs[:] = [d for d in dirs if not d.lower().startswith('disabled')]
        files[:] = [f for f in files if not f.lower().startswith('disabled')]
        for file in files:
            if file.lower().endswith('.ini'):
                if file.lower() == 'desktop.ini' or file.lower().startswith('disabled'):
                    continue
                new_ini_path = os.path.normpath(os.path.join(root, file))
                change(new_ini_path, swapvar_value)


if __name__ == "__main__":
    print("Welcome!😊")
    
    # Check if folder path was provided as command-line argument
    if len(sys.argv) > 1:
        folder_path = sys.argv[1]
        print(f"Target folder: {folder_path}")
    else:
        # Fallback to script's directory if no argument provided
        folder_path = os.path.dirname(os.path.abspath(__file__))
        print(f"Using script directory: {folder_path}")
    
    raw = input("Enter the priority Number : ").strip()
    if not raw.isdigit():
        print("Please enter a number. Nothing was changed.")
        sys.exit(1)
    swapvar_value = int(raw)
    process(folder_path, swapvar_value)
    print(f"\nPriority Number is changed to {swapvar_value} successfully\n")