import os
import re
import shutil
import sys

#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------ORFIX applier-----------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------

PS_T_RE = re.compile(r'^\s*ps-t\d+\s*=', re.IGNORECASE)
ORFIX_LINE = r"run = CommandList\global\ORFix\ORFix"

hashes = ["faceheaddiffuse", "faceheadnormalmap"]
commands = []

def insert_orfix_after_ps(lines):
    """
    Insert ORFix after each ps-t group, skipping if already present.
    Deduplicate consecutive ORFix lines.
    """
    new_lines = []
    i = 0
    
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # Check if line contains any known hash or command
        if any(h in stripped.lower() for h in hashes) or any(c in stripped for c in commands):
            new_lines.append(line)
            i += 1
            while i < len(lines):
                stripped = lines[i].strip()  # update each loop
                if "run=command" in stripped.replace(" ", "").lower():
                    commands.append(stripped.replace(" ", "").split("=")[1])
                elif "[" in stripped:  # safer than using lines[i]
                    break
                new_lines.append(lines[i])
                i += 1
            continue

        if PS_T_RE.match(stripped):
            # Found start of a ps-t group
            j = i + 1
            while j < len(lines):
                nxt = lines[j].strip()
                if nxt == "" or nxt.startswith(";") or PS_T_RE.match(nxt):
                    j += 1
                else:
                    break

            # Check if ORFix already in this block
            block = [l.strip().lower() for l in lines[i:j]]
            has_orfix_in_block = False
            for l in block:
                if l == ORFIX_LINE.lower():
                    has_orfix_in_block = True

            # Look immediately after the block for ORFix
            k = j
            while k < len(lines) and (lines[k].strip() == "" or lines[k].strip().startswith(";")):
                k += 1
            has_orfix_after = (k < len(lines) and lines[k].strip().lower() == ORFIX_LINE.lower())

            # Indentation
            indent_line = lines[j-1] if j > i else line
            indent = " " * (len(indent_line) - len(indent_line.lstrip()))

            # Copy block
            new_lines.extend(lines[i:j])

            # Add ORFix if not already present
            if not has_orfix_in_block and not has_orfix_after:
                new_lines.append(f"{indent}{ORFIX_LINE}\n")

            i = j
        else:
            # Deduplicate consecutive ORFix lines
            if stripped.lower() == ORFIX_LINE.lower():
                if new_lines and new_lines[-1].strip().lower() == ORFIX_LINE.lower():
                    i += 1
                    continue
            new_lines.append(line)
            i += 1

    return new_lines


def process_ini_file(filepath):
    with open(filepath, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()

    modified = insert_orfix_after_ps(lines)

    if modified != lines:
        backup_path = filepath + ".bak"
        if not os.path.exists(backup_path):
            shutil.copy(filepath, backup_path)

        with open(filepath, "w", encoding="utf-8") as f:
            f.writelines(modified)

        print(f"Processed: {filepath}")
    else:
        print(f"No changes: {filepath}")


def main(ini_file_path):
    base_dir = os.path.dirname(ini_file_path)
    for root, _, files in os.walk(base_dir):
        for file in files:
            if file.lower().endswith(".ini") and "disabled" not in file.lower():
                process_ini_file(os.path.join(root, file))


#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------Priority Finder----------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------
#-----------------------------------------------------------------------------------------------------------------------------------------------------------

def remove(ini_file_path):
    updated_content = []
    
    with open(ini_file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    for line in lines:
        stripped = line.strip()
        if stripped.lower().startswith('run = commandlist\\global\\orfix\\orfix'):
            continue
        updated_content.append(line)
    
    with open(ini_file_path, 'w', encoding='utf-8') as f:
        f.writelines(updated_content)


def change(ini_file_path, priority):
    t = 0
    try:
        with open(ini_file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for line in lines:
            if line.lower().startswith('match_priority ='):
                try:
                    value = int(line.split('=')[1].strip())
                    if priority == 0 or value == priority:
                        print(f"Applying ORFIX to {ini_file_path} (Priority: {value})...")
                        remove(ini_file_path)
                        main(ini_file_path)
                        t = 1
                except ValueError:
                    pass  # ignore if not a valid number

            if t == 1:
                break

    except Exception as e:
        print(f"Error processing file: {ini_file_path}\nReason: {e}\n")


def process(folder_path, priority):
    print(f"\n{'='*60}")
    print(f"Processing folder: {folder_path}")
    print(f"Target priority: {'ALL' if priority == 0 else priority}")
    print(f"{'='*60}\n")
    
    processed_count = 0
    for root, dirs, files in os.walk(folder_path):
        # Skip disabled folders
        dirs[:] = [d for d in dirs if not d.lower().startswith('disabled')]
        for file in files:
            file_lower = file.lower()
            if file_lower.endswith('.ini') and file_lower != 'desktop.ini' and 'icon' not in file_lower and not file_lower.startswith('disabled'):
                ini_file_path = os.path.normpath(os.path.join(root, file))
                change(ini_file_path, priority)
                processed_count += 1
    
    print(f"\n{'='*60}")
    print(f"Processing complete! Checked {processed_count} INI file(s)")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    print("Welcome! 😊\n")
    
    # Use command-line argument if provided, otherwise use current directory
    if len(sys.argv) > 1:
        folder_path = sys.argv[1]
        print(f"Using folder from command line: {folder_path}\n")
    else:
        folder_path = os.path.dirname(os.path.abspath(__file__))
        print(f"Using script directory: {folder_path}\n")
    
    # Use priority from command-line if provided, otherwise ask
    if len(sys.argv) > 2:
        try:
            priority = int(sys.argv[2])
            print(f"Using priority from command line: {priority}\n")
            process(folder_path, priority)
            print("\nDone!")
        except ValueError:
            print("Error: Invalid priority number provided")
            sys.exit(1)
    else:
        # Original interactive mode
        print("Interactive Mode")
        print("-" * 40)
        while True:
            try:
                user_input = input("Enter priority number (0 for all, '/' to exit): ")
                if user_input.strip() == "/":
                    print("Exiting...")
                    break
                a = int(user_input)
                process(folder_path, a)
            except ValueError:
                print("Invalid input. Please enter a number or '/' to exit.\n")
                continue
            except KeyboardInterrupt:
                print("\n\nInterrupted by user. Exiting...")
                break