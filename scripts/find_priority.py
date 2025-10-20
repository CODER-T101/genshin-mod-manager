import os
import sys

def change(ini_file_path, priority, results):
    """Check INI file for priority and add to results list"""
    try:
        with open(ini_file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()

        for line in lines:
            if line.lower().startswith('match_priority ='):
                try:
                    value = int(line.split('=')[1].strip())
                    if priority == 0 or value == priority:
                        results.append({
                            'priority': value,
                            'line': line.strip(),
                            'path': ini_file_path
                        })
                except ValueError:
                    pass  # ignore if not a valid number
                break  # Only check first match_priority in each file

    except Exception as e:
        print(f"Error processing file: {ini_file_path}\nReason: {e}\n")

def process(folder_path, priority):
    """Process all INI files and collect results"""
    results = []
    
    for root, dirs, files in os.walk(folder_path):
        # Skip disabled folders
        dirs[:] = [d for d in dirs if not d.lower().startswith('disabled')]
        for file in files:
            file_lower = file.lower()
            if file_lower.endswith('.ini') and file_lower != 'desktop.ini' and 'icon' not in file_lower and not file_lower.startswith('disabled'):
                ini_file_path = os.path.normpath(os.path.join(root, file))
                change(ini_file_path, priority, results)
    
    # Sort by priority in ascending order
    results.sort(key=lambda x: x['priority'])
    
    # Display results
    if results:
        print(f"\nFound {len(results)} INI file(s) with priority:")
        print("=" * 80)
        for item in results:
            print(f"Priority: {item['priority']}")
            print(f"Line: {item['line']}")
            print(f"Path: {item['path']}")
            print("-" * 80)
    else:
        print("\nNo matching priorities found.")

if __name__ == "__main__":
    print("Welcome! 😊")
    folder_path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    
    # Check if priority was passed as second argument
    if len(sys.argv) > 2:
        a = sys.argv[2]
        print(f"Using priority: {a}")
    else:
        a = input("Enter the priority number to find or 0 to print all priority numbers: ").strip()
        if not a.isdigit():
            print("Invalid input. Please enter a number.")
            sys.exit(1)
    
    process(folder_path, int(a))