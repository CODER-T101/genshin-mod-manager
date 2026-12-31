"""Slot pop-up entries in a character's master ini ("<Name> 3" shown when the skin changes).

The master starts with slot 0 only; ensure_slot_notice adds the branch and text for a slot when a mod
is installed into it, so the list grows with the slots actually used."""
import os
import re

HEADER_RE = re.compile(r"^\s*\[([^\]]+)\]")
BRANCH_RE = re.compile(r"^\s*(?:else\s+)?if\s+\$swapvar\s*==\s*(\d+)\s*$", re.I)
NOTICE_SECTION_RE = re.compile(r"^\s*\[ResourceSlotNotice(\d+)\]\s*$", re.I)
DATA_RE = re.compile(r'^\s*data\s*=\s*"(.*?)\s+0(?:\s+\(original\))?"\s*$', re.I)


def shown_name(char_name):
    name = " ".join(w.capitalize() for w in char_name.replace("_", " ").split())
    return name.encode("ascii", "replace").decode()


def notice_label(name, slot):
    return f"{name} {slot}" + (" (original)" if slot == 0 else "")


def notice_resource(name, slot):
    return [f"[ResourceSlotNotice{slot}]\n", "type = Buffer\n", f'data = "{notice_label(name, slot)}"\n', "\n"]


def new_master_block(char_name):
    name = shown_name(char_name)
    return ("; Slot pop-up: shows the skin number when it changes\n"
            "[CommandListSlotNotice]\n"
            "if $active == 1 && $shownslot != $swapvar\n"
            "    $shownslot = $swapvar\n"
            "    if $swapvar == 0\n"
            "        pre Resource\\ShaderFixes\\help.ini\\Notification = ResourceSlotNotice0\n"
            "    endif\n"
            "    pre run = CustomShader\\ShaderFixes\\help.ini\\FormatText\n"
            "    pre $\\ShaderFixes\\help.ini\\notification_timeout = time + 3.0\n"
            "endif\n\n" + "".join(notice_resource(name, 0)))


def new_master_ini(char_name, pos_hash):
    """Text of a fresh Master<char>.ini: slot 0 only, ] / [ cycle the slots, active while the hash draws."""
    return (f"; Merged Mod:\n\n"
            f"namespace = {char_name}\\Master\n"
            f"; Constants ---------------------------\n\n"
            f"[Constants]\n"
            f"global persist $swapvar = 0\n"
            f"global $active\n"
            f"global $creditinfo = 0\n"
            f"global $shownslot = -1\n\n"
            f"{new_master_block(char_name)}\n"
            f"[KeySwap]\n"
            f"condition = $active == 1\n"
            f"key = ]\n"
            f"back = [\n"
            f"type = cycle\n"
            f"$swapvar = 0\n"
            f"$creditinfo = 0\n\n"
            f"[Present]\n"
            f"run = CommandListSlotNotice\n"
            f"post $active = 0\n"
            f"; Overrides ---------------------------\n\n"
            f"[TextureOverride{char_name}Position]\n"
            f"hash = {pos_hash}\n"
            f"$active = 1\n")


def _name_from(lines, master_path):
    for i, line in enumerate(lines):
        m = NOTICE_SECTION_RE.match(line)
        if m and m.group(1) == "0":
            for nxt in lines[i + 1:i + 4]:
                d = DATA_RE.match(nxt)
                if d:
                    return d.group(1)
    folder = os.path.basename(os.path.dirname(os.path.abspath(master_path))) if master_path else "Slot"
    return shown_name(folder)


def ensure_slot_notice(lines, slot, master_path=""):
    """Add the pop-up branch and text for `slot` to the master ini lines in place. True if changed."""
    slot = int(slot)
    start = next((i for i, l in enumerate(lines) if l.strip().lower() == "[commandlistslotnotice]"), None)
    if start is None:
        return False
    end = next((i for i in range(start + 1, len(lines)) if HEADER_RE.match(lines[i])), len(lines))
    branches = {int(m.group(1)) for m in (BRANCH_RE.match(l) for l in lines[start:end]) if m}
    chain_end = next((i for i in range(end - 1, start, -1)
                      if lines[i].strip().lower() == "endif" and i + 1 < len(lines)
                      and "formattext" in lines[i + 1].lower()), None)
    if chain_end is None:
        return False

    changed = False
    if slot not in branches:
        keyword = "else if" if branches else "if"
        lines[chain_end:chain_end] = [f"    {keyword} $swapvar == {slot}\n",
                                      f"        pre Resource\\ShaderFixes\\help.ini\\Notification = ResourceSlotNotice{slot}\n"]
        changed = True

    sections = [i for i, l in enumerate(lines) if NOTICE_SECTION_RE.match(l)]
    if not any(int(NOTICE_SECTION_RE.match(lines[i]).group(1)) == slot for i in sections):
        if sections:
            at = sections[-1] + 1
            while at < len(lines) and lines[at].strip() and not HEADER_RE.match(lines[at]):
                at += 1
            while at < len(lines) and not lines[at].strip():
                at += 1
        else:
            at = next((i for i in range(start + 1, len(lines)) if HEADER_RE.match(lines[i])), len(lines))
        if at > 0 and lines[at - 1].strip():
            lines.insert(at, "\n")
            at += 1
        lines[at:at] = notice_resource(_name_from(lines, master_path), slot)
        changed = True
    return changed
