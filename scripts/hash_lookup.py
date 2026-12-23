"""
Find a character's VB position hash automatically.

1. Online: the public GIMI asset database (github.com/SilentNightSound/GI-Model-Importer-Assets),
   PlayerCharacterData/<Name>/hash.json -> "position_vb". The installer's own hash list uses the
   same names and values. Skins of the character (AmberCN, KleeBlossomingStarlight ...) are included.
2. Offline fallback: the most common "[TextureOverride...Position] hash = ..." in mods that are
   already in the character's folder.

Only the character name is sent (as part of a GitHub URL); nothing else.
"""

import json
import re
import urllib.request
from collections import Counter
from pathlib import Path

REPO = "SilentNightSound/GI-Model-Importer-Assets"
LIST_URL = f"https://api.github.com/repos/{REPO}/contents/PlayerCharacterData"
HASH_URL = f"https://raw.githubusercontent.com/{REPO}/main/PlayerCharacterData/{{name}}/hash.json"
_HEADERS = {"User-Agent": "GamerModManager", "Accept": "application/json"}

# folder-style names -> GIMI base names (all compared without case, spaces or punctuation)
_ALIASES = {
    "ayaka": "kamisatoayaka", "ayato": "kamisatoayato", "kazuha": "kaedeharakazuha",
    "raiden": "raidenshogun", "ei": "raidenshogun", "kokomi": "sangonomiyakokomi",
    "itto": "aratakiitto", "sara": "kujousara", "kujosara": "kujousara", "kuki": "kukishinobu",
    "shinobu": "kukishinobu", "yae": "yaemiko", "childe": "tartaglia", "scaramouche": "wanderer",
    "shikanoinheizou": "heizou", "yumemizukimizuki": "mizuki",
}

_index_cache = None


def _key(name):
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def _get_json(url, timeout):
    req = urllib.request.Request(url, headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _index(timeout):
    """Names of every character folder in the database (fetched once per session)."""
    global _index_cache
    if _index_cache is None:
        data = _get_json(LIST_URL, timeout)
        _index_cache = [d["name"] for d in data if isinstance(d, dict) and d.get("type") == "dir"]
    return _index_cache


def _matching_entries(name, index):
    raw = _key(name)
    bases = {raw, _key(_ALIASES.get(raw, raw))}
    exact = [n for n in index if _key(n) in bases]
    skins = [n for n in index if n not in exact and len(raw) >= 4
             and any(_key(n).startswith(b) for b in bases if len(b) >= 4)]
    return exact + skins


def find_online(name, timeout=8):
    """[(entry_name, hash)] from the GIMI database; [] if the character isn't there.
    Raises OSError / ValueError when the database can't be reached."""
    found = []
    for entry in _matching_entries(name, _index(timeout)):
        try:
            components = _get_json(HASH_URL.format(name=entry), timeout)
        except (OSError, ValueError):
            continue
        for comp in components if isinstance(components, list) else []:
            h = str(comp.get("position_vb") or "").lower()
            if re.fullmatch(r"[0-9a-f]{8}", h) and h not in [x for _, x in found]:
                found.append((entry, h))
    return found


_SECTION = re.compile(r"^\s*\[([^\]]+)\]", re.MULTILINE)
_HASH = re.compile(r"^\s*hash\s*=\s*([0-9a-fA-F]{8})\b", re.MULTILINE)


def find_local(folder, max_files=400):
    """[(\"your mods\", hash)] - the most used Position hashes in mods inside `folder`."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    counts = Counter()
    for i, ini in enumerate(folder.rglob("*.ini")):
        if i >= max_files:
            break
        low = ini.name.lower()
        if low.startswith("disabled") or low == "desktop.ini":
            continue
        try:
            text = ini.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        sections = list(_SECTION.finditer(text))
        for n, sec in enumerate(sections):
            title = sec.group(1).strip().lower()
            if not (title.startswith("textureoverride") and title.endswith("position")):
                continue
            end = sections[n + 1].start() if n + 1 < len(sections) else len(text)
            m = _HASH.search(text, sec.end(), end)
            if m:
                counts[m.group(1).lower()] += 1
    if not counts:
        return []
    top = counts.most_common(3)
    best = top[0][1]
    # keep the main hash plus any other that is used nearly as often (a second outfit)
    return [("your mods", h) for h, c in top if c >= max(2, best // 3) or c == best]
