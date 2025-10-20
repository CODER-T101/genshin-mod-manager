# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial release preparation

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