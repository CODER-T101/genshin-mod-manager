import os
import re
from pathlib import Path
import sys

ENABLE_SMART_SWAP = True
SECTION_PATTERNS = ['FaceHead']

LIGHTMAP_KEYWORDS = ['LightMap', 'lightmap', 'Lightmap']
DIFFUSE_KEYWORDS = ['Diffuse', 'diffuse']
NORMALMAP_KEYWORDS = ['NormalMap', 'normalmap', 'Normalmap']

REPLACEMENTS = []
DELETIONS = []
INSERTIONS = []

FIX_REFLECTION_COMMAND = True

START_DIR = sys.argv[1] if len(sys.argv) > 1 else '.'      # folder to fix (default: current folder)
FILE_EXTENSIONS = ['.ini']
DRY_RUN = False
CREATE_BACKUP = True

# Memory optimization: Process files in batches
BATCH_SIZE = 50
SKIP_LARGE_FILES = True
MAX_FILE_SIZE_MB = 5

def find_files(root_dir):
    """Recursively find all files with specified extensions."""
    files = []
    root_path = Path(root_dir).resolve()
    
    print(f"Searching for files in: {root_path}")
    print(f"Looking for extensions: {', '.join(FILE_EXTENSIONS)}\n")
    
    try:
        for dirpath, dirnames, filenames in os.walk(root_path):
            # Skip backup directories
            dirnames[:] = [d for d in dirnames if not d.endswith('.backup')]
            
            for filename in filenames:
                if any(filename.lower().endswith(ext) for ext in FILE_EXTENSIONS):
                    full_path = os.path.join(dirpath, filename)
                    if not full_path.endswith('.backup'):
                        # Check file size before adding
                        try:
                            file_size_mb = os.path.getsize(full_path) / (1024 * 1024)
                            if SKIP_LARGE_FILES and file_size_mb > MAX_FILE_SIZE_MB:
                                print(f"⚠ Skipping large file ({file_size_mb:.1f}MB): {filename}")
                                continue
                            files.append(full_path)
                        except OSError:
                            continue
    except Exception as e:
        print(f"❌ Error scanning directory: {e}")
        return []
    
    return files


def find_section_ranges(lines):
    """Find all section names and their line ranges"""
    sections = {}
    current_section = None
    section_start = 0
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith('[') and stripped.endswith(']'):
            if current_section is not None:
                sections[current_section] = (section_start, i - 1)
            current_section = stripped[1:-1]
            section_start = i
    if current_section is not None:
        sections[current_section] = (section_start, len(lines) - 1)
    return sections


def find_matching_sections(section_ranges, patterns):
    """Find all sections whose names contain any of the specified patterns."""
    matching_sections = []
    
    for section_name in section_ranges.keys():
        for pattern in patterns:
            if pattern in section_name:
                matching_sections.append(section_name)
                break
    
    return matching_sections


def find_referenced_commandlists(lines, section_ranges, target_sections):
    """Find all CommandList sections referenced by target TextureOverride sections."""
    commandlists = []
    
    for section_name in target_sections:
        if section_name in section_ranges:
            start, end = section_ranges[section_name]
            
            for i in range(start, end + 1):
                line = lines[i].strip()
                match = re.match(r'run\s*=\s*(CommandList\S+)', line, re.IGNORECASE)
                if match:
                    commandlist_name = match.group(1)
                    if '\\' not in commandlist_name or commandlist_name.count('\\') == 0:
                        if commandlist_name not in commandlists:
                            commandlists.append(commandlist_name)
    
    return commandlists


def analyze_texture_assignments(lines, start, end):
    """Analyze ps-t slot assignments in a section"""
    assignments = {'ps-t0': [], 'ps-t1': []}
    for i in range(start, end + 1):
        line = lines[i]
        match = re.search(r'\b(ps-t[01])\s*=\s*(\S+)', line)
        if match:
            slot = match.group(1)
            resource = match.group(2)
            texture_type = 'unknown'
            
            for keyword in NORMALMAP_KEYWORDS:
                if keyword in resource:
                    texture_type = 'normalmap'
                    break

            if texture_type == 'unknown':
                for keyword in LIGHTMAP_KEYWORDS:
                    if keyword in resource:
                        texture_type = 'lightmap'
                        break
            
            if texture_type == 'unknown':
                for keyword in DIFFUSE_KEYWORDS:
                    if keyword in resource:
                        texture_type = 'diffuse'
                        break
            
            assignments[slot].append((i, resource, texture_type))
    
    return assignments


