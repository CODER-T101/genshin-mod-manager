# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- **Windows exe** (`python build_exe.py` → `GamerModManager-exe.zip`): runs without Python installed. Python, PyQt6 and every library the scripts use are built in; the helper scripts, themes and character list stay as normal editable files next to the exe, which runs them itself (`GamerModManager.exe script.py …`). The exe never runs pip.
- **Character categories**: filter chips above the character grid for each element (Pyro, Hydro, Anemo, Electro, Dendro, Cryo, Geo) and rarity (5★ / 4★), with counts. Element and rarity combine (e.g. Pyro + 5★), and also work together with search. The filter is kept when you go back from a character's mods.
- Each character card shows an element dot and its star rarity, and has a gold (5★) or purple (4★) glow at the bottom, like the in-game cards.
- Built-in element/rarity list for all current characters (`character_info.py`, with common alternate folder names such as "hu tao" or "raiden shogun"). Right-click a character card to set or correct its element/rarity; that choice is saved in config.json. Characters the app doesn't know show up under an "Unsorted" chip.
- **Add Character** now has Element and Rarity dropdowns. They fill in automatically for known characters and can be picked by hand for new ones, so the new character lands under the right filters straight away.
- **Add Character fills in the hash automatically**: after you type the name, the VB position hash is looked up in the public GIMI hash database (github.com/SilentNightSound/GI-Model-Importer-Assets, the same names and values the installer uses), including skins (e.g. Klee + KleeBlossomingStarlight). If it can't be reached, it falls back to the most used Position hash in the mods already in that character's folder. A hash you typed yourself is never overwritten without asking; a 🔎 Find button looks again. Only the character name is sent. (`scripts/hash_lookup.py`)
- Add Character now also fills the installer's `"???"` placeholders **by hash**, not only by name: adding "ayato" fixes `"KamisatoAyato": "???"`, and adding "shenhe" with both hashes also fixes `"ShenheFrostFlower"`. Hashes that are already registered aren't added a second time (before, the older `???` entry kept winning and the mods stayed unmatched).
- New **📋 Installs** tab: after every bulk install it lists each character that got mods (✨ new / 🔄 updated) and any failures; keeps the last 20 installs between restarts; double-click opens the character's folder.
- Bulk install summary: when installing finishes, the install card lists every character that got mods, each mod marked ✨ new or 🔄 updated, plus anything that failed.
- Key Editor highlights the mods you just installed: their INI files are listed first, with an accent border and a "✨ NEW" badge (per character, after a drag & drop install).

### Changed — wording
- "Game Directory" is now called **Skin Mods Folder** everywhere you see it (Add Character, Settings, first-run prompt, folder setup, error messages, README), since it is the 3DMigoto `Mods\skin mods` folder that holds the character folders, not the game's install folder. The config key `game_dir` is unchanged, so existing settings keep working.
- The header's **SETTINGS** button is now **SKIN MODS FOLDER** (folder icon), since all it does is pick that folder. Its tooltip explains what to choose and shows the current folder. Until a folder is chosen it reads **CHOOSE SKIN MODS FOLDER** in the accent colour so new users find it. All "…in Settings" hints point to the new button.

### Fixed
- Settings: picking the `skin mods` folder itself no longer creates a nested `skin mods\skin mods` folder; it is used as it is.
- Picking the main 3DMigoto folder (the one with `3DMigoto Loader.exe` and `Mods`) now uses `Mods\skin mods`. Before, it created `skin mods` next to `Mods`, where 3DMigoto never loads mods from. So any of the three works: 3DMigoto folder, `Mods`, or `Mods\skin mods`.

### Removed
- **Analyze mod (AI)** button and its Ollama helper: it needed Ollama plus a ~4.7 GB model, only saw the first 2,000 characters of a mod, and its answers weren't reliable. Use Leak check, Apply fix, Texture fixer and Find priority instead.
- The silent `pip install requests` at startup (only the AI button used it), so the app starts faster and never runs pip on its own.

