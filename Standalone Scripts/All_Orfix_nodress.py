"""Apply ORFix or NNFix to character mods.

  python All_Orfix_nodress.py <folder> [AUTO|ORFIX|NNFIX] [priority] [PREVIEW]

AUTO (default): each character part gets ORFix if the game draws it with a normal map, NNFix if not
(the Traveler always gets ORFix, which handles it itself). Parts come from the list below; a part not
in the list gets whatever most of your mods (on or off) use for it. Ties and unknown parts are left
as they are and listed.
ORFIX / NNFIX: force that fix on every part.
priority: only the inis with that match_priority; 0 means every ini in the folder.
Without a priority it asks for one.
PREVIEW: list what would change and write nothing.

A fix the mod already has is only switched when its texture slots also fit the other fix, and a missing
fix is not added when its slots fit the other one; those parts are listed as CHECK IN GAME.
Fix lines already in a part keep their place and only change type. A part with none gets one after
its texture lines. Faces and parts using CommandList\\GIMI\\SetTextures are never touched.

This file is licensed under the GNU General Public License v3.0 (https://www.gnu.org/licenses/gpl-3.0.html)
because its part list is derived from GI-Model-Importer-Assets by SilentNightSound and contributors
(https://github.com/SilentNightSound/GI-Model-Importer-Assets, GPL-3.0): PlayerCharacterData/*/hash.json,
read on 2026-12-23. Each row is an IB hash followed by first index + O (ORFix) or N (NNFix).
"""
import os
import re
import shutil
import sys
from collections import defaultdict

