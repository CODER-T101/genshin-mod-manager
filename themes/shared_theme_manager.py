"""
Shared Theme Manager with Animated Themes for Mod Manager and Key Editor
Place this file in the same directory as both applications
"""

import sys
import os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "themes"))

import json
from pathlib import Path
from PyQt6.QtCore import QObject, pyqtSignal, QFileSystemWatcher, QTimer, QPropertyAnimation, QEasingCurve, pyqtProperty
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QColor, QPalette

THEME_CONFIG_FILE = Path(__file__).resolve().parent.parent / "theme_config.json"
DEFAULT_THEME = "celestial"

def _palette(name, style, bg, bg2, surface, field, control, hover, border, fg, muted, accent, accent2, accent_fg,
             chamfer=14):
    """One palette. Old keys are kept because the Key Editor, installer and dialogs read them too.
    style: 'relic' (dark hall, gold leaf, serif), 'select' (character-select screen),
    'tactical' (sharp, shooter HUD) or 'neon' (glow + scanlines)."""
    return {
        "name": name,
        "style": style,
        "chamfer": chamfer,       # size of the cut corners on cards and panels
        "bg": bg,                 # window, top
        "bg2": bg2,               # window, bottom (gradient)
        "card_bg": surface,       # panels and cards
        "folder_bg": surface,
        "entry_bg": field,        # inputs, lists
        "entry_fg": fg,
        "button_bg": control,
        "button_fg": fg,
        "button_hover": hover,
        "button_active": accent,
        "border": border,
        "fg": fg,
        "muted": muted,
        "accent": accent,         # main highlight
        "accent2": accent2,       # second glow colour
        "accent_fg": accent_fg,   # text on the accent colour
        "animated": False,
    }


def get_themes():
    return {
        # relic: warm ink, gold leaf, serif display, hairlines and grain
        "dark":        _palette("Relic · gold",      "relic",   "#0a0908", "#060504", "#12100c", "#0d0b09", "#1b1711", "#262017", "#2c2518",
                                "#f3ead5", "#948a70", "#e0b23e", "#9a6a18", "#2a1c05", chamfer=0),
        "relic_silver": _palette("Relic · silver",   "relic",   "#09090b", "#050506", "#111215", "#0c0d10", "#181a1f", "#21242a", "#2a2d34",
                                "#eef0f4", "#8c919b", "#c9d1dc", "#5d6878", "#12161c", chamfer=0),
        "relic_jade":  _palette("Relic · jade",      "relic",   "#080a08", "#040605", "#0f1310", "#0a0e0b", "#151b16", "#1d261f", "#25302a",
                                "#e9f2ea", "#879a8c", "#62d394", "#2b7a4b", "#04200e", chamfer=0),
        # character-select: deep backgrounds, portrait glow, angled cards
        "celestial":   _palette("Celestial · gold",  "select",  "#060a14", "#0f1a33", "#0d1427", "#0a1120", "#132038", "#1b2b4b", "#24365a",
                                "#eef2fb", "#8d9bbb", "#f3c35f", "#4d7dff", "#1b1303"),
        "slate_blue":  _palette("Frostbite · ice",   "select",  "#050e17", "#0a2034", "#0b1827", "#08131f", "#10223a", "#17304f", "#1f3b5c",
                                "#eaf6ff", "#88a3bd", "#7fd6ff", "#a184ff", "#03202d"),
        "purple_haze": _palette("Abyss · violet",    "select",  "#0a0614", "#1d0f33", "#130c24", "#0f091d", "#1d1435", "#291c48", "#33245a",
                                "#f2ecff", "#9d92bb", "#c38dff", "#ff5fcf", "#1c0833"),
        "sunset_soft": _palette("Pyro · ember",      "select",  "#110705", "#2a0e07", "#1a0d0a", "#140a08", "#261410", "#341c16", "#43241c",
                                "#fff0e8", "#b69a90", "#ff8a3d", "#ffcf5a", "#2a0d00"),
        # tactical: sharp edges, red/white, small cuts
        "warm_gray":   _palette("Tactical · red",    "tactical", "#0f1923", "#17252f", "#131f29", "#0f1a23", "#1b2a36", "#243644", "#2b3f4e",
                                "#ece8e1", "#8b979f", "#ff4655", "#ece8e1", "#ffffff", chamfer=8),
        "graphite":    _palette("Stealth · mono",    "tactical", "#0c0c0e", "#18181c", "#141417", "#101013", "#1d1d22", "#28282e", "#303036",
                                "#ededed", "#8f8f96", "#e9e9e9", "#7a7a82", "#0c0c0e", chamfer=8),
        # neon: near-black, glowing borders, scanlines
        "ocean_mist":  _palette("Neon · cyan",       "neon",    "#04060c", "#0a1022", "#080d1a", "#060a14", "#0d1528", "#132038", "#163050",
                                "#e6fbff", "#7f9cb3", "#00e5ff", "#ff2bd6", "#00161a"),
        "forest":      _palette("Toxic · lime",      "neon",    "#040805", "#0b1a0e", "#08110a", "#060d08", "#0d1c10", "#132a17", "#1a3b20",
                                "#eaffea", "#86a68b", "#9dff3a", "#00ffa3", "#0c1a00"),
        "sage_green":  _palette("Synthwave · pink",  "neon",    "#0c0517", "#1f0a35", "#140924", "#10071d", "#1e0f36", "#2a1649", "#3a1d5e",
                                "#fde9ff", "#a790bd", "#ff3bd4", "#3be3ff", "#2a0024"),
    }


