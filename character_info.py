"""
Element and rarity of Genshin characters, used to filter the character grid.

Folder names are matched loosely: case, spaces, "_" and "-" are ignored, and common
alternative names (hutao / hu tao, raiden / raiden shogun ...) are listed as aliases.
Characters that are missing here can be set by right-clicking their card in the app;
those choices are stored in config.json under "character_info" and win over this table.
"""
import re

ELEMENTS = ("Pyro", "Hydro", "Anemo", "Electro", "Dendro", "Cryo", "Geo")

ELEMENT_COLORS = {
    "Pyro": "#ff7a45",
    "Hydro": "#3fa9ff",
    "Anemo": "#5fe0c0",
    "Electro": "#b68cff",
    "Dendro": "#8fd14f",
    "Cryo": "#9fe4f5",
    "Geo": "#f2c14e",
}

RARITY_COLORS = {5: "#f0b04a", 4: "#b993ff"}

# name: (element, rarity)
_TABLE = {
    "aino": ("Hydro", 4),
    "albedo": ("Geo", 5),
    "alhaitham": ("Dendro", 5),
    "aloy": ("Cryo", 5),
    "amber": ("Pyro", 4),
    "arataki itto": ("Geo", 5),
    "arlecchino": ("Pyro", 5),
    "ayaka": ("Cryo", 5),
    "ayato": ("Hydro", 5),
    "baizhu": ("Dendro", 5),
    "barbara": ("Hydro", 4),
    "beidou": ("Electro", 4),
    "bennett": ("Pyro", 4),
    "candace": ("Hydro", 4),
    "charlotte": ("Cryo", 4),
    "chasca": ("Anemo", 5),
    "chevreuse": ("Pyro", 4),
    "chiori": ("Geo", 5),
    "chongyun": ("Cryo", 4),
    "citlali": ("Cryo", 5),
    "clorinde": ("Electro", 5),
    "collei": ("Dendro", 4),
    "columbina": ("Hydro", 5),
    "cyno": ("Electro", 5),
    "dahlia": ("Hydro", 4),
    "dehya": ("Pyro", 5),
    "diluc": ("Pyro", 5),
    "diona": ("Cryo", 4),
    "dori": ("Electro", 4),
    "emilie": ("Dendro", 5),
    "escoffier": ("Cryo", 5),
    "eula": ("Cryo", 5),
    "faruzan": ("Anemo", 4),
    "fischl": ("Electro", 4),
    "flins": ("Electro", 5),
    "freminet": ("Cryo", 4),
    "furina": ("Hydro", 5),
    "gaming": ("Pyro", 4),
    "ganyu": ("Cryo", 5),
    "gorou": ("Geo", 4),
    "heizou": ("Anemo", 4),
    "hutao": ("Pyro", 5),
    "iansan": ("Electro", 4),
    "ifa": ("Anemo", 4),
    "ineffa": ("Electro", 5),
    "jean": ("Anemo", 5),
    "kachina": ("Geo", 4),
    "kaeya": ("Cryo", 4),
    "kaveh": ("Dendro", 4),
    "kazuha": ("Anemo", 5),
    "keqing": ("Electro", 5),
    "kinich": ("Dendro", 5),
    "kirara": ("Dendro", 4),
    "klee": ("Pyro", 5),
    "kokomi": ("Hydro", 5),
    "kujosara": ("Electro", 4),
    "kuki shinobu": ("Electro", 4),
    "lanyan": ("Anemo", 4),
    "lauma": ("Dendro", 5),
    "layla": ("Cryo", 4),
    "lisa": ("Electro", 4),
    "lynette": ("Anemo", 4),
    "lyney": ("Pyro", 5),
    "mavuika": ("Pyro", 5),
    "mika": ("Cryo", 4),
    "mizuki": ("Anemo", 5),
    "mona": ("Hydro", 5),
    "mualani": ("Hydro", 5),
    "nahida": ("Dendro", 5),
    "navia": ("Geo", 5),
    "nefer": ("Dendro", 5),
    "neuvillette": ("Hydro", 5),
    "nilou": ("Hydro", 5),
    "ningguang": ("Geo", 4),
    "noelle": ("Geo", 4),
    "ororon": ("Electro", 4),
    "qiqi": ("Cryo", 5),
    "raiden": ("Electro", 5),
    "razor": ("Electro", 4),
    "rosaria": ("Cryo", 4),
    "sayu": ("Anemo", 4),
    "sethos": ("Electro", 4),
    "shenhe": ("Cryo", 5),
    "sigewinne": ("Hydro", 5),
    "skirk": ("Cryo", 5),
    "sucrose": ("Anemo", 4),
    "tartaglia": ("Hydro", 5),
    "thoma": ("Pyro", 4),
    "tighnari": ("Dendro", 5),
    "varesa": ("Electro", 5),
    "venti": ("Anemo", 5),
    "wanderer": ("Anemo", 5),
    "wriothesley": ("Cryo", 5),
    "xiangling": ("Pyro", 4),
    "xianyun": ("Anemo", 5),
    "xiao": ("Anemo", 5),
    "xilonen": ("Geo", 5),
    "xingqiu": ("Hydro", 4),
    "xinyan": ("Pyro", 4),
    "yae miko": ("Electro", 5),
    "yanfei": ("Pyro", 4),
    "yaoyao": ("Dendro", 4),
    "yelan": ("Hydro", 5),
    "yoimiya": ("Pyro", 5),
    "yunjin": ("Geo", 4),
    "zhongli": ("Geo", 5),
    "zibai": ("Geo", 5),
}