PARTS_DATA = """
045e580b 0O 57279O 73413N
046eaa73 0N
04929496 0O 22941O
04faa347 0O 2604O
056da8f3 0N
06e86a68 0N 9036N
072fe941 0O 25077O
073c71f5 0N 8436N
09bcb0fd 0O 16599O 63264N
0c6dd2d6 0N 13656N
0cafd227 0N 11565N 58209N
0d7dc936 0N 9933N 44766N
109b3f6c 0N 8877N 47193N
111627bf 0O 50673O 94566O 97299O
115737ff 0N 7779N
11bba20d 0O
1575ec63 0N 12822N 47160N
1afcf31d 0N 7419N
1b36c8c9 0N 7071N
1bc3490d 0N 12015N 46248N
1e8a5e3c 0O 44844O 64080O
1fbe8217 0N
1fe8a0c5 0O 32970O 77976O
21ac7bb3 0N
2aaacf16 0N
2b3f575a 0N 7596N 47349N
2faea4e4 0O 38241O
33a92492 0N 14385N 48753N
34111581 0O
345cb65a 0O
356cdbde 0N 7923N 47775N
35e439e2 0O
36713af5 0O
37076bae 0O 5592O
3738cbb7 0O 26049O
3844d706 0O 26067O
39564ab6 0N
39d89255 0N 16257O 65223N 68358O
3aebadc3 0N
3b7984fd 0N
3d13ae6b 0O 18882O 67998O
3da6f8c7 0O 13077O 60117O
3de1efe2 0N 16509N
3f71a2db 0N
41760901 0O 21072O 52122N
41ed9030 0N
4212b7da 0O
43f8af29 0O 16914O 42618O
488fceb4 0O 40554O
4c2fa96d 0O 28959O
4c8480f5 0N 8976N 37530N
4cf8240a 0N 32553N 82101N
503c0cb0 0O 52455O 77433O
518a6840 0N 16815N 45873N
5292979f 0N
531d9358 0N 9261N
56057a2c 0N 13488N
58e7c1e4 0O
5966a63f 0O 21831O
59f2a0f2 0N 23109N 76839N
5a1345c9 0O
5a665e02 0O
5ab10d49 0O
5d09aa00 0N 19968N 62868N
5d1da717 0N 15879N 56955N
5e4f8d68 0N
606a6e40 0O 31560O 77442O
610d42a2 0N
639d1fb8 0O 28278O 71181O
63e3e58e 0O 25566O
6428104d 0N 11535N 42471N
6515939e 0O 55254O
65ccd309 0N 11139N 44088N 45990N
65d5b68c 0N 43611N 77631N 77889N
660399d1 0N 11349N 51639N
686aaab9 0N
69a807fc 0O 44868O 59496O
6a090a16 0N
6a0c8973 0N
6bb79582 0N 11964N 48120N
6bba515c 0O 17379O
6c14db37 0O 21678O
6cb43453 0O
6d40de64 0O 36975O
6f8c4af6 0N
71be07bd 0O 21042O
722ea690 0O
7306ff89 0N
7321d0b1 0O 54342O 74844O
73c8cae2 0O 43845O 97119O 105087O 122247O
740a72e3 0N 11076N
74811ddf 0O
74900c81 0N 26424N 52290N
76df4025 0N 32508N 62103N
77208d51 0O 45951O
773fbe7b 0O
776c5330 0N 12501N
78246438 0O
79353adc 0O
7a583c12 0N 17769N 52473N
7ad7e69e 0O 59307O 69753O 87798O
7c6fc8c3 0N 19623N
7f380015 0N
7f79ea6e 0O 29841O 65361O
822bd44a 0O
82e14ea2 0N 20913N 51759N 54042N
83a9116d 0O 31326O 66588O 70068O
85777bb6 0N 11418N 53652N
8a61684d 0O 26166O
8dbee173 0N
8ec3c0d8 0O 49878O 66474O
8ed7c5f0 0O 8874O
8f29c0bb 0O 47910O
901f0350 0O 35808O 86649N 87237N
9455a4e2 0O 6600O
947f62b1 0N
97f78c9b 0N 21852N
980cee65 0O 32064O 79233O
9b13c166 0O 31143O 71187O 76875O
9c998b05 0O 22074O 48978N 53148O
9cc5a563 0N 11943N 45333N
9cf0789e 0N 12915N 47910N
9e1e8513 0O
9e62b4e7 0O 11634O
9ee59da3 0N
9f05d2de 0N
a16aff98 0O
a5323853 0N 38061N 56010N
a6608821 0N
a831e5b5 0N
a84cc930 0O 32682O 58719O
ab766b0a 0O
ad5364a7 0O 27675O 66633O 77811O
ad6be7a1 0N 23091N
ad75352c 0N 12384N 47157N
af184471 0O 17913O 54627O
afa69764 0O 62394O 101007N
b03c7e30 0N 5670N
b2155854 0N 10782N 45258N
b2e57c84 0N 8022N
b41d4d94 0N 5670N
b5263389 0O 33132O 79230O
b5eb19b6 0O 21129O
b7fd8da9 0O 432O
bb6ced0e 0O 56223O 69603N
bceefe19 0O 51039O
bdca273e 0N 11025N 46539N 48441N
be0be707 0O 42606O 66624O
be597118 0N 26520N
c3e809a5 0N
c4408c45 0O 32436O 79197O 109416O
c511e979 0O 35445O 81135O
c632b8df 0N 11550N 56658N
c904f198 0N 43539N 56124N
cb283c86 0O 50817O 74235O
cbf1894b 0N 10824N 48216N
cd690a66 0O
cdb045fc 0O 28425O 76071O
cdc66323 0N 9879N
ce158bd6 0O 19074N 75702O
ced409c1 0N 13137N 49623N 51717N
cf410a0d 0N 5298N
d26fddb8 0N 8340N
d4c9bab4 0N 27585N
d561fadc 0O 48570O 73152O
d5ad8084 0N 17688N
d604e27e 0O
d6371da1 0O 41928O 69225O
d75308d8 0N 17688N
d7dd3b5f 0N 549N
d8aac551 0N
dafe18b6 0O 13650N
dbdd589f 0O 2214O
e16fa548 0N 10896N
e282f691 0O 46956O 101592O
e3d9940f 0N
e46f6e57 0O
e4924b14 0O
e59b09d6 0N 29769N 66183N
e7085600 0N
e7612ed8 0O 6915O 40413O
e811d2a1 0O 40179O 74412N
ec1ed3c9 0O 44274O 85404O
ed6830cc 0O 3036O
f055eadd 0N 33879O 79377N
f30eece6 0O 29730O
f6c93dd3 0O
f6e9af7d 0O 37128O 75234O
f81f893c 0O 27393O
f9994f77 0O 24057O 83478N
faad3720 0O 33624O 66996N
fed42bef 0N 8253N 43851N
ff16c309 0N 22356N
ff554aca 0O 23271O
"""

