# 🎮 Genshin Impact Mod Manager

A feature-rich, GUI-based mod manager for Genshin Impact using 3DMigoto. Simplify your modding workflow with automated installation, profile management, and powerful utilities.

![Python Version](https://img.shields.io/badge/python-3.10-blue.svg)
![License](https://img.shields.io/badge/license-ORL--1.0-blue.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

## ✨ Features

### 🖱️ Drag & Drop Installation
- Simply drag ZIP/RAR/7z files or folders into the GUI
- Automatic character detection using VB hash scanning
- Bulk mod installation support
- Smart INI merging with priority management

### 📁 Visual Folder Browser
- Grid-based card layout with character portraits; characters without one show an element emblem
- Depth-based navigation (Parent → Character → Mod)
- Search functionality for quick filtering
- Real-time folder updates

### 🎨 Customizable Themes
- 12 built-in themes, Celestial · gold by default
- Live theme switching without restart
- Synchronized across multiple instances

### 🔧 Integrated Script Tools
- **Enable/Disable Specific Mods, Enable All**: Turn characters on or off in bulk
- **Randomizer**: One random mod per character, and back with one click
- **Change Priority**: Adjust mod loading order
- **Delete Mod**: Safe removal with confirmation
- **Find Priority**: Quick priority lookup
- **Leak Check**: Verify mod integrity
- **ORFIX / NNFIX** and **Texture Fixer**: Repair common mod issues
- **Check for updates**: Compare your loader DLL and GIMI core with the official releases
- **Key Editor**: Launch KEY.PY for swapvar management

### 💾 Backup & Restore
- Create backups of character folders or individual mods
- Timestamped backup naming
- Metadata tracking for easy restoration
- Restore with automatic path resolution

### 📊 Task Monitor
- Live script execution logs
- Expandable task cards
- Auto-cleanup of completed tasks
- Input support for interactive scripts

## 🖼️ Screenshots

| Script Guide | Manage tab |
|---|---|
| ![Script Guide](docs/screenshots/script-guide-mix.png) | ![Manage tab](docs/screenshots/script-guide-manage.png) |

## 📋 Requirements

- **Python 3.10+** only when running from source (the exe has it built in)
- **Windows OS** (Primary support)
- **3DMigoto** installed with Genshin Impact mods folder structure

### Python Dependencies
```
PyQt6>=6.4.0
Pillow>=10.0.0
rarfile>=4.1
py7zr>=0.20.0
psutil>=5.9.0
```

## 🚀 Installation

### Easiest: the exe (no Python needed)
1. Download `GamerModManager-exe.zip` from the [latest release](https://github.com/CODER-T101/genshin-mod-manager/releases/latest) and extract it to a normal folder (e.g. `D:\GamerModManager`, not `Program Files`, so it can save its settings).
2. Run `GamerModManager.exe` inside the extracted `GamerModManager` folder. Keep the files next to it (`scripts`, `themes`, `_internal` …); the exe needs them.
3. Windows may show "Windows protected your PC" because the exe isn't code-signed: click **More info → Run anyway**.

To build the exe yourself: `pip install pyinstaller PyQt6 psutil rarfile py7zr Pillow`, then `python build_exe.py`.

### Method 1: Clone Repository
```bash
git clone https://github.com/CODER-T101/genshin-mod-manager.git
cd genshin-mod-manager
pip install -r requirements.txt
```

### Method 2: Download Release (source)
1. Download `GamerModManager-source.zip` from the [latest release](https://github.com/CODER-T101/genshin-mod-manager/releases/latest)
2. Extract it, open the `GamerModManager` folder and run `pip install -r requirements.txt`
3. Run `Manager.bat` or `python Manager_GUI.pyw`

## 📖 Usage

### First Time Setup
1. Start `GamerModManager.exe` (or `Manager.bat` / `Manager_GUI.pyw` from source)
2. On the first run, click **OK** to open **Set up folders**. Later you can open it from **Scripts › Tools › Set up folders**
3. Select your 3DMigoto `Mods` folder (or `Mods\skin mods`) and click **Create Folders & Set Skin Mods Folder**. The character folders go in `Mods\skin mods`
   - Example: `D:\Games\3dmigoto - Genshin Impact\Mods\skin mods`

### Changing a Card Image
Character cards show a bundled portrait, or an emblem in the character's element colour for characters without one. To use your own picture:
- Right-click any character or mod card and choose **Change card image…**, then pick a PNG, JPG or WEBP.
- Or put a picture named `preview.png` (or `.jpg`) in that folder yourself.
- To go back, right-click the card and choose **Remove custom card image**.

### Installing Mods
1. **Drag & Drop**: Simply drag ZIP files or mod folders into the GUI
2. The manager will:
   - Extract archives automatically
   - Detect character mods using hash scanning
   - Copy to appropriate character folders
   - Merge INI files with correct priorities
   - Launch KEY.PY for swapvar configuration (optional)

### Managing Mods
1. **Browse**: Navigate through your mod folders using the card-based browser
2. **Select**: Click on a mod folder to select it
3. **Execute Scripts**: Use the right panel to run various utilities
4. **Monitor**: Check the Task Monitor panel for live script output

### Creating Backups
1. Navigate to the folder you want to backup
2. Click **Create Backup** in the right panel
3. Backups are stored in the `backups/` folder with timestamps

### Restoring Backups
1. Click **Restore Backup**
2. Select from the list of available backups
3. Confirm restoration location

## 📂 Project Structure

```
genshin-mod-manager/
├── Manager_GUI.pyw             # Main GUI application
├── Manager.bat                 # Windows launcher
├── debug_manager.bat           # Launcher that keeps a console open for errors
├── setup_mod_folders.py        # Character folder setup utility
├── character_info.py           # Element and rarity data for the character grid
├── build_exe.py                # Builds the standalone .exe
├── make_release.py             # Builds a clean release zip
├── requirements.txt            # Python dependencies
│
├── scripts/                    # Tools the manager runs
│   ├── auto_mod_installer.py   # Automated installation engine
│   ├── Add_SkinV1.2.py         # INI merging utility
│   ├── Delete_Mod.py           # Mod removal tool
│   ├── randomizer.py           # Skin randomizer (randomize / restore / preview)
│   ├── All_Orfix_nodress.py    # ORFix / NNFix applier with AUTO mode (GPL-3.0)
│   ├── Leak_Check.py           # Finds mods that leak into other slots
│   ├── KEY.PY                  # Swapvar key editor
│   ├── change_priority_for_all_V2.py
│   ├── find_priority.py
│   ├── enable_all.py
│   ├── Disableini.py
│   ├── hash_lookup.py          # Finds a character's VB position hash
│   ├── smart_ini_texture_fixer.py
│   ├── number_generate.py
│   ├── add_character_dialog.py
│   ├── remove_character_dialog.py
│   └── vertex_fix/             # Fits mods over the vertex limit (uses meshoptimizer, MIT)
│
├── Standalone Scripts/         # Scripts that also run on their own
│
├── themes/                     # Theme management
│   └── shared_theme_manager.py
│
├── Thumbnails/
│   ├── img.py                  # Copies your own portraits from Thumbnails/genshin_characters into the character folders
│   └── portraits/              # Character portraits (ModDeck Avatar Pack, see NOTICE.txt)
│
├── backups/                    # Mod backups (created on first use)
└── mods/                       # Temporary mod storage
```

## 🎨 Available Themes

- **Celestial · gold** (default)
- Relic · gold, Relic · silver, Relic · jade
- Frostbite · ice
- Abyss · violet
- Pyro · ember
- Tactical · red
- Stealth · mono
- Neon · cyan
- Toxic · lime
- Synthwave · pink

Pick one from the theme menu at the top of the window.

## 🛠️ Troubleshooting

### Python 3.10 Not Found
- Install Python 3.10 from [python.org](https://www.python.org/downloads/)
- Ensure it's added to PATH during installation

### RAR files won't extract
- Install WinRAR ([rarlab.com](https://www.rarlab.com/)) or 7-Zip ([7-zip.org](https://www.7-zip.org/)); they are found automatically.
- ZIP and 7z files need no extra program.

### Drag & drop does nothing
- Don't run the manager as Administrator: Windows blocks drags from a normal Explorer window into an elevated app.
- Drop onto any part of the window; ZIP / RAR / 7z files and mod folders are accepted.

### Permission Denied
- Run as Administrator
- Check folder permissions for the skin mods folder

### Mods Not Detected
- Ensure INI files contain valid VB hashes
- Check that character folders exist in destination
- Verify mod structure matches expected format

## 🤝 Contributing

Contributions are welcome! Please follow these steps:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

All contributions are subject to review and approval by the project maintainer. Only approved contributions may be merged into the official project.

## 📝 License

This project is licensed under the ORL-1.0 License - see the [LICENSE](LICENSE) file for details.

The character portraits in `Thumbnails/portraits` are not covered by this license: they come from the ModDeck Avatar Pack, a free non-commercial community resource, and the artwork is © miHoYo / HoYoverse. See `Thumbnails/portraits/NOTICE.txt`.

One exception: `scripts/All_Orfix_nodress.py` is licensed under the [GPL-3.0](https://www.gnu.org/licenses/gpl-3.0.html), because its built-in part list comes from [GI-Model-Importer-Assets](https://github.com/SilentNightSound/GI-Model-Importer-Assets) (GPL-3.0).

## ⚠️ Disclaimer

This tool is for educational purposes and personal use only. Modding games may violate Terms of Service. Use at your own risk.

## ⭐ Credits

- **3DMigoto**: The foundation for Genshin Impact modding
- **PyQt6**: GUI framework
- **ModDeck Avatar Pack**: character portraits (free non-commercial community resource; artwork © miHoYo / HoYoverse)
- **Community**: Character hash mappings and mod structure standards

## 📧 Support

- **Issues**: [GitHub Issues](https://github.com/CODER-T101/genshin-mod-manager/issues)
- **Discussions**: [GitHub Discussions](https://github.com/CODER-T101/genshin-mod-manager/discussions)

---
