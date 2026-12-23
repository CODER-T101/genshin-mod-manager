"""
Add New Character Dialog for Gamer Mod Manager
==============================================
Integrated dialog window for adding new characters to auto_mod_installer.py
"""

from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QLineEdit, QGroupBox, QMessageBox,
                             QFileDialog, QFormLayout, QWidget, QComboBox)
from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from pathlib import Path
import re
import shutil

try:
    from scripts import hash_lookup
except ImportError:
    try:
        import hash_lookup
    except ImportError:
        hash_lookup = None


class _HashLookup(QThread):
    """Looks the hash up off the UI thread: GIMI database first, then the mods already on disk."""
    done = pyqtSignal(str, str, list)          # (name asked for, source, [(label, hash)])
    _live = set()                              # keep running threads alive if the dialog closes

    def __init__(self, name, local_folder):
        super().__init__()
        self.name, self.local_folder = name, local_folder
        _HashLookup._live.add(self)
        self.finished.connect(lambda: _HashLookup._live.discard(self))

    def run(self):
        source, found = "none", []
        try:
            found = hash_lookup.find_online(self.name)
            source = "online" if found else "none"
        except Exception:
            source = "offline"
        if not found and self.local_folder:
            try:
                found = hash_lookup.find_local(self.local_folder)
                if found:
                    source = "local"
            except Exception:
                pass
        self.done.emit(self.name, source, found)


try:                                   # element / rarity table lives next to Manager_GUI.py
    import character_info
except ImportError:
    character_info = None


