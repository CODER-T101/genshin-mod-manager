import os
import re
import sys

try:
    import master_ini as mi
except ImportError:
    from scripts import master_ini as mi

PRIORITY_RE = re.compile(r"^\s*match_priority\s*=\s*(-?\d+)", re.I)
DISABLED_RE = re.compile(r"^disabled[_-]?", re.I)


def safe_print(text):
    try:
        print(text)
    except (UnicodeEncodeError, OSError):
        try:
            print(text.encode("ascii", errors="replace").decode("ascii"))
        except Exception:
            pass
    try:
        sys.stdout.flush()
    except Exception:
        pass


def is_disabled(name):
    return bool(DISABLED_RE.match(name))


def is_backup_folder(name, siblings):
    return is_disabled(name) and DISABLED_RE.sub("", name).lower() in siblings


def wanted_ini(name):
    low = name.lower()
    return low.endswith(".ini") and low != "desktop.ini" and "icon" not in low and not is_disabled(name)


def slot_pattern(folder_path):
    """Slot checks ($\\<namespace>\\swapvar == N) of the character this folder belongs to, or None."""
    char = mi.char_dir_of(folder_path)
    master = mi.find_master(char) if char else None
    ns = mi.namespace(mi.read_text(master)) if master else None
    return re.compile(r"^.*?" + mi.slot_re(ns).pattern, re.I) if ns else None


def file_priorities(path, pattern=PRIORITY_RE):
    found = {}
    try:
        with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                m = pattern.match(line)
                if m:
                    found.setdefault(int(m.group(1)), line.strip())
    except Exception as e:
        safe_print(f"Error processing file: {path}")
        safe_print(f"Reason: {e}")
    return found


def process(folder_path, priority):
    safe_print(f"Scanning folder: {folder_path}")
    safe_print(f"Looking for priority: {priority if priority != 0 else 'ALL'}")
    pattern = slot_pattern(folder_path) or PRIORITY_RE

    results = []
    file_count = 0
    for root, dirs, files in os.walk(folder_path):
        siblings = {d.lower() for d in dirs if not is_disabled(d)}
        dirs[:] = [d for d in dirs if not is_backup_folder(d, siblings)]
        rel_parts = os.path.relpath(root, folder_path).split(os.sep)
        off = any(is_disabled(p) for p in rel_parts if p != ".")
        for name in files:
            if not wanted_ini(name):
                continue
            path = os.path.normpath(os.path.join(root, name))
            file_count += 1
            for value, line in file_priorities(path, pattern).items():
                if priority == 0 or value == priority:
                    results.append({"priority": value, "line": line, "path": path, "off": off})

    safe_print(f"Scanned {file_count} INI files")
    results.sort(key=lambda r: (r["priority"], r["path"].lower()))

    if not results:
        if priority == 0:
            safe_print("\n⚠ No INI files with match_priority found")
        else:
            safe_print(f"\n⚠ No INI files found with priority {priority}")
        return

    safe_print(f"\nFound {len(results)} INI file(s) with matching priority:")
    safe_print("=" * 80)
    for r in results:
        safe_print(f"Priority: {r['priority']}{' (off)' if r['off'] else ''}")
        safe_print(f"Line: {r['line']}")
        safe_print(f"Path: {r['path'].replace(os.sep, '/')}")
        safe_print("-" * 80)


def read_priority():
    if len(sys.argv) > 2:
        raw = sys.argv[2]
        safe_print(f"Using priority: {raw}")
    else:
        try:
            raw = input().strip() or "0"
        except EOFError:
            raw = "0"
    try:
        return int(raw)
    except ValueError:
        safe_print("Invalid input. Please enter a number.")
        sys.exit(1)


if __name__ == "__main__":
    if sys.platform == "win32":
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    safe_print("Welcome! 😊")
    folder = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    try:
        process(folder, read_priority())
    except Exception as e:
        safe_print(f"Critical error: {e}")
        sys.exit(1)
