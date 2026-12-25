"""One place to find a character's master ini and read or change its skin slots.

Every tool that touches a master (installers, Delete_Mod, randomizer, mod switches, the manager) uses these,
so they all agree on which file is the master, what its namespace is and which slots it cycles through."""
import os
import re
from pathlib import Path

MERGED_RE = re.compile(r"^[ \t]*;[ \t]*merged[ \t]*mod", re.I | re.M)
NAMESPACE_RE = re.compile(r"^[ \t]*namespace[ \t]*=[ \t]*([^\r\n]+?)[ \t]*\r?$", re.I | re.M)
KEYSWAP_RE = re.compile(r"^[ \t]*\[KeySwap\][^\n]*\n", re.I | re.M)
SECTION_RE = re.compile(r"^[ \t]*\[", re.M)
LIST_RE = re.compile(r"^([ \t]*)\$swapvar[ \t]*=[ \t]*([0-9 ,\t]*?)[ \t]*(\r?\n|$)", re.I | re.M)


def is_off(name):
    return name.lower().startswith("disabled")


def strip_off(name):
    return re.sub(r"^disabled[_\- ]?", "", name, flags=re.I)


def read_text(path):
    return Path(path).read_bytes().decode("utf-8", "surrogateescape")


def write_text(path, text):
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(text.encode("utf-8", "surrogateescape"))
    os.replace(tmp, path)


def find_master(char_dir):
    try:
        files = sorted((f for f in Path(char_dir).iterdir() if f.is_file() and f.suffix.lower() == ".ini"),
                       key=lambda f: f.name.lower())
    except OSError:
        return None
    files = [f for f in files if not is_off(f.name) and f.name.lower() != "desktop.ini"]
    named = [f for f in files if f.name.lower().startswith("master")]
    if named:
        return named[0]
    for f in files:
        try:
            if MERGED_RE.search(read_text(f)):
                return f
        except OSError:
            pass
    return None


def namespace(text):
    m = NAMESPACE_RE.search(text)
    return m.group(1) if m else ""


def _list_match(text):
    k = KEYSWAP_RE.search(text)
    if not k:
        return None
    end = SECTION_RE.search(text, k.end())
    m = LIST_RE.search(text, k.end(), end.start() if end else len(text))
    return m


def slots(text):
    m = _list_match(text)
    return [int(n) for n in re.findall(r"\d+", m.group(2))] if m else None


def set_slots(text, values):
    m = _list_match(text)
    if not m:
        return text
    new = sorted(set(values))
    if new == [int(n) for n in re.findall(r"\d+", m.group(2))]:
        return text
    return text[:m.start()] + f"{m.group(1)}$swapvar = {','.join(map(str, new))}{m.group(3)}" + text[m.end():]


def add_slots(text, values):
    cur = slots(text)
    return text if cur is None else set_slots(text, set(cur) | set(values))


def remove_slots(text, values):
    cur = slots(text)
    return text if cur is None else set_slots(text, set(cur) - set(values))


def slot_re(ns):
    return re.compile(r"\$\\" + re.escape(ns) + r"\\swapvar\s*==\s*(\d+)", re.I)


def mod_slots(folder, ns, include_off=False):
    found = set()
    rx = slot_re(ns)
    for root, dirs, files in os.walk(folder):
        if not include_off:
            dirs[:] = [d for d in dirs if not is_off(d)]
        for name in files:
            low = name.lower()
            if not low.endswith(".ini") or low == "desktop.ini" or (is_off(name) and not include_off):
                continue
            try:
                found.update(int(n) for n in rx.findall(read_text(os.path.join(root, name))))
            except OSError:
                pass
    return found


def off_slots(char_dir, ns):
    found = set()
    try:
        for d in Path(char_dir).iterdir():
            if d.is_dir() and is_off(d.name):
                found |= mod_slots(d, ns, include_off=True)
    except OSError:
        pass
    return found


def next_slot(master_path, text=None):
    text = read_text(master_path) if text is None else text
    listed = slots(text) or []
    taken = set(listed)
    ns = namespace(text)
    if ns:
        taken |= off_slots(os.path.dirname(master_path), ns)
    return max(taken) + 1 if taken else 0


def rename_mod_path(text, old_dir, new_dir):
    out = []
    for line in text.splitlines(keepends=True):
        if MERGED_RE.match(line):
            line = line.replace(f".\\{old_dir}\\", f".\\{new_dir}\\")
        out.append(line)
    return "".join(out)


def char_dir_of(path, levels=3):
    """The character folder at or above path: the first holding a Master*.ini, else one with a merged master."""
    here = Path(path)
    chain = [here, *here.parents][:levels]
    for c in chain:
        m = find_master(c)
        if m and m.name.lower().startswith("master"):
            return c
    for c in chain:
        if find_master(c):
            return c
    return None


def is_backup(path):
    """An installer backup: DISABLED_<name> beside the real mod <name> (on, or switched off as DISABLED<name>)."""
    path = Path(path)
    if not path.name.upper().startswith("DISABLED"):
        return False
    base = strip_off(path.name)
    if (path.parent / base).is_dir():
        return True
    return path.name[8:9] == "_" and (path.parent / ("DISABLED" + base)).is_dir()


def backup_twin(mod_dir):
    mod_dir = Path(mod_dir)
    twin = mod_dir.parent / ("DISABLED_" + strip_off(mod_dir.name))
    return twin if twin.is_dir() and twin.name != mod_dir.name else None


def top_mods(char_dir, ns):
    """[(folder, slots)] for every top-level mod of a character, on or off, installer backups left out."""
    out = []
    try:
        folders = sorted((d for d in Path(char_dir).iterdir() if d.is_dir()), key=lambda d: d.name.lower())
    except OSError:
        return out
    for d in folders:
        if is_backup(d):
            continue
        s = mod_slots(d, ns)
        if s:
            out.append((d, s))
    return out


def remove_mod_path(text, folder_name):
    """Drop every '; Merged Mod' entry that lives in the given top-level folder."""
    want = folder_name.lower()

    def fix(m):
        line = m.group(0)
        body = line.rstrip("\r\n")
        end = line[len(body):]
        head, sep, rest = body.partition(":")
        if not sep:
            return line
        parts = [p.strip() for p in rest.split(",") if p.strip()]
        keep = [p for p in parts if p.lstrip(".\\/").replace("/", "\\").split("\\")[0].lower() != want]
        return head + sep + (" " + ", ".join(keep) if keep else "") + end

    return re.sub(r"^[ \t]*;[ \t]*merged[ \t]*mod[^\n]*\n?", fix, text, flags=re.I | re.M)


def randomizer_on(char_dir):
    return any(Path(char_dir).glob("randomizer_backup_*.ini.txt"))
