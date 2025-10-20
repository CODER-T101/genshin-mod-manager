import os
import re
from collections import defaultdict

def check_ini_files(root_dir):
    leak_report = {}
    duplicate_sections = defaultdict(list)
    undefined_vars = defaultdict(list)

    # Regex patterns
    re_section = re.compile(r'^\s*\[(.+?)\]')
    re_global = re.compile(r'^\s*global(?:\s+persist)?\s+\$([a-zA-Z0-9_]+)')
    re_condition = re.compile(r'^\s*(?:if|else if)\s+(.+)$')

    # Walk through all subdirectories
    for subdir, _, files in os.walk(root_dir):
        for file in files:
            if file.lower().endswith(".ini"):
                file_path = os.path.join(subdir, file)
                stack = []  # track "if" line numbers
                issues = []  # collect IF/ENDIF problems
                seen_sections = set()
                defined_vars = set()

                with open(file_path, "r", errors="ignore") as f:
                    for line_num, line in enumerate(f, start=1):
                        stripped = line.strip()

                        # --- Section check ---
                        sec_match = re_section.match(stripped)
                        if sec_match:
                            sec_name = sec_match.group(1)
                            if sec_name in seen_sections:
                                duplicate_sections[file_path].append(
                                    f"Duplicate section [{sec_name}] at line {line_num}"
                                )
                            else:
                                seen_sections.add(sec_name)

                        # --- Variable definition check ---
                        g_match = re_global.match(stripped.lower())
                        if g_match:
                            defined_vars.add(g_match.group(1))

                        # --- Condition check (if / else if) ---
                        cond_match = re_condition.match(stripped.lower())
                        if cond_match:
                            expr = cond_match.group(1)
                            for var in re.findall(r"\$[a-zA-Z0-9_]+", expr):
                                if var[1:] not in defined_vars:
                                    undefined_vars[file_path].append(
                                        f"Variable {var} used at line {line_num} before definition"
                                    )

                        # --- IF/ENDIF leak check ---
                        low = stripped.lower()
                        if low.startswith("else if"):
                            continue
                        elif low.startswith("if"):
                            stack.append(line_num)
                        elif low.startswith("endif"):
                            if stack:
                                stack.pop()
                            else:
                                issues.append(f"Unmatched 'endif' at line {line_num}")

                # Any leftover "if" lines are leaks
                for if_line in stack:
                    issues.append(f"Unmatched 'if' at line {if_line}")

                if issues:
                    leak_report[file_path] = issues

    return leak_report, duplicate_sections, undefined_vars


if __name__ == "__main__":
    root_directory = os.path.dirname(os.path.abspath(__file__))  # script’s folder
    leaks, dupes, undef = check_ini_files(root_directory)

    if leaks:
        print("=== IF/ENDIF Leaks ===")
        for file, issues in leaks.items():
            print(f"File: {file}")
            for issue in issues:
                print(f"  - {issue}")
            print()

    # if dupes:
    #     print("=== Duplicate Sections ===")
    #     for file, issues in dupes.items():
    #         print(f"File: {file}")
    #         for issue in issues:
    #             print(f"  - {issue}")
    #         print()

    if undef:
        print("=== Undefined Variables ===")
        for file, issues in undef.items():
            print(f"File: {file}")
            for issue in issues:
                print(f"  - {issue}")
            print()

    if not leaks and not dupes and not undef:
        print("All .ini files look good ✅")
