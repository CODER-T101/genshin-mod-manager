# Contributing to Genshin Mod Manager

Thank you for your interest in contributing! This document provides guidelines for contributing to the project.

## 🚀 Getting Started

### Prerequisites
- Python 3.10
- Git
- Basic knowledge of PyQt6
- Familiarity with 3DMigoto mod structure

### Setup Development Environment
```bash
# Clone the repository
git clone https://github.com/CODER-T101/genshin-mod-manager.git
cd genshin-mod-manager

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
# source venv/bin/activate  # Linux/Mac

# Install dependencies
pip install -r requirements.txt

# Install development dependencies
pip install black flake8 pytest
```

## 📝 Code Style

### Python Style Guide
- Follow PEP 8 guidelines
- Use 4 spaces for indentation
- Maximum line length: 120 characters
- Use meaningful variable names

### Formatting
```bash
# Format code with black
black Manager_GUI.pyw

# Check with flake8
flake8 Manager_GUI.pyw --max-line-length=120
```

### Naming Conventions
- Classes: `PascalCase` (e.g., `ModManagerWindow`)
- Functions: `snake_case` (e.g., `load_folder`)
- Constants: `UPPER_SNAKE_CASE` (e.g., `BASE_DIR`)
- Private methods: `_leading_underscore` (e.g., `_handle_output`)

## 🔄 Development Workflow

### 1. Create a Branch
```bash
git checkout -b feature/your-feature-name
# or
git checkout -b bugfix/issue-number-description
```

### Branch Naming
- `feature/` - New features
- `bugfix/` - Bug fixes
- `hotfix/` - Urgent fixes
- `docs/` - Documentation updates
- `refactor/` - Code refactoring

### 2. Make Changes
- Write clean, documented code
- Add comments for complex logic
- Update docstrings for functions/classes

### 3. Test Your Changes
```bash
# Run the application
python Manager_GUI.pyw

# Test specific functionality
# - Drag & drop mod installation
# - Theme switching
# - Script execution
# - Backup/restore
```

### 4. Commit Changes
```bash
git add .
git commit -m "feat: add character thumbnail caching"
```

#### Commit Message Format
```
<type>: <subject>

<body (optional)>

<footer (optional)>
```

**Types:**
- `feat`: New feature
- `fix`: Bug fix
- `docs`: Documentation
- `style`: Formatting, missing semicolons, etc.
- `refactor`: Code restructuring
- `test`: Adding tests
- `chore`: Maintenance tasks

**Examples:**
```
feat: add bulk mod installation support

- Implemented queue-based processing
- Added progress tracking in UI
- Fixed memory leaks during extraction

Closes #42
```

### 5. Push and Create PR
```bash
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub.

## 🐛 Reporting Bugs

### Before Submitting
- Check existing issues
- Verify it's not a configuration problem
- Test with latest version

### Bug Report Template
```markdown
**Describe the bug**
A clear description of what the bug is.

**To Reproduce**
Steps to reproduce:
1. Go to '...'
2. Click on '...'
3. See error

**Expected behavior**
What you expected to happen.

**Screenshots**
If applicable, add screenshots.

**Environment:**
- OS: [e.g., Windows 11]
- Python Version: [e.g., 3.10.8]
- Mod Manager Version: [e.g., 1.0.0]

**Additional context**
Any other relevant information.
```

## 💡 Suggesting Features

### Feature Request Template
```markdown
**Is your feature related to a problem?**
Clear description of the problem.

**Describe the solution**
How you envision the feature working.

**Describe alternatives**
Alternative solutions you've considered.

**Additional context**
Mockups, examples, or references.
```

## 📚 Documentation

### Code Documentation
- Add docstrings to all public functions/classes
- Use Google-style docstrings

Example:
```python
def merge_ini(master_ini_path, new_ini_path, all_things, namespace, namespace2):
    """
    Merge a new INI file into the master INI file.
    
    Args:
        master_ini_path (Path): Path to master INI file
        new_ini_path (Path): Path to new INI file to merge
        all_things (list): List containing mod paths, swapvars, and textures
        namespace (str): Primary namespace
        namespace2 (str): Secondary namespace
    
    Returns:
        int: Updated swapvar value
    
    Raises:
        FileNotFoundError: If master INI doesn't exist
        PermissionError: If file access is denied
    """
    # Implementation
```

### README Updates
- Update README.md if adding new features
- Add usage examples
- Update screenshots if UI changes

## 🧪 Testing

### Manual Testing Checklist
- [ ] Application launches without errors
- [ ] Theme switching works correctly
- [ ] Drag & drop installation completes successfully
- [ ] Scripts execute and show output
- [ ] Backups create and restore properly
- [ ] Search/filter functionality works
- [ ] Memory usage is reasonable during operations

### Test Scenarios
1. **First-time setup**
   - Set the skin mods folder
   - Create character folders
   - Install first mod

2. **Bulk operations**
   - Install 10+ mods at once
   - Create backup during installation
   - Switch themes during operations

3. **Edge cases**
   - Invalid ZIP files
   - Missing character folders
   - Corrupted INI files
   - Disk space issues

## 🎯 Areas for Contribution

### High Priority
- [ ] Linux/macOS compatibility
- [ ] Unit test coverage
- [ ] Performance optimization for large mod collections
- [ ] Better error handling and user feedback

### Medium Priority
- [ ] Mod conflict detection
- [ ] Advanced search filters
- [ ] Batch script operations
- [ ] Export/import settings

### Low Priority
- [ ] Custom theme creator
- [ ] Mod rating/favorites system
- [ ] Integration with mod repositories
- [ ] Automatic update checker

## 📋 Pull Request Process

1. **Update documentation** if needed
2. **Test thoroughly** on your local machine
3. **Update CHANGELOG.md** with your changes
4. **Ensure no merge conflicts** with main branch
5. **Request review** from maintainers
6. **Address review comments** promptly

### PR Checklist
- [ ] Code follows project style guidelines
- [ ] Documentation updated
- [ ] Tested locally
- [ ] No unnecessary files included
- [ ] Descriptive commit messages
- [ ] PR title is clear and concise

## 💬 Communication

- **GitHub Issues**: For bugs and feature requests
- **GitHub Discussions**: For questions and ideas
- **Pull Requests**: For code contributions

## 📜 Code of Conduct

- Be respectful and inclusive
- Provide constructive feedback
- Focus on the issue, not the person
- Help others learn and grow

## 🙏 Recognition

Contributors will be recognized in:
- README.md contributors section
- CHANGELOG.md for their contributions
- GitHub contributors page

Thank you for contributing! 🎉