"""
Check the 3DMigoto loader (XXMI DLL) and the GIMI core against their latest GitHub releases.

check() only reads public release info from api.github.com.
install() runs only when the user clicks Update: it downloads the official release zip, checks it,
backs up the files it will replace, puts the new ones in place and restores the old ones if anything fails.
It never touches d3dx.ini, d3dx_user.ini or Mods.
"""

import ctypes
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

_HEADERS = {"User-Agent": "GamerModManager", "Accept": "application/vnd.github+json"}

PARTS = (
    {
        "key": "loader",
        "prefix": "xxmi-package",
        "files": ("d3d11.dll", "d3dcompiler_47.dll"),
        "name": "Loader DLL (XXMI)",
        "repo": "SpectrumQT/XXMI-Libs-Package",
        "copy": "d3d11.dll and d3dcompiler_47.dll",
        "skip": "3dmloader.dll (only the XXMI Launcher uses it)",
    },
    {
        "key": "gimi",
        "prefix": "gimi-package",
        "folders": ("Core", "ShaderFixes"),
        "name": "GIMI core",
        "repo": "SilentNightSound/GIMI-Package",
        "copy": "the Core and ShaderFixes folders",
        "skip": "d3dx.ini (yours holds your settings) or the empty Mods folder",
    },
)


def find_root(game_dir):
    """The 3DMigoto folder: the first folder at or above game_dir that holds d3d11.dll."""
    if not game_dir:
        return None
    here = Path(game_dir)
    for folder in [here, *here.parents][:5]:
        if (folder / "d3d11.dll").is_file():
            return folder
    return None


def launcher_managed(root):
    """True when the XXMI Launcher runs this setup; it then installs loader and GIMI updates itself."""
    if not root:
        return False
    root = Path(root)
    if (root / "3dmloader.dll").is_file() and not any(root.glob("3DMigoto Loader*.exe")):
        return True
    if root.name.lower() == "gimi" and "xxmi" in root.parent.name.lower():
        return True
    for folder in [root, *root.parents][:3]:
        for name in ("XXMI Launcher.exe", "XXMI Launcher Config.json", "Resources/Bin/XXMI Launcher.exe"):
            if (folder / name).exists():
                return True
    return False


def _dll_version(path):
    try:
        ver = ctypes.windll.version
    except (AttributeError, OSError):
        return None
    size = ver.GetFileVersionInfoSizeW(str(path), None)
    if not size:
        return None
    buf = ctypes.create_string_buffer(size)
    if not ver.GetFileVersionInfoW(str(path), 0, size, buf):
        return None
    ptr, n = ctypes.c_void_p(), ctypes.c_uint()
    if not ver.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(n)) or not ptr.value:
        return None
    info = ctypes.cast(ptr, ctypes.POINTER(ctypes.c_uint32 * 4)).contents
    ms, ls = info[2], info[3]
    return _trim((ms >> 16, ms & 0xFFFF, ls >> 16, ls & 0xFFFF))


def _gimi_version(root):
    try:
        text = (root / "Core" / "GIMI" / "main.ini").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(r"^\s*global\s+\$version\s*=\s*(\d+)\.(\d+)", text, re.M | re.I)
    if not m:
        return None
    return _trim((int(m.group(1)), *(int(d) for d in m.group(2))))


def _trim(v):
    v = list(v)
    while len(v) > 1 and v[-1] == 0:
        v.pop()
    return tuple(v)


def _from_tag(tag):
    nums = re.findall(r"\d+", tag or "")
    return _trim(tuple(int(n) for n in nums)) if nums else None


def _gimi_tag_as_ini(v):
    return (v[0], *(int(d) for d in "".join(str(x) for x in v[1:]))) if v else None


def _show(v):
    return ".".join(map(str, v)) if v else "unknown"


