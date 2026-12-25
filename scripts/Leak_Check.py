import os
import sys
import re
from collections import defaultdict

RE_IF = re.compile(r'^if\b', re.I)                  # "if $x", "if\t$x", "if($x)"
RE_ELSE = re.compile(r'^(else\s+if\b|elif\b|else\b)', re.I)
RE_ENDIF = re.compile(r'^endif\b', re.I)
RE_NAMESPACE = re.compile(r'^\s*namespace\s*=\s*(.+?)\s*$', re.I)


def check_ini_files(root_dir):
    leak_report = {}
    duplicate_sections = defaultdict(list)
    namespaces = defaultdict(list)          # namespace (lower) -> [(file, {section names})]
    re_section = re.compile(r'^\s*\[(.+?)\]')
    for subdir, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if not d.lower().startswith("disabled")]   # 3DMigoto ignores DISABLED mods
        for file in files:
            if (file.lower().endswith(".ini") and file.lower() != "desktop.ini"
                    and not file.lower().startswith("disabled")):
                file_path = os.path.join(subdir, file)
                stack = []
                issues = []
                seen_sections = set()
                file_ns = None

                try:
                    content = None
                    for encoding in ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']:
                        try:
                            with open(file_path, "r", encoding=encoding) as f:
                                content = f.readlines()
                            break
                        except (UnicodeDecodeError, UnicodeError):
                            continue
                    
                    if content is None:
                        print(f"WARNING: Could not decode {os.path.basename(file_path)}, skipping", flush=True)
                        continue

                    section = None
                    shader_text = False
                    for line_num, line in enumerate(content, start=1):
                        try:
                            stripped = line.strip()
                            if not stripped or stripped.startswith(';'):
                                continue
                            sec_match = re_section.match(stripped)
                            if sec_match:
                                # 3DMigoto checks if/endif per section: an 'if' cannot stay open into the next one
                                for if_line in stack:
                                    issues.append(f"Unmatched 'if' at line {if_line} (section [{section}] ends at line {line_num} without 'endif')")
                                stack = []
                                section = sec_match.group(1)
                                key = section.lower()           # 3DMigoto section names ignore case
                                shader_text = key.startswith("shaderregex") and "." in key
                                if key in seen_sections:
                                    duplicate_sections[file_path].append(
                                        f"Duplicate section [{section}] at line {line_num}"
                                    )
                                else:
                                    seen_sections.add(key)
                                continue
                            ns = RE_NAMESPACE.match(stripped)
                            if ns and section is None:
                                file_ns = ns.group(1).lower()
                            if shader_text:
                                continue
                            if RE_ELSE.match(stripped):
                                if not stack:
                                    issues.append(f"'{stripped.split()[0]}' without an open 'if' at line {line_num}")
                            elif RE_IF.match(stripped):
                                stack.append(line_num)
                            elif RE_ENDIF.match(stripped):
                                if stack:
                                    stack.pop()
                                else:
                                    issues.append(f"Unmatched 'endif' at line {line_num}")
                        except Exception:
                            continue
                    for if_line in stack:
                        issues.append(f"Unmatched 'if' at line {if_line} (missing 'endif')")

                    if file_ns:
                        namespaces[file_ns].append((file_path, seen_sections))

                    if issues:
                        leak_report[file_path] = issues
                        
                except Exception as e:
                    print(f"WARNING: Error reading {os.path.basename(file_path)}: {str(e)}", flush=True)
                    continue

    # Files may share a namespace on purpose (each keeps its own [Constants]/[Present]), but two
    # files in one namespace that define the same other section clash, e.g. two masters for one
    # character with two [KeySwap]. Reported under the first file.
    per_file_sections = {"constants", "present"}
    for ns, entries in namespaces.items():
        if len(entries) < 2:
            continue
        owner = {}
        for path, secs in entries:
            for s in secs - per_file_sections:
                if s in owner and owner[s] != path:
                    duplicate_sections[owner[s]].append(
                        f"Section [{s}] in namespace '{ns}' is also in: {os.path.relpath(path, root_dir)}")
                else:
                    owner.setdefault(s, path)

    return leak_report, duplicate_sections


if __name__ == "__main__":
    if sys.stdout.encoding != 'utf-8':
        import io
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', line_buffering=True)
    if len(sys.argv) > 1:
        root_directory = sys.argv[1]
        print(f"Checking directory: {root_directory}", flush=True)
    else:
        root_directory = os.path.dirname(os.path.abspath(__file__))
        print(f"Checking script's directory: {root_directory}", flush=True)
    
    if not os.path.exists(root_directory):
        print(f"Error: Directory does not exist: {root_directory}", flush=True)
        sys.exit(1)
    
    print("", flush=True)
    print("Scanning INI files...", flush=True)
    print("", flush=True)
    
    leaks, dupes = check_ini_files(root_directory)
    
    found_issues = False

    if leaks:
        found_issues = True
        print("", flush=True)
        print("=" * 50, flush=True)
        print("IF/ENDIF LEAKS DETECTED", flush=True)
        print("=" * 50, flush=True)
        for file, issues in leaks.items():
            rel_path = os.path.relpath(file, root_directory)
            print("", flush=True)
            print(f"File: {rel_path}", flush=True)
            for issue in issues:
                print(f"   {issue}", flush=True)
        print("", flush=True)

    if dupes:
        found_issues = True
        print("", flush=True)
        print("=" * 50, flush=True)
        print("DUPLICATE SECTIONS / NAMESPACES", flush=True)
        print("=" * 50, flush=True)
        for file, issues in dupes.items():
            rel_path = os.path.relpath(file, root_directory)
            print("", flush=True)
            print(f"File: {rel_path}", flush=True)
            for issue in issues:
                print(f"   {issue}", flush=True)
        print("", flush=True)

    if not found_issues:
        print("", flush=True)
        print("=" * 50, flush=True)
        print("ALL INI LOOKS GOOD", flush=True)
        print("=" * 50, flush=True)
        print("No IF/ENDIF leaks or duplicate sections found.", flush=True)
        sys.exit(0)
    else:
        print("", flush=True)
        print("=" * 50, flush=True)
        print(f"Found issues in {len(set(leaks) | set(dupes))} file(s)", flush=True)
        print("=" * 50, flush=True)
        sys.exit(1)