_ALIASES = {
    "itto": "arataki itto",
    "kamisato ayaka": "ayaka",
    "kamisato ayato": "ayato",
    "hu tao": "hutao",
    "raiden shogun": "raiden",
    "raidenshogun": "raiden",
    "ei": "raiden",
    "kaedehara kazuha": "kazuha",
    "shikanoin heizou": "heizou",
    "kujou sara": "kujosara",
    "sara": "kujosara",
    "kuki": "kuki shinobu",
    "shinobu": "kuki shinobu",
    "sangonomiya kokomi": "kokomi",
    "yae": "yae miko",
    "yumemizuki mizuki": "mizuki",
    "childe": "tartaglia",
    "scaramouche": "wanderer",
    "lan yan": "lanyan",
    "yun jin": "yunjin",
    "yao yao": "yaoyao",
    "father": "arlecchino",
    "kirara cat": "kirara",
}


def _key(name):
    return "".join(ch for ch in str(name).lower() if ch.isalnum())


def canonical(name):
    """Folder-style key for a character name: 'Raiden Shogun' -> 'raiden', 'DISABLED_Hu Tao' -> 'hutao'."""
    name = re.sub(r"^disabled[_\- ]?", "", str(name), flags=re.I)
    target = {_key(a): t for a, t in _ALIASES.items()}.get(_key(name))
    return _key(target or name)


_LOOKUP = {_key(k): v for k, v in _TABLE.items()}
_LOOKUP.update({_key(a): _TABLE[t] for a, t in _ALIASES.items()})


def lookup(folder_name, overrides=None):
    """(element, rarity) for a character folder; either can be None when unknown.
    overrides: {folder_name: {"element": ..., "rarity": ...}} chosen by the user."""
    folder_name = re.sub(r"^disabled[_\- ]?", "", str(folder_name), flags=re.I)
    element, rarity = _LOOKUP.get(_key(folder_name), (None, None))
    if overrides:
        own = overrides.get(folder_name) or overrides.get(_key(folder_name)) or next(
            (v for k, v in overrides.items() if _key(k) == _key(folder_name)), None) or {}
        if own.get("element") in ELEMENTS:
            element = own["element"]
        if own.get("rarity") in (4, 5):
            rarity = own["rarity"]
    return element, rarity