def _latest(repo, timeout):
    req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest", headers=_HEADERS)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def check(game_dir, timeout=8):
    """One dict per part: name, installed, latest, status (current / update / unknown / error), links, steps."""
    root = find_root(game_dir)
    managed = launcher_managed(root)
    results = []
    for part in PARTS:
        r = {"key": part["key"], "name": part["name"], "repo": part["repo"], "size": None, "digest": None, "root": str(root) if root else None,
             "installed": None, "latest": None, "status": "unknown", "error": None,
             "page": f"https://github.com/{part['repo']}/releases/latest", "download": None, "asset": None,
             "published": None, "steps": [], "launcher": managed,
             "copy": part["copy"], "skip": part["skip"]}
        if root:
            have = _dll_version(root / "d3d11.dll") if part["key"] == "loader" else _gimi_version(root)
        else:
            have = None
        r["installed"] = _show(have)
        try:
            rel = _latest(part["repo"], timeout)
        except urllib.error.HTTPError as e:
            r["status"] = "error"
            r["error"] = "GitHub limit reached, try again in an hour" if e.code in (403, 429) else f"GitHub answered {e.code}"
            results.append(r)
            continue
        except (urllib.error.URLError, OSError, ValueError):
            r["status"] = "error"
            r["error"] = "Couldn't reach GitHub, check your internet"
            results.append(r)
            continue
        latest = _from_tag(rel.get("tag_name"))
        r["latest"] = _show(latest)
        r["page"] = rel.get("html_url") or r["page"]
        r["published"] = (rel.get("published_at") or "")[:10] or None
        zips = [a for a in rel.get("assets", []) if str(a.get("name", "")).lower().endswith(".zip")]
        zips.sort(key=lambda a: not str(a.get("name", "")).lower().startswith(part["prefix"]))
        if zips:
            r["asset"] = zips[0]["name"]
            r["download"] = zips[0].get("browser_download_url")
            r["size"] = zips[0].get("size")
            r["digest"] = zips[0].get("digest")
        if have and latest:
            same = have == latest or (part["key"] == "gimi" and have == _gimi_tag_as_ini(latest))
            r["status"] = "current" if same or have > latest else ("launcher" if managed else "update")
        if managed:
            r["steps"] = [
                "Close the game.",
                "Open XXMI Launcher: it downloads and installs the new version by itself "
                "(if it doesn't, click its update button).",
                "No files to copy by hand: the launcher manages them.",
            ]
            results.append(r)
            continue
        where = str(root) if root else "your 3DMigoto folder (the one with d3d11.dll)"
        r["steps"] = [
            "Close the game.",
            f"Download {r['asset'] or 'the zip'} with the button below.",
            f"Open the zip and copy {part['copy']}.",
            f"Paste into {where} and choose Replace.",
            f"Don't copy {part['skip']}.",
        ]
        results.append(r)
    return results


class UpdateError(Exception):
    pass


GAME_EXES = ("genshinimpact.exe", "yuanshen.exe", "3dmigoto loader.exe")
OFFICIAL_HOSTS = ("https://github.com/", "https://objects.githubusercontent.com/",
                  "https://release-assets.githubusercontent.com/")


def game_running():
    """Names of running programs that keep d3d11.dll locked."""
    try:
        out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True,
                             timeout=15, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return []
    names = {line.split('","')[0].strip('"').lower() for line in out.splitlines() if line.strip()}
    return sorted(n for n in names if n in GAME_EXES)


def _part(key):
    return next(p for p in PARTS if p["key"] == key)