FIX_LINES = {
    "ORFIX": r"run = CommandList\global\ORFix\ORFix",
    "NNFIX": r"run = CommandList\global\ORFix\NNFix",
}
FIX_RE = re.compile(r'^\s*run\s*=\s*CommandList\\global\\ORFix\\(ORFix|NNFix)\s*$', re.I)
SECTION_RE = re.compile(r'^\[([^\]]+)\]$')
PST_RE = re.compile(r'^\s*ps-t(\d+)\s*=', re.I)
RUN_RE = re.compile(r'^\s*run\s*=\s*(CommandList[^\s;]+)\s*$', re.I)
DRAW_RE = re.compile(r'^\s*draw\w*\s*=', re.I)
IF_RE = re.compile(r'^\s*if\b', re.I)
ELSE_RE = re.compile(r'^\s*(else|elif)\b', re.I)
ENDIF_RE = re.compile(r'^\s*endif\b', re.I)
HASH_RE = re.compile(r'^\s*hash\s*=\s*([0-9a-f]{8})\s*$', re.I)
FIRST_RE = re.compile(r'^\s*match_first_index\s*=\s*(\d+)\s*$', re.I)
PRIORITY_RE = re.compile(r'^\s*match_priority\s*=\s*(-?\d+)', re.I | re.M)
FACE_WORDS = ("faceheadnormalmap", "faceheaddiffuse")
SHARED_LISTS = ("commandlist\\global\\", "commandlist\\gimi\\", "commandlist\\texfx\\")
PREVIEW = False


def load_parts():
    parts = {}
    for row in PARTS_DATA.split():
        if len(row) == 8 and not row[-1] in "ON":
            ib = row.lower()
        else:
            parts[(ib, int(row[:-1]))] = "ORFIX" if row[-1] == "O" else "NNFIX"
    return parts


PARTS = load_parts()


def code(line):
    return line.split(";", 1)[0].strip()


def read_lines(path):
    with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
        lines = f.readlines()
    if lines and not lines[-1].endswith("\n"):
        lines[-1] += "\n"
    return lines


def split_sections(lines):
    found = []
    for no, line in enumerate(lines):
        m = SECTION_RE.match(code(line))
        if m:
            if found:
                found[-1][2] = no
            found.append([m[1].strip(), no, len(lines)])
    return {name.lower(): (start, end) for name, start, end in found}


def part_key(lines, start, end):
    ib = first = None
    for line in lines[start + 1:end]:
        c = code(line)
        ib = ib or (HASH_RE.match(c) or [None, None])[1]
        m = FIRST_RE.match(c)
        if m and first is None:
            first = int(m[1])
    return (ib.lower(), first) if ib and first is not None else None


def group(lines, sections, name):
    members, queue = [], [name]
    while queue:
        sec = queue.pop(0)
        if sec in members or sec not in sections:
            continue
        members.append(sec)
        start, end = sections[sec]
        for line in lines[start + 1:end]:
            m = RUN_RE.match(code(line))
            if m and not m[1].lower().startswith(SHARED_LISTS):
                queue.append(m[1].lower())
    return members


def group_lines(lines, sections, members):
    for sec in members:
        start, end = sections[sec]
        yield from (code(l) for l in lines[start + 1:end])


def fixes_in(lines, sections, members):
    return {m[1].upper() for c in group_lines(lines, sections, members) for m in [FIX_RE.match(c)] if m}


def has_textures(lines, sections, members):
    return any(m and int(m[1]) <= 2 for c in group_lines(lines, sections, members) for m in [PST_RE.match(c)])


def untouchable(lines, sections, members):
    text = " ".join(group_lines(lines, sections, members)).lower()
    return "commandlist\\gimi\\settexture" in text or any(w in text for w in FACE_WORDS)


def resource_files(lines, sections):
    files = {}
    for name, (start, end) in sections.items():
        if name.startswith("resource"):
            for line in lines[start + 1:end]:
                k, _, v = code(line).partition("=")
                if k.strip().lower() == "filename":
                    files[name] = v.strip().lower()
    return files


def slot_fix(lines, sections, members, files):
    """The fix whose slot order fits the mod's own textures: ORFix reads normal map/diffuse/lightmap from
    ps-t0/1/2, NNFix reads diffuse/lightmap from ps-t0/1. None when the names don't say."""
    slots = []
    for c in group_lines(lines, sections, members):
        m = re.match(r'ps-t(\d+)\s*=\s*(?:ref\s+|reference\s+|copy\s+)?(\S+)', c, re.I)
        if m:
            value = m[2].lower()
            slots.append((int(m[1]), value + " " + files.get(value, "")))
    for word, orfix_slot, nnfix_slot in (("diffuse", 1, 0), ("lightmap", 2, 1)):
        votes = {"ORFIX" if s == orfix_slot else "NNFIX" for s, v in slots if word in v and s in (orfix_slot, nnfix_slot)}
        if len(votes) == 1:
            return votes.pop()
        if votes:
            return None
    return None


