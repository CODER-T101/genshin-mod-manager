import os
import sys

def change(ini_file_path, priority, results):
    """Check INI file for priority and add to results list"""
    try:
        with open(ini_file_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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
        # Use safe print for error messages
        safe_print(f"Error processing file: {ini_file_path}")
        safe_print(f"Reason: {e}")

def safe_print(text):
    """Print text safely, handling encoding errors - ALWAYS outputs something"""
    try:
        print(text)
        sys.stdout.flush()
    except (UnicodeEncodeError, OSError):
        # Fallback 1: Try to encode with 'replace' to substitute bad chars
        try:
            safe_text = text.encode('utf-8', errors='replace').decode('utf-8')
            print(safe_text)
            sys.stdout.flush()
        except:
            # Fallback 2: Use ASCII with replacement
            try:
                safe_text = text.encode('ascii', errors='replace').decode('ascii')
                print(safe_text)
                sys.stdout.flush()
            except:
                # Last resort: Print a placeholder so we know something happened
                try:
                    print("[Output contains unsupported characters]")
                    sys.stdout.flush()
                except:
                    pass

def process(folder_path, priority):
    """Process all INI files and collect results"""
    results = []
    
    safe_print(f"Scanning folder: {folder_path}")
    safe_print(f"Looking for priority: {priority if priority != 0 else 'ALL'}")
    
    file_count = 0
    for root, dirs, files in os.walk(folder_path):
        # Skip disabled folders
        dirs[:] = [d for d in dirs if not d.lower().startswith('disabled')]
        for file in files:
            file_lower = file.lower()
            if file_lower.endswith('.ini') and file_lower != 'desktop.ini' and 'icon' not in file_lower and not file_lower.startswith('disabled'):
                ini_file_path = os.path.normpath(os.path.join(root, file))
                change(ini_file_path, priority, results)
                file_count += 1
    
    safe_print(f"Scanned {file_count} INI files")
    
    # Sort by priority in ascending order
    results.sort(key=lambda x: x['priority'])
    
    # Display results
    if results:
        safe_print(f"\nFound {len(results)} INI file(s) with matching priority:")
        safe_print("=" * 80)
        
        for item in results:
            safe_print(f"Priority: {item['priority']}")
            safe_print(f"Line: {item['line']}")
            # Use forward slashes for path display (safer)
            safe_path = item['path'].replace('\\', '/')
            safe_print(f"Path: {safe_path}")
            safe_print("-" * 80)
    else:
        if priority == 0:
            safe_print("\n⚠ No INI files with match_priority found")
        else:
            safe_print(f"\n⚠ No INI files found with priority {priority}")


if __name__ == "__main__":
    # Configure stdout for UTF-8 on Windows
    if sys.platform == 'win32':
        try:
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        except:
            pass
    
    # Flush immediately to ensure output is captured
    safe_print("Welcome! 😊")
    sys.stdout.flush()
    
    folder_path = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    
    # Check if priority was passed as second argument
    if len(sys.argv) > 2:
        a = sys.argv[2]
        safe_print(f"Using priority: {a}")
        sys.stdout.flush()
    else:
        a = input().strip()
        if not a.isdigit():
            safe_print("Invalid input. Please enter a number.")
            sys.stdout.flush()
            sys.exit(1)
    
    try:
        process(folder_path, int(a))
    except Exception as e:
        safe_print(f"Critical error: {e}")
        sys.stdout.flush()
        sys.exit(1)