import os
import sys
import json
import glob
import shutil
import zipfile
import rarfile
import subprocess
import importlib
import time
from pathlib import Path

try:
    import cv2
    import py7zr
except ImportError:
    pass

REQUIRED_PACKAGES = [
    "rarfile",
    "py7zr",
    "opencv-python",
]

def ensure_dependencies():
    """Install required packages if missing - with better feedback"""
    missing_packages = []
    
    try:
        import tkinterdnd2
    except ImportError:
        missing_packages.append("tkinterdnd2")

    # Check which packages are missing
    for package in REQUIRED_PACKAGES:
        try:
            pkg_name = package.split("-")[0] if "-" in package else package
            if pkg_name == "opencv":
                pkg_name = "cv2"
            importlib.import_module(pkg_name)
        except ImportError:
            missing_packages.append(package)
    
    
    if not missing_packages:
        return  # All packages already installed
    
    print("\n" + "="*60)
    print("📦 INSTALLING MISSING DEPENDENCIES")
    print("="*60)
    
    for package in missing_packages:
        try:
            print(f"\n⏳ Installing {package}...")
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", package],
                stdout=subprocess.DEVNULL,  # Hide pip output for cleaner display
                stderr=subprocess.PIPE
            )
            print(f"✓ {package} installed successfully!")
        except subprocess.CalledProcessError as e:
            print(f"✗ Failed to install {package}")
            print(f"Error: {e.stderr.decode() if e.stderr else 'Unknown error'}")
            print(f"\nPlease install manually: pip install {package}")
        except Exception as e:
            print(f"✗ Unexpected error installing {package}: {e}")
    
    print("\n" + "="*60)
    print("✓ Dependency check complete!")
    print("="*60 + "\n")