def mod_id(root, path):
    parts = [re.sub(r'^disabled_?', '', p, flags=re.I).lower() for p in os.path.relpath(path, root).split(os.sep)]
    return os.sep.join(parts[:3] if parts and parts[0] == "skin mods" else parts[:2])


def collect_votes(folder):
    root = os.path.abspath(folder)
    probe = root
    while os.path.dirname(probe) != probe:
        if os.path.basename(probe).lower() == "mods":
            root = probe
            break
        probe = os.path.dirname(probe)
    votes = defaultdict(lambda: {"ORFIX": set(), "NNFIX": set()})
    for base, dirs, files in os.walk(root):
        for name in files:
            if not name.lower().endswith(".ini") or name.lower() == "desktop.ini":
                continue
            path = os.path.join(base, name)
            try:
                lines = read_lines(path)
            except OSError:
                continue
            sections = split_sections(lines)
            for sec, (start, end) in sections.items():
                if not sec.startswith("textureoverride"):
                    continue
                key = part_key(lines, start, end)
                if not key or key in PARTS:
                    continue
                found = fixes_in(lines, sections, group(lines, sections, sec))
                if len(found) == 1:
                    votes[key][found.pop()].add(mod_id(root, path))
    return votes


def decide(key, votes):
    if key in PARTS:
        return PARTS[key], "list"
    v = votes.get(key)
    if v:
        o, n = len(v["ORFIX"]), len(v["NNFIX"])
        if o != n:
            return ("ORFIX" if o > n else "NNFIX"), f"vote {max(o, n)}:{min(o, n)}"
        return None, f"tie {o}:{n} in your mods"
    return None, "not in the list and no mod of yours has a fix for it"


def retype_section(lines, start, end, fix_line):
    out, last = [lines[start]], ""
    for line in lines[start + 1:end]:
        if FIX_RE.match(code(line)):
            if last == "fix":
                continue
            out.append(re.match(r'\s*', line)[0] + fix_line + "\n")
            last = "fix"
            continue
        if code(line):
            last = "code"
        out.append(line)
    return out


def add_fix(lines, start, end, fix_line):
    body = lines[start + 1:end]
    level, after, depth = [], [], 0
    for line in body:
        c = code(line)
        if ENDIF_RE.match(c):
            depth -= 1
            level.append(depth)
        elif ELSE_RE.match(c):
            level.append(depth - 1)
        elif IF_RE.match(c):
            level.append(depth)
            depth += 1
        else:
            level.append(depth)
        after.append(depth)
    groups, current = [], []
    for i, line in enumerate(body):
        c = code(line)
        m = PST_RE.match(c)
        if m:
            current.append((i, int(m[1])))
        elif DRAW_RE.match(c) and current:
            groups.append((current, i))
            current = []
    if current:
        groups.append((current, len(body)))
    inserts = []
    for found, limit in groups:
        if not any(slot <= 2 for _, slot in found):
            continue
        first, last = found[0][0], found[-1][0]
        target = min(level[first:last + 1])
        pos = last + 1
        while pos < limit and after[pos - 1] > target:
            pos += 1
        if after[pos - 1] > target:
            pos = last + 1
        anchor = body[pos - 1] if ENDIF_RE.match(code(body[pos - 1])) else body[last]
        inserts.append((pos, re.match(r'\s*', anchor)[0] + fix_line + "\n"))
    for pos, text in reversed(inserts):
        body.insert(pos, text)
    return [lines[start]] + body