def _download(url, dest, size, progress):
    if not url.startswith(OFFICIAL_HOSTS[0]):
        raise UpdateError("Refusing to download from outside github.com.")
    req = urllib.request.Request(url, headers={"User-Agent": "GamerModManager"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp, open(dest, "wb") as out:
            if not resp.geturl().startswith(OFFICIAL_HOSTS):
                raise UpdateError("The download was redirected away from GitHub; stopped.")
            total = int(resp.headers.get("Content-Length") or size or 0)
            done = 0
            while True:
                chunk = resp.read(1 << 16)
                if not chunk:
                    break
                out.write(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError(f"Download failed: {e}")


def _verify(zpath, r, part):
    data = zpath.read_bytes()
    if r.get("size") and len(data) != int(r["size"]):
        raise UpdateError("The download is incomplete (size doesn't match GitHub's). Nothing was changed.")
    digest = str(r.get("digest") or "")
    if digest.lower().startswith("sha256:") and hashlib.sha256(data).hexdigest() != digest.split(":", 1)[1].lower():
        raise UpdateError("The download doesn't match GitHub's checksum. Nothing was changed.")
    try:
        with zipfile.ZipFile(zpath) as z:
            if z.testzip() is not None:
                raise UpdateError("The zip is damaged. Nothing was changed.")
            names = z.namelist()
    except zipfile.BadZipFile:
        raise UpdateError("The download isn't a valid zip. Nothing was changed.")
    base = {n.rsplit("/", 1)[-1].lower() for n in names}
    missing = [f for f in part.get("files", ()) if f.lower() not in base]
    missing += [d for d in part.get("folders", ()) if not any(n.lower().startswith(d.lower() + "/") for n in names)]
    if missing:
        raise UpdateError(f"The zip doesn't contain {', '.join(missing)}; it may have changed layout. Nothing was changed.")


def _extract(zpath, part, stage):
    """Unpack only the files this part needs into stage; returns their paths relative to the 3DMigoto folder."""
    members = []
    stage_real = stage.resolve()
    with zipfile.ZipFile(zpath) as z:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            if info.is_dir() or name.startswith("/") or ".." in name.split("/"):
                continue
            leaf = name.rsplit("/", 1)[-1]
            if leaf.lower() in (f.lower() for f in part.get("files", ())):
                rel = leaf
            elif any(name.lower().startswith(d.lower() + "/") for d in part.get("folders", ())):
                rel = name
            else:
                continue
            target = (stage / rel).resolve()
            if stage_real not in target.parents:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            members.append(rel)
    return members


def _backup(root, key, installed, members):
    home = root / "_update_backups"
    home.mkdir(exist_ok=True)
    for old in home.glob(f"{key}-*"):
        shutil.rmtree(old, ignore_errors=True)
    dest = home / f"{key}-{installed}"
    added = []
    for rel in members:
        src = root / rel
        if src.is_file():
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dest / rel)
        else:
            added.append(rel)
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "added_files.json").write_text(json.dumps(added, indent=1), encoding="utf-8")
    return dest, added


def _restore(root, backup, members, added):
    for rel in members:
        try:
            if rel in added:
                (root / rel).unlink(missing_ok=True)
            elif (backup / rel).is_file():
                shutil.copy2(backup / rel, root / rel)
        except OSError:
            pass


def list_backups(root):
    """[(name, bytes)] of the backups kept by earlier updates."""
    home = Path(root) / "_update_backups" if root else None
    if not home or not home.is_dir():
        return []
    out = []
    for d in sorted(home.iterdir()):
        if d.is_dir():
            out.append((d.name, sum(f.stat().st_size for f in d.rglob("*") if f.is_file())))
    return out


def delete_backups(root, name=None):
    """Remove one update backup (name) or all of them. Only ever deletes inside <root>/_update_backups."""
    home = (Path(root) / "_update_backups").resolve()
    target = (home / name).resolve() if name else home
    if target != home and home not in target.parents:
        raise UpdateError("That isn't an update backup.")
    if target.exists():
        shutil.rmtree(target)
    if home.is_dir() and not any(home.iterdir()):
        home.rmdir()


def backup_label(name):
    """'gimi-8.9.4' -> 'GIMI core 8.9.4'."""
    key, _, ver = name.partition("-")
    part = next((p for p in PARTS if p["key"] == key), None)
    return f"{part['name']} {ver}" if part else name


def rollback(root, name):
    """Put the files from one update backup back in place and remove files that update added.
    If any file can't be replaced, everything is returned to how it was. The backup is removed afterwards."""
    root = Path(root)
    home = (root / "_update_backups").resolve()
    backup = (home / name).resolve()
    if home not in backup.parents or not backup.is_dir():
        raise UpdateError("That backup doesn't exist.")
    running = game_running()
    if running:
        raise UpdateError(f"Close the game first ({', '.join(running)} is running). Nothing was changed.")
    try:
        added = json.loads((backup / "added_files.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        added = []
    files = [f.relative_to(backup).as_posix() for f in backup.rglob("*")
             if f.is_file() and f.name != "added_files.json"]
    undo = root / "_update_work" / "undo"
    shutil.rmtree(undo.parent, ignore_errors=True)
    undo.mkdir(parents=True)
    touched = []
    try:
        for rel in files + list(added):
            cur = root / rel
            if cur.is_file():
                (undo / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(cur, undo / rel)
        try:
            for rel in files:
                (root / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(backup / rel, root / rel)
                touched.append(rel)
            for rel in added:
                (root / rel).unlink(missing_ok=True)
                touched.append(rel)
        except OSError as e:
            for rel in touched:
                try:
                    if (undo / rel).is_file():
                        shutil.copy2(undo / rel, root / rel)
                except OSError:
                    pass
            raise UpdateError(f"Couldn't restore {rel} ({e.strerror or e}). Nothing was changed.")
    finally:
        shutil.rmtree(undo.parent, ignore_errors=True)
    shutil.rmtree(backup, ignore_errors=True)
    if home.is_dir() and not any(home.iterdir()):
        home.rmdir()
    return {"label": backup_label(name), "files": len(files), "removed": len(added)}


def install(r, progress=None):
    """Download and put in place the latest release for one part (a dict from check()). Returns a summary dict."""
    part = _part(r["key"])
    if r.get("launcher"):
        raise UpdateError("XXMI Launcher manages this setup; update from the launcher instead.")
    root = Path(r["root"]) if r.get("root") else None
    if not root or not (root / "d3d11.dll").is_file():
        raise UpdateError("Couldn't find your 3DMigoto folder (the one with d3d11.dll).")
    if not r.get("download") or not r.get("asset"):
        raise UpdateError("This release has no zip to download.")
    running = game_running()
    if running:
        raise UpdateError(f"Close the game first ({', '.join(running)} is running). Nothing was changed.")
    work = root / "_update_work"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir()
    try:
        zpath = work / Path(r["asset"]).name
        _download(r["download"], zpath, r.get("size"), progress)
        _verify(zpath, r, part)
        stage = work / "stage"
        members = _extract(zpath, part, stage)
        if not members:
            raise UpdateError("Nothing to install was found in the zip. Nothing was changed.")
        backup, added = _backup(root, part["key"], r.get("installed") or "old", members)
        done = []
        try:
            for rel in members:
                dest = root / rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                os.replace(stage / rel, dest)
                done.append(rel)
        except OSError as e:
            _restore(root, backup, done, added)
            raise UpdateError(f"Couldn't replace {rel} ({e.strerror or e}). Your old files were put back.")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {"name": r["name"], "version": r.get("latest"), "files": len(members), "backup": str(backup), "root": str(root)}


if __name__ == "__main__":
    import sys
    for r in check(sys.argv[1] if len(sys.argv) > 1 else "."):
        print(f"{r['name']}: installed {r['installed']}, latest {r['latest'] or '?'} -> {r['status']}"
              + (f" ({r['error']})" if r["error"] else ""))
