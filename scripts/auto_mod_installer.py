import os
import sys
import glob
import shutil
import zipfile
import subprocess
import importlib
import time
import tempfile
from pathlib import Path

REQUIRED_PACKAGES = [
    "rarfile",
    "py7zr",
]   # (opencv-python was listed here but nothing uses it: a ~40 MB download for nothing)

def _import_optional():
    """(Re)import the optional archive libraries; a missing one is None instead of a crash."""
    global rarfile, py7zr
    try: import rarfile
    except ImportError: rarfile = None
    try: import py7zr
    except ImportError: py7zr = None

rarfile = py7zr = None
_import_optional()

def ensure_dependencies():
    """Install required packages if missing - with better feedback"""
    missing_packages = []
    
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
    importlib.invalidate_caches()
    _import_optional()
    _configure_rar_tools()

def show_yes_no_popup(title, message, icon_type="warning", theme=None):
    """
    Show a Yes/No confirmation dialog
    
    Returns:
        bool: True if user clicked Yes, False if No or closed dialog
    """
    try:
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QApplication
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont
        
        # Get or create QApplication instance
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        # Default theme if none provided
        if theme is None:
            theme = {
                'bg': '#1a1a2e',
                'fg': '#eee',
                'entry_bg': '#16213e',
                'border': '#0f3460',
                'accent': '#e94560',
                'button_bg': '#16213e',
                'button_fg': '#eee',
                'button_hover': '#0f3460',
                'button_active': '#e94560',
            }
        
        # Icon and color mapping
        icons = {
            "info": ("ℹ️", "#00bcd4"),
            "warning": ("⚠️", "#ff9800"),
            "error": ("❌", "#f44336"),
            "success": ("✅", "#4caf50")
        }
        
        icon_emoji, icon_color = icons.get(icon_type, icons["warning"])
        
        # Create dialog
        dialog = QDialog()
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumWidth(500)
        dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        # Apply theme stylesheet
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {theme['bg']};
                border: 3px solid {icon_color};
                border-radius: 12px;
            }}
            QLabel {{
                color: {theme['fg']};
                background-color: transparent;
            }}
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
            QPushButton:pressed {{
                background-color: {theme['button_active']};
            }}
        """)
        
        # Main layout
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)
        
        # Header with icon and title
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
        
        # Separator line
        separator = QLabel()
        separator.setFixedHeight(2)
        separator.setStyleSheet(f"background-color: {icon_color}; border-radius: 1px;")
        layout.addWidget(separator)
        
        # Message area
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
            line-height: 1.6;
        """)
        layout.addWidget(message_label)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        user_choice = {'value': False}  # Store result
        
        yes_button = QPushButton("✓ YES - Update")
        yes_button.setFixedWidth(150)
        yes_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #4caf50;
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #45a049;
            }}
        """)
        yes_button.clicked.connect(lambda: [user_choice.update({'value': True}), dialog.accept()])
        yes_button.setDefault(True)
        button_layout.addWidget(yes_button)
        
        no_button = QPushButton("✗ NO - Skip")
        no_button.setFixedWidth(150)
        no_button.setStyleSheet(f"""
            QPushButton {{
                background-color: #f44336;
                color: white;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: #da190b;
            }}
        """)
        no_button.clicked.connect(lambda: [user_choice.update({'value': False}), dialog.reject()])
        button_layout.addWidget(no_button)
        
        layout.addLayout(button_layout)
        
        # Show dialog and return result
        dialog.exec()
        return user_choice['value']
        
    except Exception as e:
        # Fallback to simple prompt
        print(f"Could not show styled popup: {e}")
        try:
            if sys.platform == 'win32':
                import ctypes
                # MB_YESNO = 0x4, MB_ICONQUESTION = 0x20, MB_TOPMOST = 0x40000
                result = ctypes.windll.user32.MessageBoxW(0, message, title, 0x4 | 0x20 | 0x40000)
                return result == 6  # IDYES = 6
            else:
                print(f"\n{'='*60}")
                print(f"  {title.upper()}")
                print('='*60)
                for line in message.split('\n'):
                    print(f"  {line}")
                print(f"{'='*60}")
                response = input("Update mod? (y/n): ").strip().lower()
                return response in ['y', 'yes']
        except:
            return False  # Default to skip if all else fails

def show_popup(title, message, icon_type="warning", theme=None):
    """
    Show a beautifully styled popup message box
    
    Args:
        title: Window title
        message: Message content
        icon_type: "info", "warning", "error", or "success"
        theme: Optional theme dict with colors (from ThemeManager)
    """
    try:
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QApplication
        from PyQt6.QtCore import Qt
        from PyQt6.QtGui import QFont
        
        # Get or create QApplication instance
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        
        # Default theme if none provided
        if theme is None:
            theme = {
                'bg': '#1a1a2e',
                'fg': '#eee',
                'entry_bg': '#16213e',
                'border': '#0f3460',
                'accent': '#e94560',
                'button_bg': '#16213e',
                'button_fg': '#eee',
                'button_hover': '#0f3460',
                'button_active': '#e94560',
            }
        
        # Icon and color mapping
        icons = {
            "info": ("ℹ️", "#00bcd4"),
            "warning": ("⚠️", "#ff9800"),
            "error": ("❌", "#f44336"),
            "success": ("✅", "#4caf50")
        }
        
        icon_emoji, icon_color = icons.get(icon_type, icons["warning"])
        
        # Create dialog
        dialog = QDialog()
        dialog.setWindowTitle(title)
        dialog.setModal(True)
        dialog.setMinimumWidth(500)
        dialog.setWindowFlags(dialog.windowFlags() | Qt.WindowType.WindowStaysOnTopHint)
        
        # Apply theme stylesheet
        dialog.setStyleSheet(f"""
            QDialog {{
                background-color: {theme['bg']};
                border: 3px solid {icon_color};
                border-radius: 12px;
            }}
            QLabel {{
                color: {theme['fg']};
                background-color: transparent;
            }}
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
            QPushButton:pressed {{
                background-color: {theme['button_active']};
            }}
        """)
        
        # Main layout
        layout = QVBoxLayout(dialog)
        layout.setSpacing(15)
        layout.setContentsMargins(25, 25, 25, 25)
        
        # Header with icon and title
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
        
        # Separator line
        separator = QLabel()
        separator.setFixedHeight(2)
        separator.setStyleSheet(f"background-color: {icon_color}; border-radius: 1px;")
        layout.addWidget(separator)
        
        # Message area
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
            line-height: 1.6;
        """)
        layout.addWidget(message_label)
        
        # Button
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        ok_button = QPushButton("OK")
        ok_button.setFixedWidth(120)
        ok_button.clicked.connect(dialog.accept)
        ok_button.setDefault(True)
        ok_button.setFocus()
        button_layout.addWidget(ok_button)
        
        layout.addLayout(button_layout)
        
        # Show dialog
        dialog.exec()
        
    except Exception as e:
        # Fallback to simple popup
        print(f"Could not show styled popup: {e}")
        try:
            if sys.platform == 'win32':
                import ctypes
                icons = {
                    "info": 0x40,
                    "warning": 0x30,
                    "error": 0x10,
                    "success": 0x40
                }
                icon = icons.get(icon_type, 0x30)
                ctypes.windll.user32.MessageBoxW(0, message, title, 0x0 | icon | 0x40000)
            else:
                print(f"\n{'='*60}")
                print(f"  {title.upper()}")
                print('='*60)
                for line in message.split('\n'):
                    print(f"  {line}")
                print(f"{'='*60}\n")
        except:
            print(f"\n{title}: {message}\n")