def needs_swap(assignments):
    """Determine if slots need to be swapped based on GIMI standard."""
    lightmap_on_wrong_slot = any(t == 'lightmap' for _, _, t in assignments['ps-t1'])
    diffuse_on_wrong_slot  = any(t == 'diffuse'  for _, _, t in assignments['ps-t0'])
    normalmap_on_wrong_slot = any(t == 'normalmap' for _, _, t in assignments['ps-t0'])
    
    if lightmap_on_wrong_slot or diffuse_on_wrong_slot or normalmap_on_wrong_slot:
        issues = []
        if lightmap_on_wrong_slot:
            issues.append("LightMap on ps-t1 (should be ps-t0)")
        if diffuse_on_wrong_slot:
            issues.append("Diffuse on ps-t0 (should be ps-t1)")
        if normalmap_on_wrong_slot:
            issues.append("NormalMap on ps-t0 (should be ps-t1)")
        return True, ", ".join(issues)
    
    lightmap_on_correct_slot = any(t == 'lightmap' for _, _, t in assignments['ps-t0'])
    diffuse_on_correct_slot  = any(t == 'diffuse'  for _, _, t in assignments['ps-t1'])
    normalmap_on_correct_slot = any(t == 'normalmap' for _, _, t in assignments['ps-t1'])
    
    if lightmap_on_correct_slot or diffuse_on_correct_slot or normalmap_on_correct_slot:
        return False, "Already correct (proper slot assignments)"
    
    return False, "No texture types detected (no changes needed)"


def smart_swap_texture_slots(lines, section_name, start, end):
    """Fix only the incorrect slot assignments, leave correct ones alone"""
    changes = []
    assignments = analyze_texture_assignments(lines, start, end)
    should_swap, reason = needs_swap(assignments)
    
    changes.append(f"  Analysis: {reason}")
    
    if not should_swap:
        changes.append(f"  ✓ No swap needed")
        return lines, changes
    
    changes.append(f"  → Fixing incorrect slot assignments")
    modified_lines = lines[:]
    
    for i, resource, texture_type in assignments['ps-t0']:
        if texture_type == 'diffuse':
            old_line = modified_lines[i]
            modified_lines[i] = re.sub(r'\bps-t0\s*=', 'ps-t1 =', old_line)
            changes.append(f"  Line {i+1}: ps-t0 → ps-t1 (Diffuse)")
    
    for i, resource, texture_type in assignments['ps-t1']:
        if texture_type == 'lightmap':
            old_line = modified_lines[i]
            modified_lines[i] = re.sub(r'\bps-t1\s*=', 'ps-t0 =', old_line)
            changes.append(f"  Line {i+1}: ps-t1 → ps-t0 (LightMap)")
    
    for i, resource, texture_type in assignments['ps-t0']:
        if texture_type == 'normalmap':
            old_line = modified_lines[i]
            modified_lines[i] = re.sub(r'\bps-t0\s*=', 'ps-t1 =', old_line)
            changes.append(f"  Line {i+1}: ps-t0 → ps-t1 (NormalMap)")
    
    return modified_lines, changes


def fix_reflection_command(lines, section_ranges):
    """Fix CommandListReflectionTexture by changing ps-t0 to ps-t1"""
    section_name = 'CommandListReflectionTexture'
    if section_name not in section_ranges:
        return lines, []
    
    start, end = section_ranges[section_name]
    changes = []
    modified_lines = lines[:]
    
    for i in range(start, end + 1):
        line = modified_lines[i]
        if re.search(r'\bps-t0\s*=', line):
            old_line = line.strip()
            modified_lines[i] = re.sub(r'\bps-t0\s*=', 'ps-t1 =', line)
            new_line = modified_lines[i].strip()
            changes.append(f"  Line {i+1}: '{old_line}' → '{new_line}'")
    
    return modified_lines, changes


def process_file(filepath):
    """Process a single INI file with improved error handling"""
    try:
        encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252']
        content = None
        used_encoding = None
        
        for encoding in encodings:
            try:
                with open(filepath, 'r', encoding=encoding) as f:
                    content = f.read()
                used_encoding = encoding
                break
            except (UnicodeDecodeError, OSError):
                continue
        
        if content is None:
            print(f"  ⚠ Could not read file (encoding issue): {filepath}")
            return []
        
        lines = content.split('\n')
        section_ranges = find_section_ranges(lines)
        modified_lines = lines[:]
        all_changes = []
        
        if ENABLE_SMART_SWAP:
            matching_sections = find_matching_sections(section_ranges, SECTION_PATTERNS)
            
            if matching_sections:
                commandlist_sections = find_referenced_commandlists(lines, section_ranges, matching_sections)
                all_sections_to_swap = matching_sections + commandlist_sections
                
                for section_name in all_sections_to_swap:
                    if section_name in section_ranges:
                        start, end = section_ranges[section_name]
                        modified_lines, changes = smart_swap_texture_slots(
                            modified_lines, section_name, start, end
                        )
                        if changes:
                            all_changes.append(f"[SMART SWAP: {section_name}]")
                            all_changes.extend(changes)
                        section_ranges = find_section_ranges(modified_lines)
        
        if FIX_REFLECTION_COMMAND and 'CommandListReflectionTexture' in section_ranges:
            modified_lines, changes = fix_reflection_command(modified_lines, section_ranges)
            if changes:
                all_changes.append(f"[CommandListReflectionTexture]")
                all_changes.extend(changes)
        
        changed = modified_lines != lines
        if changed and CREATE_BACKUP and not DRY_RUN:
            backup_path = filepath + '.backup'
            if not os.path.exists(backup_path):            # keep the oldest, i.e. the untouched original
                try:
                    with open(backup_path, 'w', encoding=used_encoding) as f:
                        f.write(content)
                except OSError:
                    print(f"  ⚠ Could not create backup for: {filepath}")
                    return []                              # no backup, no edit

        if changed and not DRY_RUN:
            modified_content = '\n'.join(modified_lines)
            try:
                with open(filepath, 'w', encoding=used_encoding) as f:
                    f.write(modified_content)
            except OSError as e:
                print(f"  ⚠ Could not write to file: {filepath} - {e}")
                return []
        
        return all_changes
        
    except Exception as e:
        print(f"  ❌ Error processing {filepath}: {str(e)}")
        return []


