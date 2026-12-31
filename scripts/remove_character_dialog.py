"""
Remove Character Dialog for Gamer Mod Manager
==============================================
Integrated dialog window for removing characters from auto_mod_installer.py
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QLineEdit, QGroupBox, QMessageBox,
                             QListWidget, QListWidgetItem, QCheckBox, QWidget)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from pathlib import Path
import re
import sys
import shutil  # Still needed for rmtree (folder deletion)


class RemoveCharacterDialog(QDialog):
    """Dialog for removing characters from the mod system"""
    
    def __init__(self, parent=None, installer_path=None, game_dir=None, theme=None):
        super().__init__(parent)
        self.installer_path = Path(installer_path) if installer_path else None
        self.game_dir = Path(game_dir) if game_dir else None
        self.theme = theme or {}
        self.characters_data = []
        
        self.setWindowTitle("Remove Character")
        self.setMinimumWidth(700)
        self.setMinimumHeight(600)
        self.setModal(True)
        
        self.setup_ui()
        self.apply_theme()
        self.load_characters()
    
    def setup_ui(self):
        """Setup the dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Header
        header = QLabel("🗑️ Remove Character from Mod System")
        header_font = QFont("Arial", 14, QFont.Weight.Bold)
        header.setFont(header_font)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Warning
        warning = QLabel(
            "⚠️ This will remove the character from auto_mod_installer.py\n"
            "AND permanently delete the character folder and all mods inside it!"
        )
        warning.setWordWrap(True)
        warning.setAlignment(Qt.AlignmentFlag.AlignCenter)
        warning.setStyleSheet("color: #ff9800; font-size: 10pt; font-weight: bold;")
        layout.addWidget(warning)
        
        # Search box
        search_layout = QHBoxLayout()
        search_label = QLabel("🔍 Search:")
        search_label.setFixedWidth(80)
        search_layout.addWidget(search_label)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type to filter characters...")
        self.search_input.textChanged.connect(self.filter_characters)
        search_layout.addWidget(self.search_input)
        
        layout.addLayout(search_layout)
        
        # Character list
        list_group = QGroupBox("Select Character to Remove")
        list_layout = QVBoxLayout(list_group)
        
        self.character_list = QListWidget()
        self.character_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self.character_list.currentItemChanged.connect(self.on_character_selected)
        list_layout.addWidget(self.character_list)
        
        layout.addWidget(list_group)
        
        # Details panel
        details_group = QGroupBox("Character Details")
        details_layout = QVBoxLayout(details_group)
        
        self.details_label = QLabel("No character selected")
        self.details_label.setWordWrap(True)
        self.details_label.setStyleSheet("padding: 10px; font-size: 10pt;")
        details_layout.addWidget(self.details_label)
        
        layout.addWidget(details_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        cancel_btn = QPushButton("✖ Cancel")
        cancel_btn.setFixedWidth(120)
        cancel_btn.setFixedHeight(40)
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        self.remove_btn = QPushButton("🗑️ Remove Character")
        self.remove_btn.setFixedWidth(180)
        self.remove_btn.setFixedHeight(40)
        self.remove_btn.setEnabled(False)
        self.remove_btn.clicked.connect(self.remove_character)
        button_layout.addWidget(self.remove_btn)
        
        layout.addLayout(button_layout)
    
    def apply_theme(self):
        """Apply theme styling"""
        if not self.theme:
            return
        
        bg = self.theme.get('bg', '#1a1a2e')
        fg = self.theme.get('fg', '#eee')
        entry_bg = self.theme.get('entry_bg', '#16213e')
        border = self.theme.get('border', '#0f3460')
        accent = self.theme.get('accent', '#e94560')
        button_bg = self.theme.get('button_bg', '#16213e')
        button_fg = self.theme.get('button_fg', '#eee')
        button_hover = self.theme.get('button_hover', '#0f3460')
        
        self.setStyleSheet(f"""
            QDialog {{
                background-color: {bg};
            }}
            QLabel {{
                color: {fg};
            }}
            QLineEdit {{
                background-color: {entry_bg};
                color: {fg};
                border: 2px solid {border};
                border-radius: 5px;
                padding: 8px;
                font-size: 10pt;
            }}
            QLineEdit:focus {{
                border-color: {accent};
            }}
            QListWidget {{
                background-color: {entry_bg};
                color: {fg};
                border: 2px solid {border};
                border-radius: 5px;
                padding: 5px;
                font-size: 10pt;
            }}
            QListWidget::item {{
                padding: 8px;
                border-radius: 3px;
            }}
            QListWidget::item:selected {{
                background-color: {accent};
                color: white;
            }}
            QListWidget::item:hover {{
                background-color: {button_hover};
            }}
            QPushButton {{
                background-color: {button_bg};
                color: {button_fg};
                border: 2px solid {border};
                border-radius: 5px;
                padding: 8px 16px;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: {button_hover};
                border-color: {accent};
            }}
            QPushButton:disabled {{
                background-color: #2a2a3e;
                color: #666;
                border-color: #333;
            }}
            QCheckBox {{
                color: {fg};
                spacing: 8px;
            }}
            QCheckBox::indicator {{
                width: 18px;
                height: 18px;
                border: 2px solid {border};
                border-radius: 3px;
                background-color: {entry_bg};
            }}
            QCheckBox::indicator:checked {{
                background-color: {accent};
                border-color: {accent};
            }}
            QGroupBox {{
                border: 2px solid {border};
                border-radius: 8px;
                margin-top: 10px;
                padding-top: 15px;
                font-weight: bold;
                color: {accent};
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 15px;
                padding: 0 5px;
            }}
        """)
    
    def load_characters(self):
        """Load characters from auto_mod_installer.py safely"""

        if not self.installer_path or not self.installer_path.exists():
            QMessageBox.critical(
                self,
                "Installer Not Found",
                "Please select a valid auto_mod_installer.py file"
            )
            self.reject()
            return

        try:
            # ---- Read installer file ----
            with open(self.installer_path, "r", encoding="utf-8") as f:
                content = f.read()

            # ---- Execute in isolated namespace ----
            # The installer imports helpers that sit next to it in the scripts folder
            scripts_dir = str(self.installer_path.parent)
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)

            sandbox = {"__name__": "installer_data", "__file__": str(self.installer_path)}
            exec(compile(content, str(self.installer_path), "exec"), sandbox)

            DEST_CHARACTER_FOLDERS = sandbox.get("DEST_CHARACTER_FOLDERS")
            ALIASES = sandbox.get("ALIASES")
            fetch_func = sandbox.get("fetch_character_vb_hashes")
            if callable(fetch_func):
                vbpos_hashes = fetch_func()
            else:
                vbpos_hashes = {}

            # ---- Validate ----
            if not isinstance(DEST_CHARACTER_FOLDERS, list):
                raise ValueError("DEST_CHARACTER_FOLDERS is missing or not a list")

            if not isinstance(ALIASES, dict):
                ALIASES = {}

            if not isinstance(vbpos_hashes, dict):
                vbpos_hashes = {}

            # ---- Build character data ----
            self.characters_data = []
            for char in sorted(DEST_CHARACTER_FOLDERS):
                # ALIASES keys are normalised (no spaces), so "kuki shinobu" must be looked up as "kukishinobu"
                display_name = ALIASES.get(self._norm(char), "Unknown")
                # Hash keys are CamelCase ("KukiShinobu"): match them case- and space-insensitively
                hashes_by_norm = {self._norm(k): v for k, v in vbpos_hashes.items()}
                hash_list = hashes_by_norm.get(self._norm(display_name), [])
                if isinstance(hash_list, list) and hash_list:
                    hash_display = ", ".join(hash_list)
                else:
                    hash_list = []
                    hash_display = "Unknown"

                # ---- Folder existence check ----
                folder_exists = False
                folder_path = None

                if self.game_dir:
                    char_lower = char.lower()

                    for item in self.game_dir.iterdir():
                        if not item.is_dir():
                            continue

                        name = item.name.lower()
                        if name == char_lower or name == f"disabled{char_lower}":
                            folder_exists = True
                            folder_path = item
                            break

                self.characters_data.append({
                    "name": char,
                    "alias": display_name,
                    "alias_key": display_name if display_name != "Unknown" else None,
                    "alias_value": char,
                    "hash": hash_display,
                    "hash_list": hash_list,
                    "folder_exists": folder_exists,
                    "folder_path": folder_path
                })

            self.populate_character_list()

        except Exception as e:
            QMessageBox.critical(
                self,
                "Error",
                f"Failed to load characters:\n{e}"
            )
            self.reject()
    
    def populate_character_list(self, filter_text=""):
        """Populate the character list widget"""
        self.character_list.clear()
        
        for char_data in self.characters_data:
            # Filter
            if filter_text:
                if (filter_text.lower() not in char_data['name'].lower() and
                    filter_text.lower() not in char_data['alias'].lower()):
                    continue
            
            # Create item
            display_text = f"{char_data['name']}"
            if char_data['alias'] != "Unknown":
                display_text += f" ({char_data['alias']})"
            
            if char_data['folder_exists']:
                display_text += " 📁"
            
            item = QListWidgetItem(display_text)
            item.setData(Qt.ItemDataRole.UserRole, char_data)
            self.character_list.addItem(item)
    
    def filter_characters(self, text):
        """Filter character list based on search text"""
        self.populate_character_list(text)
    
    def on_character_selected(self, current, previous):
        """Update details when a character is selected"""
        if not current:
            self.details_label.setText("No character selected")
            self.remove_btn.setEnabled(False)
            return
        
        char_data = current.data(Qt.ItemDataRole.UserRole)
        
        details = f"<b>Character Name:</b> {char_data['name']}<br>"
        details += f"<b>Alias:</b> {char_data['alias'].title()}<br>"
        details += f"<b>Hash:</b> {char_data['hash']}<br>"
        
        if char_data['folder_exists']:
            folder_path = char_data.get('folder_path') or self.game_dir / char_data['name']
            details += f"<br><b>Folder:</b> {folder_path}<br>"
            details += f"<span style='color: #4caf50;'>✓ Folder exists</span>"
        else:
            details += f"<br><span style='color: #888;'>Folder does not exist</span>"
        
        self.details_label.setText(details)
        self.remove_btn.setEnabled(True)
    
    def remove_character(self):
        """Process removing the character"""
        current_item = self.character_list.currentItem()
        if not current_item:
            return
        
        char_data = current_item.data(Qt.ItemDataRole.UserRole)
        char_name = char_data['name']
        alias_key = char_data.get('alias_key')  # The key from ALIASES dict
        alias_value = char_data.get('alias_value')  # The value for hash lookup
        char_hash = char_data['hash']  # Display string
        char_hash_list = char_data.get('hash_list', [])  # Actual list
        
        # Build confirmation message
        msg = (
            f"Remove '{char_name}' from the mod system?\n\n"
            f"This will remove:\n"
        )
        
        # Only show items that exist
        msg += f"  • '{char_name}' from DEST_CHARACTER_FOLDERS\n"
        
        if alias_key:
            msg += f"  • '{alias_key}' from ALIASES\n"
        else:
            msg += f"  • (No alias found in ALIASES)\n"
        
        if char_hash != "Unknown":
            hash_count = len(char_hash_list)
            if hash_count > 1:
                msg += f"  • {hash_count} hashes from vbpos_hashes:\n"
                msg += f"    {char_hash}\n"
            else:
                msg += f"  • Hash '{char_hash}' from vbpos_hashes\n"
        else:
            msg += f"  • (No hash found in vbpos_hashes)\n"
        
        # Always mention folder deletion
        if char_data['folder_exists']:
            folder_path = char_data.get('folder_path') or self.game_dir / char_name
            msg += f"\n⚠️ WARNING: This will also DELETE the folder:\n{folder_path}\n"
            msg += "ALL MODS in this folder will be permanently lost!\n"
        else:
            msg += "\n(Folder does not exist, so nothing to delete.)\n"
        
        reply = QMessageBox.question(
            self,
            "Confirm Removal",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        # Process removal
        try:
            # Read file (no backup creation)
            with open(self.installer_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            changes = []
            
            # Remove from DEST_CHARACTER_FOLDERS
            content, success = self.remove_from_dest_character_folders(content, char_name)
            if success:
                changes.append("DEST_CHARACTER_FOLDERS")
            
            removed_keys = set()
            if alias_key:
                content, success, removed_keys = self.remove_from_aliases(content, char_name)
                if success:
                    changes.append("ALIASES")
            
            # Remove from vbpos_hashes: the character's own key plus every alias key that pointed at it
            if alias_key and alias_key != "Unknown":
                content, success = self.remove_from_vbpos_hashes(content, removed_keys | {alias_key, char_name})
                if success:
                    changes.append("vbpos_hashes")
            
            # Write changes
            if changes:
                with open(self.installer_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            # Always delete folder if it exists
            folder_deleted = False
            if char_data['folder_exists']:
                folder_path = char_data.get('folder_path') or self.game_dir / char_name
                try:
                    shutil.rmtree(folder_path)
                    folder_deleted = True
                except Exception as e:
                    QMessageBox.warning(self, "Folder Deletion Failed", 
                                    f"Could not delete folder:\n{e}\n\nCharacter was removed from installer.")
            
            # Success message
            success_msg = f"Character '{char_name}' removed successfully!\n\n"
            if changes:
                success_msg += f"Updated: {', '.join(changes)}\n"
            if folder_deleted:
                success_msg += f"\nFolder deleted: {folder_path}"
            
            QMessageBox.information(self, "Success", success_msg)
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to remove character:\n{e}")
    
    @staticmethod
    def remove_from_dest_character_folders(content, char_name):
        """Remove character from DEST_CHARACTER_FOLDERS"""
        pattern = r"(DEST_CHARACTER_FOLDERS = \[)(.*?)(\])"
        match = re.search(pattern, content, re.DOTALL)
        
        if not match:
            return content, False
        
        entries = [e.strip().strip("'\"") for e in match.group(2).split(",") if e.strip()]
        
        if char_name not in entries:
            return content, False
        
        entries.remove(char_name)
        
        formatted_entries = []
        for i in range(0, len(entries), 4):
            line_entries = entries[i:i+4]
            formatted_line = ", ".join(f"'{e}'" for e in line_entries)
            formatted_entries.append(f"    {formatted_line}")
        
        new_list = "DEST_CHARACTER_FOLDERS = [\n" + ",\n".join(formatted_entries) + "\n]"
        new_content = content[:match.start()] + new_list + content[match.end():]
        return new_content, True
    
    @staticmethod
    def _norm(name):
        """Same normalisation as auto_mod_installer.normalize()."""
        return name.replace(" ", "").replace("_", "").lower()

    @staticmethod
    def remove_from_aliases(content, char_name):
        """Remove only this character's "Key": "value" pairs from ALIASES.
        ALIASES keeps several characters on one line, so the old "drop every line that mentions it" also
        removed neighbours (removing Lynette deleted Layla, Lisa and LisaStudent). Returns
        (content, removed, removed_keys)."""
        match = re.search(r"(ALIASES = \{)(.*?)(\})", content, re.DOTALL)
        if not match:
            return content, False, set()
        target = RemoveCharacterDialog._norm(char_name)
        removed_keys = set()
        def drop(m):
            if RemoveCharacterDialog._norm(m.group(2)) == target or RemoveCharacterDialog._norm(m.group(1)) == target:
                removed_keys.add(RemoveCharacterDialog._norm(m.group(1)))
                return ""
            return m.group(0)
        body = re.sub(r'"([^"]*)"\s*:\s*"([^"]*)"\s*,?[ \t]*', drop, match.group(2))
        if not removed_keys:
            return content, False, set()
        body = "\n".join(l for l in body.split("\n") if l.strip())          # drop lines left empty
        new_content = content[:match.start()] + f"ALIASES = {{\n{body}\n}}" + content[match.end():]
        return new_content, True, removed_keys

    @staticmethod
    def remove_from_vbpos_hashes(content, names):
        """Remove the vbpos_hashes entries whose key matches any of names (case/space-insensitive).
        The old exact-case test never matched the lower-case alias it was given, so hashes were never removed."""
        if isinstance(names, str):
            names = {names}
        targets = {RemoveCharacterDialog._norm(n) for n in names}
        pattern = r"(def fetch_character_vb_hashes\(\):.*?vbpos_hashes = \{)(.*?)(\n    \})"
        match = re.search(pattern, content, re.DOTALL)
        if not match:
            return content, False
        new_lines, found = [], False
        for line in match.group(2).split('\n'):
            m = re.match(r'\s*["\']([^"\']+)["\']\s*:', line)
            if m and RemoveCharacterDialog._norm(m.group(1)) in targets:
                found = True
                continue
            if line.strip():
                new_lines.append(line)
        if not found:
            return content, False
        new_content = content[:match.start(2)] + "\n" + "\n".join(new_lines) + content[match.end(2):]
        return new_content, True


# Integration function for the main GUI
def show_remove_character_dialog(parent, installer_path=None, game_dir=None, theme=None):
    """
    Show the remove character dialog
    
    Args:
        parent: Parent window
        installer_path: Path to auto_mod_installer.py
        game_dir: skin mods folder (holds the character folders)
        theme: Theme dictionary from ThemeManager
    
    Returns:
        True if character was removed, False otherwise
    """
    dialog = RemoveCharacterDialog(parent, installer_path, game_dir, theme)
    return dialog.exec() == QDialog.DialogCode.Accepted