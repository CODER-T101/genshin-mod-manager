"""Hashes a character's mods use: position, blend, texcoord, draw (vertex limit) and IB, plus the
IB parts (Head / Body / Dress and their first index). Each mod folder votes once per hash, so
outdated mods show up as the minority."""
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

try:
    import master_ini as mi
except ImportError:
    from scripts import master_ini as mi

SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]")
HASH_RE = re.compile(r"^\s*hash\s*=\s*([0-9a-fA-F]{8})\b")
FIRST_RE = re.compile(r"^\s*match_first_index\s*=\s*(\d+)")
ROLES = [("position", "Position"), ("blend", "Blend"), ("texcoord", "Texcoord"),
         ("draw", "Draw"), ("ib", "IB")]
SUFFIXES = [("vertexlimitraise", "draw"), ("position", "position"), ("blend", "blend"),
            ("texcoord", "texcoord"), ("ib", "ib")]


def _read(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []


def _sections(lines):
    out, cur = [], None
    for line in lines:
        m = SECTION_RE.match(line)
        if m:
            cur = [m.group(1).strip(), None, None]
            out.append(cur)
            continue
        if cur is None:
            continue
        h = HASH_RE.match(line)
        if h and cur[1] is None:
            cur[1] = h.group(1).lower()
        f = FIRST_RE.match(line)
        if f and cur[2] is None:
            cur[2] = int(f.group(1))
    return out


def _part_name(section, char):
    name = section[len("textureoverride"):] if section.lower().startswith("textureoverride") else section
    key = re.sub(r"[^a-z]", "", char.lower())
    flat = name.lower()
    for n in range(len(name), 0, -1):
        if re.sub(r"[^a-z]", "", flat[:n]) == key:
            return name[n:].lstrip("_ ") or name
    return name


def master_position(char_dir):
    f = mi.find_master(char_dir)
    if f:
        for name, h, _ in _sections(_read(f)):
            if h and name.lower().startswith("textureoverride") and name.lower().endswith("position"):
                return h
    return None


def collect(char_dir):
    char_dir = Path(char_dir)
    char = re.sub(r"^disabled_?", "", char_dir.name, flags=re.I)
    votes = defaultdict(Counter)
    voters = defaultdict(lambda: defaultdict(list))
    parts = defaultdict(Counter)
    mods = 0
    for mod in sorted(p for p in char_dir.iterdir() if p.is_dir()):
        seen, seen_parts = {}, set()
        for root, dirs, files in os.walk(mod):
            for f in files:
                fl = f.lower()
                if not fl.endswith(".ini") or fl.startswith("disabled") or fl == "desktop.ini":
                    continue
                for name, h, first in _sections(_read(Path(root) / f)):
                    low = name.lower()
                    if not h or not low.startswith("textureoverride") or "\\" in name:
                        continue
                    role = next((r for suf, r in SUFFIXES if low.endswith(suf)), None)
                    if role and first is None:
                        seen.setdefault(role, h)
                    elif first is not None:
                        seen_parts.add((h, _part_name(name, char), first))
        if seen or seen_parts:
            mods += 1
        for role, h in seen.items():
            votes[role][h] += 1
            voters[role][h].append(mod.name)
        for h, part, first in seen_parts:
            parts[h][(part, first)] += 1
    result = {"mods": mods, "roles": [], "parts": [], "master_position": master_position(char_dir)}
    for role, label in ROLES:
        master = result["master_position"] if role == "position" else None
        if not votes[role] and not master:
            continue
        ranked = votes[role].most_common()
        top = master or ranked[0][0]
        others = [(h, c, voters[role][h]) for h, c in ranked if h != top]
        result["roles"].append({"role": role, "label": label, "hash": top, "count": votes[role].get(top, 0),
                                "total": sum(votes[role].values()), "others": others,
                                "from_master": bool(master)})
    ib = next((r["hash"] for r in result["roles"] if r["role"] == "ib"), None)
    if ib and parts.get(ib):
        best = {}
        for (part, first), c in parts[ib].most_common():
            if part.lower() not in best and first not in {v[1] for v in best.values()}:
                best[part.lower()] = (part, first, c)
        result["parts"] = sorted(best.values(), key=lambda v: v[1])
    return result
