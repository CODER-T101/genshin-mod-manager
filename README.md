# 🎮 Genshin Impact Mod Manager

A feature-rich, GUI-based mod manager for Genshin Impact using 3DMigoto. Simplify your modding workflow with automated installation, profile management, and powerful utilities.

![Python Version](https://img.shields.io/badge/python-3.10-blue.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)
![Platform](https://img.shields.io/badge/platform-Windows-lightgrey.svg)

## ✨ Features

### 🖱️ Drag & Drop Installation
- Simply drag ZIP/RAR/7z files or folders into the GUI
- Automatic character detection using VB hash scanning
- Bulk mod installation support
- Smart INI merging with priority management

### 📁 Visual Folder Browser
- Grid-based card layout with character thumbnails
- Depth-based navigation (Parent → Character → Mod)
- Search functionality for quick filtering
- Real-time folder updates

### 🎨 Customizable Themes
- 9 built-in themes (Dark Elegance, Forest Night, Ocean Mist, etc.)
- Animated accent colors for supported themes
- Live theme switching without restart
- Synchronized across multiple instances

### 🔧 Integrated Script Tools
- **Enable/Disable All**: Bulk INI management
- **Change Priority**: Adjust mod loading order
- **Delete Mod**: Safe removal with confirmation
- **Find Priority**: Quick priority lookup
- **Leak Check**: Verify mod integrity
- **ORFIX**: Apply fixes for specific issues
- **Key Editor**: Launch KEY.PY for swapvar management

### 💾 Backup & Restore
- Create backups of character folders or individual mods
- Timestamped backup naming
- Metadata tracking for easy restoration
- Restore with automatic path resolution

### 👤 Profile Management
- Save and load mod configurations
- Quick profile switching
- Profile-specific mod lists

### 📊 Task Monitor
- Live script execution logs
- Expandable task cards
- Auto-cleanup of completed tasks
- Input support for interactive scripts

## 🖼️ Screenshots

*Add your screenshots here showing the main interface, theme options, and drag-drop functionality*

## 📋 Requirements

- **Python 3.10** (Required for script compatibility)
- **Windows OS** (Primary support)
- **3DMigoto** installed with Genshin Impact mods folder structure

### Python Dependencies
```
PyQt6>=6.4.0
opencv-python>=4.8.0
Pillow>=10.0.0
rarfile>=4.1
py7zr>=0.20.0
psutil>=5.9.0
```

## 🚀 Installation

### Method 1: Clone Repository
```bash
git clone https://github.com/CODER-T101/genshin-mod-manager.git
cd genshin-mod-manager
pip install -r requirements.txt
```

### Method 2: Download Release
1. Download the latest release from [Releases](https://github.com/CODER-T101/genshin-mod-manager/releases)
2. Extract to your desired location
3. Run `Manager.bat` or `python Manager_GUI.py`

## 📖 Usage

### First Time Setup
1. Launch `Manager_GUI.py` or use `Manager.bat`
2. Click **Settings** (⚙️) to set your game directory
   - Example: `D:\Games\3dmigoto - Genshin Impact\Mods\skin mods`
3. Run **Setup Folders** to create character folders if needed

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

### Execute Scripts

The mod manager provides scripts at different folder depths to manage mods efficiently. The folder structure is 3 levels deep:

1. **Depth 1** – All character folders.  
   - Scripts available at this level:
     - **Disable All INI**: Disables all mods except those specified in the input bar.  
       *Example:* To enable mods only for Chiori, Raiden, and Zhongli, type their names in the input bar and run this script. All other mods will be disabled.  
     - **Enable All**: Enables all mods for all characters.

2. **Depth 2** – Individual character folder (mods of the selected character).  
   - Scripts available at this level:
     - **Find Priority (`find_priority.py`)**: Search for a mod by priority number. Typing `0` lists all mods with their current priorities.  
     - **Delete Mod (`Delete_Mod.py`)**: Deletes a mod by entering its priority number in the input bar.  
     - **Leak Check (`Leak_Check.py`)**: Checks if the INI files of a mod have unbalanced `if-else` statements (more `if` than `else` or vice versa).  
     - **Apply ORFIX (`All_Orfix_nodress.py`)**: Fixes ORFIX issues for the selected mod.  
     - **Key Script (`KEY.PY`)**: Opens the key GUI for editing swapvar keys for the selected mod.

3. **Depth 3** – Specific mod selected within a character folder.  
   - The scripts available are the same as Depth 2 and apply directly to the selected mod.

**Usage Steps:**
1. Navigate to the desired depth in the folder browser.
2. Select the mod or character folder.
3. Choose the appropriate script from the right panel.
4. Enter any required input (e.g., character names, priority number) in the input bar.
5. Execute the script and monitor the **Task Monitor** panel for logs and errors.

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
├── Manager_GUI.py              # Main GUI application
├── Manager.bat                 # Windows launcher
├── setup_mod_folders.py        # Character folder setup utility
├── config.json                 # Game directory configuration
├── theme_config.json           # Theme settings
├── requirements.txt            # Python dependencies
│
├── scripts/                    # Utility scripts
│   ├── auto_mod_installer.py   # Automated installation engine
│   ├── Add_SkinV1.2.py         # INI merging utility
│   ├── Delete_Mod.py           # Mod removal tool
│   ├── change_priority_for_all_V2.py
│   ├── find_priority.py
│   ├── enable_all.py
│   ├── Disableini.py
│   ├── Leak_Check.py
│   ├── KEY.PY                  # Swapvar key editor
│   └── All_Orfix_nodress.py    # ORFIX application
│
├── themes/                     # Theme management
│   └── shared_theme_manager.py
│
├── Thumbnails/                 # Character images
│   ├── characters.py
│   ├── img.py
│   └── genshin_characters/     # Character PNG files
│
├── profiles/                   # User profiles
├── backups/                    # Mod backups
└── mods/                       # Temporary mod storage
```

## 🎨 Available Themes

1. 🪨 Graphite Gray
2. 🎩 Dark Elegance
3. 🦉 Forest Night
4. 🌙 Slate Blue
5. ☕ Warm Gray
6. 🌊 Ocean Mist (Animated)
7. 🌅 Sunset Soft (Animated)
8. 💜 Purple Haze (Animated)
9. 🌿 Sage Green (Animated)

## 🛠️ Troubleshooting

### Python 3.10 Not Found
- Install Python 3.10 from [python.org](https://www.python.org/downloads/)
- Ensure it's added to PATH during installation

### WinRAR Error
- Install WinRAR from [rarlab.com](https://www.rarlab.com/)
- Or modify `auto_mod_installer.py` to use alternative extraction tools

### Permission Denied
- Run as Administrator
- Check folder permissions for game directory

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

## 📝 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## ⚠️ Disclaimer

This tool is for educational purposes and personal use only. Modding games may violate Terms of Service. Use at your own risk.

## 🙏 Credits

- **3DMigoto**: The foundation for Genshin Impact modding
- **PyQt6**: GUI framework
- **Community**: Character hash mappings and mod structure standards

## 📧 Support

- **Issues**: [GitHub Issues](https://github.com/CODER-T101/genshin-mod-manager/issues)
- **Discussions**: [GitHub Discussions](https://github.com/CODER-T101/genshin-mod-manager/discussions)

---