class AnimatedAccent(QObject):
    """Handles color animation for accent colors"""
    color_changed = pyqtSignal(QColor)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._color = QColor("#ff00ff")
        self.animation = QPropertyAnimation(self, b"color")
        self.animation.setLoopCount(-1)  # Infinite loop
        self.animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
    
    @pyqtProperty(QColor)
    def color(self):
        return self._color
    
    @color.setter
    def color(self, value):
        self._color = value
        self.color_changed.emit(value)
    
    def start_animation(self, colors, duration):
        """Start color animation through a list of colors"""
        self.animation.stop()
        self.animation.setDuration(duration)
        
        # Create keyframes for smooth transitions
        num_colors = len(colors)
        for i, color_hex in enumerate(colors):
            key_value = i / (num_colors - 1) if num_colors > 1 else 0
            self.animation.setKeyValueAt(key_value, QColor(color_hex))
        
        self.animation.start()
    
    def stop_animation(self):
        self.animation.stop()


class ThemeManager(QObject):
    """Manages theme synchronization across applications with animation support"""
    theme_changed = pyqtSignal(str)
    accent_color_changed = pyqtSignal(str)  # Emits hex color for animated accents
    
    def __init__(self):
        super().__init__()
        self.themes = get_themes()
        self.watcher = QFileSystemWatcher()
        self.animated_accent = AnimatedAccent(self)
        self.animated_accent.color_changed.connect(self._on_accent_animated)
        self.current_animation_active = False
        
        # Ensure theme config file exists
        THEME_CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if not THEME_CONFIG_FILE.exists():
            self.save_theme(DEFAULT_THEME)
        
        # Watch for file changes
        self.watcher.addPath(str(THEME_CONFIG_FILE))
        self.watcher.fileChanged.connect(self._on_file_changed)
    
    def _on_accent_animated(self, color):
        """Handle animated accent color changes"""
        self.accent_color_changed.emit(color.name())
    
    def get_current_theme(self):
        """Read current theme from file"""
        try:
            with open(THEME_CONFIG_FILE, 'r') as f:
                data = json.load(f)
                theme_name = data.get('theme', DEFAULT_THEME)
                if theme_name not in self.themes:
                    theme_name = DEFAULT_THEME
                return theme_name
        except:
            return DEFAULT_THEME
    
    def save_theme(self, theme_name):
        """Save theme to file"""
        if theme_name not in self.themes:
            theme_name = DEFAULT_THEME
        
        try:
            with open(THEME_CONFIG_FILE, 'w') as f:
                json.dump({'theme': theme_name}, f, indent=4)
        except Exception as e:
            print(f"Error saving theme: {e}")
    
    def _on_file_changed(self, path):
        """Handle file change event"""
        # Re-add the path as it gets removed after change
        if not self.watcher.files():
            self.watcher.addPath(str(THEME_CONFIG_FILE))
        
        # Emit signal with new theme
        theme_name = self.get_current_theme()
        self.theme_changed.emit(theme_name)
    
    def get_theme_data(self, theme_name):
        """Get theme color data"""
        return self.themes.get(theme_name, self.themes[DEFAULT_THEME])
    
    def is_animated(self, theme_name):
        """Check if theme has animations"""
        theme = self.themes.get(theme_name, self.themes[DEFAULT_THEME])
        return theme.get('animated', False)
    
    def start_theme_animation(self, theme_name):
        """Start animation for animated themes"""
        theme = self.themes.get(theme_name)
        if theme and theme.get('animated', False):
            colors = theme.get('animation_colors', [])
            duration = theme.get('animation_duration', 5000)
            self.animated_accent.start_animation(colors, duration)
            self.current_animation_active = True
        else:
            self.stop_theme_animation()
    
    def stop_theme_animation(self):
        """Stop any running animations"""
        self.animated_accent.stop_animation()
        self.current_animation_active = False
    
    def get_all_theme_names(self):
        """Get list of available theme names"""
        return list(self.themes.keys())
    
    def get_theme_display_name(self, theme_name):
        """Get human-readable theme name"""
        theme = self.themes.get(theme_name, self.themes[DEFAULT_THEME])
        return theme.get('name', theme_name.title())


# Instance lock functionality
LOCK_FILE = Path(__file__).resolve().parent.parent / "key_editor.lock"

def create_lock():
    """Create a lock file with current process ID"""
    try:
        LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(LOCK_FILE, 'w') as f:
            f.write(str(os.getpid()))
        return True
    except:
        return False

def remove_lock():
    """Remove the lock file"""
    try:
        if LOCK_FILE.exists():
            LOCK_FILE.unlink()
        return True
    except:
        return False

def _pid_alive(pid):
    """True if a process with this PID is running. Never touches the process.
    (os.kill(pid, 0) must not be used for this on Windows: there it calls TerminateProcess and KILLS the
    process - whatever program happens to have that PID now.)"""
    if pid <= 0:
        return False
    try:
        import psutil
        try:
            p = psutil.Process(pid)
            # a stale lock whose PID was reused by an unrelated program must not count as "editor running"
            return p.is_running() and "python" in p.name().lower()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return False
    except ImportError:
        pass
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.OpenProcess.restype = wintypes.HANDLE
        k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        h = k32.OpenProcess(0x1000, False, pid)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = wintypes.DWORD()
            return bool(k32.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259   # STILL_ACTIVE
        finally:
            k32.CloseHandle(h)
    try:
        os.kill(pid, 0)                                   # POSIX: signal 0 only checks
        return True
    except OSError:
        return False

def is_locked():
    """Check if lock file exists and the process that wrote it is still running"""
    if not LOCK_FILE.exists():
        return False
    try:
        with open(LOCK_FILE, 'r') as f:
            pid = int(f.read().strip())
    except (OSError, ValueError):
        remove_lock()                                     # unreadable lock: stale
        return False
    if _pid_alive(pid):
        return True
    remove_lock()                                         # process gone: stale lock
    return False
