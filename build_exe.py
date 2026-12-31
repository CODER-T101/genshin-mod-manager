"""Build GamerModManager.exe (no Python needed on the user's PC).

    pip install pyinstaller PyQt6 psutil rarfile py7zr Pillow
    python build_exe.py

Result:
    ..\\GamerModManager-exe\\GamerModManager\\GamerModManager.exe   (run it from that folder)
    ..\\GamerModManager-exe.zip                                      (hand this to people)

How it works: the exe contains Python, PyQt6 and every library the helper scripts use. The helper scripts,
themes and character list stay as normal files next to the exe (Add Character edits the installer script),
and the exe runs them itself: `GamerModManager.exe some_script.py args` (see _run_helper_script_mode).
"""
import ast
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
NAME = "GamerModManager"
OUT_DIR = ROOT.parent / f"{NAME}-exe"
ZIP_PATH = ROOT.parent / f"{NAME}-exe.zip"

# same rules as make_release.py, plus files that only matter when running from source
SKIP_DIRS = {"docs", "backups", "__pycache__", ".git", ".github", "mods", "Standalone Scripts", "weapons_feature_backup"}
SKIP_NAMES = {"config.json", "backup_config.json", "theme_config.json", "auto_installer_config.json",
              "backup manager.txt", "Manager_GUI_no_comments.py", "Leak_Check_no_comments.py",
              "auto_mod_installerOG.py", "randomizer_debug.log", "CODER-T101.txt", "install_history.json",
              "Manager_GUI.pyw", "Manager.bat", "debug_manager.bat", "make_release.py", "build_exe.py",
              "key_editor.lock"}
SKIP_SUFFIX = {".log", ".bak", ".pyc", ".old"}
DEFAULT_CONFIG = '{\n    "game_dir": "",\n    "show_tutorial": true\n}\n'
LOCAL_PACKAGES = {"scripts", "themes"}     # loaded from the files next to the exe, never frozen


def app_files():
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or set(rel.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith(".restore_") for part in rel.parts):
            continue
        if p.name in SKIP_NAMES or p.suffix.lower() in SKIP_SUFFIX:
            continue
        if p.suffix.lower() == ".png" and p.parent == ROOT:
            continue
        if rel.parts[0] == "Thumbnails" and rel.parts[1] != "portraits" and (len(rel.parts) > 2 or p.suffix.lower() != ".py"):
            continue
        yield p, rel


def script_imports():
    """Every module imported anywhere in the app's own .py files (so the exe bundles it)."""
    local = {p.stem.lower() for p in ROOT.rglob("*") if p.suffix.lower() in (".py", ".pyw")} | LOCAL_PACKAGES
    found = set()
    for p, _ in app_files():
        if p.suffix.lower() != ".py":
            continue
        try:
            tree = ast.parse(p.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as e:
            print(f"  ! skipped (syntax error) {p.name}: {e}")
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                found.add(node.module)
    return sorted(m for m in found if m.split(".")[0].lower() not in local and m.split(".")[0] != "__future__")


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        sys.exit("PyInstaller is missing:  pip install pyinstaller PyQt6 psutil rarfile py7zr Pillow")

    work = Path(tempfile.mkdtemp(prefix="gmm_build_"))
    # always needed: ssl/http for the online hash lookup (HTTPS to GitHub); PyInstaller sometimes misses them
    mods = sorted(set(script_imports()) | {"ssl", "_ssl", "http.client", "urllib.request", "certifi"})
    stub = work / "_gmm_bundle_deps.py"
    stub.write_text("# generated: lets PyInstaller see what the helper scripts import\n" +
                    "".join(f"try:\n    import {m}\nexcept Exception:\n    pass\n" for m in mods),
                    encoding="utf-8")
    print(f"Bundling {len(mods)} modules used by the scripts: {', '.join(mods)}")

    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
           "--name", NAME, "--icon", str(ROOT / "lol.ico"),
           "--distpath", str(work / "dist"), "--workpath", str(work / "build"), "--specpath", str(work),
           "--paths", str(work), "--hidden-import", "_gmm_bundle_deps",
           "--collect-submodules", "py7zr", "--collect-submodules", "rarfile",
           "--hidden-import", "ssl", "--hidden-import", "_ssl"]
    for pkg in sorted(LOCAL_PACKAGES) + ["character_info", "shared_theme_manager", "hash_lookup"]:
        cmd += ["--exclude-module", pkg]
    cmd.append(str(ROOT / "Manager_GUI.pyw"))
    subprocess.run(cmd, check=True)

    built = work / "dist" / NAME
    target = OUT_DIR / NAME
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    shutil.copytree(built, target)
    n = 0
    for p, rel in app_files():
        dest = target / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, dest)
        n += 1
    (target / "config.json").write_text(DEFAULT_CONFIG, encoding="utf-8")
    (target / "mods").mkdir(exist_ok=True)
    print(f"Copied {n} app files next to the exe")

    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(target.rglob("*")):
            if p.is_file():
                z.write(p, Path(NAME) / p.relative_to(target))
        z.writestr(f"{NAME}/mods/.keep", "")
    shutil.rmtree(work, ignore_errors=True)
    print(f"\nExe:  {target / (NAME + '.exe')}")
    print(f"Zip:  {ZIP_PATH}  ({ZIP_PATH.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
