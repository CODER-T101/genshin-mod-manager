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

def get_themes():
    return {
        "graphite": {
            "name": "🪨 Graphite Gray",
            "bg": "#1c1c1c",
            "fg": "#e0e0e0",
            "entry_bg": "#2a2a2a",
            "entry_fg": "#b0b0b0",
            "button_bg": "#333333",
            "button_fg": "#e0e0e0",
            "button_hover": "#404040",
            "button_active": "#555555",
            "border": "#555555",
            "folder_bg": "#151515",
            "accent": "#707070",
            "card_bg": "#282828",
            "animated": False
        },
        "dark": {
            "name": "🎩 Dark Elegance",
            "bg": "#1a1a2e",
            "fg": "#d4d4d4",
            "entry_bg": "#16213e",
            "entry_fg": "#a8d5a8",
            "button_bg": "#16213e",
            "button_fg": "#d4d4d4",
            "button_hover": "#0f3460",
            "button_active": "#c57b7b",
            "border": "#0f3460",
            "folder_bg": "#0f1419",
            "accent": "#c57b7b",
            "card_bg": "#16213e",
            "animated": False
        },
        "forest": {
            "name": "🦉 Forest Night",
            "bg": "#1a2420",
            "fg": "#c8e6c3",
            "entry_bg": "#243329",
            "entry_fg": "#a8d5a3",
            "button_bg": "#2d4033",
            "button_fg": "#c8e6c3",
            "button_hover": "#38503d",
            "button_active": "#88c280",
            "border": "#5a8054",
            "folder_bg": "#151e19",
            "accent": "#88c280",
            "card_bg": "#273a2f",
            "animated": False
        },
        "slate_blue": {
            "name": "🌙 Slate Blue",
            "bg": "#1e2833",
            "fg": "#d0d8e0",
            "entry_bg": "#283540",
            "entry_fg": "#b8c5d0",
            "button_bg": "#2f3d4a",
            "button_fg": "#d0d8e0",
            "button_hover": "#3a4a5a",
            "button_active": "#8fa8c2",
            "border": "#5a7090",
            "folder_bg": "#1a232c",
            "accent": "#8fa8c2",
            "card_bg": "#263340",
            "animated": False
        },
        "warm_gray": {
            "name": "☕ Warm Gray",
            "bg": "#2a2520",
            "fg": "#e0d8d0",
            "entry_bg": "#352f28",
            "entry_fg": "#c8beb0",
            "button_bg": "#3d3630",
            "button_fg": "#e0d8d0",
            "button_hover": "#4a423a",
            "button_active": "#b8a090",
            "border": "#6a5d50",
            "folder_bg": "#1f1c18",
            "accent": "#b8a090",
            "card_bg": "#322c25",
            "animated": False
        },
        "ocean_mist": {
            "name": "🌊 Ocean Mist (Soft)",
            "bg": "#1a2830",
            "fg": "#c8d8e0",
            "entry_bg": "#243440",
            "entry_fg": "#a8c8d8",
            "button_bg": "#2d4050",
            "button_fg": "#c8d8e0",
            "button_hover": "#385060",
            "button_active": "#7ea8c0",
            "border": "#5a8095",
            "folder_bg": "#151f26",
            "accent": "#7ea8c0",
            "card_bg": "#273845",
            "animated": True,
            "animation_colors": ["#5a8095", "#6a92a8", "#7ea8c0", "#8ab5cc", "#7ea8c0"],
            "animation_duration": 8000
        },
        "sunset_soft": {
            "name": "🌅 Sunset Soft (Gentle)",
            "bg": "#2a2220",
            "fg": "#e8d0c0",
            "entry_bg": "#352b28",
            "entry_fg": "#d8b8a8",
            "button_bg": "#3d3330",
            "button_fg": "#e8d0c0",
            "button_hover": "#4a3d38",
            "button_active": "#c89880",
            "border": "#8a6a55",
            "folder_bg": "#1f1a18",
            "accent": "#c89880",
            "card_bg": "#322925",
            "animated": True,
            "animation_colors": ["#a88070", "#b89080", "#c89880", "#d0a088", "#c89880"],
            "animation_duration": 9000
        },
        "purple_haze": {
            "name": "💜 Purple Haze (Soft)",
            "bg": "#252030",
            "fg": "#d8d0e0",
            "entry_bg": "#302838",
            "entry_fg": "#c0b0d0",
            "button_bg": "#3a3345",
            "button_fg": "#d8d0e0",
            "button_hover": "#453d50",
            "button_active": "#a890c0",
            "border": "#6a5580",
            "folder_bg": "#1c1826",
            "accent": "#a890c0",
            "card_bg": "#2d2638",
            "animated": True,
            "animation_colors": ["#8070a0", "#9080b0", "#a890c0", "#b8a0d0", "#a890c0"],
            "animation_duration": 10000
        },
        "sage_green": {
            "name": "🌿 Sage Green (Gentle)",
            "bg": "#222a24",
            "fg": "#d0e0d4",
            "entry_bg": "#2a352e",
            "entry_fg": "#b8ccc0",
            "button_bg": "#333d37",
            "button_fg": "#d0e0d4",
            "button_hover": "#3d4842",
            "button_active": "#90b89c",
            "border": "#5a7a64",
            "folder_bg": "#1a201c",
            "accent": "#90b89c",
            "card_bg": "#29332d",
            "animated": True,
            "animation_colors": ["#6a8a74", "#7a9a84", "#8aaa94", "#90b89c", "#8aaa94"],
            "animation_duration": 11000
        }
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
            self.save_theme("dark")
        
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
                theme_name = data.get('theme', 'dark')
                if theme_name not in self.themes:
                    theme_name = 'dark'
                return theme_name
        except:
            return 'dark'
    
    def save_theme(self, theme_name):
        """Save theme to file"""
        if theme_name not in self.themes:
            theme_name = 'dark'
        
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
        return self.themes.get(theme_name, self.themes['dark'])
    
    def is_animated(self, theme_name):
        """Check if theme has animations"""
        theme = self.themes.get(theme_name, self.themes['dark'])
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
        theme = self.themes.get(theme_name, self.themes['dark'])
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

def is_locked():
    """Check if lock file exists and process is still running"""
    if not LOCK_FILE.exists():
        return False
    
    try:
        with open(LOCK_FILE, 'r') as f:
            pid = int(f.read().strip())
        
        # Check if process with this PID exists
        try:
            import psutil
            if psutil.pid_exists(pid):
                # Process exists, but is it still running?
                try:
                    proc = psutil.Process(pid)
                    if proc.is_running():
                        return True
                except psutil.NoSuchProcess:
                    pass
            
            # Process doesn't exist - stale lock
            remove_lock()
            return False
        except ImportError:
            # psutil not available, fallback to simple check
            # Try to send signal 0 (doesn't actually send signal, just checks if process exists)
            try:
                os.kill(pid, 0)
                return True  # Process exists
            except OSError:
                # Process doesn't exist - stale lock
                remove_lock()
                return False
    except:
        # Can't read lock file properly, assume it's stale
        remove_lock()
        return False