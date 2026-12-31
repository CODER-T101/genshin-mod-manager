import os
import re
import shutil
import sys

source_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "genshin_characters")
dest_root = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
print(f"destination: {dest_root}")
if not os.path.isdir(source_folder):
    print("No genshin_characters folder, nothing to copy.")
    sys.exit(0)

image_extensions = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp")

ALIASES = {
    "raidenshogun": "raiden", "shogun": "raiden", "raidenei": "raiden",
    "kujousara": "kujosara", "sara": "kujosara",
    "shinobu": "kukishinobu", "kuki": "kukishinobu",
    "itto": "aratakiitto", "arataki": "aratakiitto",
    "kamisatoayaka": "ayaka", "ayakaspringbloom": "ayaka", "kamisatoayato": "ayato",
    "yae": "yaemiko", "miko": "yaemiko",
    "sangonomiyakokomi": "kokomi", "kaedeharakazuha": "kazuha", "shikanoinheizou": "heizou",
    "childe": "tartaglia", "ajax": "tartaglia",
    "scaramouche": "wanderer", "kunikuzushi": "wanderer",
    "neuvillett": "neuvillette", "yumemizuki": "mizuki", "yumemizukimizuki": "mizuki",
}

JUNK = re.compile(r"^(zzzzz|\d+|png|jpg|jpeg|webp|img|image|icon|portrait|card|avatar|genshin|impact"
                  r"|character|characters|tier|list|maker|version|template|images|chart|media)$")


def norm(name):
    s = name.lower()
    if s.startswith("disabled"):
        s = s[len("disabled"):]
    return re.sub(r"[^a-z0-9]", "", s)


def canon(key):
    return ALIASES.get(key, key)


def candidates(stem):
    words = [w for w in re.split(r"[^a-z0-9]+", stem.lower()) if w]
    words = [re.sub(r"(png|jpg|jpeg|webp)$", "", w) if len(w) > 6 else w for w in words]
    words = [w for w in words if w and not JUNK.match(w)]
    out = [norm(stem), "".join(words)]
    for size in range(len(words), 0, -1):
        for i in range(len(words) - size + 1):
            out.append("".join(words[i:i + size]))
    seen, result = set(), []
    for c in out:
        c = canon(c)
        if c and c not in seen:
            seen.add(c)
            result.append(c)
    return result


def has_image(folder):
    try:
        return any(f.lower().endswith(image_extensions) and os.path.isfile(os.path.join(folder, f))
                   for f in os.listdir(folder))
    except OSError:
        return False


folders = {}
for folder in os.listdir(dest_root):
    if os.path.isdir(os.path.join(dest_root, folder)):
        folders.setdefault(canon(norm(folder)), []).append(folder)


def match(stem):
    cands = candidates(stem)
    for c in cands:
        if c in folders:
            return folders[c]
    for c in cands:
        if len(c) < 4:
            continue
        hits = {k for k in folders if len(k) >= 4 and (k.startswith(c) or c.startswith(k))}
        if len(hits) == 1:
            return folders[hits.pop()]
    return []


done = set()
for filename in sorted(os.listdir(source_folder)):
    if not filename.lower().endswith(image_extensions):
        continue
    source_path = os.path.join(source_folder, filename)
    targets = match(os.path.splitext(filename)[0])
    if not targets:
        print(f"Skipping {filename}, no matching folder found")
        continue
    for name in targets:
        dest_folder = os.path.join(dest_root, name)
        if dest_folder in done:
            continue
        done.add(dest_folder)
        if has_image(dest_folder):
            print(f"Kept the existing picture in {name}")
            continue
        shutil.copy2(source_path, os.path.join(dest_folder, filename))
        print(f"Copied {filename} to {name}")

print("Finished copying images to matching folders (including disabled ones).")
