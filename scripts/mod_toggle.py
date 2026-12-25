"""Turn one mod folder off or on.

Off renames the folder to DISABLED<name>, so 3DMigoto skips it, and drops the mod's slots from the
master ini's cycle list. On reverses both. A slot another enabled folder still uses stays in the list."""
import re
from pathlib import Path

try:
    import master_ini as mi
except ImportError:
    from scripts import master_ini as mi

PREFIX = "DISABLED"
LOCAL_RE = re.compile(r"\$swapvar\s*==\s*(\d+)", re.I)
HEADER_RE = re.compile(r"^\s*\[([^\]]+)\]")
MASTER_SKIP = {"constants", "keyswap", "commandlistslotnotice", "commandlistrandomizerlock"}


class ToggleError(Exception):
    pass


def master_slots(text):
    found, section = set(), ""
    for line in text.splitlines():
        h = HEADER_RE.match(line)
        if h:
            section = h.group(1).strip().lower()
        elif section not in MASTER_SKIP and not line.lstrip().startswith(";"):
            found.update(int(n) for n in LOCAL_RE.findall(line))
    return found


def toggle(folder):
    """Returns (new_path, turned_on, changed_slots). Raises ToggleError with a message on refusal."""
    folder = Path(folder)
    if not folder.is_dir():
        raise ToggleError(f"\"{folder.name}\" no longer exists here. Refresh the view.")
    char_dir = folder.parent
    turning_on = mi.is_off(folder.name)
    new_name = mi.strip_off(folder.name) if turning_on else PREFIX + folder.name
    if not new_name:
        raise ToggleError("Folder name is empty without the DISABLED prefix.")
    target = char_dir / new_name
    if target.exists():
        raise ToggleError(f"Can't rename to \"{new_name}\": a folder with that name already exists here.")

    master = mi.find_master(char_dir)
    text = ns = None
    if master:
        if (char_dir / f"randomizer_backup_{master.name}.txt").exists():
            raise ToggleError("The randomizer is on for this character. Turn it off first.")
        text = mi.read_text(master)
        ns = mi.namespace(text)

    slots = set()
    if ns:
        slots = mi.mod_slots(folder, ns)
        if not turning_on:
            keep = master_slots(text) | {0}
            for d in char_dir.iterdir():
                if d.is_dir() and d != folder and not mi.is_off(d.name):
                    keep |= mi.mod_slots(d, ns)
            slots -= keep
        else:
            slots -= {0}

    try:
        folder.rename(target)
    except OSError as e:
        raise ToggleError(f"Couldn't rename the folder: {e.strerror or e}")

    if text is not None:
        new_text = mi.add_slots(text, slots) if turning_on else mi.remove_slots(text, slots)
        new_text = mi.rename_mod_path(new_text, folder.name, new_name)
        if new_text != text:
            try:
                mi.write_text(master, new_text)
            except OSError as e:
                target.rename(folder)
                raise ToggleError(f"Couldn't update {master.name}: {e.strerror or e}")
    return target, turning_on, sorted(slots)
