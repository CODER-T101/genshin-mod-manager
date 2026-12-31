import os
import sys
import json
import subprocess
from pathlib import Path
from PyQt6.QtWidgets import (QApplication, QFileDialog, QMessageBox, 
                             QDialog, QVBoxLayout, QLabel, QPushButton, 
                             QProgressBar, QTextEdit, QCheckBox)
from PyQt6.QtCore import Qt

# Dynamic paths
SCRIPT_DIR = Path(__file__).resolve().parent
THUMBNAILS_DIR = SCRIPT_DIR / "Thumbnails"
IMG_SCRIPT = THUMBNAILS_DIR / "img.py"
DOWNLOAD_SCRIPT = THUMBNAILS_DIR / "characters..py"
CONFIG_FILE = SCRIPT_DIR / "config.json"

# Character names
CHARACTER_NAMES = [
    'aino', 'dehya', 'dahlia', 'aloy', 'amber', 'arlecchino', 'ayaka', 'barbara', 
    'beidou', 'bennett', 'candace', 'charlotte', 'chevreuse', 'chiori', 'chongyun', 
    'citlali', 'collei', 'cyno', 'diluc', 'diona', 'dori', 'faruzan', 'fischl', 
    'lauma', 'freminet', 'furina', 'gaming', 'ganyu', 'gorou', 'heizou', 'hutao',
    'arataki itto', 'jean', 'kachina', 'kaeya', 'kaveh', 'kazuha', 'keqing', 
    'kirara', 'klee', 'kujosara', 'kuki shinobu', 'lanyan', 'layla', 'lisa',
    'lynette', 'mavuika', 'mika', 'mona', 'mualani', 'mizuki', 'nahida', 
    'ningguang', 'noelle', 'ororon', 'qiqi', 'raiden', 'razor', 'rosaria', 
    'sayu', 'sethos', 'sucrose', 'thoma', 'tighnari', 'xiangling', 'xianyun', 
    'xilonen', 'xingqiu', 'xinyan', 'yanfei', 'yaoyao', 'yelan', 'yunjin', 'zhongli'
]


def _installer_characters():
    """The installer's own folder list (scripts/auto_mod_installer.py, DEST_CHARACTER_FOLDERS), so every
    character the installer can route mods to gets a folder. Falls back to CHARACTER_NAMES above."""
    import ast, re
    try:
        src = (SCRIPT_DIR / "scripts" / "auto_mod_installer.py").read_text(encoding="utf-8")
        m = re.search(r"DEST_CHARACTER_FOLDERS = (\[.*?\])", src, re.DOTALL)
        names = ast.literal_eval(m.group(1)) if m else []
        names = [n for n in names if isinstance(n, str) and n.strip()]
        if names:
            return sorted(set(names) | set(CHARACTER_NAMES))
    except Exception:
        pass
    return CHARACTER_NAMES