### Changed — "Relic" look (new default)
- New default theme family **Relic** (gold, silver, jade): a dark warm hall with light from above, a vignette and fine film grain; hairline borders with a gold rule and diamond on each panel; Palatino serif headings, tabs and card names; small tracked gold caps for section labels; gold-leaf gradient on primary buttons; diamond emblem logo.
- Character cards in Relic: serif names (capitalised), diamond + fading gold rule above the name, gold hairline and corner diamonds when selected.
- The previous "Celestial · gold" theme is still available (theme key `celestial`); saved configs using `dark` now open in Relic · gold.

### Changed — game-launcher look
- Character-select style: cards are full-art with the name in condensed caps over a dark fade, angled corners, glow and corner brackets when hovered/selected; mods without a preview show the character's portrait faded.
- Disabled mods get an "OFF" tag and dimmed art instead of the raw "DISABLED_" prefix.
- Window backdrop with colour glows (scanlines on neon themes, stripes on tactical), angled HUD panels, condensed caps headings and tabs (Bahnschrift), monochrome icons instead of emoji.
- Themes: Celestial · gold (default), Frostbite · ice, Abyss · violet, Pyro · ember (character-select); Tactical · red, Stealth · mono (sharp); Neon · cyan, Toxic · lime, Synthwave · pink (neon). Saved theme names keep working.
- Search box always visible (Ctrl+F, Esc clears), F5 refresh, Backspace / Alt+Left goes back.

### Performance
- Thumbnails are decoded at thumbnail size by Qt (no PIL encode/decode round-trip) and cached, so going Back doesn't reload them.
- Cards are styled by the window stylesheet instead of each card restyling itself on hover; the pulsing opacity effect on the selected card and the animated theme accents were removed.

### Fixed
- Add New Character: the ❓ next to the hash box was a plain label (clicking did nothing) — it is now a help button with a short explanation and a check of the entered hashes (wrong length/characters, already used by another character); the Game Directory field was invisible and is shown again.
- A stray "Loading N folders…" label stayed behind the character cards (letters peeked through the gaps).
- Enable Specific Mods: names separated by commas ("klee, keqing") were read as "klee," so Klee got disabled; commas, spaces, mixed case, repeats and two-word names ("hu tao, arataki itto") now all work.
- Dropping several mods while the Randomizer is on shows the warning once instead of once per file.
- Drag & drop now works anywhere on the window (log boxes and the search field used to swallow the drop); the confirmation dialog no longer freezes Explorer's drag. Warns when running as Administrator (Windows blocks drops into elevated apps).
- Crash on exit ("BackupWorker has been deleted").
- Saving settings no longer erases `show_tutorial`; a corrupt `config.json` no longer crashes startup.
- Installer: dropped archives are extracted to a temp folder and cleaned up (no more leftover folders next to the archive); zip-slip protection for nested archives; `rarfile`/`py7zr` load independently and are installed on first use; UnRAR / 7-Zip are found automatically instead of one fixed WinRAR path; asks before running a program bundled inside a mod.
- Character hash table: duplicate entries (Escoffier, Columbina, Varesa) silently dropped hashes - merged.
- Helper scripts run correctly when the manager is started with `pythonw`; console windows no longer flash.
- INI files are read/written as UTF-8 by Add_Skin (no corruption on non-English Windows).
- Random app crash after an install/delete/fix step finished (a still-running script thread was released too early); bulk installs were most exposed.
- Bulk install: the manager no longer freezes ("Not Responding") while Key Editor windows are open; character folders are matched exactly (case-insensitive).
- ORFIX/NNFIX backups are taken *before* the fix runs (they could contain already-fixed files) and back up the right folder (names containing "to", e.g. "Stockings", picked the wrong folder).
- Backup/restore: cannot start a second backup/restore or "Clear all backups" while one is still copying; restored characters are no longer reported as "not in installer" when they are.
- Folder browser got slower each time a folder was opened (scroll handlers piled up).
- Delete Mod deleted nothing when run from another folder, and skipped mods whose INI isn't UTF-8; all scripts now keep non-UTF-8 INI text byte-for-byte.
- Updating an existing mod now really keeps a `DISABLED_` copy of the old version (the backup always failed before and the old mod was deleted).
- Remove Character no longer removes other characters' aliases (removing Lynette removed Layla/Lisa); Add Character no longer duplicates entries.
- Randomizer: restore only re-enables mods the randomizer disabled; the original master INI backup is never overwritten.
- Enable/Disable All, Change Priority, Key Editor, Texture fixer: several data-loss/edge-case fixes (name collisions, `&& $x` conditions, CRLF line endings, backups only for changed files).
- Theme lock no longer stays "already open" forever after a crash.
- Folder Setup now creates every character the installer knows.
- Dropping a folder that contains archives no longer extracts them inside your folder.
- Installer popups now use your theme.

