import os
import sys
from pathlib import Path
import atexit

# Add themes folder to path
SCRIPT_DIR = Path(__file__).resolve().parent
THEMES_DIR = SCRIPT_DIR.parent / "themes"   # ← go up one folder
sys.path.insert(0, str(THEMES_DIR))

from shared_theme_manager import ThemeManager, create_lock, remove_lock, is_locked

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QLineEdit, QScrollArea, QFrame, QMessageBox,
    QGroupBox
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

class INIKeyEditor(QMainWindow):
    def __init__(self, folder_path=None, highlight=None):
        super().__init__()
        self.folder_path = folder_path or os.path.dirname(os.path.abspath(__file__))
        # mod folders that were just installed (passed by the manager with --highlight): shown first, marked NEW
        self.highlight = {h.strip().lower() for h in (highlight or []) if h.strip()}
        self.setWindowTitle("🔑 INI Key Editor")
        self.setGeometry(100, 100, 1400, 800)
        
        self.data = []
        self.entries = []
        self.file_buttons = {}
        
        # Use shared theme manager
        self.theme_manager = ThemeManager()
        self.theme_manager.theme_changed.connect(self.on_theme_changed_external)
        self.theme_manager.accent_color_changed.connect(self.update_animated_colors)
        self.current_theme = self.theme_manager.get_current_theme()
        
        self.init_ui()
        self.load_ini_files()
        self.populate_ui()
        self.apply_theme(self.current_theme)
    
    def closeEvent(self, event):
        """Remove lock file when closing"""
        remove_lock()
        self.theme_manager.stop_theme_animation()
        event.accept()
    
    def auto_fill_file(self, file_path):
        """Auto fill all keys in a given file with NUMPAD1, NUMPAD2, ..."""
        signs = ["0", "9", "8", "7", "6", "k", "/", ".", ","]
        numpad_limit = 9
        counter = 1
        
        for item, entry_widget in self.entries:
            if item["file"] == file_path:
                if counter <= numpad_limit:
                    value = f"NUMPAD{counter}"
                else:
                    sign_index = counter - numpad_limit - 1
                    if sign_index < len(signs):
                        value = signs[sign_index]
                    else:
                        break
                
                entry_widget.setText(value)
                item["value"] = value
                counter += 1
    
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # Header with title and controls
        header = QWidget()
        header.setFixedHeight(80)
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(20, 10, 20, 10)
        
        title = QLabel("🔑 INI KEY EDITOR")
        title.setFont(QFont("Arial", 20, QFont.Weight.Bold))
        header_layout.addWidget(title)
        
        header_layout.addStretch()
        
        self.path_label = QLabel(f"📁 {os.path.basename(self.folder_path)}")
        self.path_label.setFont(QFont("Consolas", 9))
        header_layout.addWidget(self.path_label)
        
        self.toggle_btn = QPushButton("🌓 Theme")
        self.toggle_btn.setFixedSize(100, 40)
        self.toggle_btn.clicked.connect(self.toggle_theme)
        header_layout.addWidget(self.toggle_btn)
        
        self.save_all_btn = QPushButton("💾 Save All")
        self.save_all_btn.setFixedSize(120, 40)
        self.save_all_btn.clicked.connect(self.save_all)
        header_layout.addWidget(self.save_all_btn)
        
        main_layout.addWidget(header)
        self.header = header
        
        # Stats bar
        stats_bar = QWidget()
        stats_bar.setFixedHeight(40)
        stats_layout = QHBoxLayout(stats_bar)
        stats_layout.setContentsMargins(20, 5, 20, 5)
        
        self.stats_label = QLabel("Loading...")
        self.stats_label.setFont(QFont("Consolas", 9))
        stats_layout.addWidget(self.stats_label)
        
        main_layout.addWidget(stats_bar)
        self.stats_bar = stats_bar
        
        # Scrollable area
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setSpacing(15)
        self.scroll_layout.setContentsMargins(20, 20, 20, 20)
        self.scroll_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        scroll.setWidget(self.scroll_content)
        main_layout.addWidget(scroll)
        
        self.scroll_area = scroll
    
    def load_ini_files(self):
        """Load all INI files from the folder"""
        root_folder = self.folder_path
        
        for folder, dirs, files in os.walk(root_folder):
            if "disabled" in os.path.basename(folder).lower():
                dirs[:] = []                 # also skip everything inside a disabled folder
                continue
            dirs[:] = [d for d in dirs if "disabled" not in d.lower()]
            
            for file in files:
                if not file.lower().endswith(".ini") or file.lower() == "desktop.ini":
                    continue
                if file.lower().startswith("disabled"):
                    continue
                
                path = os.path.join(folder, file)
                try:
                    # surrogateescape: INIs that are not UTF-8 (e.g. Chinese mods) load and save byte-for-byte
                    with open(path, 'r', encoding='utf-8', errors='surrogateescape', newline='') as f:
                        section = None
                        lines = f.readlines()
                        for i, line in enumerate(lines):
                            if line.strip().startswith('['):
                                section = line.strip().strip('[]')
                            elif '=' in line:
                                key, val = map(str.strip, line.split('=', 1))
                                if key.lower() == "key":
                                    self.data.append({
                                        "file": path,
                                        "section": section or "",
                                        "line_index": i,
                                        "value": val,
                                        "lines": lines
                                    })
                except Exception as e:
                    print(f"Failed to read {path}: {e}")
    
    def is_new_mod_file(self, file_path):
        """True if this INI lives in one of the just-installed mod folders (top folder inside the character)."""
        if not self.highlight:
            return False
        try:
            rel = os.path.relpath(file_path, self.folder_path)
        except ValueError:
            return False
        parts = Path(rel).parts
        return len(parts) > 1 and parts[0].lower() in self.highlight

    def populate_ui(self):
        """Populate the UI with INI file entries grouped by file"""
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        self.entries.clear()
        self.file_buttons.clear()
        
        if not self.data:
            no_keys = QLabel("🚫 No keys found in INI files")
            no_keys.setAlignment(Qt.AlignmentFlag.AlignCenter)
            no_keys.setFont(QFont("Arial", 14, QFont.Weight.Bold))
            self.scroll_layout.addWidget(no_keys)
            self.stats_label.setText("📊 0 files | 0 keys")
            return
        
        # Group by file
        files_dict = {}
        for item in self.data:
            file = item["file"]
            if file not in files_dict:
                files_dict[file] = []
            files_dict[file].append(item)
        
        # Update stats
        total_files = len(files_dict)
        total_keys = len(self.data)
        new_files = [fp for fp in files_dict if self.is_new_mod_file(fp)]
        stats = f"📊 {total_files} files | {total_keys} keys"
        if new_files:
            stats += f"   |   ✨ {len(new_files)} file(s) from newly installed mods (shown first)"
        self.stats_label.setText(stats)

        # Newly installed mods first, everything else keeps its order
        ordered = sorted(files_dict.items(), key=lambda kv: not self.is_new_mod_file(kv[0]))
        for file_path, items in ordered:
            card = self.create_file_card(file_path, items)
            self.scroll_layout.addWidget(card)
    
    def create_file_card(self, file_path, items):
        """Create a styled card for a file with all its keys"""
        card = QGroupBox()
        is_new = self.is_new_mod_file(file_path)
        if is_new:
            card.setObjectName("newCard")          # styled in apply_theme(): accent border
        card_layout = QVBoxLayout(card)
        card_layout.setSpacing(8)
        card_layout.setContentsMargins(15, 20, 15, 15)
        
        # Header with file info and buttons
        header_layout = QHBoxLayout()
        
        file_name = os.path.basename(file_path)
        folder_name = os.path.basename(os.path.dirname(file_path))
        
        if is_new:
            badge = QLabel("✨ NEW")
            badge.setObjectName("newBadge")
            badge.setFont(QFont("Arial", 9, QFont.Weight.Bold))
            badge.setToolTip("This mod was just installed")
            header_layout.addWidget(badge)

        file_label = QLabel(f"📄 {file_name}")
        file_label.setFont(QFont("Consolas", 11, QFont.Weight.Bold))
        header_layout.addWidget(file_label)
        
        folder_label = QLabel(f"📁 {folder_name}")
        folder_label.setFont(QFont("Consolas", 9))
        header_layout.addWidget(folder_label)
        
        key_count = QLabel(f"🔑 {len(items)} keys")
        key_count.setFont(QFont("Consolas", 9))
        header_layout.addWidget(key_count)
        
        header_layout.addStretch()
        
        auto_btn = QPushButton("⚡ Auto Fill")
        auto_btn.setFixedSize(100, 32)
        auto_btn.clicked.connect(lambda: self.auto_fill_file(file_path))
        header_layout.addWidget(auto_btn)
        
        save_btn = QPushButton("💾 Save")
        save_btn.setFixedSize(90, 32)
        save_btn.clicked.connect(lambda: self.save_file(file_path))
        header_layout.addWidget(save_btn)
        
        self.file_buttons[file_path] = save_btn
        
        card_layout.addLayout(header_layout)
        
        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        card_layout.addWidget(separator)
        
        # Keys grid
        for item in items:
            row = QWidget()
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(5, 5, 5, 5)
            row_layout.setSpacing(15)
            
            section_label = QLabel(f"[{item['section']}]" if item['section'] else "[no section]")
            section_label.setFont(QFont("Consolas", 9))
            section_label.setFixedWidth(200)
            row_layout.addWidget(section_label)
            
            entry = QLineEdit(item["value"])
            entry.setFont(QFont("Consolas", 10, QFont.Weight.Bold))
            entry.setMinimumHeight(35)
            entry.setPlaceholderText("Enter key binding...")
            entry.textChanged.connect(lambda text, i=item: self.on_entry_changed(i, text))
            row_layout.addWidget(entry)
            
            self.entries.append((item, entry))
            
            card_layout.addWidget(row)
        
        return card
    
    def on_entry_changed(self, item, text):
        """Update data when entry text changes"""
        item["value"] = text

    @staticmethod
    def _key_line(old, value):
        """Rewrite a 'key = ...' line keeping its indentation and line ending."""
        indent = old[:len(old) - len(old.lstrip())]
        ending = "\r\n" if old.endswith("\r\n") else ("\n" if old.endswith("\n") else "")
        return f"{indent}key = {value}{ending}"

    def _write_file(self, file_path):
        """Apply this file's entries to its lines; write it only if something changed. Returns True if written."""
        lines = None
        changed = False
        for item, entry in self.entries:
            if item["file"] != file_path:
                continue
            lines = item["lines"]
            new_line = self._key_line(lines[item["line_index"]], entry.text().strip())
            if new_line != lines[item["line_index"]]:
                lines[item["line_index"]] = new_line
                changed = True
        if lines is None or not changed:
            return False
        with open(file_path, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
            f.writelines(lines)
        return True
    
    def save_all(self):
        """Save all INI files"""
        try:
            unique_files = list(dict.fromkeys(item["file"] for item, _ in self.entries))
            saved_count = sum(1 for file_path in unique_files if self._write_file(file_path))
            QMessageBox.information(self, "Success",
                                  f"✅ Saved {saved_count} changed file(s)!" if saved_count
                                  else "No changes to save.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"❌ Failed to save:\n{e}")
    
    def save_file(self, file_path):
        """Save a specific INI file"""
        try:
            written = self._write_file(file_path)
            QMessageBox.information(self, "Success",
                                  f"✅ {os.path.basename(file_path)} saved!" if written else "No changes to save.")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"❌ Failed to save:\n{e}")
    
    def toggle_theme(self):
        """Toggle between themes and save to shared config"""
        themes = self.theme_manager.get_all_theme_names()
        index = (themes.index(self.current_theme) + 1) % len(themes)
        new_theme = themes[index]
        
        self.theme_manager.save_theme(new_theme)
        self.apply_theme(new_theme)
    
    def on_theme_changed_external(self, theme_name):
        """Handle theme change from external source (mod manager)"""
        if theme_name != self.current_theme:
            self.apply_theme(theme_name)
    
    def update_animated_colors(self, hex_color):
        """Update UI elements with animated accent color"""
        # Update header border
        theme = self.theme_manager.get_theme_data(self.current_theme)
        self.header.setStyleSheet(f"""
            QWidget {{
                background-color: {theme['folder_bg']};
                border-bottom: 3px solid {hex_color};
            }}
        """)
    
    def apply_theme(self, theme_name):
        """Apply the selected theme"""
        theme = self.theme_manager.get_theme_data(theme_name)
        self.current_theme = theme_name
        
        # Stop any running animations
        self.theme_manager.stop_theme_animation()
        
        self.setStyleSheet(f"""
            QMainWindow {{
                background-color: {theme['bg']};
            }}
            QWidget {{
                background-color: {theme['bg']};
                color: {theme['fg']};
            }}
            QPushButton {{
                background-color: {theme['button_bg']};
                color: {theme['button_fg']};
                border: 2px solid {theme['border']};
                border-radius: 6px;
                padding: 8px 16px;
                font-weight: bold;
                font-size: 10pt;
            }}
            QPushButton:hover {{
                background-color: {theme['button_hover']};
                border-color: {theme['accent']};
            }}
            QPushButton:pressed {{
                background-color: {theme['button_active']};
            }}
            QLineEdit {{
                background-color: {theme['entry_bg']};
                color: {theme['entry_fg']};
                border: 2px solid {theme['border']};
                border-radius: 5px;
                padding: 8px 12px;
                font-size: 10pt;
            }}
            QLineEdit:focus {{
                border-color: {theme['accent']};
            }}
            QLabel {{
                color: {theme['fg']};
                background-color: transparent;
            }}
            QGroupBox {{
                background-color: {theme['card_bg']};
                border: 2px solid {theme['border']};
                border-radius: 10px;
                margin-top: 10px;
                padding-top: 10px;
            }}
            QGroupBox#newCard {{
                border: 3px solid {theme['accent']};
            }}
            QLabel#newBadge {{
                background-color: {theme['accent']};
                color: {theme['bg']};
                border-radius: 4px;
                padding: 2px 8px;
            }}
            QScrollArea {{
                border: none;
                background-color: {theme['bg']};
            }}
            QFrame[frameShape="4"] {{
                background-color: {theme['border']};
                max-height: 1px;
            }}
        """)
        
        self.header.setStyleSheet(f"""
            QWidget {{
                background-color: {theme['folder_bg']};
                border-bottom: 3px solid {theme['accent']};
            }}
        """)
        
        self.stats_bar.setStyleSheet(f"""
            QWidget {{
                background-color: {theme['card_bg']};
                border-bottom: 1px solid {theme['border']};
            }}
        """)
        
        # Start animation if theme supports it
        if self.theme_manager.is_animated(theme_name):
            self.theme_manager.start_theme_animation(theme_name)


def launch_key_editor(folder_path=None):
    """Launch the Key Editor (for direct Python imports only)"""
    if is_locked():
        QMessageBox.warning(None, "Already Running", 
                          "Key Editor is already open!\nPlease close the existing instance first.")
        return None
    
    create_lock()
    
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    
    editor = INIKeyEditor(folder_path)
    editor.show()
    
    return editor


if __name__ == "__main__":
    # Check lock BEFORE creating QApplication
    if is_locked():
        # Create minimal app just for the message box
        temp_app = QApplication(sys.argv)
        QMessageBox.warning(None, "Already Running", 
                          "Key Editor is already open!\nPlease close the existing instance first.")
        sys.exit(1)  # Exit with error code
    
    # Create the lock
    if not create_lock():
        temp_app = QApplication(sys.argv)
        QMessageBox.critical(None, "Error", "Failed to create lock file")
        sys.exit(1)
    
    # Register cleanup
    atexit.register(remove_lock)
    
    # Now launch normally:  KEY.PY <folder> [--highlight <mod folder name>]...
    folder, highlight, args = None, [], sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--highlight" and i + 1 < len(args):
            highlight.append(args[i + 1]); i += 2
        else:
            if folder is None:
                folder = args[i]
            i += 1

    app = QApplication(sys.argv)
    editor = INIKeyEditor(folder, highlight)
    editor.show()
    sys.exit(app.exec())