def _add_themes_path():
    """The theme module lives in ../themes; make it importable so popups use the user's theme."""
    import os, sys
    themes = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "themes")
    if os.path.isdir(themes) and themes not in sys.path:
        sys.path.insert(0, themes)

def _configure_rar_tools():
    """rarfile needs an external extractor. Look for UnRAR (WinRAR) and 7-Zip in the usual places instead of
    assuming one fixed path."""
    import os, shutil                  # imported here: the Remove Character dialog exec()s this file with split globals
    if rarfile is None: return
    pf = [os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")]
    def find(names, rel):
        for n in names:
            p = shutil.which(n)
            if p: return p
        for base in pf:
            for r in rel:
                c = os.path.join(base, r)
                if os.path.isfile(c): return c
        return None
    unrar = find(["UnRAR.exe", "unrar"], [r"WinRAR\UnRAR.exe"])
    sevenz = find(["7z.exe", "7zz"], [r"7-Zip\7z.exe"])
    if unrar: rarfile.UNRAR_TOOL = unrar
    if sevenz and hasattr(rarfile, "SEVENZIP_TOOL"): rarfile.SEVENZIP_TOOL = sevenz

_configure_rar_tools()

def _need(lib, label):
    """Raise a readable error when an archive library is missing."""
    if lib is None:
        raise RuntimeError(f"{label} support is not installed. Run:  pip install {label}")

failed_items = []

# Character folder destinations
DEST_CHARACTER_FOLDERS = [
    'aino', 'aloy', 'amber', 'arataki itto',
    'arlecchino', 'ayaka', 'barbara', 'beidou',
    'bennett', 'candace', 'charlotte', 'chevreuse',
    'chiori', 'chongyun', 'citlali', 'collei',
    'columbina', 'cyno', 'dahlia', 'dehya',
    'diluc', 'diona', 'dori', 'escoffier',
    'faruzan', 'fischl', 'freminet', 'furina',
    'gaming', 'ganyu', 'gorou', 'heizou',
    'hutao', 'illuga', 'jean', 'kachina',
    'kaeya', 'kaveh', 'kazuha', 'keqing',
    'kirara', 'klee', 'kujosara', 'kuki shinobu',
    'lanyan', 'lauma', 'layla', 'lisa',
    'lynette', 'mavuika', 'mika', 'mizuki',
    'mona', 'mualani', 'nahida', 'nefer',
    'neuvillette', 'ningguang', 'noelle', 'ororon',
    'qiqi', 'raiden', 'razor', 'rosaria',
    'sayu', 'sethos', 'skirk', 'sucrose',
    'thoma', 'tighnari', 'varesa', 'xiangling',
    'xianyun', 'xilonen', 'xingqiu', 'xinyan',
    'yanfei', 'yaoyao', 'yelan', 'yunjin',
    'zhongli', 'zibai'
]

ALIASES = {


    "Albedo": "???", "Alhaitham": "???", "Aloy": "aloy", 'Aino': "aino", 'Dehya': "dehya",
    "Amber": "amber", "AmberCN": "amber", "AratakiItto": "arataki itto",
    "Arlecchino": "arlecchino", "AyakaSpringbloom": "ayaka",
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
    "Venti": "???", "Wanderer": "???", "Wriothesley": "???",
    "Xiangling": "xiangling", "Xianyun": "xianyun", "Xiao": "???", "Nefer": "nefer",
    "Xilonen": "xilonen", "Xingqiu": "xingqiu", "XingqiuBamboo": "xingqiu",
    "Xinyan": "xinyan", "YaeMiko": "???", "Yanfei": "yanfei", "YaoYao": "yaoyao", "lauma": "Lauma",
    "Yelan": "yelan", "TranquilBanquet": "yelan", "Yoimiya": "???", "YunJin": "yunjin", "Zhongli": "zhongli",
    "Neuvillett": "neuvillette",
    "Aino": "aino",
    "Illuga": "illuga",
    "Skirk": "skirk",
    "Columbina": "columbina",
    "Varesa": "varesa",
    "Escoffier": "escoffier",
    "Zibai": "zibai"
}

def normalize(name: str):
    """Normalize character names for comparison"""
    return name.replace(" ", "").replace("_", "").lower()

ALIASES = {normalize(k): normalize(v) for k, v in ALIASES.items()}
NORMALIZED_MAP = {normalize(name): name for name in DEST_CHARACTER_FOLDERS}

def fetch_character_vb_hashes():
    """Fetch character VB hash mappings"""
    vbpos_hashes = {















        "Aino": ["d94c8962", "e1ae6ddb"],
        "Albedo": ["df65bb00"],
        "Alhaitham": ["3ef08385"],
        "Aloy": ["46de82f3"],
        "Nefer": ["346c7248", "be085382", "1bf11413"],
        "Amber": ["a2ea4b2d"],
        "AmberCN": ["557b2eff"],
        "AratakiItto": ["3e61a41f"],
        "Arlecchino": ["6895f405"],
        "AyakaSpringbloom": ["cf78a1d0"],
        "Baizhu": ["17baa562"],
        "Barbara": ["85282151"],
        "BarbaraSummertime": ["8b9e7c22"],
        "Beidou": ["51197c51"],
        "Bennett": ["6cff51b4"],
        "Candace": ["9cee8711"],
        "Charlotte": ["c5a6d98e"],
        "Chasca": ["b5a29a7d"],
        "Chevreuse": ["4d8d965a"],
        "Chiori": ["c8e25747"],
        "Chongyun": ["489e3621"],
        "Citlali": ["362dc30c"],
        "Clorinde": ["07f8ad68"],
        "Collei": ["348e58c4"],
        "Columbina": ["641ebf44", "5fdbf01d", "0bd6a639"],
        "Cyno": ["226f076e"],
        "Dehya": ["9aeecbcb"],
        "Diluc": ["71625c4d"],
        "DilucFlamme": ["a2d909c8"],
        "Diona": ["e8083f19"],
        "Dori": ["2a2a63ab"],
        "Emilie": ["62679081"],
        "Eula": ["107ba6e7"],
        "Faruzan": ["6162188c"],
        "Fischl": ["bf6aef4d"],
        "FischlHighness": ["8f473224"],
        "Freminet": ["86559a85"],
        "Furina": ["8294fe98"],
        "GaMing": ["b94ef036"],
        "Ganyu": ["a5169f1d"],
        "GanyuTwilight": ["9b3f356e"],
        "Gorou": ["3ce94cac"],
        "Heizou": ["51a75ba6"],
        "HuTao": ["dd16576c"],
        "Iansan": ["6891e2e2"],
        "JeanCN": ["191af650"],
        "Kachina": ["888c4b7c"],
        "KaedeharaKazuha": ["7c0c47b3"],
        "Kaeya": ["8a081f34"],
        "KaeyaSailwind": ["b9b77eff"],
        "KamisatoAyaka": ["0107925f"],
        "KamisatoAyato": ["b473c856"],
        "Kaveh": ["b56fd424"],
        "Keqing": ["3aaf3e94"],
        "KeqingOpulent": ["0d7e3cc5"],
        "Kirara": ["b57d7fe2", "f8013ba9"],
        "Klee": ["dcd74904"],
        "KleeBlossomingStarlight": ["0f5fedb4"],
        "KujouSara": ["b82eaa26"],
        "KukiShinobu": ["7cfb62ea"],
        "Layla": ["2656ccca"],
        "Lisa": ["2a557add"],
        "LisaStudent": ["37c70461"],
        "Lynette": ["98eb2db4"],
        "Lyney": ["6f7b7740"],
        "Mavuika": ["80b13a2f"],
        "Mika": ["1876e82e"],
        "Mizuki": ["bbdaf598"],
        "Mona": ["7a1dc890"],
        "MonaCN": ["515f3ce6"],
        "Mualani": ["03872d46"],
        "Nahida": ["7106f05d"],
        "Navia": ["f4e09bd7"],
        "Nilou": ["b2acc1df"],
        "Ningguang": ["f9e1b52b"],
        "NingguangOrchid": ["db37b198"],
        "Noelle": ["d1384d15"],
        "RaidenShogun": ["e48c61f3"],
        "Razor": ["4662c505"],
        "Rosaria": ["748f40a5"],
        "RosariaCN": ["59a1f8b1"],
        "SangonomiyaKokomi": ["dde4750a"],
        "Sayu": ["c70b7fce"],
        "Sethos": ["60d33d25"],
        "Shenhe": ["e44b58b5"],
        "ShenheFrostFlower": ["ee0980eb"],
        "Sigewinne": ["c883a144"],
        "Sucrose": ["b655c335"],
        "Tartaglia": ["186eac84"],
        "Thoma": ["24ecd71a"],
        "Tighnari": ["ed2e7d59"],
        "TravelerBoy": ["c77e380b"],
        "TravelerGirl": ["8239be13"],
        "Varesa": ["9784dbe3"],
        "Venti": ["09a91a5c"],
        "Wanderer": ["0110e1c7"],
        "Wriothesley": ["aa6f1268"],
        "Xiangling": ["9427917d"],
        "Xianyun": ["39838e8f"],
        "Xiao": ["9464bf2d"],
        "Xilonen": ["a4571ede"],
        "XingqiuBamboo": ["cc158a1e"],
        "Xinyan": ["76ed85f0"],
        "YaeMiko": ["3a7f71f5"],
        "Yanfei": ["eb8b62d3"],
        "YaoYao": ["293449d6"],
        "Yelan": ["c58c76f9"],
        "TranquilBanquet": ["02c325ef"],
        "Yoimiya": ["65618289"],
        "YunJin": ["221f052e"],
        "Zhongli": ["a75ba32e"],
        "Qiqi": ["cad5bebb"],
        "Lauma": ["89e96109"],
        "Lanyan": ["e9049ebd"],
        "Neuvillett": ["cad3a022"],
        "Illuga": ["f6b6a8bc"],
        "Skirk": ["1d025d3b"],
        "Escoffier": ["08361b1d", "13433454", "1569d000"],
        "Zibai": ["4a9f2849"]
    }
    return vbpos_hashes

def backup_mod_folder(folder):
    """Copy a mod folder to DISABLED_<name> beside it (3DMigoto ignores DISABLED folders), replacing an older
    backup of the same mod. Returns the backup path."""
    folder = os.path.normpath(folder)
    backup = os.path.join(os.path.dirname(folder), f"DISABLED_{os.path.basename(folder)}")
    if os.path.exists(backup):
        shutil.rmtree(backup)
    shutil.copytree(folder, backup)
    return backup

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
            with open(file, encoding='utf-8', errors='surrogateescape') as f:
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
        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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
    with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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


    with open(new_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
        new_ini_content = f.readlines()

    in_keyswap = False
    in_mergedmod_section = False
    textures = []
    in_textures= False
    existing_values_in_swavpar = []
    mod_paths = []                      # stays empty if the file has no "; Merged Mod:" line (was a crash)
    max_value = 0
    swapvar_value, namespace = get_swapvar_and_namespace_from_master_ini(master_ini_path,0)
    _, namespace2 = get_swapvar_and_namespace_from_master_ini(new_ini_path,0)

    for i,line in enumerate(new_ini_content):
        if line.strip().lower().replace(" ", "").startswith(';mergedmod'):     # same test that found the file
            paths = line.split(":", 1)[1].strip() if ":" in line else ""  # works with or without spaces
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

def silence_credit_popups(lines):
    """Comment out a mod's 'Created by ...' pop-up (Notification = ResourceCreditInfo* and the
    FormatText / notification_timeout lines right after it). The master ini shows the skin
    number instead. Other pop-ups (toggle info etc.) are left alone."""
    import re
    credit = re.compile(r'help\.ini\\Notification\s*=\s*ResourceCreditInfo', re.I)
    follow = re.compile(r'help\.ini\\(FormatText|notification_timeout)', re.I)
    out, after_credit = [], False
    for line in lines:
        s = line.strip()
        live = bool(s) and not s.startswith(';')
        if live and (credit.search(s) or (after_credit and follow.search(s))):
            after_credit = True
            indent = line[:len(line) - len(line.lstrip())]
            out.append(indent + ';CREDIT-OFF; ' + line.lstrip())
            continue
        if live:
            after_credit = False
        out.append(line)
    return out


def process_ini_file(new_ini_path, swapvar_value, master_ini_path, base_dir, namespace, merged = 0, mod_root = ""):
    try:

        if not mod_root:
            backup_master_ini = create_backup(master_ini_path)
        backup_new_ini = create_backup(new_ini_path)

        if not mod_root and os.path.abspath(new_ini_path) == os.path.abspath(master_ini_path):
            return

        with open(new_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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

        updated_content = silence_credit_popups(updated_content)

        with open(new_ini_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
            f.writelines(updated_content)

        if mod_root:
            return

        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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

        with open(master_ini_path, 'w', encoding='utf-8', errors='surrogateescape') as f:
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
        
        with open(master_ini_path, 'r', encoding='utf-8', errors='surrogateescape') as f:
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

def _safe_dest(extract_folder, member):
    """Join an archive member onto the extract folder; refuse names that climb out of it (zip-slip)."""
    base = os.path.abspath(extract_folder)
    dest = os.path.abspath(os.path.join(base, member))
    if dest != base and not dest.startswith(base + os.sep):
        raise ValueError(f"unsafe path in archive: {member}")
    return dest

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
                            dest_path = _safe_dest(extract_folder, f)
                            if os.path.exists(dest_path):
                                continue
                            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                            if f.endswith('/'):
                                continue
                            with zip_ref.open(f) as source_file:
                                with open(dest_path, 'wb') as target_file:
                                    target_file.write(source_file.read())

                elif lower_name.endswith('.rar'):
                    _need(rarfile, "rarfile")
                    with rarfile.RarFile(archive_path) as rar_ref:
                        log(f"Extracting: {os.path.basename(archive_path)}")
                        for f in rar_ref.namelist():
                            dest_path = _safe_dest(extract_folder, f)
                            if os.path.exists(dest_path):
                                continue
                            os.makedirs(os.path.dirname(dest_path), exist_ok=True)
                            if f.endswith('/'):
                                continue
                            with rar_ref.open(f) as source_file:
                                with open(dest_path, 'wb') as target_file:
                                    target_file.write(source_file.read())
                
                elif lower_name.endswith('.7z'):
                    _need(py7zr, "py7zr")
                    with py7zr.SevenZipFile(archive_path, mode='r') as z:
                        log(f"Extracting: {os.path.basename(archive_path)}")
                        all_files = z.getnames()
                        files_to_extract = []
                        for f in all_files:
                            dest_path = _safe_dest(extract_folder, f)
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
        
        while current != root_abs and os.path.dirname(current) != current:
            parent = os.path.dirname(current)
            if parent == root_abs or not parent.startswith(root_abs):
                break
            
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
        _rel = os.path.relpath(abs_folder, os.path.abspath(root_folder)).lower()
        if "disabled" in _rel or "assets" in _rel:
            dirs[:] = []
            continue

        found = False
        for filename in filenames:
            if filename.lower().endswith('.ini') and "disabled" not in filename.lower():
                ini_path = os.path.join(foldername, filename)
                try:
                    with open(ini_path, 'r', encoding='utf-8', errors='ignore') as f:
                        contents = f.read()
                        # Updated loop to work with inverted structure
                        for character, hash_list in vbpos_hashes.items():
                            for vb_hash in hash_list:
                                if vb_hash in contents:
                                    mod_root = find_top_parent_with_inis(abs_folder, root_folder)
                                    rel_path = os.path.relpath(mod_root, root_folder)
                                    detected_mods[mod_root] = character
                                    log(f"Found: '{rel_path}' -> {character}")
                                    already_walked.add(mod_root)
                                    dirs[:] = []
                                    found = True
                                    break
                            if found:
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
    
    def log(msg):
        if log_func:
            log_func(msg)
        else:
            print(msg)

    for mod_folder, character in mod_character_map.items():
        if "disabled" in os.path.basename(mod_folder.rstrip("\\/")).lower():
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
                    _add_themes_path()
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
                
                user_choice = show_yes_no_popup(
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
                log(ini_file)
                result = get_swapvar_and_namespace(ini_file)
                if result is None:
                    log(f"❌ Error: Could not read swapvar from {os.path.basename(ini_file)}")
                    failed_items.append(mod_root)
                    continue
                
                swapvar, namespace = result
                if swapvar:
                    dest = os.path.dirname(updated)
                    
                    # Back up the old version first. create_backup() only copies files, so on a folder it always
                    # failed and the old mod was deleted without the backup the dialog promised.
                    try:
                        backup_path = backup_mod_folder(updated)
                        log(f"💾 Old version backed up to: {os.path.basename(backup_path)}")
                        log(f"🔄 Updating: {os.path.basename(updated)}")
                    except Exception as backup_err:
                        log(f"❌ Could not back up {os.path.basename(updated)}: {backup_err}")
                        log("   Update skipped so the old version is not lost.")
                        failed_items.append(mod_root)
                        continue
                    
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


_TEMP_DIRS = []

def main(source_path=None, mods_base_path=None, log_func=None):
    """Install a mod archive/folder (see _main). Temporary extraction folders are always removed afterwards."""
    cwd = os.getcwd()                   # Add_Skin chdir()s into character folders: put it back afterwards
    try:
        return _main(source_path, mods_base_path, log_func)
    finally:
        try: os.chdir(cwd)
        except OSError: pass
        while _TEMP_DIRS:
            shutil.rmtree(_TEMP_DIRS.pop(), ignore_errors=True)

def _main(source_path=None, mods_base_path=None, log_func=None):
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
    
    # Convert paths to strings
    if source_path:
        source_path = str(source_path)
    else:
        source_path = os.getcwd()
    
    if not mods_base_path:
        log("ERROR: mods_base_path is required")
        return None
    
    mods_base_path = str(mods_base_path)

    # ── RANDOMIZER CHECK ──────────────────────────────────────────
    from pathlib import Path as _Path
    _randomizer_active = any(
        True for _ in _Path(mods_base_path).rglob("randomizer_backup_*.ini.txt")
    )
    if _randomizer_active:
        log("⛔ Randomizer is active - installation blocked")
        show_popup(
            "Randomizer Is Active",
            "The Randomizer is currently ON.\n\n"
            "Installing mods while the Randomizer is active can corrupt\n"
            "your mod setup and break the randomizer restore.\n\n"
            "👉 Please turn OFF the Randomizer first, then try again.\n\n"
            "  Go to the Randomizer tab → click Restore / Turn Off",
            icon_type="error",
            theme=None  # theme_data isn't loaded yet here, pass None
        )
        return None
    
    ensure_dependencies()                       # first run on a fresh PC: fetch rarfile / py7zr before they are needed

    # Handle single archive files
    if os.path.isfile(source_path) and source_path.lower().endswith(('.zip', '.rar', '.7z')):
        log(f"Detected archive file: {os.path.basename(source_path)}")
        archive_name = os.path.splitext(os.path.basename(source_path))[0]
        _tmp_root = tempfile.mkdtemp(prefix="gmm_")                      # removed again when main() ends
        _TEMP_DIRS.append(_tmp_root)
        temp_extract_dir = os.path.join(_tmp_root, archive_name)         # keeps the archive's name for the mod folder
        
        # Extract the main archive
        try:
            os.makedirs(temp_extract_dir, exist_ok=True)
            
            if source_path.lower().endswith('.zip'):
                log(f"Extracting ZIP archive...")
                with zipfile.ZipFile(source_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_extract_dir)
                    
            elif source_path.lower().endswith('.rar'):
                log(f"Extracting RAR archive...")
                _need(rarfile, "rarfile")
                with rarfile.RarFile(source_path) as rar_ref:
                    rar_ref.extractall(temp_extract_dir)
                    
            elif source_path.lower().endswith('.7z'):
                log(f"Extracting 7Z archive...")
                _need(py7zr, "py7zr")
                with py7zr.SevenZipFile(source_path, mode='r') as z:
                    z.extractall(temp_extract_dir)
            
            source_path = temp_extract_dir
            log(f"Extracted to: {archive_name}/")
            
        except Exception as e:
            log(f"Failed to extract archive: {e}")
            return None
    
    elif os.path.isdir(source_path) and any(
            f.lower().endswith(('.zip', '.rar', '.7z'))
            for _r, _d, files in os.walk(source_path) for f in files):
        # A dropped folder that contains archives: work on a temporary copy, otherwise the nested archives
        # were extracted into the user's own folder and the extra folders were left behind.
        _tmp_root = tempfile.mkdtemp(prefix="gmm_")
        _TEMP_DIRS.append(_tmp_root)
        _copy = os.path.join(_tmp_root, os.path.basename(os.path.normpath(source_path)))
        try:
            shutil.copytree(source_path, _copy)
            source_path = _copy
        except Exception as e:
            log(f"Could not make a working copy ({e}); extracting in place")

    log("Fetching character VB hashes...")
    character_vb_map = fetch_character_vb_hashes()
    log("Got character hashes")

    log("Extracting nested archives...")
    extract_all_archives(source_path, log_func)
    log("Extraction complete")

    # Run fix exe if exists
    exe_path = os.path.join(source_path, "57ReleaseVersion.exe")
    if os.path.isfile(exe_path) and not show_yes_no_popup(
            "Run program from mod?",
            "This mod contains a program (57ReleaseVersion.exe) that wants to run on your PC.\n\n"
            "Only run it if you trust where this mod came from.\n\nRun it?", icon_type="warning"):
        log("Skipped the mod's fix program")
    elif os.path.isfile(exe_path):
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
    
    try:
        # Try to get theme from ThemeManager if available
        _add_themes_path()
        from shared_theme_manager import ThemeManager
        theme_manager = ThemeManager()
        current_theme = theme_manager.get_current_theme()
        theme_data = theme_manager.get_theme_data(current_theme)
    except:
        theme_data = None
    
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
        show_popup("No Mods Found", message, icon_type="warning", theme=theme_data)
        return None

    log("Copying mods to character folders...")
    dest_folders = copy_mods_to_destination(detected, mods_base_path, log_func)

    if dest_folders == "no_merge":
        log("Installation failed - could not copy mods")
        message = (
            "No merge mod is detected to merge more mods!\n\n"
        )
        show_popup("Installation Failed", message, icon_type="error")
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
        show_popup("Installation Failed", message, icon_type="error")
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

if __name__ == "__main__":
    ensure_dependencies()
    
    # Command line usage
    source = sys.argv[1] if len(sys.argv) > 1 else os.getcwd()
    
    # You need to provide the mods base path
    if len(sys.argv) > 2:
        mods_base = sys.argv[2]
    else:
        # Default fallback
        mods_base = os.path.abspath(
            os.path.join(source, "..", "..", "3dmigoto - Genshin Impact", "Mods", "skin mods")
        )
    
    result = main(source_path=source, mods_base_path=mods_base)
    
    if result:
        print(f"\nInstalled to {len(result)} character folder(s)")
        for folder in result:
            print(f"  - {os.path.basename(folder)}")