def main():
    print("=" * 70)
    print("SMART INI TEXTURE FIXER (PATTERN MATCHING MODE)")
    print("=" * 70)
    
    if DRY_RUN:
        print("🔍 DRY RUN MODE - No files will be modified\n")
    
    if CREATE_BACKUP and not DRY_RUN:
        print("💾 Backup mode: ON (.backup files will be created)\n")
    
    print("Configuration:")
    
    if ENABLE_SMART_SWAP:
        print("\n✓ Smart Swap: ENABLED")
        print("  Section patterns to match:")
        for pattern in SECTION_PATTERNS:
            print(f"    • *{pattern}*")
        print("  CommandList sections: AUTO-DETECTED")
        print("  Will only swap if LightMap/Diffuse are on wrong slots")
    
    if FIX_REFLECTION_COMMAND:
        print("\n✓ Fix CommandListReflectionTexture: ENABLED")
        print("  Will change ps-t0 to ps-t1")
    
    print()
    
    files = find_files(START_DIR)
    
    if not files:
        print("❌ No files found!")
        return
    
    print(f"Found {len(files)} file(s)")
    print(f"Processing in batches of {BATCH_SIZE}...\n")
    print("=" * 70)
    
    total_changes = 0
    files_modified = 0
    files_already_correct = 0
    files_with_errors = 0
    
    # Process files in batches to manage memory
    for batch_start in range(0, len(files), BATCH_SIZE):
        batch_end = min(batch_start + BATCH_SIZE, len(files))
        batch = files[batch_start:batch_end]
        
        print(f"\n📦 Batch {batch_start // BATCH_SIZE + 1}/{(len(files) + BATCH_SIZE - 1) // BATCH_SIZE}")
        print(f"Processing files {batch_start + 1} to {batch_end} of {len(files)}")
        
        for file_path in batch:
            try:
                rel_path = os.path.relpath(file_path, START_DIR)
                changes = process_file(file_path)
                
                if changes:
                    if not any(change.strip().startswith('Line ') for change in changes):
                        files_already_correct += 1
                    else:
                        files_modified += 1
                        status = "Would modify" if DRY_RUN else "Modified"
                        print(f"\n✓ {status}: {rel_path}")
                        
                        for change in changes[:10]:
                            print(f"  {change}")
                        
                        if len(changes) > 10:
                            print(f"  ... and {len(changes) - 10} more changes")
                        
                        total_changes += len([c for c in changes if 'Line' in c])
            except Exception as e:
                print(f"\n❌ Error with {os.path.basename(file_path)}: {str(e)}")
                files_with_errors += 1
        
        # Force garbage collection after each batch
        import gc
        gc.collect()
        
        sys.stdout.flush()
    
    print("\n" + "=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Total files scanned: {len(files)}")
    print(f"Files already correct: {files_already_correct}")
    print(f"Files modified: {files_modified}")
    print(f"Files with errors: {files_with_errors}")
    print(f"Total line changes: {total_changes}")
    
    if CREATE_BACKUP and not DRY_RUN and files_modified > 0:
        print(f"\n💾 Backup files created with .backup extension")
    
    if DRY_RUN:
        print("\n⚠ DRY RUN - No actual changes were made")
        print("Set DRY_RUN = False to apply changes")


if __name__ == "__main__":
    try:
        main()
        print("\n✓ Done!")
    except KeyboardInterrupt:
        print("\n\n⚠ Operation cancelled by user")
    except Exception as e:
        print(f"\n❌ Fatal error: {str(e)}")
        import traceback
        traceback.print_exc()