def process_ini_file(path, mode, votes):
    lines = read_lines(path)
    original = list(lines)
    sections = split_sections(lines)
    plan, notes = {}, []
    files = resource_files(lines, sections)
    for name, (start, end) in sections.items():
        if not name.startswith("textureoverride"):
            continue
        key = part_key(lines, start, end)
        if not key:
            continue
        members = group(lines, sections, name)
        if untouchable(lines, sections, members):
            continue
        existing = fixes_in(lines, sections, members)
        if not existing and not has_textures(lines, sections, members):
            continue
        fix, why = (mode, "forced") if mode != "AUTO" else decide(key, votes)
        label = original[start].strip()[1:-1]
        if fix is None:
            notes.append(f"   Left as is, {why}: [{label}]")
            continue
        if mode == "AUTO":
            fits = slot_fix(lines, sections, members, files)
            name_of = {"ORFIX": "ORFix", "NNFIX": "NNFix"}
            if existing and existing != {fix} and fits != fix:
                has = "/".join(name_of[x] for x in sorted(existing))
                notes.append(f"   CHECK IN GAME, kept the mod's {has} ({why} says {name_of[fix]}, its texture slots "
                             f"{'fit ' + name_of[fits] if fits else 'do not say'}): [{label}]")
                continue
            if not existing and fits and fits != fix:
                notes.append(f"   CHECK IN GAME, no fix added ({why} says {name_of[fix]}, its texture slots fit "
                             f"{name_of[fits]}): [{label}]")
                continue
        action = "retype" if existing else "add"
        for sec in members:
            if sec in plan and plan[sec][0] != fix:
                plan[sec] = (None, action, label)
                notes.append(f"   Left as is, parts sharing [{original[sections[sec][0]].strip()[1:-1]}] need different fixes")
            elif sec not in plan:
                plan[sec] = (fix, action, label)
    report = []
    for sec in sorted(plan, key=lambda s: -sections[s][0]):
        fix, action, label = plan[sec]
        if fix is None:
            continue
        start, end = sections[sec]
        if action == "retype":
            new = retype_section(lines, start, end, FIX_LINES[fix])
        elif has_textures(lines, sections, [sec]):
            new = add_fix(lines, start, end, FIX_LINES[fix])
        else:
            continue
        if new != lines[start:end]:
            lines[start:end] = new
            report.append(f"   {'ORFix' if fix == 'ORFIX' else 'NNFix'}: [{original[start].strip()[1:-1]}]")
    report.reverse()
    if lines == original:
        print(f"No changes: {path}")
    elif PREVIEW:
        print(f"Would change: {path}")
    else:
        backup = path + ".bak"
        if not os.path.exists(backup):
            shutil.copy(path, backup)
        with open(path, "w", encoding="utf-8", errors="surrogateescape") as f:
            f.writelines(lines)
        print(f"Processed: {path}")
    for line in report + notes:
        print(line)


def wanted_ini(name):
    low = name.lower()
    return low.endswith(".ini") and low != "desktop.ini" and "icon" not in low and not low.startswith("disabled")


def process(folder_path, priority, mode, votes):
    print(f"\n{'=' * 60}")
    print(f"Processing folder: {folder_path}")
    print(f"Target priority: {'ALL' if priority == 0 else priority}")
    print(f"Fix type: {mode}")
    print(f"{'=' * 60}\n")
    sys.stdout.flush()
    checked = 0
    for root, dirs, files in os.walk(folder_path):
        dirs[:] = [d for d in dirs if not d.lower().startswith("disabled")]
        for name in sorted(files):
            if not wanted_ini(name):
                continue
            path = os.path.normpath(os.path.join(root, name))
            checked += 1
            try:
                with open(path, "r", encoding="utf-8", errors="surrogateescape") as f:
                    values = {int(v) for v in PRIORITY_RE.findall(f.read())}
                if priority != 0 and priority not in values:
                    continue
                shown = priority if priority else (min(values) if values else 0)
                print(f"Applying {mode} to {path} (Priority: {shown})...")
                process_ini_file(path, mode, votes)
            except Exception as e:
                print(f"Error processing file: {path}\nReason: {e}\n")
    print(f"\n{'=' * 60}")
    print(f"Processing complete! Checked {checked} INI file(s)")
    print(f"{'=' * 60}\n")


def main():
    global PREVIEW
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    print("Welcome! 😊\n")
    folder_path = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    print(f"Using folder: {folder_path}\n")
    extra = sys.argv[2:]
    PREVIEW = any(a.upper() == "PREVIEW" for a in extra)
    if PREVIEW:
        print("PREVIEW: nothing will be written\n")
    mode = next((a.upper() for a in extra if a.upper() in ("AUTO", "ORFIX", "NNFIX")), "AUTO")
    print(f"Using fix type: {mode}\n")
    votes = collect_votes(folder_path) if mode == "AUTO" else {}
    priority = next((int(a) for a in extra if re.fullmatch(r'-?\d+', a)), None)
    if priority is not None:
        process(folder_path, priority, mode, votes)
        print("\nDone!")
        return
    print("Interactive Mode")
    print("-" * 40)
    while True:
        try:
            answer = input("Enter priority number (0 for all, '/' to exit): ")
            if answer.strip() == "/":
                print("Exiting...")
                break
            process(folder_path, int(answer), mode, votes)
        except ValueError:
            print("Invalid input. Please enter a number or '/' to exit.\n")
        except (KeyboardInterrupt, EOFError):
            print("\nExiting...")
            break


if __name__ == "__main__":
    main()