def show_styled_popup(title, message, icon_type="warning", buttons="ok", theme=None):
    """
    Show a styled popup message box
    
    Args:
        title: Window title
        message: Message content
        icon_type: "info", "warning", "error", or "success"
        buttons: "ok" or "yes_no"
        theme: Optional theme dict
    
    Returns:
        bool: True if Yes/OK clicked, False if No/Cancel
    """
    try:
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QApplication
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont
        
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        if theme is None:
            theme = {
                'bg': '#1a1a2e', 'fg': '#eee', 'entry_bg': '#16213e',
                'border': '#0f3460', 'button_bg': '#16213e', 'button_fg': '#eee',
                'button_hover': '#0f3460', 'button_active': '#e94560',
            }
        
        icons = {
            "info": ("ℹ️", "#00bcd4"), "warning": ("⚠️", "#ff9800"),
            "error": ("❌", "#f44336"), "success": ("✅", "#4caf50")
        }
        icon_emoji, icon_color = icons.get(icon_type, icons["warning"])
        
        dialog = QDialog()
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumWidth(500)
        dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {theme['bg']};
                border: 3px solid {icon_color};
                border-radius: 12px;
            }}
            QLabel {{ color: {theme['fg']}; background-color: transparent; }}
            QPushButton {{
                background-color: {theme['button_bg']};
                color: {theme['button_fg']};
                border: 2px solid {theme['border']};
                border-radius: 6px;
                padding: 10px 25px;
                font-weight: bold;
                font-size: 11pt;
            }}
            QPushButton:hover {{
                background-color: {theme['button_hover']};
                border-color: {icon_color};
            }}
            QPushButton:pressed {{ background-color: {theme['button_active']}; }}
        """)
        
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)
        
        # Header
        header_layout = QHBoxLayout()
        header_layout.setSpacing(15)
        
        icon_label = QLabel(icon_emoji)
        icon_label.setStyleSheet(f"font-size: 48pt; color: {icon_color}; background: transparent;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header_layout.addWidget(icon_label)
        
        title_label = QLabel(title)
        title_font = QFont("Segoe UI", 16, QFont.Weight.Bold)
        title_label.setFont(title_font)
        title_label.setStyleSheet(f"color: {icon_color}; background: transparent;")
        title_label.setWordWrap(True)
        header_layout.addWidget(title_label, 1)
        
        layout.addLayout(header_layout)
        
        # Separator
        separator = QLabel()
        separator.setFixedHeight(2)
        separator.setStyleSheet(f"background-color: {icon_color}; border-radius: 1px;")
        layout.addWidget(separator)
        
        # Message
        message_label = QLabel(message)
        message_label.setWordWrap(True)
        message_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        message_font = QFont("Segoe UI", 10)
        message_label.setFont(message_font)
        message_label.setStyleSheet(f"""
            padding: 15px;
            background-color: {theme['entry_bg']};
            border-radius: 8px;
            border: 1px solid {theme['border']};
        """)
        layout.addWidget(message_label)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        user_choice = {'value': False}
        
        if buttons == "yes_no":
            yes_button = QPushButton("✓ YES - Update")
            yes_button.setFixedWidth(150)
            yes_button.setStyleSheet("""
                QPushButton {
                    background-color: #4caf50;
                    color: white;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #45a049; }
            """)
            yes_button.clicked.connect(lambda: [user_choice.update({'value': True}), dialog.accept()])
            yes_button.setDefault(True)
            button_layout.addWidget(yes_button)
            
            no_button = QPushButton("✗ NO - Skip")
            no_button.setFixedWidth(150)
            no_button.setStyleSheet("""
                QPushButton {
                    background-color: #f44336;
                    color: white;
                    font-weight: bold;
                }
                QPushButton:hover { background-color: #da190b; }
            """)
            no_button.clicked.connect(lambda: [user_choice.update({'value': False}), dialog.reject()])
            button_layout.addWidget(no_button)
        else:
            ok_button = QPushButton("OK")
            ok_button.setFixedWidth(120)
            ok_button.clicked.connect(lambda: [user_choice.update({'value': True}), dialog.accept()])
            ok_button.setDefault(True)
            ok_button.setFocus()
            button_layout.addWidget(ok_button)
        
        layout.addLayout(button_layout)
        
        dialog.exec()
        return user_choice['value']
        
    except Exception as e:
        print(f"Could not show styled popup: {e}")
        try:
            if sys.platform == 'win32':
                import ctypes
                if buttons == "yes_no":
                    result = ctypes.windll.user32.MessageBoxW(0, message, title, 0x4 | 0x20 | 0x40000)
                    return result == 6
                else:
                    ctypes.windll.user32.MessageBoxW(0, message, title, 0x0 | 0x30 | 0x40000)
                    return True
            else:
                print(f"\n{'='*60}\n  {title.upper()}\n{'='*60}")
                for line in message.split('\n'):
                    print(f"  {line}")
                print(f"{'='*60}")
                if buttons == "yes_no":
                    response = input("Update mod? (y/n): ").strip().lower()
                    return response in ['y', 'yes']
                return True
        except:
            return False if buttons == "yes_no" else True
        
# Configure WinRAR tool
rarfile.UNRAR_TOOL = r"C:\Program Files\WinRAR\UnRAR.exe"

failed_items = []

# Configuration file path
CONFIG_FILE = Path(__file__).parent / "auto_installer_config.json"

def load_config():
    """Load configuration from file"""
    if CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, 'r') as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_config(config):
    """Save configuration to file"""
    try:
        with open(CONFIG_FILE, 'w') as f:
            json.dump(config, f, indent=4)
        return True
    except Exception as e:
        print(f"Warning: Could not save config: {e}")
        return False

def get_destination_folder():
    """Get or ask for destination folder (saves for future use)"""
    config = load_config()
    
    # Check if we have a saved destination
    if 'destination_folder' in config and os.path.exists(config['destination_folder']):
        print(f"\n✓ Using saved destination: {config['destination_folder']}")
        
        # Ask if user wants to change it
        try:
            change = input("\nChange destination folder? (y/n, default=n): ").strip().lower()
            if change != 'y':
                return config['destination_folder']
        except:
            return config['destination_folder']
    
    # Ask for destination folder
    print("\n" + "="*60)
    print("  FIRST TIME SETUP")
    print("="*60)
    print("\nPlease select your 'Mods' destination folder.")
    print("(Usually: ...\\3dmigoto - Genshin Impact\\Mods\\skin mods)")
    print("\nThis will be saved for future use.")
    
    input("\nPress Enter to browse for folder...")
    
    # Browse for folder
    try:
        import tkinter as tk
        from tkinter import filedialog
        
        root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        dest_folder = filedialog.askdirectory(
            title="Select 'skin mods' Destination Folder"
        )
        root.destroy()
        
        if not dest_folder:
            print("\n❌ No folder selected!")
            return None
            
    except Exception as e:
        print(f"\n⚠️ Browser failed: {e}")
        dest_folder = input("\nEnter path to 'skin mods' folder: ").strip().strip('"')
    
    if not dest_folder or not os.path.exists(dest_folder):
        print("\n❌ Invalid folder!")
        return None
    
    # Save to config
    config['destination_folder'] = dest_folder
    if save_config(config):
        print(f"\n✓ Saved destination: {dest_folder}")
    
    return dest_folder


# Character folder destinations
DEST_CHARACTER_FOLDERS = [
    'aino', 'aloy', 'amber', 'arataki itto',
    'arlecchino', 'ayaka', 'barbara', 'beidou',
    'bennett', 'candace', 'charlotte', 'chevreuse',
    'chiori', 'chongyun', 'citlali', 'columbina', 'collei',
    'cyno', 'dahlia', 'dehya', 'diluc',
    'diona', 'dori', 'faruzan', 'fischl',
    'freminet', 'furina', 'gaming', 'ganyu',
    'gorou', 'heizou', 'hutao', 'jean',
    'kachina', 'kaeya', 'kaveh', 'kazuha',
    'keqing', 'kirara', 'klee', 'kujosara',
    'kuki shinobu', 'lanyan', 'lauma', 'layla',
    'lisa', 'lynette', 'mavuika', 'mika',
    'mizuki', 'mona', 'mualani', 'nahida',
    'nefer', 'neuvillette', 'ningguang', 'noelle',
    'ororon', 'qiqi', 'raiden', 'razor',
    'rosaria', 'sayu', 'sethos', 'sucrose',
    'thoma', 'tighnari', 'xiangling', 'xianyun',
    'xilonen', 'xingqiu', 'xinyan', 'yanfei',
    'yaoyao', 'yelan', 'yunjin', 'zhongli'
]

ALIASES = {

    "Albedo": "???", "Alhaitham": "???", "Aloy": "aloy", 'Aino': "aino", 'Dehya': "dehya",
    "Amber": "amber", "AmberCN": "amber", "AratakiItto": "arataki itto",
    "Arlecchino": "arlecchino", "AyakaSpringbloom": "ayaka", "Columbina:": "columbina",
    "Baizhu": "???", "Barbara": "barbara", "BarbaraSummertime": "???", "Beidou": "beidou",
    "Bennett": "bennett", "Candace": "candace", "Charlotte": "charlotte",
    "Chasca": "???", "Chevreuse": "chevreuse", "Chiori": "chiori",
    "Chongyun": "chongyun", "Citlali": "Citlali", "Clorinde": "???",
    "Collei": "collei", "Columbina": "columbina", "Cyno": "cyno", "Dahlia": "dahlia", "Diluc": "diluc",
    "DilucFlamme": "diluc", "Diona": "diona", "Dori": "dori", "Emilie": "???",
    "Eula": "???", "Faruzan": "faruzan", "Fischl": "fischl",
    "FischlHighness": "fischl", "Freminet": "Freminet", "Furina": "furina",
    "GaMing": "Gaming", "Gaming": "Gaming", "Ganyu": "ganyu",
    "GanyuTwilight": "ganyu", "Gorou": "gorou", "Heizou": "heizou",
    "HuTao": "hutao", "Iansan": "???", "Jean": "jean", "JeanCN": "jean",
    "Kachina": "kachina", "KaedeharaKazuha": "kazuha", "Kaeya": "kaeya",
    "KaeyaSailwind": "kaeya", "KamisatoAyaka": "ayaka", "KamisatoAyato": "???",
    "Kaveh": "kaveh", "Keqing": "keqing", "KeqingOpulent": "keqing",
    "Kirara": "kirara", "Klee": "klee", "KleeBlossomingStarlight": "klee",
    "KujouSara": "kujosara", "KukiShinobu": "kuki shinobu", "Lanyan": "Lanyan",
    "Layla": "layla", "Lisa": "lisa", "LisaStudent": "lisa", "Lynette": "lynette",
    "Lyney": "???", "Mavuika": "mavuika", "Mika": "mika", "Mizuki": "mizuki",
    "Mona": "mona", "MonaCN": "mona", "Mualani": "mualani", "Nahida": "Nahida",
    "Navia": "???", "Nilou": "???", "Ningguang": "ningguang",
    "NingguangOrchid": "ningguang", "Noelle": "noelle", "Ororon": "ororon",
    "Qiqi": "qiqi", "RaidenShogun": "raiden", "Razor": "razor", "Rosaria": "rosaria",
    "RosariaCN": "rosaria", "SangonomiyaKokomi": "???", "Sayu": "sayu",
    "Sethos": "sethos", "Shenhe": "???", "ShenheFrostFlower": "???",
    "Sigewinne": "???", "Sucrose": "sucrose", "Tartaglia": "???", "Thoma": "thoma",
    "Tighnari": "tighnari", "TravelerBoy": "???", "TravelerGirl": "???",
    "Varesa": "???", "Venti": "???", "Wanderer": "???", "Wriothesley": "???",
    "Xiangling": "xiangling", "Xianyun": "xianyun", "Xiao": "???", "Nefer": "nefer",
    "Xilonen": "xilonen", "Xingqiu": "xingqiu", "XingqiuBamboo": "xingqiu",
    "Xinyan": "xinyan", "YaeMiko": "???", "Yanfei": "yanfei", "YaoYao": "yaoyao", "lauma": "Lauma",
    "Yelan": "yelan", "TranquilBanquet": "yelan", "Yoimiya": "???", "YunJin": "yunjin", "Zhongli": "zhongli",
    "neuvillett": "Neuvillette",
    "aino": "Aino"
}

def normalize(name: str):
    """Normalize character names for comparison"""
    return name.replace(" ", "").replace("_", "").lower()

ALIASES = {normalize(k): normalize(v) for k, v in ALIASES.items()}
NORMALIZED_MAP = {normalize(name): name for name in DEST_CHARACTER_FOLDERS}

def fetch_character_vb_hashes():
    """Fetch character VB hash mappings"""
    vbpos_hashes = {

        "d94c8962": "Aino", "df65bb00": "Albedo", "3ef08385": "Alhaitham", "46de82f3": "Aloy",
        "346c7248": "Nefer", "be085382": "Nefer", "1bf11413": "Nefer",
        "a2ea4b2d": "Amber", "557b2eff": "AmberCN", "3e61a41f": "AratakiItto",
        "6895f405": "Arlecchino", "cf78a1d0": "AyakaSpringbloom", "17baa562": "Baizhu",
        "85282151": "Barbara", "8b9e7c22": "BarbaraSummertime", "51197c51": "Beidou",
        "6cff51b4": "Bennett", "9cee8711": "Candace", "c5a6d98e": "Charlotte",
        "b5a29a7d": "Chasca", "4d8d965a": "Chevreuse", "c8e25747": "Chiori",
        "489e3621": "Chongyun", "362dc30c": "Citlali", "07f8ad68": "Clorinde",
        "348e58c4": "Collei", "641ebf44": "Columbina", "5fdbf01d": "Columbina", "226f076e": "Cyno", "9aeecbcb": "Dehya",
        "71625c4d": "Diluc", "a2d909c8": "DilucFlamme", "e8083f19": "Diona",
        "2a2a63ab": "Dori", "62679081": "Emilie", "107ba6e7": "Eula",
        "6162188c": "Faruzan", "bf6aef4d": "Fischl", "8f473224": "FischlHighness",
        "86559a85": "Freminet", "8294fe98": "Furina", "b94ef036": "GaMing",
        "a5169f1d": "Ganyu", "9b3f356e": "GanyuTwilight", "3ce94cac": "Gorou",
        "51a75ba6": "Heizou", "dd16576c": "HuTao", "6891e2e2": "Iansan",
        "191af650": "JeanCN", "888c4b7c": "Kachina", "7c0c47b3": "KaedeharaKazuha",
        "8a081f34": "Kaeya", "b9b77eff": "KaeyaSailwind", "0107925f": "KamisatoAyaka",
        "b473c856": "KamisatoAyato", "b56fd424": "Kaveh", "3aaf3e94": "Keqing",
        "0d7e3cc5": "KeqingOpulent", "b57d7fe2": "Kirara", "f8013ba9" : "Kirara", "dcd74904": "Klee",
        "0f5fedb4": "KleeBlossomingStarlight", "b82eaa26": "KujouSara",
        "7cfb62ea": "KukiShinobu", "2656ccca": "Layla", "2a557add": "Lisa",
        "37c70461": "LisaStudent", "98eb2db4": "Lynette", "6f7b7740": "Lyney",
        "80b13a2f": "Mavuika", "1876e82e": "Mika", "bbdaf598": "Mizuki",
        "7a1dc890": "Mona", "515f3ce6": "MonaCN", "03872d46": "Mualani",
        "7106f05d": "Nahida", "f4e09bd7": "Navia",
        "b2acc1df": "Nilou", "f9e1b52b": "Ningguang", "db37b198": "NingguangOrchid",
        "d1384d15": "Noelle", "e48c61f3": "RaidenShogun", "4662c505": "Razor",
        "748f40a5": "Rosaria", "59a1f8b1": "RosariaCN", "dde4750a": "SangonomiyaKokomi",
        "c70b7fce": "Sayu", "60d33d25": "Sethos", "e44b58b5": "Shenhe",
        "ee0980eb": "ShenheFrostFlower", "c883a144": "Sigewinne", "b655c335": "Sucrose",
        "186eac84": "Tartaglia", "24ecd71a": "Thoma", "ed2e7d59": "Tighnari",
        "c77e380b": "TravelerBoy", "8239be13": "TravelerGirl", "9784dbe3": "Varesa",
        "09a91a5c": "Venti", "0110e1c7": "Wanderer", "aa6f1268": "Wriothesley",
        "9427917d": "Xiangling", "39838e8f": "Xianyun", "9464bf2d": "Xiao",
        "a4571ede": "Xilonen", "cc158a1e": "XingqiuBamboo", "76ed85f0": "Xinyan",
        "3a7f71f5": "YaeMiko", "eb8b62d3": "Yanfei", "293449d6": "YaoYao",
        "c58c76f9": "Yelan", "02c325ef": "TranquilBanquet", "65618289": "Yoimiya", "221f052e": "YunJin",
        "a75ba32e": "Zhongli", "cad5bebb": "Qiqi", "89e96109": "Lauma", "e9049ebd": "Lanyan",
        "cad3a022": "Neuvillett",
        "e1ae6ddb": "Aino"
    }
    return vbpos_hashes

# [Rest of the functions remain the same - I'll include the key ones below]

def create_backup(file_path):
    try:
        base_name = os.path.basename(file_path)
        dir_name = os.path.dirname(file_path)
        backup_file_name = f"DISABLED_{base_name}"
        backup_file_path = os.path.join(dir_name, backup_file_name)

        if os.path.exists(backup_file_path):
            return backup_file_path
        
        shutil.copy(file_path, backup_file_path)
        return backup_file_path
    except Exception as e:
        print(f"Error in create_backup: {e}")
        raise

def get_swapvar_and_namespace(file_name , log_func = None):
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)
    try:
        log(file_name)
        with open(file_name, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                stripped = line.strip()
                # Check if line contains swapvar pattern
                if "if $\\" in stripped and "\\swapvar" in stripped and "=" in stripped:
                    try:
                        namespace = stripped.split("$\\",1)[1]
                        namespace = namespace.split("\\swapvar",1)[0]
                        swapvar = stripped.split("==", 1)[1].strip()
                        log(f'{swapvar}, {namespace}')
                        return int(swapvar),namespace
                    except ValueError:
                        continue
    except FileNotFoundError:
        return None

    return None

            
def get_master_ini_file(dest_folder):
    try:
        script_dir = os.path.abspath(dest_folder)
        ini_files = glob.glob(os.path.join(script_dir, "*.ini"))
        
        ini_files = [file for file in ini_files if os.path.basename(file).lower() != "desktop.ini" and ('disabled' not in os.path.basename(file).lower())]

        if not ini_files:
            raise FileNotFoundError("No .ini file found in the script's folder.")
            
        for i,file in enumerate(ini_files):
            with open(file, encoding='utf-8') as f:
                merge_content = f.readlines()
            
            for line in merge_content:
                if line.strip().lower().startswith('; merged mod'):
                    print(f"Master .ini file found: {ini_files[i]}\n")
                    return ini_files[i]

    except Exception as e:
        print(f"Error in get_master_ini_file: {e}")
        raise

def get_swapvar_and_namespace_from_master_ini(master_ini_path,n):
    try:
        swapvar_value = 0
        namespace = ""       
        with open(master_ini_path, 'r', encoding='utf-8') as f:
            in_keyswap_section = False
            for line in f:
                line = line.strip()
                
                if line.lower().startswith('[keyswap]'):
                    in_keyswap_section = True
                    continue

                if in_keyswap_section:
                    if "$swapvar" in line:
                        try:
                            # Get the existing swapvar values and determine the next available value
                            existing_values = line.split('=')[1].strip().split(',')
                            swapvar_value = max(map(int, existing_values)) + 1  # Find the max value and increment
                            if n == 1:
                                print(f"Found existing swapvar values: {existing_values}. Next swapvar will be: {swapvar_value}\n\n")
                            break
                        except ValueError:
                            print("Error in updating swapvar values")
                            pass
                    
                if "namespace" in line.lower():
                    parts = line.split('=')  # Corrected to split by '='
                    if len(parts) == 2:
                        namespace = parts[1].strip()
        
        return swapvar_value, namespace
    except Exception as e:
        print(f"Error in get_swapvar_and_namespace_from_master_ini: {e}")
        raise

def get_relative_path(file_path, base_dir):
    try:
        relative_path = os.path.relpath(file_path, base_dir).replace(os.sep, '\\')
        return relative_path
    except Exception as e:
        print(f"Error in get_relative_path: {e}")
        raise

def is_merged_mod_ini(ini_file_path):
    # Check if the .ini file is a merged mod or a master ini.
    try:
        with open(ini_file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read().lower()
        has_merged = ";mergedmod" in content.strip().replace(" ","")
        has_namespace = "namespace" in content
        return (bool(has_merged), bool(has_namespace))
    except Exception as e:
        print(f"Error in is_merged_mod_ini: {e}")
        raise

def merge_ini(master_ini_path, new_ini_path, all_things,namespace,namespace2):
    # Read the content of the master INI file
    with open(master_ini_path, 'r', encoding='utf-8') as f:
        master_ini_content = f.readlines()  # Read lines as a list

    # Unpack the all_things list into mod_paths, existing_values_in_swapvar, and textures
    mod_paths, existing_values_in_swapvar, textures = all_things

    mod_paths_set = {os.path.normpath(path.strip()) for path in mod_paths}  # Normalize paths
    swapvar, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
    base_dir = os.path.dirname(master_ini_path)
    # Prepare to update content
    process_ini_file(new_ini_path, swapvar, master_ini_path , base_dir , namespace)
    for  paths in mod_paths_set:
        process_ini_file(paths, swapvar, master_ini_path , base_dir , namespace, 1 )
    
    return swapvar

def rename_file_with_disable(new_ini_path):
    directory, filename = os.path.split(new_ini_path)
    new_filename = f"DISABLED{filename}"
    new_file_path = os.path.join(directory, new_filename)
    os.rename(new_ini_path, new_file_path)
    return new_file_path

def merge_master_inis(master_ini_path, new_ini_path):
    # Backup both files before merging
    backup_master_ini = create_backup(master_ini_path)
    to_add_path = new_ini_path.replace(os.path.dirname(master_ini_path), "").lstrip("\\")
    to_add_path = os.path.normpath(os.path.dirname(to_add_path))


    with open(new_ini_path, 'r', encoding='utf-8') as f:
        new_ini_content = f.readlines()

    in_keyswap = False
    in_mergedmod_section = False
    textures = []
    in_textures= False
    existing_values_in_swavpar = []
    max_value = 0
    swapvar_value, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
    _, namespace2 = get_swapvar_and_namespace_from_master_ini(new_ini_path,0)

    for i,line in enumerate(new_ini_content):
        if line.strip().startswith('; Merged Mod'):
            paths = line[len("; Merged Mod:"):].strip()  # Remove the prefix
            mod_paths = [path.strip() for path in paths.split(",") if path.strip()]
            mod_paths = [os.path.join(".", to_add_path, path.lstrip(".\\")) for path in mod_paths]
        
        if line.lower().startswith("[key"):
            in_keyswap =True
        
        if line.startswith('$swapvar') and in_keyswap:
            _, value = line.split("=", 1)
            existing_values_in_swavpar = [int(v.strip()) + (swapvar_value-1) for v in value.split(",") if v.strip().isdigit() and v.strip() != '0']

        if line.lower().startswith('[textureoverride') or line.lower().startswith('[shaderoverride'):
            in_textures = True
        elif not line.strip():
            in_textures = False

        if in_textures:
            textures.append(line) 
    
    all_things = [mod_paths,existing_values_in_swavpar,textures]
    swapvar_value = merge_ini(master_ini_path,new_ini_path, all_things,namespace,namespace2)
    # new_file_path = rename_file_with_disable(new_ini_path)
    return mod_paths, swapvar_value

def process_ini_file(new_ini_path, swapvar_value, master_ini_path, base_dir, namespace, merged = 0, mod_root = ""):
    try:

        if not mod_root:
            backup_master_ini = create_backup(master_ini_path)
        backup_new_ini = create_backup(new_ini_path)

        if not mod_root and os.path.abspath(new_ini_path) == os.path.abspath(master_ini_path):
            return

        with open(new_ini_path, 'r', encoding='utf-8') as f:
            new_ini_content = f.readlines()

        updated_content = []
        Check_Empty_Lines = 0
        in_texture_override = False
        in_if_block = False
        match_priority_found = False
        if_block_found = False
        in_hash = False
        endif_found = False

        for i, line in enumerate(new_ini_content):
            stripped_line = line.strip()

            if in_texture_override and in_hash:
                if 'match_priority' in stripped_line:
                    match_priority_found = True
                    updated_content.append(f'match_priority = {swapvar_value}\n')
                    continue
                elif not match_priority_found:
                    updated_content.append(f'match_priority = {swapvar_value}\n')
                if f'if $\\{namespace}\\swapvar' in stripped_line or (f'if $\\' in stripped_line and '\\swapvar' in stripped_line):
                    if_block_found = True
                    if merged == 1:
                        updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                        updated_content.append(f'   {line}')
                    else:
                        updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                    in_hash = False
                    continue
                elif not if_block_found:
                    updated_content.append(f'if $\\{namespace}\\swapvar == {swapvar_value}\n')
                    in_if_block = True
                    in_hash = False

            if merged == 1:
                if stripped_line.strip() == "" and in_texture_override:
                    continue
                elif stripped_line.startswith('[') and in_texture_override:
                    in_texture_override = False
                    updated_content.append('endif\n\n')

            if stripped_line.lower().startswith('[textureoverride') or stripped_line.lower().startswith('[shaderoverride'):
                match_priority_found = False
                if_block_found = False
                endif_found = False
                if in_if_block:
                    if merged == 1:
                        updated_content.append('endif\nendif\n\n')
                    else:
                        updated_content.append('endif\n\n')
                    in_if_block = False
                in_texture_override = True
                updated_content.append(line)
                continue

            if in_texture_override and stripped_line.startswith('hash ='):
                in_hash = True
                updated_content.append(line)
                continue

            if in_if_block:
                next_line = new_ini_content[i + 1].strip() if i + 1 < len(new_ini_content) else ''
                updated_content.append(f'    {line}')


                if not next_line and Check_Empty_Lines == 0:
                    next_lines = new_ini_content[i+1:i+6]  # Look ahead at the next 5 lines
                    for next_line in next_lines:
                        next_line = next_line.strip()
                        if next_line.startswith("["):  # New section begins, don't close block
                            break
                        elif next_line:  # Content exists after the empty line
                            Check_Empty_Lines = 1  # Indicate there is content
                            break

                if next_line.startswith('['):
                    if merged == 1:
                        updated_content.append('endif\nendif\n\n')
                    else:
                        updated_content.append('endif\n\n')
                    in_if_block = False
                    in_hash = False
                    in_texture_override = False
           
                continue

            updated_content.append(line)

        if in_if_block:
            if merged == 1:
                updated_content.append('endif\nendif\n\n')
            else:
                updated_content.append('endif\n\n')

        with open(new_ini_path, 'w', encoding='utf-8') as f:
            f.writelines(updated_content)

        if mod_root:
            return

        with open(master_ini_path, 'r', encoding='utf-8') as f:
            master_ini_content = f.readlines()

        in_keyswap_section = False
        in_merged_mod_section = False
        new_relative_path = get_relative_path(new_ini_path, base_dir)

        new_relative_path = ".\\" + new_relative_path  # Correct this line

        for i, line in enumerate(master_ini_content):
            stripped_line = line.strip()

            if stripped_line.lower().startswith('[keyswap]'):
                in_keyswap_section = True
                continue

            if in_keyswap_section and '$swapvar' in stripped_line:
                existing_values = stripped_line.split('=')[1].strip().split(',')
                existing_values = list(map(str.strip, existing_values))
                if str(swapvar_value) not in existing_values:
                    existing_values.append(str(swapvar_value))
                master_ini_content[i] = f"$swapvar = {','.join(existing_values)}\n"
    
            if stripped_line.strip().lower().startswith('; merged mod:'):
                in_merged_mod_section = True
                parts = line.split(':')[1].strip().split(',')
                if new_relative_path not in parts:
                    parts.append(new_relative_path)
                    parts = [part.strip().lstrip('.\\') for part in parts]
                    master_ini_content[i] = "; Merged Mod: " + ', '.join([part.strip() if part.startswith(".\\") else (".\\" + part).strip() for part in parts]) + "\n"

        if not in_merged_mod_section:
            master_ini_content.append(f"; Merged Mod: {new_relative_path}\n")

        with open(master_ini_path, 'w', encoding='utf-8') as f:
            f.writelines(master_ini_content)
    
    except Exception as e:
        print(f"Error in process_ini_file: {e}")
        failed_items.append(os.path.dirname(new_ini_path))
        raise

def process_folder(folder_path, dest_folder):
    try:
        master_ini_path = get_master_ini_file(dest_folder)
        base_dir = os.path.dirname(master_ini_path)
        
        swapvar_value, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
        
        with open(master_ini_path, 'r', encoding='utf-8') as f:
            master_ini_content = f.readlines()

        # Extract all already added relative paths from the "Merged Mod" section
        added_files = []
        x = 0
        for line in master_ini_content:
            if 'Merged Mod:' in line:
                parts = line.split(':')[1].strip().split(',')
                added_files.extend([part.strip() for part in parts])
        
        # Normalize paths for comparison
        added_files = [os.path.relpath(os.path.join(base_dir, f.strip('.\\')), start=base_dir) for f in added_files if f.strip()]
        mod_folder_swapvar_map = {}  # Keeps track of mod folder to swapvar mapping
        EXCLUDED_FOLDERS = {"exception"}
        merged_mods = []

        for root, dirs, files in os.walk(folder_path):
            dirs[:] = [d for d in dirs if d.lower() not in EXCLUDED_FOLDERS and not d.lower().startswith('disabled')]
            files[:] = [f for f in files if not f.strip().lower().startswith('disabled')]

            for file in files:
                if file.lower().endswith('.ini') and file.lower() != 'desktop.ini':
                    new_ini_path = os.path.normpath(os.path.join(root, file))

                    relative_path = os.path.relpath(new_ini_path, base_dir).replace("\\", "/")
                    relative_path_alt = os.path.relpath(new_ini_path, base_dir).replace("/", "\\")

                    if any(relative_path == added_file or relative_path_alt == added_file for added_file in added_files):
                        continue  # Skip files already handled by merged mods

                    if new_ini_path == master_ini_path:
                        continue

                    check_merge, merge_type = is_merged_mod_ini(new_ini_path)
                    if check_merge and merge_type:
                        merged_mods.append(new_ini_path)

        # Process merged mods first
        for merged_ini in merged_mods:
            print(f"Found merged mod INI: {merged_ini}")
            # a = input(f"Do you want to merge this merged mod into {master_ini_path} (y/n)? ")
            a = "y"
            x = 1

            if a.lower() in ('y', 'yes'):
                added_files.append(os.path.relpath(merged_ini, start=base_dir))
                merged_added, swapvar_new_value = merge_master_inis(master_ini_path, merged_ini)
                swapvar_value = swapvar_value + 1
                for i in merged_added:
                    i = i.strip('.\\')
                    added_files.append(i)
                print("\n")
            elif a.lower() == 'n':
                continue
            else:
                print("Invalid Input!")

        # Second pass: process remaining individual INIs
        for root, dirs, files in os.walk(folder_path):
            dirs[:] = [d for d in dirs if d.lower() not in EXCLUDED_FOLDERS and not d.lower().startswith('disabled')]
            files[:] = [f for f in files if not f.strip().lower().startswith('disabled')]

            for file in files:
                if file.lower().endswith('.ini') and file.lower() != 'desktop.ini':
                    new_ini_path = os.path.normpath(os.path.join(root, file))
                    if new_ini_path == master_ini_path:
                        continue

                    relative_path = os.path.relpath(new_ini_path, base_dir).replace("\\", "/")
                    relative_path_alt = os.path.relpath(new_ini_path, base_dir).replace("/", "\\")

                    if any(relative_path == added_file or relative_path_alt == added_file for added_file in added_files):
                        continue  # Skip files already handled by merged mods

                    print(f"Found new .ini file: {os.path.relpath(new_ini_path, base_dir)}")
                    x = 1
                    # user_input = input(f"Do you want to add this ini to the master (y/n)? ")
                    user_input = "y"

                    if user_input.lower() in ('y', 'yes'):
                        relative_root = os.path.relpath(root, base_dir)
                        top_mod_folder = relative_root.split(os.sep)[0]
                        if top_mod_folder not in mod_folder_swapvar_map:
                            mod_folder_swapvar_map[top_mod_folder] = swapvar_value
                            swapvar_value += 1
                        current_swapvar = mod_folder_swapvar_map[top_mod_folder]

                        process_ini_file(new_ini_path, current_swapvar, master_ini_path, base_dir, namespace)

        return x

    except Exception as e:
        print(f"Error in process_folder: {e}")
        raise

def Add_SkinV1_2(dest_folder):
    print("Welcome to ADD_SkinV1.2!😊")
    folder_path = dest_folder
    if process_folder(folder_path, dest_folder) == 0:
        print("No ini file found!")
    print("Thanks for using this Tool!😊")
    dest_folder

def extract_all_archives(root_folder, log_func=None):
    """Extract all ZIP, RAR, and 7z archives in the folder"""
    extracted_folders = []
    
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)

    for foldername, _, filenames in os.walk(root_folder):
        for filename in filenames:
            lower_name = filename.lower()
            if not lower_name.endswith(('.zip', '.rar', '.7z')):
                continue

            archive_path = os.path.join(foldername, filename)
            extract_folder = os.path.join(foldername, os.path.splitext(filename)[0])
            extracted_folders.append(extract_folder)

            try:
                os.makedirs(extract_folder, exist_ok=True)

                if lower_name.endswith('.zip'):
                    with zipfile.ZipFile(archive_path, 'r') as zip_ref:
                        log(f"Extracting: {os.path.basename(archive_path)}")
                        for f in zip_ref.namelist():
                            dest_path = os.path.normpath(os.path.join(extract_folder, f))
                            if os.path.exists(dest_path):
                                continue
                            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                            if f.endswith('/'):
                                continue
                            with zip_ref.open(f) as source_file:
                                with open(dest_path, 'wb') as target_file:
                                    target_file.write(source_file.read())

                elif lower_name.endswith('.rar'):
                    with rarfile.RarFile(archive_path) as rar_ref:
                        log(f"Extracting: {os.path.basename(archive_path)}")
                        for f in rar_ref.namelist():
                            dest_path = os.path.normpath(os.path.join(extract_folder, f))
                            if os.path.exists(dest_path):
                                continue
                            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                            if f.endswith('/'):
                                continue
                            with rar_ref.open(f) as source_file:
                                with open(dest_path, 'wb') as target_file:
                                    target_file.write(source_file.read())
                
                elif lower_name.endswith('.7z'):
                    with py7zr.SevenZipFile(archive_path, mode='r') as z:
                        log(f"Extracting: {os.path.basename(archive_path)}")
                        all_files = z.getnames()
                        files_to_extract = []
                        for f in all_files:
                            dest_path = os.path.normpath(os.path.join(extract_folder, f))
                            if not os.path.exists(dest_path):
                                files_to_extract.append(f)
                        if files_to_extract:
                            z.extract(path=extract_folder, targets=files_to_extract)

            except PermissionError:
                log(f"Permission denied for '{os.path.basename(archive_path)}', skipping")
            except Exception as e:
                log(f"Failed to extract '{os.path.basename(archive_path)}': {e}")

    return extracted_folders

def find_mod_characters(root_folder, vbpos_hashes, log_func=None):
    """Scan INI files and detect character mods"""
    detected_mods = {}
    already_walked = set()
    
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)

    def find_top_parent_with_inis(start_folder, root_folder):
        """Find the topmost folder (closest to root) that contains INI files"""
        current = os.path.abspath(start_folder)
        root_abs = os.path.abspath(root_folder)
        top_with_ini = current
        
        # Walk up the directory tree
        while current != root_abs and os.path.dirname(current) != current:
            parent = os.path.dirname(current)
            if parent == root_abs or not parent.startswith(root_abs):
                break
            
            # Check if parent has any INI files (in any subdirectory)
            has_ini = False
            for _, _, files in os.walk(parent):
                if any(f.lower().endswith('.ini') for f in files):
                    has_ini = True
                    top_with_ini = parent
                    break
            
            if has_ini:
                current = parent
            else:
                break
        
        return top_with_ini

    for foldername, dirs, filenames in os.walk(root_folder):
        abs_folder = os.path.abspath(foldername)

        if abs_folder in already_walked:
            dirs[:] = []
            continue
        if "disabled" in foldername.lower() or "assets" in foldername.lower():
            dirs[:] = []
            continue

        found = False
        for filename in filenames:
            if filename.lower().endswith('.ini') and "disabled" not in filename.lower():
                ini_path = os.path.join(foldername, filename)
                try:
                    with open(ini_path, 'r', encoding='utf-8', errors='ignore') as f:
                        contents = f.read()
                        for vb_hash, character in vbpos_hashes.items():
                            if vb_hash in contents:
                                # Find the top parent folder containing INI files
                                mod_root = find_top_parent_with_inis(abs_folder, root_folder)
                                rel_path = os.path.relpath(mod_root, root_folder)
                                detected_mods[mod_root] = character
                                log(f"Found: '{rel_path}' -> {character}")
                                already_walked.add(mod_root)
                                dirs[:] = []
                                found = True
                                break
                except Exception as e:
                    log(f"Could not read {os.path.basename(ini_path)}: {e}")
            if found:
                break
    return detected_mods

def copy_mods_to_destination(mod_character_map, mods_base_path, log_func=None):
    """Copy detected mods to their character folders"""
    unmatched = set()
    dest = set()
    skipped = {}
    seen_mod_roots = set()
    
    # Fetch theme once before loop
    
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)

    for mod_folder, character in mod_character_map.items():
        if "disabled" in mod_folder.lower():
            continue

        normalized = normalize(character)
        if normalized in ALIASES:
            normalized = normalize(ALIASES[normalized])
        char_folder = NORMALIZED_MAP.get(normalized, None)

        if not char_folder:
            unmatched.add(normalized)
            continue

        dest_folder = os.path.normpath(os.path.join(mods_base_path, char_folder))
        alt_dest_folder = os.path.normpath(os.path.join(mods_base_path, "DISABLED" + os.path.basename(dest_folder)))

        mod_root = mod_folder.rstrip("\\/")
        mod_name = os.path.basename(mod_root)

        if mod_root in seen_mod_roots:
            continue
        seen_mod_roots.add(mod_root)

        if not os.path.exists(dest_folder):
            if os.path.exists(alt_dest_folder):
                dest_folder = alt_dest_folder
            else:
                log(f"Folder not found: {character}")
                continue

        final_dest = os.path.join(dest_folder, mod_name)
        try:
            if os.path.exists(final_dest):
                log(f"Mod already exists: '{os.path.basename(final_dest)}'")
                
                # **NEW CODE: Ask user if they want to update**
                try:
                    from shared_theme_manager import ThemeManager
                    theme_manager = ThemeManager()
                    current_theme = theme_manager.get_current_theme()
                    theme_data = theme_manager.get_theme_data(current_theme)
                except:
                    theme_data = None
                
                # Show confirmation dialog
                message = (
                    f"Mod '{mod_name}' already exists in {char_folder}!\n\n"
                    f"📁 Location: {final_dest}\n\n"
                    f"Do you want to UPDATE this mod?\n\n"
                    f"✓ YES - Backup old version and install new one\n"
                    f"✗ NO - Keep existing mod, skip installation"
                )
                
                user_choice = show_styled_popup(
                    "Mod Already Exists", 
                    message, 
                    icon_type="warning",
                    theme=theme_data
                )
                
                if user_choice:  # User clicked YES - update the mod
                    log(f"User chose to update: '{mod_name}'")
                    log(f"Copying '{os.path.basename(mod_root)}' -> '{char_folder}'")  # ADD THIS LINE
                    skipped.setdefault(mod_root, []).append(final_dest)
                else:  # User clicked NO - skip this mod
                    log(f"Skipping (user declined update): '{os.path.basename(final_dest)}'")
                # **END NEW CODE**
                
                continue
            else:
                try:
                    master_ini = get_master_ini_file(dest_folder)
                except FileNotFoundError:
                    log(f"No namespace merged mod in {dest_folder}")
                    return "no_merge"
                except Exception as e:
                    log(f"Unexpected error in get_master_ini_file for '{dest_folder}': {e}")
                    failed_items.append(mod_root)
                    continue

                if master_ini:
                    log(f"Copying '{os.path.basename(mod_root)}' -> '{char_folder}'")
                    dest.add(dest_folder)
                    shutil.copytree(mod_root, final_dest)
                else:
                    log(f"No namespace merged mod in {dest_folder}")
                    return "no_merge"

        except Exception as e:
            log(f"Error copying '{os.path.basename(mod_root)}': {e}")
            failed_items.append(mod_root)

    if unmatched:
        log(f"Unmatched characters: {', '.join(sorted(unmatched))}")
    
    # Return both copied and skipped folders
    all_folders = {
        "copied": list(dest),
        "skipped": skipped
    }
    return all_folders

def run_add_skin_for_each_mod(dest_folder, skipped, log_func=None):
    """Run Add_Skin for each destination folder"""
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)
    
    def safe_remove_directory(path, max_retries=3):
        """Safely remove a directory with retries for Windows permission issues"""
        for attempt in range(max_retries):
            try:
                if not os.path.exists(path):
                    return True
                    
                # Make all files writable before deletion
                for root, dirs, files in os.walk(path, topdown=False):
                    for f in files:
                        try:
                            file_path = os.path.join(root, f)
                            os.chmod(file_path, 0o777)
                        except:
                            pass
                    for d in dirs:
                        try:
                            dir_path = os.path.join(root, d)
                            os.chmod(dir_path, 0o777)
                        except:
                            pass
                
                # Try to remove
                shutil.rmtree(path, onerror=lambda func, path, exc: os.chmod(path, 0o777) or func(path))
                return True
                
            except PermissionError as e:
                if attempt < max_retries - 1:
                    time.sleep(0.5)  # Wait before retry
                    continue
                log(f"⚠️ Permission denied after {max_retries} attempts: {e}")
                return False
            except Exception as e:
                log(f"⚠️ Unexpected error removing directory: {e}")
                return False
        return False
    
    log("\n🧠 Running Add_SkinV1.2 integration in each destination character folder...")

    # For Updating Mods
    # skipped is a dict: {mod_root: [list of destination paths]}
    for mod_root, dest_paths in skipped.items():
        for updated in dest_paths:
            try:
                # updated is a folder path, we need to find the INI file inside it
                ini_file = None
                if os.path.isdir(updated):
                    for file in os.listdir(updated):
                        if file.lower().endswith('.ini') and 'disabled' not in file.lower():
                            ini_file = os.path.join(updated, file)
                            break
                
                if not ini_file:
                    log(f"❌ Error: No INI file found in {os.path.basename(updated)}")
                    failed_items.append(mod_root)
                    continue
                
                log(ini_file)
                result = get_swapvar_and_namespace(ini_file)
                log("got out")
                if result is None:
                    log(f"❌ Error: Could not read swapvar from {os.path.basename(ini_file)}")
                    failed_items.append(mod_root)
                    continue
                
                swapvar, namespace = result
                if swapvar:
                    dest = os.path.dirname(updated)
                    
                    # Create backup first
                    try:
                        backup_path = create_backup(updated)
                        log(f"🔄 Updating: {os.path.basename(updated)}")
                    except Exception as backup_err:
                        log(f"⚠️ Could not create backup: {backup_err}")
                    
                    # Try to remove the old directory
                    if not safe_remove_directory(updated):
                        log(f"⚠️ Could not remove old folder, trying rename method...")
                        # Fallback: rename old folder instead of deleting
                        temp_name = f"{updated}_old_{int(time.time())}"
                        try:
                            if os.path.exists(temp_name):
                                safe_remove_directory(temp_name)
                            os.rename(updated, temp_name)
                            log(f"✓ Renamed old folder to: {os.path.basename(temp_name)}")
                        except Exception as rename_err:
                            log(f"❌ Failed to update (folder in use): {os.path.basename(updated)}")
                            log(f"   Error: {rename_err}")
                            log(f"   → Close File Explorer or any programs using this folder")
                            log(f"   → Or manually delete: {updated}")
                            failed_items.append(mod_root)
                            continue
                    
                    # Copy new version
                    try:
                        shutil.copytree(mod_root, updated)
                        run_add_skin_script(dest, updated, swapvar, namespace)
                        log(f"✓ Updated successfully: {os.path.basename(updated)}")
                    except Exception as copy_err:
                        log(f"❌ Failed to copy new version: {copy_err}")
                        failed_items.append(mod_root)
                else:
                    log(f"❌ Error: Swapvar value not found in {os.path.basename(updated)}!")
                    failed_items.append(mod_root)
                    
            except Exception as e:
                log(f"❌ Error updating {os.path.basename(updated)}: {e}")
                import traceback
                log(f"   Details: {traceback.format_exc()}")
                failed_items.append(mod_root)

    # For Normal Merge (new mods)
    for characters in dest_folder:
        try:
            log(f"🚀 Running Add_Skin in: {os.path.basename(characters)}")
            run_add_skin_script(characters)
        except Exception as e:
            log(f"❌ Error running Add_Skin in {os.path.basename(characters)}: {e}")
            failed_items.append(characters)


def run_add_skin_script(dest_folder, updated = "", swapvar = 0, namespace = "",log_func=None):
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)
    os.chdir(dest_folder)
    if swapvar:
        log("Updating....")
        for root, dirs, files in os.walk(updated):
            for f in files:
                if f.lower().endswith(".ini"):
                    process_ini_file(os.path.join(root, f),swapvar,None,dest_folder,namespace,0,"skipped")
        return
    Add_SkinV1_2(dest_folder)

def launch_key_script_for_folders(dest_folders, scripts_dir, log_func=None):
    """Launch KEY.PY script for each updated character folder sequentially"""
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)
    
    key_script = os.path.join(scripts_dir, "KEY.PY")
    
    if not os.path.exists(key_script):
        log("⚠ KEY.PY not found, skipping key script launch")
        return
    
    log("\n🔑 Launching Key Script for updated folders (one at a time)...")
    
    for folder in dest_folders:
        try:
            log(f"📂 Opening KEY.PY for: {os.path.basename(folder)}")
            log("⏳ Waiting for KEY.PY to close before continuing...")
            
            # Launch and WAIT for the process to complete
            process = subprocess.Popen(
                [sys.executable, key_script, folder], 
                cwd=scripts_dir,
                creationflags=subprocess.CREATE_NEW_CONSOLE if sys.platform == 'win32' else 0
            )
            
            # Wait for the process to finish
            process.wait()
            
            log(f"✓ KEY.PY closed for {os.path.basename(folder)}")
            
        except Exception as e:
            log(f"❌ Failed to launch KEY.PY for {os.path.basename(folder)}: {e}")


def main(source_path=None, mods_base_path=None, log_func=None):
    """
    Main installer function
    
    Args:
        source_path: Path to mod archive/folder (str or Path)
        mods_base_path: Base path for mods, e.g., "path/to/Mods/skin mods" (str or Path)
        log_func: Function to call for logging messages (default: print)
    
    Returns:
        List of destination folders where mods were installed, or None if no mods found
    """
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)
    
    try:
        from shared_theme_manager import ThemeManager
        theme_manager = ThemeManager()
        current_theme = theme_manager.get_current_theme()
        theme_data = theme_manager.get_theme_data(current_theme)
    except:
        theme_data = None
        
    # Convert paths to strings
    if source_path:
        source_path = str(source_path)
    else:
        source_path = os.getcwd()
    
    if not mods_base_path:
        log("ERROR: mods_base_path is required")
        return None
    
    mods_base_path = str(mods_base_path)
    
    # Handle single archive files
    if os.path.isfile(source_path) and source_path.lower().endswith(('.zip', '.rar', '.7z')):
        log(f"Detected archive file: {os.path.basename(source_path)}")
        parent_dir = os.path.dirname(source_path)
        archive_name = os.path.splitext(os.path.basename(source_path))[0]
        temp_extract_dir = os.path.join(parent_dir, archive_name)
        
        # Extract the main archive
        try:
            os.makedirs(temp_extract_dir, exist_ok=True)
            
            if source_path.lower().endswith('.zip'):
                log(f"Extracting ZIP archive...")
                with zipfile.ZipFile(source_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_extract_dir)
                    
            elif source_path.lower().endswith('.rar'):
                log(f"Extracting RAR archive...")
                with rarfile.RarFile(source_path) as rar_ref:
                    rar_ref.extractall(temp_extract_dir)
                    
            elif source_path.lower().endswith('.7z'):
                log(f"Extracting 7Z archive...")
                with py7zr.SevenZipFile(source_path, mode='r') as z:
                    z.extractall(temp_extract_dir)
            
            source_path = temp_extract_dir
            log(f"Extracted to: {archive_name}/")
            
        except Exception as e:
            log(f"Failed to extract archive: {e}")
            return None
    
    log("Fetching character VB hashes...")
    character_vb_map = fetch_character_vb_hashes()
    log("Got character hashes")

    log("Extracting nested archives...")
    extract_all_archives(source_path, log_func)
    log("Extraction complete")

    # Run fix exe if exists
    exe_path = os.path.join(source_path, "57ReleaseVersion.exe")
    if os.path.isfile(exe_path):
        try:
            log("Running INI fix tool...")
            subprocess.run([exe_path], check=True, timeout=30)
            log("Fixed INI files")
        except subprocess.TimeoutExpired:
            log("Fix tool timed out")
        except Exception as e:
            log(f"Failed to run fix tool: {e}")

    log("Scanning INI files for characters...")
    detected = find_mod_characters(source_path, character_vb_map, log_func)
    log(f"Found {len(detected)} mod(s)")
    
    # Example usage for "No Mods Found"
    if not len(detected):
        log("No mods detected")
        message = (
            "No compatible mods were found in the selected location.\n\n"
            "Possible reasons:\n"
            "  • Hash does not match with existing characters\n"
            "  • INI files are missing or corrupted\n\n"
            f"Searched location:\n  {source_path}"
        )
        show_styled_popup("No Mods Found", message, icon_type="warning", theme=theme_data)
        return None

    log("Copying mods to character folders...")
    dest_folders = copy_mods_to_destination(detected, mods_base_path, log_func)

    if dest_folders == "no_merge":
        log("Installation failed - could not copy mods")
        message = (
            "No merge mod is detected to merge more mods!\n\n"
        )
        show_styled_popup("Installation Failed", message, icon_type="error")
        return None
    # Check if we have copied folders OR if all mods were skipped (already exist)
    if dest_folders is None or (not dest_folders and failed_items):
        log("Installation failed - could not copy mods")
        message = (
            "Mods were detected but could not be copied.\n\n"
            "Possible reasons:\n"
            "  • Character folders don't exist at the destination\n"
            "  • Permission denied (try running as administrator)\n"
            "  • Disk space issue\n"
            f"Destination path:\n  {mods_base_path}"
        )
        show_styled_popup("Installation Failed", message, icon_type="error")
        return None

    if not dest_folders:
        log("All mods already exist - skipping")
        return []
    
    skipped = dest_folders["skipped"]
    dest_folders = dest_folders["copied"]

    

    if not dest_folders and not skipped:
        log("All mods already exist - skipping")
        return []    
    
    log(f"Mods copied to {len(dest_folders)} character folder(s)")

    if skipped:
        log(f"Updating {len(skipped)} character folder(s)") 

    log("Running Add_Skin integration...")
    run_add_skin_for_each_mod(dest_folders,skipped, log_func)
    log("All done")
    log(skipped)

    if failed_items:
        log(f"Failed to process {len(failed_items)} item(s)")
    
    log("Installation complete")
    all_affected_folders = dest_folders.copy()
    for mod_root, dest_paths in skipped.items():
        for dest_path in dest_paths:
            parent_dir = os.path.dirname(dest_path)
            if parent_dir not in all_affected_folders:
                all_affected_folders.append(parent_dir)
    
    return all_affected_folders

def browse_for_path(title="Select Folder", allow_multiple=False):
    """Open drag & drop window for path selection (files AND folders hybrid)"""
    try:
        from tkinterdnd2 import DND_FILES, TkinterDnD
        import tkinter as tk
        from tkinter import filedialog, messagebox
        use_dnd = True
    except ImportError:
        import tkinter as tk
        from tkinter import filedialog, messagebox
        use_dnd = False
        TkinterDnD = None
    
    try:
        # Create hidden root window
        if use_dnd:
            root = TkinterDnD.Tk()
        else:
            root = tk.Tk()
        root.withdraw()
        root.attributes('-topmost', True)
        
        print(f"\n📂 {title}")
        if allow_multiple:
            if use_dnd:
                print("   Drag & drop files and folders into the window!")
            else:
                print("   Select files and folders (manual mode)")
            
            # Hybrid selection dialog with drag & drop
            selected_paths = []
            
            # Use tk.Toplevel for both cases
            selection_dialog = tk.Toplevel(root)
            selection_dialog.title("Select Sources - Drag & Drop")
            selection_dialog.geometry("700x500")
            selection_dialog.attributes('-topmost', True)
            
            tk.Label(selection_dialog, 
                    text="🎯 DRAG & DROP files and folders here\nor use buttons below",
                    font=("Arial", 13, "bold"), pady=15, bg="#f0f0f0").pack(fill=tk.X)
            
            # Drop zone
            drop_frame = tk.Frame(selection_dialog, bg="#e8f4f8", relief=tk.SUNKEN, bd=3)
            drop_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=10)
            
            drop_label = tk.Label(drop_frame, 
                                 text="📁 Drop files & folders here\n\n"
                                      "You can select BOTH files and folders\n"
                                      "from Windows Explorer and drag them here!",
                                 font=("Arial", 11), 
                                 bg="#e8f4f8", fg="#555",
                                 pady=20)
            drop_label.pack(expand=True)
            
            # List of selected items
            list_frame = tk.Frame(selection_dialog)
            list_frame.pack(fill=tk.BOTH, expand=True, padx=15, pady=5)
            
            tk.Label(list_frame, text="Selected items:", font=("Arial", 10, "bold")).pack(anchor=tk.W)
            
            scrollbar = tk.Scrollbar(list_frame)
            scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
            
            path_listbox = tk.Listbox(list_frame, height=6, yscrollcommand=scrollbar.set, font=("Consolas", 9))
            path_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
            scrollbar.config(command=path_listbox.yview)
            
            def add_paths(paths):
                """Add paths from drag & drop or manual selection"""
                for path in paths:
                    path = path.strip().strip('{}').strip('"')  # Clean up path
                    if path and os.path.exists(path) and path not in selected_paths:
                        selected_paths.append(path)
                        icon = "📄" if os.path.isfile(path) else "📁"
                        path_listbox.insert(tk.END, f"{icon} {os.path.basename(path)}")
                update_drop_label()
            
            def update_drop_label():
                if selected_paths:
                    drop_label.config(text=f"✅ {len(selected_paths)} item(s) added!\n\n"
                                          "Drop more or click Done")
                else:
                    drop_label.config(text="📁 Drop files & folders here\n\n"
                                          "You can select BOTH files and folders\n"
                                          "from Windows Explorer and drag them here!")
            
            if use_dnd:
                def on_drop(event):
                    """Handle drag & drop event"""
                    files = selection_dialog.tk.splitlist(event.data)
                    add_paths(files)
                
                drop_frame.drop_target_register(DND_FILES)
                drop_frame.dnd_bind('<<Drop>>', on_drop)
            
            def add_files():
                files = filedialog.askopenfilenames(
                    title="Select Archive Files",
                    filetypes=[
                        ("Archive files", "*.zip *.rar *.7z"),
                        ("All files", "*.*")
                    ]
                )
                add_paths(files)
            
            def add_folder():
                folder = filedialog.askdirectory(title="Select a Folder")
                if folder:
                    add_paths([folder])
            
            def remove_selected():
                selection = path_listbox.curselection()
                if selection:
                    index = selection[0]
                    path_listbox.delete(index)
                    selected_paths.pop(index)
                    update_drop_label()
            
            def clear_all():
                path_listbox.delete(0, tk.END)
                selected_paths.clear()
                update_drop_label()
            
            def done_selecting():
                cleanup_and_close()
            
            # Buttons - 2 rows for better fit
            btn_frame = tk.Frame(selection_dialog)
            btn_frame.pack(pady=15)
            
            # Row 1
            row1 = tk.Frame(btn_frame)
            row1.pack()
            tk.Button(row1, text="📄 Add Files", 
                     command=add_files, width=18, height=2, font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=8)
            tk.Button(row1, text="📁 Add Folder", 
                     command=add_folder, width=18, height=2, font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=8)
            
            # Row 2
            row2 = tk.Frame(btn_frame)
            row2.pack(pady=10)
            tk.Button(row2, text="❌ Remove", 
                     command=remove_selected, width=18, height=2, font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=8)
            tk.Button(row2, text="🗑 Clear All", 
                     command=clear_all, width=18, height=2, font=("Arial", 11, "bold")).pack(side=tk.LEFT, padx=8)
            
            tk.Button(selection_dialog, text="✅ Done - Start Installation", 
                     command=done_selecting, width=30, height=2, 
                     bg="#4CAF50", fg="white", font=("Arial", 11, "bold")).pack(pady=10)
            
            # Show count label
            count_label = tk.Label(selection_dialog, text="Selected: 0 items", 
                                  font=("Arial", 9), fg="gray")
            count_label.pack()
            
            update_job = None
            
            def update_count():
                nonlocal update_job
                try:
                    if selection_dialog.winfo_exists():
                        count_label.config(text=f"Selected: {len(selected_paths)} items")
                        update_job = selection_dialog.after(100, update_count)
                except:
                    pass
            
            def cleanup_and_close():
                nonlocal update_job
                if update_job is not None:
                    try:
                        selection_dialog.after_cancel(update_job)
                        update_job = None
                    except:
                        pass
                selection_dialog.destroy()
            
            update_count()
            
            if not use_dnd:
                drop_label.config(text="⚠️ Drag & drop not available\n\n"
                                      "Install tkinterdnd2:\n"
                                      "pip install tkinterdnd2\n\n"
                                      "Use buttons below instead")
            
            selection_dialog.wait_window()
            root.destroy()
            
            return selected_paths if selected_paths else None
        else:
            # Single selection - folder only for destination
            print("   (Select destination folder)")
            
            path = filedialog.askdirectory(title=title)
            root.destroy()
            return [path] if path else None
        
    except ImportError as e:
        print(f"⚠️ tkinter not fully available: {e}")
        paths_input = input(f"{title} - Enter paths (comma-separated): ").strip()
        paths = [p.strip().strip('"') for p in paths_input.split(',') if p.strip()]
        return paths if paths else None
    except Exception as e:
        print(f"⚠️ Browser failed: {e}")
        import traceback
        traceback.print_exc()
        paths_input = input(f"{title} - Enter paths (comma-separated): ").strip()
        paths = [p.strip().strip('"') for p in paths_input.split(',') if p.strip()]
        return paths if paths else None

if __name__ == "__main__":
    print("="*60)
    print("  GENSHIN IMPACT AUTO MOD INSTALLER")
    print("  (Full-Featured Standalone)")
    print("="*60)
    print()
    
    # Check dependencies
    ensure_dependencies()
    
    # Get or load destination folder (saved config)
    mods_base_path = get_destination_folder()
    if not mods_base_path:
        print("\n❌ Installation cancelled - no destination folder")
        input("\nPress Enter to exit...")
        sys.exit(1)
    
    # Get source path(s) - always use browser
    print("\n" + "="*60)
    print("  SELECT MODS TO INSTALL")
    print("="*60)
    
    source_paths = browse_for_path("Select Mod Archive(s) or Folder", allow_multiple=True)
    if not source_paths:
        print("\n❌ No mods selected!")
        input("\nPress Enter to exit...")
        sys.exit(1)
    
    # Verify all paths exist
    source_paths = [p for p in source_paths if os.path.exists(p)]
    if not source_paths:
        print("\n❌ No valid paths!")
        input("\nPress Enter to exit...")
        sys.exit(1)
    
    print("\n" + "-"*60)
    print(f"Sources: {len(source_paths)} item(s)")
    for i, src in enumerate(source_paths, 1):
        print(f"  [{i}] {os.path.basename(src)}")
    print(f"Destination: {mods_base_path}")
    print("-"*60)
    
    # Process each source
    for source_path in source_paths:
        print(f"\n{'='*60}")
        print(f"Processing: {os.path.basename(source_path)}")
        print('='*60)
        
        result = main(source_path=source_path, mods_base_path=mods_base_path)
        
        if result:
            print(f"\n✓ Installed to {len(result)} character folder(s)")
            for folder in result:
                print(f"  - {os.path.basename(folder)}")
        else:
            print(f"\n⚠️ No mods installed from this source")
    
    print("\n" + "="*60)
    print("✅ ALL INSTALLATIONS COMPLETE!")
    print("="*60)
    input("\nPress Enter to exit...")