class AddCharacterDialog(QDialog):
    """Dialog for adding new characters to the mod system"""
    
    def __init__(self, parent=None, installer_path=None, game_dir=None, theme=None, save_category=None):
        super().__init__(parent)
        self.save_category = save_category     # callback(folder_name, element, rarity) -> stores it for the filters
        self.category_manually_edited = False
        self._hash_autofilled = False           # True while the hash box holds what the lookup put there
        self._setting_hash = False
        self._lookup_thread = None
        self.installer_path = Path(installer_path) if installer_path else None
        self.game_dir = Path(game_dir) if game_dir else None
        self.theme = theme or {}
        self.alias_manually_edited = False  # Track if user manually edited alias
        
        self.setWindowTitle("Add New Character")
        self.setMinimumWidth(600)
        self.setModal(True)
        
        self.setup_ui()
        self.apply_theme()
    
    def setup_ui(self):
        """Setup the dialog UI"""
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Header
        header = QLabel("🎮 Add New Character to Mod System")
        header_font = QFont("Arial", 14, QFont.Weight.Bold)
        header.setFont(header_font)
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(header)
        
        # Instruction
        instruction = QLabel(
            "Add a new character to the auto mod installer.\n"
            "This will update the installer and create the character folder."
        )
        instruction.setWordWrap(True)
        instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instruction.setStyleSheet("color: #aaa; font-size: 10pt;")
        layout.addWidget(instruction)
        
        # Form group
        form_group = QGroupBox("Character Information")
        form_layout = QFormLayout(form_group)
        form_layout.setSpacing(15)
        form_layout.setContentsMargins(20, 20, 20, 20)
        
        # Character name input
        self.char_name_input = QLineEdit()
        self.char_name_input.setPlaceholderText("e.g., clorinde, neuvillette")
        self.char_name_input.textChanged.connect(self.on_char_name_changed)
        form_layout.addRow("Character Name:", self.char_name_input)
        
        # Auto-normalized preview
        self.normalized_label = QLabel("(will be: )")
        self.normalized_label.setStyleSheet("color: #888; font-size: 9pt; font-style: italic;")
        form_layout.addRow("", self.normalized_label)
        
        # Alias name input
        self.alias_input = QLineEdit()
        self.alias_input.setPlaceholderText("e.g., Clorinde, Neuvillette")
        self.alias_input.textChanged.connect(self.on_alias_changed)
        form_layout.addRow("Display/Alias Name:", self.alias_input)

        # Element + rarity (used by the character filters); filled in for known characters
        self.element_combo = QComboBox()
        self.rarity_combo = QComboBox()
        self.element_combo.addItem("Not set", None)
        self.rarity_combo.addItem("Not set", None)
        if character_info is not None:
            from PyQt6.QtGui import QPixmap, QPainter, QColor, QIcon
            for el in character_info.ELEMENTS:
                pm = QPixmap(14, 14)
                pm.fill(Qt.GlobalColor.transparent)
                pp = QPainter(pm)
                pp.setRenderHint(QPainter.RenderHint.Antialiasing)
                pp.setPen(Qt.PenStyle.NoPen)
                pp.setBrush(QColor(character_info.ELEMENT_COLORS[el]))
                pp.drawEllipse(2, 2, 10, 10)
                pp.end()
                self.element_combo.addItem(QIcon(pm), el, el)
            self.rarity_combo.addItem("5\u2605", 5)
            self.rarity_combo.addItem("4\u2605", 4)
        self.element_combo.activated.connect(self._on_category_picked)
        self.rarity_combo.activated.connect(self._on_category_picked)
        cat_widget = QWidget()
        cat_layout = QHBoxLayout(cat_widget)
        cat_layout.setContentsMargins(0, 0, 0, 0)
        cat_layout.addWidget(self.element_combo, 1)
        cat_layout.addWidget(self.rarity_combo, 1)
        cat_widget.setToolTip("Used by the Pyro / Hydro / 5\u2605 ... filters above the character list.\n"
                              "Filled in automatically for characters the app already knows.")
        form_layout.addRow("Element / Rarity:", cat_widget)
        if character_info is None:
            cat_widget.setVisible(False)
            form_layout.labelForField(cat_widget).setVisible(False)
        
        # Hash input (supports multiple hashes)
        hash_layout = QHBoxLayout()
        self.hash_input = QLineEdit()
        self.hash_input.setPlaceholderText("Comma-separated (e.g., 07f8ad68, a1b2c3d4)")
        self.hash_input.textChanged.connect(self.validate_hash_input)
        self.hash_input.textEdited.connect(self._on_hash_typed)
        hash_layout.addWidget(self.hash_input)

        self.find_hash_btn = QPushButton("🔎 Find")
        self.find_hash_btn.setToolTip("Look the hash up automatically\n"
                                      "(online hash database, then the mods already in this character's folder)")
        self.find_hash_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.find_hash_btn.clicked.connect(lambda: self.lookup_hash(force=True))
        self.find_hash_btn.setVisible(hash_lookup is not None)
        hash_layout.addWidget(self.find_hash_btn)
        self._lookup_timer = QTimer(self)
        self._lookup_timer.setSingleShot(True)
        self._lookup_timer.setInterval(900)          # wait until the user stops typing the name
        self._lookup_timer.timeout.connect(self.lookup_hash)
        
        # Was a plain QLabel, so clicking the ❓ did nothing (and "✅ 2" was clipped at 30 px).
        self.hash_status = QPushButton("❓")
        self.hash_status.setObjectName("hashStatus")
        self.hash_status.setMinimumWidth(56)
        self.hash_status.setCursor(Qt.CursorShape.PointingHandCursor)
        self.hash_status.setToolTip("What is this? Click for help")
        self.hash_status.clicked.connect(self.show_hash_help)
        hash_layout.addWidget(self.hash_status)
        hash_layout.setContentsMargins(0, 0, 0, 0)
        
        hash_widget = QWidget()
        hash_widget.setLayout(hash_layout)
        form_layout.addRow("VB Position Hash(es):", hash_widget)
        
        # Hash help text
        hash_help = QLabel("💡 Filled in automatically when you type a name · click ❓ for help")
        hash_help.setStyleSheet("color: #888; font-size: 9pt; font-style: italic;")
        hash_help.setWordWrap(True)
        self.hash_help = hash_help
        form_layout.addRow("", hash_help)
        
        # Skin mods folder (where the character folders live)
        dir_layout = QHBoxLayout()
        self.game_dir_input = QLineEdit()
        if self.game_dir:
            self.game_dir_input.setText(str(self.game_dir))
        self.game_dir_input.setPlaceholderText("Leave empty to skip folder creation")
        dir_layout.addWidget(self.game_dir_input)
        
        browse_btn = QPushButton("📂 Browse")
        browse_btn.setFixedWidth(100)
        browse_btn.clicked.connect(self.browse_game_dir)
        dir_layout.addWidget(browse_btn)
        
        dir_layout.setContentsMargins(0, 0, 0, 0)
        dir_widget = QWidget()                 # was a QLabel: it sized to its empty text, hiding the field
        dir_widget.setLayout(dir_layout)
        form_layout.addRow("Skin Mods Folder:", dir_widget)
        
        layout.addWidget(form_group)
        
        # Installer path section
        installer_group = QGroupBox("Auto Installer Location")
        installer_layout = QVBoxLayout(installer_group)
        
        installer_path_layout = QHBoxLayout()
        self.installer_path_input = QLineEdit()
        if self.installer_path:
            self.installer_path_input.setText(str(self.installer_path))
        self.installer_path_input.setReadOnly(True)
        installer_path_layout.addWidget(self.installer_path_input)
        
        installer_browse_btn = QPushButton("📁 Browse")
        installer_browse_btn.setFixedWidth(100)
        installer_browse_btn.clicked.connect(self.browse_installer)
        installer_path_layout.addWidget(installer_browse_btn)
        
        installer_layout.addLayout(installer_path_layout)
        layout.addWidget(installer_group)
        
        # Buttons
        button_layout = QHBoxLayout()
        button_layout.addStretch()
        
        cancel_btn = QPushButton("✖ Cancel")
        cancel_btn.setFixedWidth(120)
        cancel_btn.setFixedHeight(40)
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)
        
        self.add_btn = QPushButton("✓ Add Character")
        self.add_btn.setFixedWidth(150)
        self.add_btn.setFixedHeight(40)
        self.add_btn.clicked.connect(self.add_character)
        button_layout.addWidget(self.add_btn)
        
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
            QLineEdit:read-only {{
                background-color: #2a2a3e;
                color: #888;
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
            QPushButton#hashStatus {{
                padding: 6px 8px;
                font-size: 11pt;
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
    
    def _on_category_picked(self, _index=None):
        self.category_manually_edited = True

    def _prefill_category(self, name):
        """Known character -> pick its element and rarity (until the user chooses something themselves)."""
        if character_info is None or self.category_manually_edited:
            return
        element, rarity = character_info.lookup(name)
        self.element_combo.setCurrentIndex(max(0, self.element_combo.findData(element)) if element else 0)
        self.rarity_combo.setCurrentIndex(max(0, self.rarity_combo.findData(rarity)) if rarity else 0)

    def on_char_name_changed(self, text):
        """Update normalized preview when character name changes"""
        normalized = self.normalize_character_name(text)
        self.normalized_label.setText(f"(will be: {normalized})")
        self._prefill_category(normalized)
        if hash_lookup is not None and (not self.hash_input.text().strip() or self._hash_autofilled):
            self._lookup_timer.start()
        
        # Auto-fill alias only if user hasn't manually edited it
        if not self.alias_manually_edited and text:
            suggested_alias = text.upper()
            
            # Temporarily disconnect to avoid triggering manual edit flag
            self.alias_input.textChanged.disconnect(self.on_alias_changed)
            self.alias_input.setText(suggested_alias)
            self.alias_input.textChanged.connect(self.on_alias_changed)
    
    # ── automatic hash lookup ───────────────────────────────────────────
    def _on_hash_typed(self, _text):
        self._hash_autofilled = False            # the user's own input is never overwritten

    def _set_hint(self, text, color="#888"):
        self.hash_help.setText(text)
        self.hash_help.setStyleSheet(f"color: {color}; font-size: 9pt; font-style: italic;")

    def lookup_hash(self, force=False):
        if hash_lookup is None:
            return
        name = self.normalize_character_name(self.char_name_input.text())
        if not name:
            if force:
                self._set_hint("Type the character's name first.", "#f0a84a")
            return
        if not force and self.hash_input.text().strip() and not self._hash_autofilled:
            return
        game_dir = self.game_dir_input.text().strip() if hasattr(self, "game_dir_input") else ""
        local = str(Path(game_dir) / name) if game_dir else None
        self._set_hint(f"🔎 Looking up the hash for '{name}'…")
        self.find_hash_btn.setEnabled(False)
        t = _HashLookup(name, local)
        t.done.connect(self._on_lookup_done)
        self._lookup_thread = t
        t.start()

    def _on_lookup_done(self, name, source, found):
        try:
            self.find_hash_btn.setEnabled(True)
        except RuntimeError:                      # dialog already closed
            return
        if name != self.normalize_character_name(self.char_name_input.text()):
            return                                # the name changed meanwhile; a newer lookup follows
        if not found:
            msg = {"offline": "Couldn't reach the online hash database and found no mods for this name on disk.",
                   }.get(source, f"No hash found for '{name}'.")
            self._set_hint(f"❌ {msg} Enter it by hand: click ❓ to see how.", "#f0a84a")
            return
        if self.hash_input.text().strip() and not self._hash_autofilled and \
                QMessageBox.question(self, "Replace hash?",
                                     "Replace what you typed with the hash that was found?\n\n"
                                     + "\n".join(f"{h}  ({label})" for label, h in found)) != QMessageBox.StandardButton.Yes:
            return
        hashes = []
        for _, h in found:
            if h not in hashes:
                hashes.append(h)
        self.hash_input.setText(", ".join(hashes))
        self._hash_autofilled = True
        where = {"online": "the online hash database", "local": "the mods already in this character's folder"}[source]
        labels = sorted({label for label, _ in found})
        extra = f" ({', '.join(labels)})" if source == "online" and len(labels) > 1 else ""
        self._set_hint(f"✅ Found {len(hashes)} hash{'es' if len(hashes) > 1 else ''} in {where}{extra}.", "#4caf50")

    def on_alias_changed(self, text):
        """Track when user manually edits the alias field AND auto-uppercase"""
        self.alias_manually_edited = True
        
        # Auto-uppercase: ALL CAPS
        upper_text = text.upper()
        if text != upper_text:
            self.alias_input.blockSignals(True)
            cursor_pos = self.alias_input.cursorPosition()
            self.alias_input.setText(upper_text)
            self.alias_input.setCursorPosition(cursor_pos)
            self.alias_input.blockSignals(False)
    
    def validate_hash_input(self, text):
        """Validate hash input in real-time (supports multiple hashes)"""
        if not text:
            self.hash_status.setText("❓")
            self.hash_status.setStyleSheet("")
            self.hash_status.setToolTip("What is this? Click for help")
            return
        
        # Parse comma-separated hashes
        hashes = [h.strip() for h in text.split(',') if h.strip()]
        
        if not hashes:
            self.hash_status.setText("❓")
            self.hash_status.setStyleSheet("")
            return
        self.hash_status.setToolTip("Click for details")
        
        # Check if all are valid
        all_valid = all(self.validate_hash(h) for h in hashes)
        all_complete = all(len(h) == 8 for h in hashes)
        
        if not all_complete:
            self.hash_status.setText(f"⏳ {len(hashes)}")
            self.hash_status.setStyleSheet("color: orange;")
        elif all_valid:
            self.hash_status.setText(f"✅ {len(hashes)}")
            self.hash_status.setStyleSheet("color: #4caf50;")
        else:
            self.hash_status.setText("❌")
            self.hash_status.setStyleSheet("color: #f44336;")
    
    # ── hash help / helpers ──────────────────────────────────────────────
    def _hash_report(self):
        """Human-readable check of what is in the hash box."""
        hashes = [h.strip() for h in self.hash_input.text().split(',') if h.strip()]
        if not hashes:
            return "Nothing entered yet."
        lines = []
        known = self._known_hashes()
        for h in hashes:
            if len(h) != 8:
                lines.append(f"⏳ {h} — needs 8 characters (has {len(h)})")
            elif not self.validate_hash(h):
                lines.append(f"❌ {h} — only 0-9 and a-f are allowed")
            elif h.lower() in known:
                lines.append(f"⚠️ {h} — already used by '{known[h.lower()]}'")
            else:
                lines.append(f"✅ {h}")
        return "\n".join(lines)

    def show_hash_help(self):
        QMessageBox.information(
            self, "What is the hash?",
            "It's a short code that tells the installer which character a mod is for.\n\n"
            "Usually you don't need to do anything: after you type the name, the hash is looked up "
            "in the public GIMI hash database (or in the mods already in that character's folder) and filled in. "
            "Click 🔎 Find to look again.\n\n"
            "By hand: open any mod for this character, open its .ini file, "
            "find the section with \"Position\" in its name and copy the 8-letter code after \"hash =\".\n\n"
            "Example:\n"
            "    [TextureOverrideKleePosition]\n"
            "    hash = 0c96c6d3\n\n"
            "More than one? Separate them with commas.\n\n"
            "Your input:\n" + self._hash_report())

    def _known_hashes(self):
        """{hash: character} already registered in auto_mod_installer.py (to warn about duplicates)."""
        try:
            content = Path(self.installer_path_input.text() or self.installer_path).read_text(
                encoding="utf-8", errors="replace")
            body = re.search(r"vbpos_hashes = \{(.*?)\n    \}", content, re.DOTALL).group(1)
        except Exception:
            return {}
        known = {}
        for name, values in re.findall(r'["\']([^"\']+)["\']\s*:\s*\[([^\]]*)\]', body):
            for h in re.findall(r'["\']([0-9a-fA-F]{8})["\']', values):
                known.setdefault(h.lower(), name)
        return known

    def browse_game_dir(self):
        """Browse for the skin mods folder"""
        current = self.game_dir_input.text()
        directory = QFileDialog.getExistingDirectory(
            self,
            "Select Skin Mods Folder",
            current if current else str(Path.home())
        )
        if directory:
            self.game_dir_input.setText(directory)
    
    def browse_installer(self):
        """Browse for auto_mod_installer.py"""
        current = self.installer_path_input.text()
        start_dir = str(Path(current).parent) if current else str(Path(__file__).parent)
        
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select auto_mod_installer.py",
            start_dir,
            "Python Files (*.py);;All Files (*)"
        )
        if file_path:
            self.installer_path_input.setText(file_path)
            self.installer_path = Path(file_path)
    
    @staticmethod
    def normalize_character_name(name):
        """Normalize character name (lowercase, no spaces/underscores)"""
        return name.lower().replace(" ", "").replace("_", "")
    
    @staticmethod
    def validate_hash(hash_value):
        """Validate that hash is 8 hexadecimal characters"""
        if len(hash_value) != 8:
            return False
        try:
            int(hash_value, 16)
            return True
        except ValueError:
            return False
    
    def add_character(self):
        """Process adding the character"""
        char_name = self.char_name_input.text().strip()
        alias_name = self.alias_input.text().strip()
        alias_name = alias_name.upper()
        game_dir = self.game_dir_input.text().strip()
        
        if not char_name:
            QMessageBox.warning(self, "Missing Input", "Please enter a character name")
            self.char_name_input.setFocus()
            return
        
        if not alias_name:
            QMessageBox.warning(self, "Missing Input", "Please enter an alias/display name")
            self.alias_input.setFocus()
            return
        
        # Parse and validate hashes
        char_hashes_raw = self.hash_input.text().strip().lower()
        char_hashes = [h.strip() for h in char_hashes_raw.split(',') if h.strip()]
        
        if not char_hashes:
            QMessageBox.warning(self, "Missing Input", "Please enter at least one VB position hash")
            self.hash_input.setFocus()
            return
        
        # Validate all hashes
        invalid_hashes = [h for h in char_hashes if not self.validate_hash(h)]
        if invalid_hashes:
            QMessageBox.warning(self, "Invalid Hash", 
                              f"These hashes are invalid: {', '.join(invalid_hashes)}\n\n"
                              "Each hash must be exactly 8 hexadecimal characters (0-9, a-f)")
            self.hash_input.setFocus()
            return
        
        if not self.installer_path or not self.installer_path.exists():
            QMessageBox.critical(self, "Installer Not Found", 
                               "Please select a valid auto_mod_installer.py file")
            return
        
        # Normalize character name
        char_name = self.normalize_character_name(char_name)

        element = self.element_combo.currentData()
        rarity = self.rarity_combo.currentData()
        rarity_text = f"{rarity}\u2605" if rarity else "not set"
        msg = (
            f"Add this character to the mod system?\n\n"
            f"Character: {char_name}\n"
            f"Alias: {alias_name}\n"
            f"Hash(es): {', '.join(char_hashes)}\n"
            f"Element / rarity: {element or 'not set'} / {rarity_text}\n"
        )
        if game_dir:
            msg += f"\nFolder will be created at:\n{Path(game_dir) / char_name}"
        
        reply = QMessageBox.question(
            self,
            "Confirm Addition",
            msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return
        
        # Process
        try:
            # Read file (no backup creation)
            with open(self.installer_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            changes = []

            content, success = self.add_to_dest_character_folders(content, char_name)
            if success:
                changes.append("DEST_CHARACTER_FOLDERS")

            # Entries that already own these hashes but point to "???" (e.g. "KamisatoAyato": "???",
            # "ShenheFrostFlower": "???") now point to this folder, whatever their key is called.
            content, filled = self.fill_placeholders_by_hash(content, char_hashes, char_name)
            if filled:
                changes.append("ALIASES (" + ", ".join(filled) + ")")
            
            # Update ALIASES
            content, success = self.add_to_aliases(content, char_name, alias_name)
            if success:
                changes.append("ALIASES")

            new_hashes = [h for h in char_hashes if h not in self._hash_owners(content)]
            if new_hashes:                       # hashes that are already registered aren't added twice
                content, success = self.add_to_vbpos_hashes(content, new_hashes, alias_name)
                if success:
                    changes.append("vbpos_hashes")
            
            # Write changes
            if changes:
                with open(self.installer_path, 'w', encoding='utf-8') as f:
                    f.write(content)
            
            # Create character folder and default INI file
            folder_created = False
            ini_created = False

            if game_dir:
                folder_path = Path(game_dir) / char_name
                folder_path.mkdir(parents=True, exist_ok=True)
                folder_created = True

                # Create the default INI file without overwriting an existing one
                ini_path = folder_path / f"Master{char_name}.ini"

                if not ini_path.exists():
                    # Skin-number pop-up ("<Name> 3") shown whenever the skin changes.
                    # Must sit BEFORE [KeySwap]: the installer rewrites $swapvar lines after it.
                    shown_name = " ".join(w.capitalize() for w in char_name.replace("_", " ").split())
                    shown_name = shown_name.encode("ascii", "replace").decode()
                    slot_lines = ["; Slot pop-up: shows the skin number when it changes",
                                  "[CommandListSlotNotice]",
                                  "if $active == 1 && $shownslot != $swapvar",
                                  "    $shownslot = $swapvar"]
                    for i in range(100):
                        slot_lines.append(f"    {'if' if i == 0 else 'else if'} $swapvar == {i}")
                        slot_lines.append(f"        pre Resource\\ShaderFixes\\help.ini\\Notification = ResourceSlotNotice{i}")
                    slot_lines += ["    endif",
                                   "    pre run = CustomShader\\ShaderFixes\\help.ini\\FormatText",
                                   "    pre $\\ShaderFixes\\help.ini\\notification_timeout = time + 3.0",
                                   "endif", ""]
                    for i in range(100):
                        label = f"{shown_name} {i}" + (" (original)" if i == 0 else "")
                        slot_lines += [f"[ResourceSlotNotice{i}]", "type = Buffer", f'data = "{label}"', ""]
                    slot_block = "\n".join(slot_lines) + "\n"

                    ini_content = (
                        f"; Merged Mod:\n\n"
                        f"namespace = {char_name}\\Master\n"
                        f"; Constants ---------------------------\n\n"
                        f"[Constants]\n"
                        f"global persist $swapvar = 0\n"
                        f"global $active\n"
                        f"global $creditinfo = 0\n"
                        f"global $shownslot = -1\n\n"
                        f"{slot_block}"
                        f"[KeySwap]\n"
                        f"condition = $active == 1\n"
                        f"key = ]\n"
                        f"back = [\n"
                        f"type = cycle\n"
                        f"$swapvar = 0\n"
                        f"$creditinfo = 0\n\n"
                        f"[Present]\n"
                        f"run = CommandListSlotNotice\n"
                        f"post $active = 0\n"
                        f"; Overrides ---------------------------\n\n"
                        f"[TextureOverride{char_name}Position]\n"
                        f"hash = {char_hashes[0]}\n"
                        f"$active = 1\n"
                    )

                    ini_path.write_text(ini_content, encoding="utf-8")
                    ini_created = True

            
            # Element / rarity for the filters: only stored when it differs from the built-in table
            category_saved = False
            if self.save_category is not None and character_info is not None:
                if (element, rarity) != character_info.lookup(char_name):
                    try:
                        self.save_category(char_name, element, rarity)
                        category_saved = True
                    except Exception as e:
                        print(f"Couldn't save element/rarity: {e}")

            # Success message
            success_msg = f"Character '{char_name}' added successfully!\n\n"
            if changes:
                success_msg += f"Updated: {', '.join(changes)}\n"
            if folder_created:
                success_msg += f"\nFolder created: {folder_path}"
            if ini_created:
                success_msg += f"\nINI file created: {ini_path}"
            if category_saved:
                success_msg += f"\nElement / rarity saved for the character filters."
            
            QMessageBox.information(self, "Success", success_msg)
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to add character:\n{e}")
    
    @staticmethod
    def _hash_owners(content):
        """{hash: key in vbpos_hashes}."""
        m = re.search(r"vbpos_hashes = \{(.*?)\n    \}", content, re.DOTALL)
        owners = {}
        if m:
            for name, values in re.findall(r'["\']([^"\']+)["\']\s*:\s*\[([^\]]*)\]', m.group(1)):
                for h in re.findall(r'["\']([0-9a-fA-F]{8})["\']', values):
                    owners.setdefault(h.lower(), name)
        return owners

    @classmethod
    def fill_placeholders_by_hash(cls, content, char_hashes, char_name):
        """Point every ALIASES entry whose vbpos key owns one of char_hashes and is still "???" to char_name."""
        owners = cls._hash_owners(content)
        keys = []
        for h in char_hashes:
            k = owners.get(h.lower())
            if k and k not in keys:
                keys.append(k)
        match = re.search(r"(ALIASES = \{)(.*?)(\})", content, re.DOTALL)
        if not keys or not match:
            return content, []
        body, filled = match.group(2), []
        for k in keys:
            pat = re.compile(r'(["\']' + re.escape(k) + r'["\']\s*:\s*)["\']\?\?\?["\']', re.IGNORECASE)
            body, n = pat.subn(lambda mm: mm.group(1) + f'"{char_name}"', body)
            if n:
                filled.append(k)
        if not filled:
            return content, []
        return content[:match.start(2)] + body + content[match.end(2):], filled

    @staticmethod
    def add_to_dest_character_folders(content, char_name):
        """Add character to DEST_CHARACTER_FOLDERS"""
        pattern = r"(DEST_CHARACTER_FOLDERS = \[)(.*?)(\])"
        match = re.search(pattern, content, re.DOTALL)
        
        if not match:
            return content, False
        
        if f"'{char_name}'" in match.group(2):
            return content, False
        
        entries = [e.strip().strip("'\"") for e in match.group(2).split(",") if e.strip()]
        entries.append(char_name)
        entries.sort()
        
        formatted_entries = []
        for i in range(0, len(entries), 4):
            line_entries = entries[i:i+4]
            formatted_line = ", ".join(f"'{e}'" for e in line_entries)
            formatted_entries.append(f"    {formatted_line}")
        
        new_list = "DEST_CHARACTER_FOLDERS = [\n" + ",\n".join(formatted_entries) + "\n]"
        new_content = content[:match.start()] + new_list + content[match.end():]
        return new_content, True
    
    @staticmethod
    def add_to_aliases(content, char_name, alias_name):
        """Add character to ALIASES"""
        pattern = r"(ALIASES = \{)(.*?)(\})"
        match = re.search(pattern, content, re.DOTALL)
        
        if not match:
            return content, False
        
        # The entry is stored as alias_name.title() but alias_name arrives in UPPER case, so the old exact
        # check never matched and every repeat add appended another copy. Compare keys case-insensitively.
        existing = re.search(rf'("{re.escape(alias_name)}"\s*:\s*)"([^"]*)"', match.group(2), re.IGNORECASE)
        if existing:
            if existing.group(2) != "???":
                return content, False
            # placeholder entry ("???"): fill in the real folder name instead of adding a duplicate key
            body = match.group(2)
            body = body[:existing.start(2) - 1] + f'"{char_name}"' + body[existing.end(2) + 1:]
            return content[:match.start(2)] + body + content[match.end(2):], True
        
        dict_content = match.group(2).rstrip()
        if not dict_content.endswith(','):
            dict_content += ','
        
        new_entry = f'    "{alias_name.title()}": "{char_name}"'
        new_dict = f"ALIASES = {{\n{dict_content}\n{new_entry}\n}}"
        
        new_content = content[:match.start()] + new_dict + content[match.end():]
        return new_content, True
    
    @staticmethod
    def add_to_vbpos_hashes(content, char_hashes, alias_name):
        """Add hashes to vbpos_hashes (supports multiple hashes per character)"""
        pattern = r"(def fetch_character_vb_hashes\(\):.*?vbpos_hashes = \{)(.*?)(\n    \})"
        match = re.search(pattern, content, re.DOTALL)
        
        if not match:
            return content, False
        
        # Check if this character (alias_name) already exists
        if re.search(rf'"{re.escape(alias_name)}"\s*:', match.group(2), re.IGNORECASE):   # same fix as above
            return content, False
        
        dict_content = match.group(2).rstrip()
        if not dict_content.endswith(','):
            dict_content += ','
        
        # Format as list of hashes
        hash_list = ', '.join(f'"{h}"' for h in char_hashes)
        new_entry = f'        "{alias_name.title()}": [{hash_list}]'
        
        new_dict_section = (
            f"def fetch_character_vb_hashes():\n"
            f"    \"\"\"Fetch character VB hash mappings\"\"\"\n"
            f"    vbpos_hashes = {{\n{dict_content}\n{new_entry}\n    }}"
        )
        
        new_content = content[:match.start()] + new_dict_section + content[match.end():]
        return new_content, True


# Integration function for the main GUI
def show_add_character_dialog(parent, installer_path=None, game_dir=None, theme=None, save_category=None):
    """
    Show the add character dialog
    
    Args:
        parent: Parent window
        installer_path: Path to auto_mod_installer.py
        game_dir: skin mods folder (holds the character folders)
        theme: Theme dictionary from ThemeManager
    
    Returns:
        True if character was added, False otherwise
    """
    dialog = AddCharacterDialog(parent, installer_path, game_dir, theme, save_category=save_category)
    return dialog.exec() == QDialog.DialogCode.Accepted