class SetupDialog(QDialog):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Mod Folder Setup")
        self.setMinimumSize(600, 400)
        self.mods_path = None
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        # Info label
        info = QLabel("Select your 3dmigoto Mods folder\n"
                     "This will create character folders and set it as your skin mods folder")
        info.setWordWrap(True)
        info.setStyleSheet("font-size: 11pt; padding: 10px;")
        layout.addWidget(info)
        
        # Path label
        self.path_label = QLabel("No folder selected")
        self.path_label.setStyleSheet("padding: 10px; background-color: #2a2a2a; border-radius: 5px;")
        self.path_label.setWordWrap(True)
        layout.addWidget(self.path_label)
        
        # Browse button
        browse_btn = QPushButton("📁 Select 3dmigoto Mods Folder")
        browse_btn.clicked.connect(self.browse_mods_folder)
        browse_btn.setStyleSheet("font-size: 11pt; padding: 10px;")
        layout.addWidget(browse_btn)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        # Log text
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background-color: #1a1a1a; color: #00ff00; font-family: monospace;")
        layout.addWidget(self.log_text)
        
        self.download_box = QCheckBox("Download character portraits from the internet (optional)")
        self.download_box.setToolTip("The portraits are fan-shared game art from tiermaker.com. They are not included "
                                     "with the manager; this downloads them to your PC only.\n"
                                     "Without them, cards show the character's initial. You can set any card's "
                                     "picture later: right-click it and choose Change card image.")
        self.download_box.setVisible(DOWNLOAD_SCRIPT.exists())
        layout.addWidget(self.download_box)

        # Create button
        self.create_btn = QPushButton("✨ Create Folders & Set Skin Mods Folder")
        self.create_btn.clicked.connect(self.create_folders)
        self.create_btn.setEnabled(False)
        self.create_btn.setStyleSheet("font-size: 11pt; padding: 10px;")
        layout.addWidget(self.create_btn)
    
    def browse_mods_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select 3dmigoto - Genshin Impact\\Mods folder",
            ""
        )
        if folder:
            self.mods_path = Path(folder)
            self.path_label.setText(f"Selected: {self.mods_path}")
            self.create_btn.setEnabled(True)
            self.log(f"📁 Selected mods folder: {self.mods_path}")
    
    def log(self, message):
        self.log_text.append(message)
        QApplication.processEvents()
    
    def save_game_directory(self):
        """Save the selected folder as the skin mods folder in config"""
        try:
            config = {}
            try:                                   # keep other settings (e.g. show_tutorial)
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                if not isinstance(config, dict): config = {}
            except (OSError, ValueError):
                pass
            config["game_dir"] = str(self.mods_path)
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
            self.log(f"✅ Skin mods folder saved to config: {self.mods_path}")
            return True
        except Exception as e:
            self.log(f"❌ Failed to save config: {e}")
            return False
    
    def create_folders(self):
        if not self.mods_path:
            QMessageBox.warning(self, "Error", "Please select a folder first")
            return
        
        self.create_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        
        try:
            # Check if the selected folder itself is named "skin mods"
            if self.mods_path.name.lower() == "skin mods":
                # User already selected the "skin mods" folder
                target_folder = self.mods_path
                self.log(f"✅ Selected folder is 'skin mods': {target_folder}")
            else:
                # Check if "skin mods" subfolder exists
                skin_mods_subfolder = self.mods_path / "skin mods"
                if skin_mods_subfolder.exists():
                    # "skin mods" subfolder exists, use it
                    target_folder = skin_mods_subfolder
                    self.log(f"✅ Found 'skin mods' subfolder: {target_folder}")
                else:
                    # No "skin mods" folder, create character folders directly in selected folder
                    target_folder = self.mods_path / "skin mods"
                    self.log(f"📁 No 'skin mods' subfolder found")
                    target_folder.mkdir(exist_ok=True)
                    self.log(f"📁 Creating 'skin mods' folder in: {self.mods_path}")
            
            # Get existing folders (including disabled variants)
            existing_folders = set()
            for folder in target_folder.iterdir():
                if folder.is_dir():
                    folder_name = folder.name.lower()
                    existing_folders.add(folder_name)
                    
                    # Also check for "disabled" and "Disabled" prefixes
                    if folder_name.startswith('disabled'):
                        # Remove "disabled" prefix to get character name
                        char_name = folder_name[8:]  # len("disabled") = 8
                        existing_folders.add(char_name)
                    elif folder.name.startswith('Disabled'):
                        # Remove "Disabled" prefix (case-sensitive check)
                        char_name = folder.name[8:].lower()  # len("Disabled") = 8
                        existing_folders.add(char_name)
            
            # Filter out characters that already have folders (enabled or disabled)
            all_characters = _installer_characters()
            missing_characters = [char for char in all_characters if char.lower() not in existing_folders]
            
            if not missing_characters:
                self.log(f"✅ All {len(all_characters)} character folders already exist!")
                self.progress_bar.setMaximum(1)
                self.progress_bar.setValue(1)
            else:
                self.log(f"📁 Found {len(missing_characters)} missing character folders")
                self.progress_bar.setMaximum(len(missing_characters))
                
                # Create only missing character folders
                for i, char_name in enumerate(missing_characters, 1):
                    char_folder = target_folder / char_name
                    char_folder.mkdir(exist_ok=True)
                    self.log(f"  ✅ Created: {char_name}")
                    self.progress_bar.setValue(i)
                    QApplication.processEvents()
                
                self.log(f"✅ Created {len(missing_characters)} missing folders!")
            
            # Save target folder as the skin mods folder
            self.log(f"\n💾 Setting skin mods folder to: {target_folder}")
            # Temporarily change mods_path to target_folder for saving
            original_path = self.mods_path
            self.mods_path = target_folder
            if self.save_game_directory():
                self.log(f"✅ Skin mods folder set!")
            self.mods_path = original_path  # Restore original path
            
            if self.download_box.isChecked() and DOWNLOAD_SCRIPT.exists():
                self.log("\n⬇️ Downloading character portraits...")
                env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
                proc = subprocess.Popen([sys.executable, "-u", str(DOWNLOAD_SCRIPT)], cwd=str(THUMBNAILS_DIR),
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                        encoding="utf-8", errors="replace", env=env,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in proc.stdout:
                    self.log(f"  {line.rstrip()}")
                if proc.wait() != 0:
                    self.log("⚠️ Some portraits could not be downloaded. Those cards show the initial instead.")

            # Run img.py if it exists
            if IMG_SCRIPT.exists():
                self.log(f"\n🖼️ Running image copy script...")
                self.progress_bar.setValue(self.progress_bar.maximum())
                
                result = subprocess.run(
                    [sys.executable, str(IMG_SCRIPT), str(target_folder)],
                    capture_output=True,
                    text=True,
                    cwd=str(THUMBNAILS_DIR)
                )
                
                if result.returncode == 0:
                    self.log("✅ Images copied successfully!")
                    if result.stdout:
                        for line in result.stdout.splitlines():
                            self.log(f"  {line}")
                else:
                    self.log(f"⚠️ Image script failed: {result.stderr}")
            else:
                self.log(f"⚠️ Image script not found at: {IMG_SCRIPT}")
            
            self.log("\n" + "="*50)
            self.log("🎉 SETUP COMPLETE!")
            self.log("="*50)
            self.log(f"📁 Character folders ready in: {target_folder}")
            self.log(f"🎮 Skin mods folder set to: {target_folder}")
            self.log("\nTo change a card's picture: right-click the card in the Mod Manager and choose "
                     "Change card image, or put a preview.png in that folder.")
            self.log("\nYou can now close this window and use the Mod Manager!")
            
            QMessageBox.information(self, "Setup Complete!", 
                f"✅ Character folders created\n"
                f"✅ Skin mods folder set\n\n"
                f"Skin mods folder: {target_folder}\n\n"
                f"Restart the Mod Manager to see the changes!")
            
        except Exception as e:
            self.log(f"\n❌ ERROR: {e}")
            QMessageBox.critical(self, "Error", f"Failed to complete setup:\n{e}")
        finally:
            self.create_btn.setEnabled(True)
            self.progress_bar.setVisible(False)


if __name__ == "__main__":
    app = QApplication(sys.argv)
    dialog = SetupDialog()
    dialog.show()
    sys.exit(app.exec())