### Changed
- New layout for small/laptop screens: the mod browser uses the full height on the left; the Task Monitor is now a **📊 Tasks** tab next to Scripts/Backup/Installs (opens automatically when a task starts, shows how many are running); a status bar at the bottom always shows the latest task status (click it to open Tasks); compact header; card grid fits the window width and re-packs search results; long mod names fit on two lines with "…" (full name on hover); window and panel sizes are remembered.
- The mod folder is no longer loaded twice at startup.
- OpenCV is no longer installed (nothing used it; ~40 MB).
- Leak Check skips `DISABLED` mods (3DMigoto ignores them).
- Scripts refuse to run until a mod folder is set (they would have run on the manager's own `scripts` folder).
- `Manager.bat` / `debug_manager.bat` work from any folder (no hard-coded paths).
- Added `make_release.py` to build a clean zip to share.

## [1.0.0] - 2025-01-XX

### Added
- GUI-based mod manager with PyQt6
- Drag & drop mod installation
- Visual folder browser with card layout
- 9 customizable themes (4 with animations)
- Integrated script tools:
  - Enable/Disable All INI files
  - Change Priority management
  - Delete Mod with confirmation
  - Find Priority utility
  - Leak Check verification
  - ORFIX application
  - Key Editor integration
- Backup and restore functionality
- Profile management system
- Task monitor with live logs
- Search and filter functionality
- Character thumbnail support
- Automatic archive extraction (ZIP, RAR, 7z)
- Smart INI merging with priority management
- Bulk mod installation support
- Lock file system for single-instance scripts
- Memory-efficient thumbnail loading
- Animated theme support with color transitions

### Features
- Python 3.10 compatibility check
- Automatic dependency installation
- WinRAR/7-Zip integration
- Character detection via VB hash scanning
- Relative path management
- Swapvar automatic management
- Namespace handling in INI files
- Metadata tracking for backups

### UI/UX
- Modern dark-themed interface
- Responsive card-based layout
- Expandable task cards
- Toast notifications
- Smooth animations
- Context-aware script visibility
- Depth-based navigation
- Real-time folder updates

### Scripts
- `auto_mod_installer.py`: Automated mod installation engine
- `Add_SkinV1.2.py`: INI merging utility
- `Delete_Mod.py`: Safe mod removal
- `change_priority_for_all_V2.py`: Bulk priority changes
- `find_priority.py`: Priority lookup tool
- `enable_all.py`: Enable all INI files
- `Disableini.py`: Disable all INI files
- `Leak_Check.py`: Mod integrity verification
- `KEY.PY`: Swapvar key editor
- `All_Orfix_nodress.py`: ORFIX fix application

### Documentation
- Comprehensive README with usage guide
- Contributing guidelines
- Code of Conduct
- MIT License
- Installation instructions
- Troubleshooting section

### Known Issues
- Windows-only (Linux/macOS support planned)
- Requires WinRAR for RAR extraction
- Large mod collections may cause memory usage spikes

---

## Version History

### Version Numbering
- **MAJOR**: Incompatible API changes
- **MINOR**: New features (backwards-compatible)
- **PATCH**: Bug fixes (backwards-compatible)

### Future Plans
- [ ] Linux/macOS compatibility
- [ ] Built-in archive extraction (no WinRAR dependency)
- [ ] Mod conflict detection
- [ ] Advanced search filters
- [ ] Mod repository integration
- [ ] Automatic updates
- [ ] Custom theme creator
- [ ] Batch operations
- [ ] Improved memory management
- [ ] Unit test coverage

---

[Unreleased]: https://github.com/CODER-T101/genshin-mod-manager/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/CODER-T101/genshin-mod-manager/releases/tag/v1.0.0