"""Build a clean zip to hand to other people:  python make_release.py
Leaves out your personal config, backups, crash logs, backup copies and stale duplicate scripts."""
import zipfile, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKIP_DIRS = {"docs", "genshin_characters", "backups", "__pycache__", ".git", ".github", "mods", "Standalone Scripts", "weapons_feature_backup"}
SKIP_NAMES = {"config.json", "backup_config.json", "theme_config.json", "auto_installer_config.json",
              "backup manager.txt", "Manager_GUI_no_comments.py", "Leak_Check_no_comments.py",
              "auto_mod_installerOG.py", "randomizer_debug.log", "CODER-T101.txt",
              "install_history.json"}
SKIP_SUFFIX = {".log", ".bak", ".pyc", ".old"}          # .old = rotated crash logs
DEFAULT_CONFIG = '{\n    "game_dir": "",\n    "show_tutorial": true\n}\n'

out = ROOT.parent / "GamerModManager-release.zip"
n = 0
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for p in sorted(ROOT.rglob("*")):
        rel = p.relative_to(ROOT)
        if not p.is_file() or set(rel.parts[:-1]) & SKIP_DIRS: continue
        if any(part.startswith(".restore_") for part in rel.parts): continue   # half-finished restore staging
        if p.name in SKIP_NAMES or p.suffix.lower() in SKIP_SUFFIX: continue
        if p.suffix.lower() in {".png"} and p.parent == ROOT: continue
        if rel.parts[0] == "Thumbnails" and rel.parts[1] != "portraits" and (len(rel.parts) > 2 or p.suffix.lower() != ".py"): continue      # stray root screenshots
        z.write(p, Path("GamerModManager") / rel); n += 1
    z.writestr("GamerModManager/config.json", DEFAULT_CONFIG)               # fresh config: no personal paths
    z.writestr("GamerModManager/mods/.keep", "")
print(f"{n} files -> {out}  ({out.stat().st_size / 1e6:.1f} MB)")
