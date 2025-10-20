import sys
import os
import subprocess
from pathlib import Path
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QFileDialog, QComboBox, QListWidget, QLabel, 
                             QMessageBox, QInputDialog, QTextEdit, QSplitter, QGroupBox,
                             QListWidgetItem, QScrollArea, QGridLayout, QFrame, QLineEdit,
                             QGraphicsOpacityEffect, QSizePolicy, QDialog)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QProcess, QProcessEnvironment, QUrl, QPropertyAnimation, QEasingCurve, QTimer, QPoint
from PyQt6.QtGui import QFont, QColor, QDragEnterEvent, QDropEvent
import shutil
import json
import uuid
from datetime import datetime

# Find Python 3.10 executable
def get_python310_path():
    """Locate Python 3.10 executable"""
    common_paths = [
        r"C:\Python310\python.exe",
        r"C:\Program Files\Python310\python.exe",
        r"C:\Users\%USERNAME%\AppData\Local\Programs\Python\Python310\python.exe",
        shutil.which("python3.10"),
        shutil.which("py"),
    ]
    
    for path in common_paths:
        if path and Path(path).exists():
            try:
                result = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=2)
                if "Python 3.10" in result.stdout:
                    return path
            except:
                continue
    
    try:
        result = subprocess.run(["py", "-3.10", "--version"], capture_output=True, text=True, timeout=2)
        if "Python 3.10" in result.stdout:
            return "py -3.10"
    except:
        pass
    
    return None

# === DYNAMIC PATH SETUP ===
# Get the directory where this script is located
SCRIPT_DIR = Path(__file__).resolve().parent
BASE_DIR = SCRIPT_DIR

# All other paths relative to BASE_DIR
THEMES_DIR = BASE_DIR / "themes"
MODS_DIR = BASE_DIR / "mods"
BACKUPS_DIR = BASE_DIR / "backups"
SCRIPTS_DIR = BASE_DIR / "scripts"
PROFILES_DIR = BASE_DIR / "profiles"
CONFIG_FILE = BASE_DIR / "config.json"

# Add themes directory to Python path
sys.path.insert(0, str(THEMES_DIR))

# Now import from themes directory
from shared_theme_manager import ThemeManager, is_locked

# Get Python 3.10 path AFTER all path setup
PYTHON310_PATH = get_python310_path()

class ScriptRunner(QThread):
    output = pyqtSignal(str)
    finished = pyqtSignal()
    error = pyqtSignal(str)
    folder_detected = pyqtSignal(str)
    
    def __init__(self, script_path, parent_terminal, working_dir=None, *args):
        super().__init__()
        self.script_path = script_path
        self.args = args
        self.parent_terminal = parent_terminal
        self.working_dir = working_dir or SCRIPTS_DIR
        self.process = None
        self.is_auto_installer = "auto_mod_installer" in str(script_path)
        self.finished.connect(self.cleanup)

    def cleanup(self):
        """Clean up process resources properly"""
        if self.process:
            # Disconnect all signals FIRST
            try:
                self.process.readyReadStandardOutput.disconnect()
                self.process.readyReadStandardError.disconnect()
            except:
                pass
            
            # Terminate the process if still running
            if self.process.state() == QProcess.ProcessState.Running:
                self.process.terminate()
                if not self.process.waitForFinished(3000):
                    self.process.kill()
                    self.process.waitForFinished(1000)
            
            self.process.deleteLater()
            self.process = None
    
    def run(self):
        try:
            if not PYTHON310_PATH:
                self.error.emit("Python 3.10 not found! Please install Python 3.10")
                self.finished.emit()
                return
            
            self.output.emit(f"Running {self.script_path.name} with Python 3.10...")
            self.process = QProcess()
            self.process.readyReadStandardOutput.connect(self._handle_stdout)
            self.process.readyReadStandardError.connect(self._handle_stderr)
            self.process.setWorkingDirectory(str(self.working_dir))
            env = QProcessEnvironment.systemEnvironment()
            env.insert("PYTHONUNBUFFERED", "1")
            env.insert("PYTHONIOENCODING", "utf-8")
            env.insert("PYTHONUTF8", "1")
            self.process.setProcessEnvironment(env)
            
            if "py" in PYTHON310_PATH and "-3.10" in PYTHON310_PATH:
                self.process.start("py", ["-3.10", "-u", str(self.script_path)] + list(self.args))
            else:
                self.process.start(PYTHON310_PATH, ["-u", str(self.script_path)] + list(self.args))
            
            self.process.waitForFinished(-1)
            exit_code = self.process.exitCode()
            if exit_code == 0:
                self.output.emit(f"{self.script_path.name} completed successfully")
            else:
                self.output.emit(f"{self.script_path.name} exited with code {exit_code}")
        except Exception as e:
            self.error.emit(f"Error running script: {str(e)}")
        finally:
            self.finished.emit()
    
    def _handle_stdout(self):
        if self.process:
            data = bytes(self.process.readAllStandardOutput()).decode('utf-8', errors='ignore')
            if data:
                for line in data.splitlines():
                    self.output.emit(line)
                    
                    if self.is_auto_installer and "Copying" in line and "->" in line:
                        try:
                            parts = line.split("->")
                            if len(parts) > 1:
                                char_name = parts[1].strip().strip("'\"")
                                self.folder_detected.emit(char_name)
                        except:
                            pass
                    
                if data and not data.endswith('\n'):
                    self.output.emit("")
    
    def _handle_stderr(self):
        if self.process:
            data = bytes(self.process.readAllStandardError()).decode('utf-8', errors='ignore')
            if data:
                self.output.emit(f"WARNING: {data}")
    
    def write_input(self, text):
        if self.process and self.process.state() == QProcess.ProcessState.Running:
            self.process.write((text + "\n").encode())
    

class BackupWorker(QThread):
    """Worker thread for backup/restore operations to prevent GUI freezing"""
    progress = pyqtSignal(str)
    finished = pyqtSignal(bool, str, float)
    
    def __init__(self, source_dir, dest_dir, operation='backup', metadata=None):
        super().__init__()
        self.source_dir = Path(source_dir)
        self.dest_dir = Path(dest_dir)
        self.operation = operation
        self.metadata = metadata or {}
        self._is_cancelled = False
    
    def cancel(self):
        """Request cancellation"""
        self._is_cancelled = True
    
    def run(self):
        try:
            if self.operation == 'backup':
                self.progress.emit(f"Backing up {self.source_dir}...")
                self.dest_dir.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(str(self.source_dir), str(self.dest_dir), dirs_exist_ok=True)
                
                # Save metadata in the BACKUPS_DIR (parent of dest_dir)
                if self.metadata:
                    metadata_file = self.dest_dir.parent / f"{self.dest_dir.name}_metadata.json"
                    self.progress.emit(f"Saving metadata to {metadata_file}...")
                    with open(metadata_file, 'w') as f:
                        json.dump(self.metadata, f, indent=4)
                
                self.progress.emit("Calculating backup size...")
                backup_size = 0
                for f in self.dest_dir.rglob('*'):
                    if f.is_file():
                        try:
                            backup_size += f.stat().st_size
                        except:
                            pass
                
                size_mb = backup_size / (1024 * 1024)
                self.finished.emit(True, "Backup complete!", size_mb)
                
            elif self.operation == 'restore':
                self.progress.emit("Clearing existing files...")
                if self.dest_dir.exists():
                    for item in self.dest_dir.iterdir():
                        try:
                            if item.is_file():
                                item.unlink()
                            elif item.is_dir():
                                shutil.rmtree(str(item))
                        except Exception as e:
                            self.progress.emit(f"Warning: Could not delete {item.name}: {e}")
                
                self.progress.emit("Copying backup files...")
                shutil.copytree(str(self.source_dir), str(self.dest_dir), dirs_exist_ok=True)
                self.finished.emit(True, "Restore complete!", 0.0)
                
        except PermissionError as e:
            self.finished.emit(False, f"Permission denied: {e}", 0.0)
        except Exception as e:
            self.finished.emit(False, f"Error: {e}", 0.0)

class ToastNotification(QLabel):
    def __init__(self, message, parent=None):
        super().__init__(message, parent)
        self.setStyleSheet("""
            QLabel {
                background-color: rgba(46, 204, 113, 200);
                color: white;
                padding: 15px 25px;
                border-radius: 8px;
                font-size: 11pt;
                font-weight: bold;
                border: 2px solid rgba(39, 174, 96, 255);
            }
        """)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        
        self.opacity_effect = QGraphicsOpacityEffect()
        self.setGraphicsEffect(self.opacity_effect)
        self.opacity_effect.setOpacity(0.0)
        
        self.fade_in = None
        self.fade_out = None
        self.adjustSize()
        
    def show_toast(self, duration=2000):
        """Show the toast with fade in/out animation"""
        # Cleanup old animations first
        if self.fade_in:
            self.fade_in.stop()
            try:
                self.fade_in.finished.disconnect()
            except:
                pass
            self.fade_in.deleteLater()
        
        if self.parent():
            parent_rect = self.parent().geometry()
            x = parent_rect.center().x() - self.width() // 2
            y = parent_rect.top() + 80
            self.move(x, y)
        
        self.show()
        
        self.fade_in = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_in.setDuration(300)
        self.fade_in.setStartValue(0.0)
        self.fade_in.setEndValue(1.0)
        self.fade_in.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.fade_in.start()
        
        QTimer.singleShot(duration, self.fade_out_and_close)
    
    def fade_out_and_close(self):
        """Fade out and close the toast"""
        # Cleanup old animation
        if self.fade_out:
            self.fade_out.stop()
            try:
                self.fade_out.finished.disconnect()
            except:
                pass
            self.fade_out.deleteLater()
        
        self.fade_out = QPropertyAnimation(self.opacity_effect, b"opacity")
        self.fade_out.setDuration(300)
        self.fade_out.setStartValue(1.0)
        self.fade_out.setEndValue(0.0)
        self.fade_out.setEasingCurve(QEasingCurve.Type.InCubic)
        
        def on_finished():
            try:
                self.fade_out.finished.disconnect()
            except:
                pass
            self.close()
        
        self.fade_out.finished.connect(on_finished)
        self.fade_out.start()

class TaskCard(QFrame):
    def cleanup(self):
        """Clean up resources"""
        try:
            # Safely disconnect signals - check if they exist first
            if hasattr(self, 'toggle_log_btn') and self.toggle_log_btn:
                self.toggle_log_btn.clicked.disconnect()
            if hasattr(self, 'close_btn') and self.close_btn:
                self.close_btn.clicked.disconnect()
            if hasattr(self, 'input_field') and self.input_field:
                self.input_field.returnPressed.disconnect()
        except:
            pass
        
        try:
            # Clear text and logs
            if hasattr(self, 'log_text') and self.log_text:
                self.log_text.clear()
            if hasattr(self, 'logs'):
                self.logs.clear()
        except:
            pass
    
    def __init__(self, task_id, task_name, theme=None):
        super().__init__()
        self.task_id = task_id
        self.task_name = task_name
        self.theme = theme or {}
        self.status = "running"
        self.logs = []
        self.setup_ui()
        
    def setup_ui(self):
        self.setMinimumHeight(120)
        layout = QVBoxLayout(self)
        layout.setSpacing(8)
        
        header_layout = QHBoxLayout()
        
        self.status_icon = QLabel("⏳")
        self.status_icon.setStyleSheet("font-size: 24pt; border: none;")
        header_layout.addWidget(self.status_icon)
        
        self.title_label = QLabel(self.task_name)
        self.title_label.setStyleSheet("font-size: 11pt; font-weight: bold; border: none;")
        self.title_label.setWordWrap(True)
        header_layout.addWidget(self.title_label, 1)
        
        self.time_label = QLabel(datetime.now().strftime("%H:%M:%S"))
        self.time_label.setStyleSheet("font-size: 9pt; color: #888; border: none;")
        header_layout.addWidget(self.time_label)
        
        layout.addLayout(header_layout)
        
        self.status_label = QLabel("Running...")
        self.status_label.setStyleSheet("font-size: 10pt; border: none; color: #aaa;")
        layout.addWidget(self.status_label)
        
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        self.log_text.setStyleSheet("""
            QTextEdit {
                background-color: #0d1117;
                border: 1px solid #30363d;
                border-radius: 3px;
                padding: 5px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 8pt;
            }
        """)
        layout.addWidget(self.log_text)
        
        btn_layout = QHBoxLayout()
        
        self.toggle_log_btn = QPushButton("📋 Hide Logs")
        self.toggle_log_btn.setFixedHeight(32)
        self.toggle_log_btn.setMinimumWidth(120)
        self.toggle_log_btn.clicked.connect(self.toggle_logs)
        btn_layout.addWidget(self.toggle_log_btn)
        
        btn_layout.addStretch()
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type input and press Enter...")
        self.input_field.setVisible(False)
        btn_layout.addWidget(self.input_field, 1)
        
        self.close_btn = QPushButton("✖")
        self.close_btn.setFixedSize(28, 28)
        self.close_btn.setVisible(False)
        self.close_btn.clicked.connect(lambda: self.setVisible(False))
        btn_layout.addWidget(self.close_btn)
        
        layout.addLayout(btn_layout)
        
        self.update_theme(self.theme)
        
    def toggle_logs(self):
        if self.log_text.maximumHeight() == 0:
            self.log_text.setMaximumHeight(200)
            self.toggle_log_btn.setText("📋 Hide Logs")
        else:
            self.log_text.setMaximumHeight(0)
            self.toggle_log_btn.setText("📋 Show Logs")
    
    def add_log(self, message):
        self.logs.append(message)
        self.log_text.append(message)
        self.log_text.verticalScrollBar().setValue(
            self.log_text.verticalScrollBar().maximum()
        )
        
    def update_status(self, status, message=""):
        self.status = status
        icons = {
            "running": "⏳",
            "success": "✅",
            "failed": "❌",
            "warning": "⚠️"
        }
        colors = {
            "running": "#3498db",
            "success": "#2ecc71",
            "failed": "#e74c3c",
            "warning": "#f39c12"
        }
        
        self.status_icon.setText(icons.get(status, "❓"))
        if message:
            self.status_label.setText(message)
        
        border_color = colors.get(status, "#555")
        bg_color = self.theme.get('card_bg', '#16213e')
        
        self.setStyleSheet(f"""
            QFrame {{
                border: 3px solid {border_color};
                border-radius: 8px;
                background-color: {bg_color};
                padding: 10px;
            }}
        """)
        
        if status in ["success", "failed", "warning"]:
            self.close_btn.setVisible(True)
            self.input_field.setVisible(False)
            self.time_label.setText(datetime.now().strftime("%H:%M:%S"))
    
    def show_input_field(self):
        self.input_field.setVisible(True)
        self.input_field.setFocus()
    
    def update_theme(self, theme):
        self.theme = theme
        if self.status == "running":
            border = theme.get('accent', '#3498db')
        else:
            colors = {
                "success": "#2ecc71",
                "failed": "#e74c3c",
                "warning": "#f39c12"
            }
            border = colors.get(self.status, theme.get('border', '#0f3460'))
        
        bg = theme.get('card_bg', '#16213e')
        self.setStyleSheet(f"""
            QFrame {{
                border: 3px solid {border};
                border-radius: 8px;
                background-color: {bg};
                padding: 10px;
            }}
        """)

class FolderCard(QFrame):
    clicked = pyqtSignal(str)
    
    def __init__(self, folder_name, folder_path, is_mod=False, theme=None):
        super().__init__()
        self.folder_path = folder_path
        self.folder_name = folder_name
        self.is_mod = is_mod
        self.is_selected = False
        self.theme = theme or {}
        self.thumbnail_pixmap = None
        self.setup_ui()
    
    def _load_thumbnail(self):
        """Load thumbnail image - SMALL SIZE for memory efficiency"""
        from PyQt6.QtGui import QPixmap
        from PIL import Image
        import io
        
        folder = Path(self.folder_path)
        if not folder.exists() or not folder.is_dir():
            return None
        
        image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.webp', '*.bmp', '*.gif']
        
        for ext in image_extensions:
            images = list(folder.glob(ext))
            if images:
                images.sort()
                image_path = images[0]
                
                try:
                    # Use PIL to load and resize BEFORE converting to QPixmap
                    # This is much more memory efficient
                    pil_image = Image.open(image_path)
                    
                    # Get original dimensions
                    orig_width, orig_height = pil_image.size
                    
                    # Skip very large images (>4000px wide)
                    if orig_width > 4000 or orig_height > 4000:
                        continue
                    
                    # Resize to thumbnail IMMEDIATELY (140px wide max for display)
                    # Calculate height to maintain aspect ratio
                    thumbnail_width = 140
                    thumbnail_height = int((thumbnail_width / orig_width) * orig_height)
                    
                    # Resize using PIL (more efficient than Qt)
                    pil_image.thumbnail((thumbnail_width, thumbnail_height), Image.Resampling.LANCZOS)
                    
                    # Convert PIL image to bytes
                    img_byte_arr = io.BytesIO()
                    pil_image.save(img_byte_arr, format='PNG')
                    img_byte_arr.seek(0)
                    
                    # Load into QPixmap from bytes
                    pixmap = QPixmap()
                    pixmap.loadFromData(img_byte_arr.read(), 'PNG')
                    
                    if not pixmap.isNull():
                        return pixmap
                        
                except Exception as e:
                    # Skip corrupted or unreadable images
                    continue
        
        return None
    
    def _load_thumbnail_no_pil(self):
        """Load thumbnail without PIL - using QPixmap directly"""
        from PyQt6.QtGui import QPixmap
        
        folder = Path(self.folder_path)
        if not folder.exists() or not folder.is_dir():
            return None
        
        image_extensions = ['*.png', '*.jpg', '*.jpeg', '*.webp', '*.bmp', '*.gif']
        
        for ext in image_extensions:
            images = list(folder.glob(ext))
            if images:
                images.sort()
                image_path = images[0]
                
                try:
                    # Load with QPixmap
                    pixmap = QPixmap(str(image_path))
                    
                    if pixmap.isNull():
                        continue
                    
                    # Skip huge images
                    if pixmap.width() > 4000 or pixmap.height() > 4000:
                        continue
                    
                    # Scale DOWN to thumbnail size immediately
                    # This creates a SMALL pixmap in memory
                    if pixmap.width() > 140:
                        scaled = pixmap.scaledToWidth(140, 
                                                    Qt.TransformationMode.SmoothTransformation)
                        return scaled
                    else:
                        return pixmap
                        
                except Exception:
                    continue
        
        return None
    
    def cleanup(self):
        """Explicitly clean up resources"""
        if hasattr(self, 'thumbnail_pixmap') and self.thumbnail_pixmap:
            del self.thumbnail_pixmap
            self.thumbnail_pixmap = None
        
        if hasattr(self, 'icon_label'):
            self.icon_label.clear()


    def setup_ui(self):
        self.setFixedSize(180, 140)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        # Try to load thumbnail first
        self.thumbnail_pixmap = self._load_thumbnail()
        
        if self.thumbnail_pixmap:
            self.icon_label = QLabel()
            # SCALE the pixmap to fit the container
            scaled_pixmap = self.thumbnail_pixmap.scaled(
                140, 80,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation
            )
            self.icon_label.setPixmap(scaled_pixmap)
            self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.icon_label.setStyleSheet("border: none;")
        else:
            self.icon_label = QLabel("📂" if not self.is_mod else "📦")
            self.icon_label.setStyleSheet("font-size: 48pt; border: none;")
            self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(self.icon_label)
    
        self.name_label = QLabel(self.folder_name)
        self.name_label.setWordWrap(True)
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setStyleSheet("font-size: 11pt; font-weight: bold; border: none;")
        layout.addWidget(self.name_label)
        
    def update_theme(self, theme):
        self.theme = theme
        if self.is_selected:
            self.set_selected(True)
        else:
            border = self.theme.get('border', '#0f3460')
            bg = self.theme.get('card_bg', '#16213e')
            self.setStyleSheet(f"""
                QFrame {{ 
                    border-color: {border}; 
                    background-color: {bg};
                    border-width: 3px;
                    border-style: solid;
                    border-radius: 10px;
                }}
            """)
   
    def set_selected(self, selected):
        self.is_selected = selected
        if selected and self.theme:
            accent = self.theme.get('accent', '#e94560')
            button_active = self.theme.get('button_active', '#e94560')
            button_hover = self.theme.get('button_hover', '#0f3460')
            
            self.setStyleSheet(f"""
                QFrame {{ 
                    border-color: {accent}; 
                    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                            stop:0 {button_active}, 
                                            stop:0.5 {button_hover}, 
                                            stop:1 {accent});
                    border-width: 5px;
                    border-style: solid;
                    border-radius: 10px;
                }}
            """)
            
            # Only style emoji icons, not image thumbnails
            if not self.thumbnail_pixmap:
                self.icon_label.setStyleSheet(f"font-size: 52pt; border: none; color: {accent}; font-weight: bold;")
            else:
                self.icon_label.setStyleSheet("border: none;")
            
            self.name_label.setStyleSheet(f"font-size: 12pt; font-weight: bold; border: none; color: white; background-color: rgba(0, 0, 0, 0.3); padding: 5px; border-radius: 3px;")
        else:
            border = self.theme.get('border', '#0f3460') if self.theme else '#0f3460'
            bg = self.theme.get('card_bg', '#16213e') if self.theme else '#16213e'
            self.setStyleSheet(f"""
                QFrame {{ 
                    border-color: {border}; 
                    background-color: {bg};
                    border-width: 3px;
                    border-style: solid;
                    border-radius: 10px;
                }}
            """)
            
            # Reset styling
            if not self.thumbnail_pixmap:
                self.icon_label.setStyleSheet("font-size: 48pt; border: none;")
            else:
                self.icon_label.setStyleSheet("border: none;")
            
            self.name_label.setStyleSheet("font-size: 11pt; font-weight: bold; border: none;")
        
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.folder_path)
    
    def enterEvent(self, event):
        if not self.is_selected and self.theme:
            accent = self.theme.get('accent', '#e94560')
            hover = self.theme.get('button_hover', '#0f3460')
            self.setStyleSheet(f"QFrame {{ border-color: {accent}; background-color: {hover}; }}")
    
    def leaveEvent(self, event):
        if not self.is_selected and self.theme:
            border = self.theme.get('border', '#0f3460')
            bg = self.theme.get('card_bg', '#16213e')
            self.setStyleSheet(f"QFrame {{ border-color: {border}; background-color: {bg}; }}")
    
    def __del__(self):
        """Clean up pixmap resources"""
        if hasattr(self, 'thumbnail_pixmap') and self.thumbnail_pixmap:
            self.thumbnail_pixmap = None

class InstallHintDialog(QDialog):
    """Simple instruction popup for mod installation"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Install Mods")
        self.setMinimumSize(400, 200)
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Icon
        icon_label = QLabel("📦")
        icon_label.setStyleSheet("font-size: 48pt; border: none;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)
        
        # Instruction text
        instruction = QLabel("Drag & drop ZIP files or folders into this GUI")
        instruction.setStyleSheet("font-size: 12pt; border: none;")
        instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instruction.setWordWrap(True)
        layout.addWidget(instruction)
        
        layout.addStretch()
        
        # OK button
        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        ok_btn = QPushButton("OK")
        ok_btn.clicked.connect(self.accept)
        ok_btn.setFixedWidth(100)
        btn_layout.addWidget(ok_btn)
        layout.addLayout(btn_layout)

class ModManagerWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("🎮 Gamer Mod Manager (Python 3.10)")
        self.setGeometry(100, 50, 1400, 800)
        self.setAcceptDrops(True)
        self.game_dir = None
        self.script_runner = None
        self.backup_worker = None
        self.current_browse_path = None
        self.parent_browse_path = None
        self.is_in_subfolder = False
        
        self.selected_mod_path = None
        self.selected_card = None
        
        self.all_folder_cards = []
        self.search_animation = None
        self.saved_scroll_position = None
        
        self._bulk_install_queue = []
        self._bulk_install_current_index = 0
        self._bulk_install_destination = None
        self._bulk_updated_folders = []
        
        self.task_cards = {}
        self.auto_scroll_enabled = True
        self.info_task_id = None
        
        self.theme_manager = ThemeManager()
        self.theme_manager.theme_changed.connect(self.on_theme_changed_external)
        self.theme_manager.accent_color_changed.connect(self.update_animated_colors)
        self.current_theme = self.theme_manager.get_current_theme()
        
        self.setup_directories()
        self.load_config()
        self.init_ui()
        self.apply_theme(self.current_theme)
        
        if not PYTHON310_PATH:
            self.log_terminal("WARNING: Python 3.10 not detected!")
            self.log_terminal("Please install Python 3.10 from python.org")
            QMessageBox.warning(self, "Python 3.10 Not Found", 
                              "Python 3.10 could not be detected.\n"
                              "Please install Python 3.10 to run scripts.\n\n"
                              "Download from: https://www.python.org/downloads/")
        else:
            self.log_terminal(f"Python 3.10 detected: {PYTHON310_PATH}")
        
        self.gc_timer = QTimer()
        self.gc_timer.timeout.connect(self._periodic_gc)
        self.gc_timer.start(30000)
        self.is_installing = False
    
    def run_setup_script(self):
        """Launch the folder setup script"""
        setup_script = BASE_DIR / "setup_mod_folders.py"
        
        if not setup_script.exists():
            QMessageBox.warning(self, "Script Not Found", 
                            f"Setup script not found at:\n{setup_script}")
            return
        
        try:
            if sys.platform == 'win32':
                subprocess.Popen([sys.executable, str(setup_script)], 
                            creationflags=subprocess.CREATE_NO_WINDOW)
            else:
                subprocess.Popen([sys.executable, str(setup_script)])
            
            self.log_terminal("Launched folder setup script")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to launch setup:\n{e}")

    def _set_scripts_enabled(self, enabled):
        """Enable or disable all script buttons"""
        # Disable parent folder scripts
        if hasattr(self, 'parent_scripts_group'):
            for child in self.parent_scripts_group.findChildren(QPushButton):
                child.setEnabled(enabled)
        
        # Disable mod scripts
        if hasattr(self, 'subfolder_scripts_group'):
            for child in self.subfolder_scripts_group.findChildren(QPushButton):
                child.setEnabled(enabled)
        
        # Disable other important buttons
        if hasattr(self, 'back_btn'):
            self.back_btn.setEnabled(enabled)
        if hasattr(self, 'refresh_btn'):
            self.refresh_btn.setEnabled(enabled)
        if hasattr(self, 'settings_btn'):
            self.settings_btn.setEnabled(enabled)


    def _periodic_gc(self):
        """Periodic garbage collection for long sessions"""
        import gc
        gc.collect()
        if hasattr(self, 'log_counter'):
            self.log_counter += 1
        else:
            self.log_counter = 1
        
        # Every 10 collections (5 minutes), log stats
        if self.log_counter % 10 == 0:
            import sys
            running_tasks = len([c for c in self.task_cards.values() if c.status == "running"])
            if running_tasks == 0:
                # Only log when idle
                pass
        
    def setup_directories(self):
        for directory in [BASE_DIR, MODS_DIR, BACKUPS_DIR, SCRIPTS_DIR, PROFILES_DIR]:
            directory.mkdir(parents=True, exist_ok=True)
    
    def load_config(self):
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE, "r") as f:
                config = json.load(f)
                self.game_dir = Path(config.get("game_dir", ""))
                if not self.game_dir.exists():
                    self.game_dir = None
        else:
            self.save_config()
    
    def save_config(self):
        config = {"game_dir": str(self.game_dir) if self.game_dir else ""}
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=4)
    
    def populate_theme_combo(self):
        """Populate the theme dropdown with all available themes"""
        self.theme_combo.blockSignals(True)
        self.theme_combo.clear()
        
        themes = self.theme_manager.get_all_theme_names()
        for theme in themes:
            display_name = self.theme_manager.get_theme_display_name(theme)
            self.theme_combo.addItem(display_name, theme)
        
        current_index = self.theme_combo.findData(self.current_theme)
        if current_index >= 0:
            self.theme_combo.setCurrentIndex(current_index)
        
        self.theme_combo.blockSignals(False)
    
    def on_theme_combo_changed(self, display_name):
        """Handle theme selection from dropdown"""
        current_index = self.theme_combo.currentIndex()
        if current_index >= 0:
            theme_name = self.theme_combo.itemData(current_index)
            if theme_name and theme_name != self.current_theme:
                self.theme_manager.save_theme(theme_name)
                self.apply_theme(theme_name)
    
    def on_theme_changed_external(self, theme_name):
        if theme_name != self.current_theme:
            self.apply_theme(theme_name)
            current_index = self.theme_combo.findData(theme_name)
            if current_index >= 0:
                self.theme_combo.blockSignals(True)
                self.theme_combo.setCurrentIndex(current_index)
                self.theme_combo.blockSignals(False)
    
    def apply_theme(self, theme_name):
        theme = self.theme_manager.get_theme_data(theme_name)
        self.current_theme = theme_name
        
        self.theme_manager.stop_theme_animation()
        
        self.setStyleSheet(f"""
    QMainWindow {{
        background-color: {theme['bg']};
    }}
    QWidget {{
        background-color: {theme['bg']};
        color: {theme['fg']};
        font-family: 'Segoe UI', Arial;
        font-size: 10pt;
    }}
    QPushButton {{
        background-color: {theme['button_bg']};
        color: {theme['button_fg']};
        border: 2px solid {theme['border']};
        border-radius: 5px;
        padding: 8px 16px;
        font-weight: bold;
    }}
    QPushButton:hover {{
        background-color: {theme['button_hover']};
        border-color: {theme['accent']};
    }}
    QPushButton:pressed {{
        background-color: {theme['button_active']};
    }}
    QPushButton:disabled {{
        background-color: #2a2a3e;
        color: #666;
        border-color: #333;
    }}
    QListWidget {{
        background-color: {theme['entry_bg']};
        border: 2px solid {theme['border']};
        border-radius: 5px;
        padding: 5px;
    }}
    QListWidget::item {{
        padding: 8px;
        border-radius: 3px;
        margin: 2px;
    }}
    QListWidget::item:selected {{
        background-color: {theme['accent']};
        color: white;
    }}
    QListWidget::item:hover {{
        background-color: {theme['button_hover']};
    }}
    QTextEdit {{
        background-color: #0d1117;
        color: {theme['entry_fg']};
        border: 2px solid {theme['border']};
        border-radius: 5px;
        padding: 8px;
        font-family: 'Consolas', 'Courier New', monospace;
        font-size: 9pt;
    }}
    QComboBox {{
        background-color: {theme['entry_bg']};
        border: 2px solid {theme['border']};
        border-radius: 5px;
        padding: 5px 10px;
        min-width: 150px;
    }}
    QComboBox:hover {{
        border-color: {theme['accent']};
    }}
    QComboBox::drop-down {{
        border: none;
    }}
    QComboBox::down-arrow {{
        image: none;
        border-left: 5px solid transparent;
        border-right: 5px solid transparent;
        border-top: 5px solid {theme['fg']};
        margin-right: 5px;
    }}
    QLabel {{
        color: {theme['fg']};
        font-weight: bold;
    }}
    QGroupBox {{
        border: 2px solid {theme['border']};
        border-radius: 8px;
        margin-top: 10px;
        padding-top: 10px;
        font-weight: bold;
        color: {theme['accent']};
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 15px;
        padding: 0 5px;
    }}
    QLineEdit {{
        background-color: {theme['entry_bg']};
        border: 2px solid {theme['border']};
        border-radius: 5px;
        padding: 5px 10px;
        color: {theme['fg']};
    }}
    QLineEdit:focus {{
        border-color: {theme['accent']};
    }}
    QLineEdit:disabled {{
        background-color: #2a2a3e;
        color: #666;
        border-color: #333;
    }}
    QScrollArea {{
        border: none;
        background-color: {theme['bg']};
    }}
    QFrame {{
        background-color: {theme['card_bg']};
        border: 3px solid {theme['border']};
        border-radius: 10px;
    }}
    """)
        
        for i in range(self.cards_layout.count()):
            widget = self.cards_layout.itemAt(i).widget()
            if isinstance(widget, FolderCard):
                widget.update_theme(theme)
        
        for task_id, card in self.task_cards.items():
            card.update_theme(theme)
        
        if self.theme_manager.is_animated(theme_name):
            self.theme_manager.start_theme_animation(theme_name)
            self.log_terminal(f"Started animation for theme: {self.theme_manager.get_theme_display_name(theme_name)}")
        
    def update_animated_colors(self, hex_color):
        for i in range(self.cards_layout.count()):
            widget = self.cards_layout.itemAt(i).widget()
            if isinstance(widget, FolderCard) and widget.is_selected:
                theme = self.theme_manager.get_theme_data(self.current_theme)
                button_active = theme.get('button_active', '#e94560')
                button_hover = theme.get('button_hover', '#0f3460')
                
                widget.setStyleSheet(f"""
                    QFrame {{ 
                        border-color: {hex_color}; 
                        background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                                stop:0 {button_active}, 
                                                stop:0.5 {button_hover}, 
                                                stop:1 {hex_color});
                        border-width: 5px;
                        border-style: solid;
                        border-radius: 10px;
                    }}
                """)
                widget.icon_label.setStyleSheet(f"font-size: 52pt; border: none; color: {hex_color}; font-weight: bold;")
        
        if hasattr(self, 'parent_scripts_group'):
            self.parent_scripts_group.setStyleSheet(f"QGroupBox {{ color: {hex_color}; }}")
        if hasattr(self, 'subfolder_scripts_group'):
            self.subfolder_scripts_group.setStyleSheet(f"QGroupBox {{ color: {hex_color}; }}")
    
    def init_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(15, 15, 15, 15)
        
        header = self.create_header()
        main_layout.addWidget(header)
        
        from PyQt6.QtWidgets import QSizePolicy
        
        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.setHandleWidth(8)
        self.splitter.setChildrenCollapsible(False)
        
        # Style the splitter handle to be more visible
        self.splitter.setStyleSheet("""
            QSplitter::handle {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #1e3a5f, stop:0.5 #4a90e2, stop:1 #1e3a5f);
                border: 1px solid #4a90e2;
                border-radius: 2px;
                margin: 2px 0px;
            }
            QSplitter::handle:hover {
                background-color: #5fa3e8;
                border: 2px solid #7bb9f5;
            }
        """)

        top_widget = QWidget()
        top_widget.setMinimumHeight(300)
        top_layout = QHBoxLayout(top_widget)

        left_panel = self.create_browser_panel()
        top_layout.addWidget(left_panel, 3)

        right_panel = self.create_right_panel()
        top_layout.addWidget(right_panel, 1)

        self.splitter.addWidget(top_widget)

        self.terminal_panel = self.create_terminal_panel()
        self.terminal_panel.setMinimumHeight(200)
        self.splitter.addWidget(self.terminal_panel)

        main_layout.addWidget(self.splitter)

        self.splitter.setStretchFactor(0, 1)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setSizes([500, 300])

        
        self.log_terminal("Gamer Mod Manager initialized")
        self.log_terminal(f"Base Directory: {BASE_DIR}")
        if self.game_dir:
            self.log_terminal(f"Game Directory: {self.game_dir}")
            self.load_folder(self.game_dir, is_parent=True)
        else:
            self.log_terminal("No game directory set - please configure in Settings")
        self.log_terminal("TIP: Drag & drop ZIP files or folders to auto-install mods")
    
    def create_header(self):
        """Update header with settings button reference"""
        header = QGroupBox()
        layout = QHBoxLayout(header)
        
        title = QLabel("🎮 GAMER MOD MANAGER")
        title_font = QFont("Arial", 16, QFont.Weight.Bold)
        title.setFont(title_font)
        layout.addWidget(title)
        
        layout.addStretch()
        
        cleanup_btn = QPushButton("🔓 Clear Locks")
        cleanup_btn.clicked.connect(self.clear_all_locks)
        cleanup_btn.setFixedWidth(120)
        cleanup_btn.setToolTip("Clear stale lock files")
        layout.addWidget(cleanup_btn)
        
        self.game_dir_label = QLabel(f"Game Dir: {self.game_dir if self.game_dir else 'Not Set'}")
        self.game_dir_label.setStyleSheet("font-size: 9pt;")
        layout.addWidget(self.game_dir_label)
        
        theme_label = QLabel("🌓 Theme:")
        layout.addWidget(theme_label)
        
        self.theme_combo = QComboBox()
        self.theme_combo.setMinimumWidth(150)
        self.populate_theme_combo()
        self.theme_combo.currentTextChanged.connect(self.on_theme_combo_changed)
        layout.addWidget(self.theme_combo)

        setup_btn = QPushButton("🔧 Setup Folders")
        setup_btn.clicked.connect(self.run_setup_script)
        setup_btn.setFixedWidth(130)
        setup_btn.setToolTip("Create character folders in mods directory")
        layout.addWidget(setup_btn)
        
        return header

    def clear_all_locks(self):
        from shared_theme_manager import remove_lock
        if remove_lock():
            self.log_terminal("All lock files cleared")
            QMessageBox.information(self, "Success", "Lock files cleared successfully")
        else:
            self.log_terminal("No lock files found or failed to clear")
            QMessageBox.information(self, "Info", "No lock files to clear")
    
    def create_browser_panel(self):
        """Store refresh button reference"""
        panel = QGroupBox("📁 Mod Folder Browser")
        from PyQt6.QtWidgets import QSizePolicy
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        
        nav_layout = QHBoxLayout()
        
        self.back_btn = QPushButton("⬅ Back to Parent")
        self.back_btn.clicked.connect(self.browser_back)
        self.back_btn.setVisible(False)
        nav_layout.addWidget(self.back_btn)
        
        self.browser_path_label = QLabel("Loading...")
        self.browser_path_label.setStyleSheet("font-size: 9pt;")
        nav_layout.addWidget(self.browser_path_label)
        
        nav_layout.addStretch()
        
        self.search_toggle_btn = QPushButton("🔍 Search")
        self.search_toggle_btn.setCheckable(True)
        self.search_toggle_btn.clicked.connect(self.toggle_search_bar)
        self.search_toggle_btn.setFixedWidth(100)
        nav_layout.addWidget(self.search_toggle_btn)
        
        self.refresh_btn = QPushButton("🔄 Refresh")  # Store reference
        self.refresh_btn.clicked.connect(self.refresh_current_folder)
        self.refresh_btn.setFixedWidth(100)
        nav_layout.addWidget(self.refresh_btn)
        
        layout.addLayout(nav_layout)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("🔍 Type to search folders...")
        self.search_input.textChanged.connect(self.filter_folders)
        self.search_input.setMaximumHeight(0)
        layout.addWidget(self.search_input)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.browser_scroll_area = scroll
        
        self.cards_container = QWidget()
        self.cards_layout = QGridLayout(self.cards_container)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setContentsMargins(5, 5, 5, 5)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        
        scroll.setWidget(self.cards_container)
        layout.addWidget(scroll)
        
        return panel
    
    def show_install_hint(self):
        """Show simple instruction popup"""
        dialog = InstallHintDialog(self)
        dialog.exec()
    
    def create_right_panel(self):
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setSpacing(10)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setSpacing(10)
        
        # Parent scripts
        self.parent_scripts_group = QGroupBox("🔧 Parent Folder Scripts")
        parent_layout = QVBoxLayout(self.parent_scripts_group)
        
        disable_btn = QPushButton("❌ Disable All INI")
        disable_btn.clicked.connect(lambda: self.run_script("Disableini.py"))
        parent_layout.addWidget(disable_btn)
        
        enable_btn = QPushButton("✅ Enable All")
        enable_btn.clicked.connect(lambda: self.run_script("enable_all.py"))
        parent_layout.addWidget(enable_btn)
        
        scroll_layout.addWidget(self.parent_scripts_group)
        
        # Mod scripts
        self.subfolder_scripts_group = QGroupBox("🔧 Mod Scripts")
        subfolder_layout = QVBoxLayout(self.subfolder_scripts_group)
        subfolder_layout.setSpacing(10)
        
        scripts = [
            ("find_priority.py", "🔍 Find Priority"),
            ("change_priority_for_all_V2.py", "⭐ Change Priority"),
            ("Delete_Mod.py", "🗑 Delete Mod"),
            ("Leak_Check.py", "🔒 Leak Check"),
            ("Orfix_fixnodress.py", "👗 Fix No Dress"),
            ("All_Orfix_nodress.py", "🔧 Apply ORFIX"),
            ("KEY.PY", "🔑 Key Script"),
        ]

        self.subfolder_buttons = {}
        for script_name, button_text in scripts:
            if (SCRIPTS_DIR / script_name).exists():
                btn = QPushButton(button_text)
                
                # Special handling for Delete_Mod.py
                if script_name == "Delete_Mod.py":
                    btn.clicked.connect(self.run_delete_mod_script)
                elif script_name == "All_Orfix_nodress.py":
                    btn.clicked.connect(self.run_ALL_ORFIX_script)
                else:
                    btn.clicked.connect(lambda checked, sn=script_name: self.run_script(sn))
                
                self.subfolder_buttons[script_name] = btn
                subfolder_layout.addWidget(btn)
        
        # Add "Open INI" button (initially hidden, only shown when mod selected)
        self.open_ini_btn = QPushButton("📄 Open INI")
        self.open_ini_btn.clicked.connect(self.open_master_ini)
        self.open_ini_btn.setVisible(False)
        subfolder_layout.addWidget(self.open_ini_btn)

        self.subfolder_scripts_group.setVisible(False)
        scroll_layout.addWidget(self.subfolder_scripts_group)
        
        # Profiles
        profiles_group = QGroupBox("👤 Profiles")
        profiles_layout = QVBoxLayout(profiles_group)
        
        self.profile_combo = QComboBox()
        self.update_profiles()
        profiles_layout.addWidget(QLabel("Select Profile:"))
        profiles_layout.addWidget(self.profile_combo)
        
        create_profile_btn = QPushButton("➕ Create Profile")
        create_profile_btn.clicked.connect(self.create_profile)
        profiles_layout.addWidget(create_profile_btn)
        
        deploy_btn = QPushButton("🚀 Deploy Profile")
        deploy_btn.clicked.connect(self.deploy_profile)
        profiles_layout.addWidget(deploy_btn)
        
        scroll_layout.addWidget(profiles_group)
        
        # Backup
        backup_group = QGroupBox("💾 Backup")
        backup_layout = QVBoxLayout(backup_group)
        
        backup_btn = QPushButton("📦 Create Backup")
        backup_btn.clicked.connect(self.create_backup)
        backup_layout.addWidget(backup_btn)
        
        restore_btn = QPushButton("♻ Restore Backup")
        restore_btn.clicked.connect(self.restore_backup)
        backup_layout.addWidget(restore_btn)
        
        scroll_layout.addWidget(backup_group)
        
        scroll_layout.addStretch()
        
        scroll.setWidget(scroll_content)
        layout.addWidget(scroll)
        
        return panel
    
    def create_terminal_panel(self):
        panel = QGroupBox("📊 Task Monitor")

        from PyQt6.QtWidgets import QSizePolicy
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(panel)
        
        self.task_scroll_area = QScrollArea()
        self.task_scroll_area.setWidgetResizable(True)
        self.task_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.task_cards_container = QWidget()
        self.task_cards_layout = QVBoxLayout(self.task_cards_container)
        self.task_cards_layout.setSpacing(10)
        self.task_cards_layout.setContentsMargins(5, 5, 5, 5)
        self.task_cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        self.task_scroll_area.setWidget(self.task_cards_container)
        layout.addWidget(self.task_scroll_area)
        
        btn_layout = QHBoxLayout()
        
        clear_btn = QPushButton("🗑 Clear Completed")
        clear_btn.clicked.connect(self.clear_completed_tasks)
        btn_layout.addWidget(clear_btn)
        
        btn_layout.addStretch()
        
        install_btn = QPushButton("📦 Install Mod")
        install_btn.clicked.connect(self.show_install_hint)
        btn_layout.addWidget(install_btn)
        
        layout.addLayout(btn_layout)
        
        return panel
    
    def clear_completed_tasks(self):
        """Clear completed tasks immediately"""
        for task_id, card in list(self.task_cards.items()):
            if card.status in ["success", "failed", "warning"]:
                # Disconnect all signals
                try:
                    card.close_btn.clicked.disconnect()
                    card.toggle_log_btn.clicked.disconnect()
                    card.input_field.returnPressed.disconnect()
                except:
                    pass
                
                # Clear content
                card.log_text.clear()
                card.setParent(None)  # Remove from layout
                card.deleteLater()
                del self.task_cards[task_id]
    
    def clear_all_tasks(self):
        """Clear all task cards"""
        for task_id, card in list(self.task_cards.items()):
            card.deleteLater()
            del self.task_cards[task_id]
    
    def expand_terminal_if_needed(self):
        """Expand terminal panel to maximum when running a script"""
        sizes = self.splitter.sizes()
        total_height = sum(sizes)
        
        # Expand terminal to take 70% of space when script runs
        browse_height = int(total_height * 0.5)
        terminal_height = int(total_height * 0.5)
        
        self.splitter.setSizes([browse_height, terminal_height])
        QApplication.processEvents()

    
    def create_task_card(self, task_name):
        # More aggressive auto-cleanup (max 10 instead of 15)
        completed = [tid for tid, card in list(self.task_cards.items()) 
                    if card.status in ["success", "failed", "warning"]]
        
        # Keep only last 10 completed tasks
        if len(completed) > 10:
            for tid in completed[:-10]:
                if tid in self.task_cards:
                    try:
                        card = self.task_cards[tid]
                        # Full cleanup
                        try:
                            card.toggle_log_btn.clicked.disconnect()
                            card.close_btn.clicked.disconnect()
                            card.input_field.returnPressed.disconnect()
                        except:
                            pass
                        card.log_text.clear()
                        card.logs.clear()
                        card.setParent(None)
                        card.deleteLater()
                    except:
                        pass
                    finally:
                        del self.task_cards[tid]
        
        task_id = str(uuid.uuid4())
        card = TaskCard(task_id, task_name, self.theme_manager.get_theme_data(self.current_theme))
        self.task_cards[task_id] = card
        self.task_cards_layout.addWidget(card)
        
        self.expand_terminal_if_needed()
        
        QApplication.processEvents()
        scroll_bar = self.task_scroll_area.verticalScrollBar()
        scroll_bar.setValue(scroll_bar.maximum())
        
        QTimer.singleShot(50, self._scroll_terminal_to_bottom)
        QTimer.singleShot(150, self._scroll_terminal_to_bottom)
        
        return task_id
    
    def _scroll_terminal_to_bottom(self):
        """Helper method to scroll terminal to bottom"""
        scroll_bar = self.task_scroll_area.verticalScrollBar()
        scroll_bar.setValue(scroll_bar.maximum())

    def update_task_card(self, task_id, log_message=None, status=None, status_message=None):
        if task_id in self.task_cards:
            card = self.task_cards[task_id]
            if log_message:
                card.add_log(log_message)
                
                # Auto-scroll to bottom when new logs come in
                if self.auto_scroll_enabled:
                    QApplication.processEvents()
                    self._scroll_terminal_to_bottom()
            
            if status:
                card.update_status(status, status_message or "")
                # Also scroll to bottom when status changes
                QApplication.processEvents()
                self._scroll_terminal_to_bottom()
    
    def send_terminal_input(self):
        pass
    
    def log_terminal(self, message):
        """Legacy method - now creates/updates a temporary info card"""
        # Only create info card if no other tasks are running
        if not self.task_cards or all(card.status != "running" for card in self.task_cards.values()):
            if not hasattr(self, 'info_task_id') or self.info_task_id not in self.task_cards:
                self.info_task_id = self.create_task_card("System Info")
                self.update_task_card(self.info_task_id, status="success", status_message="Ready")
            self.update_task_card(self.info_task_id, log_message=message)
        elif hasattr(self, 'info_task_id') and self.info_task_id in self.task_cards:
            # If there's a running task, just add to info card without creating new
            self.update_task_card(self.info_task_id, log_message=message)
    
    def toggle_search_bar(self):
        """Animate search bar with proper cleanup"""
        # Properly stop and delete old animation
        if hasattr(self, 'search_animation') and self.search_animation:
            self.search_animation.stop()
            try:
                self.search_animation.finished.disconnect()
            except:
                pass
            self.search_animation.deleteLater()
            self.search_animation = None
        
        if self.search_toggle_btn.isChecked():
            self.search_animation = QPropertyAnimation(self.search_input, b"maximumHeight")
            self.search_animation.setDuration(250)
            self.search_animation.setStartValue(0)
            self.search_animation.setEndValue(40)
            self.search_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
            
            # Use a lambda that cleans up after itself
            def on_anim_finished():
                self.search_input.setFocus()
                try:
                    self.search_animation.finished.disconnect()
                except:
                    pass
            
            self.search_animation.finished.connect(on_anim_finished)
            self.search_animation.start()
            self.search_toggle_btn.setText("✖ Close")
        else:
            self.search_input.clear()
            self.filter_folders("")
            self.search_animation = QPropertyAnimation(self.search_input, b"maximumHeight")
            self.search_animation.setDuration(200)
            self.search_animation.setStartValue(40)
            self.search_animation.setEndValue(0)
            self.search_animation.setEasingCurve(QEasingCurve.Type.InCubic)
            self.search_animation.start()
            self.search_toggle_btn.setText("🔍 Search")
    
    def filter_folders(self, search_text):
        """Filter visible folder cards based on search text"""
        search_text = search_text.lower().strip()
        
        visible_count = 0
        for card in self.all_folder_cards:
            if not search_text or search_text in card.folder_name.lower():
                card.setVisible(True)
                visible_count += 1
            else:
                card.setVisible(False)
    
    def update_script_visibility(self):
        self.parent_scripts_group.setVisible(not self.is_in_subfolder)
        self.subfolder_scripts_group.setVisible(self.is_in_subfolder)
        
        if self.is_in_subfolder and hasattr(self, "subfolder_buttons"):
            for name, btn in self.subfolder_buttons.items():
                btn.setVisible(True)
    
    def show_toast(self, message, success=True):
        """Show a floating toast notification"""
        toast = ToastNotification(message, self)
        
        # Change color based on success/failure
        if not success:
            toast.setStyleSheet("""
                QLabel {
                    background-color: rgba(231, 76, 60, 200);
                    color: white;
                    padding: 15px 25px;
                    border-radius: 8px;
                    font-size: 11pt;
                    font-weight: bold;
                    border: 2px solid rgba(192, 57, 43, 255);
                }
            """)
        
        toast.show_toast()
    
    def refresh_current_folder(self):
        if self.current_browse_path:
            self.load_folder(self.current_browse_path, is_parent=not self.is_in_subfolder)
            self.show_toast("🔄 Folder Refreshed")
    
    def load_folder(self, folder_path, is_parent=False):
        folder_path = Path(folder_path)
        if not folder_path.exists():
            QMessageBox.warning(self, "Error", "Folder does not exist")
            return
        
        # SAVE scroll position BEFORE clearing
        if not is_parent and not self.is_in_subfolder:
            if self.browser_scroll_area:
                scroll_bar = self.browser_scroll_area.verticalScrollBar()
                self.saved_scroll_position = scroll_bar.value()
        
        # Clear old widget from scroll area
        old_widget = self.browser_scroll_area.widget()
        if old_widget and old_widget != self.cards_container:
            old_widget.deleteLater()
        
        # Clear cards AND set scroll area widget back
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item.widget():
                widget = item.widget()
                if isinstance(widget, FolderCard):
                    try:
                        widget.cleanup()
                    except:
                        pass
                widget.deleteLater()
        
        # IMPORTANT: Re-set the cards_container as the scroll widget
        self.browser_scroll_area.setWidget(self.cards_container)
        
        self.all_folder_cards.clear()
        self.selected_mod_path = None
        self.selected_card = None
        
        self.current_browse_path = folder_path
        self.browser_path_label.setText(str(folder_path))
        
        if is_parent:
            self.parent_browse_path = folder_path
            self.is_in_subfolder = False
            self.back_btn.setVisible(False)
            
            # Restore scroll position when returning to depth 1
            if self.saved_scroll_position is not None and self.browser_scroll_area:
                QTimer.singleShot(100, self._restore_scroll_position)
        else:
            self.is_in_subfolder = True
            self.back_btn.setVisible(True)
        
        self.update_script_visibility()
        
        try:
            folders = [f for f in folder_path.iterdir() if f.is_dir()]
            folders.sort(key=lambda x: x.name.lower())
            
            row = 0
            col = 0
            max_cols = 5
            
            current_theme = self.theme_manager.get_theme_data(self.current_theme)
            for folder in folders:
                card = FolderCard(folder.name, str(folder), is_mod=not is_parent, theme=current_theme)
                card.clicked.connect(self.on_card_clicked)
                self.cards_layout.addWidget(card, row, col)
                self.all_folder_cards.append(card)
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
            
        except PermissionError:
            QMessageBox.warning(self, "Error", "Permission denied to access this folder")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading folder:\n{str(e)}")

        if self.is_in_subfolder and self.current_browse_path and self.parent_browse_path:
            try:
                folder_depth = len(self.current_browse_path.relative_to(self.parent_browse_path).parts)
            except ValueError:
                folder_depth = 0

            # Hide "Open INI" button when no specific mod is selected
            if hasattr(self, "open_ini_btn"):
                self.open_ini_btn.setVisible(False)

            if folder_depth > 1:
                allowed_scripts = ["change_priority_for_all_V2.py", "find_priority.py", "KEY.PY", "Delete_Mod.py", "All_Orfix_nodress.py"]
                for name, btn in self.subfolder_buttons.items():
                    if name in allowed_scripts:
                        btn.setVisible(True)
                    else:
                        btn.setVisible(False)
            else:
                for name, btn in self.subfolder_buttons.items():
                    btn.setVisible(name != "change_priority_for_all_V2.py")

    def on_card_clicked(self, folder_path):
        if not self.is_in_subfolder:
            self.load_folder(folder_path, is_parent=False)
            self.selected_mod_path = None
            self.selected_card = None
        else:
            if self.selected_card:
                self.selected_card.set_selected(False)
            
            self.selected_mod_path = Path(folder_path)
            
            for i in range(self.cards_layout.count()):
                widget = self.cards_layout.itemAt(i).widget()
                if isinstance(widget, FolderCard) and widget.folder_path == folder_path:
                    widget.set_selected(True)
                    self.selected_card = widget
                    break
            
            task_id = self.create_task_card(f"Mod Selected: {self.selected_mod_path.name}")
            self.update_task_card(task_id, log_message=f"Name: {self.selected_mod_path.name}")
            self.update_task_card(task_id, log_message=f"Path: {self.selected_mod_path}")
            
            try:
                ini_files = list(self.selected_mod_path.rglob("*.ini"))
                ini_files = [f for f in ini_files if not f.name.lower().startswith('disabled') 
                            and f.name.lower() != 'desktop.ini']
                self.update_task_card(task_id, log_message=f"INI Files: {len(ini_files)}")
            except:
                self.update_task_card(task_id, log_message="INI Files: Unknown")
            
            self.update_task_card(task_id, 
                                log_message="Use scripts panel to perform actions",
                                status="success",
                                status_message="Mod ready")
            
            if hasattr(self, "subfolder_buttons"):
                self.subfolder_scripts_group.setVisible(True)
                
                try:
                    folder_depth = len(self.selected_mod_path.relative_to(self.parent_browse_path).parts)
                except ValueError:
                    folder_depth = 1
                
                if hasattr(self, "open_ini_btn"):
                    self.open_ini_btn.setVisible(folder_depth > 1)
                
                if folder_depth > 1:
                    allowed_scripts = ["change_priority_for_all_V2.py", "find_priority.py", "KEY.PY", "Delete_Mod.py", "All_Orfix_nodress.py"]
                    for name, btn in self.subfolder_buttons.items():
                        btn.setVisible(name in allowed_scripts)
                else:
                    for name, btn in self.subfolder_buttons.items():
                        btn.setVisible(name in ["change_priority_for_all_V2.py", "find_priority.py"])
    
    def _restore_scroll_position(self):
        """Helper method to restore saved scroll position"""
        if self.browser_scroll_area and self.saved_scroll_position is not None:
            scroll_bar = self.browser_scroll_area.verticalScrollBar()
            scroll_bar.setValue(self.saved_scroll_position)
            # Force a second update with captured value
            saved_pos = self.saved_scroll_position  # Capture by value
            QTimer.singleShot(50, lambda pos=saved_pos, sb=scroll_bar: sb.setValue(pos))

    def browser_back(self):
        if self.parent_browse_path:
            self.load_folder(self.parent_browse_path, is_parent=True)
    
    def clear_terminal(self):
        """Clear all completed task cards"""
        self.clear_completed_tasks()
    
    def open_settings(self):
        game_dir = QFileDialog.getExistingDirectory(
            self, 
            "Select Game Directory",
            str(self.game_dir) if self.game_dir else ""
        )
        if game_dir:
            self.game_dir = Path(game_dir)
            self.save_config()
            self.game_dir_label.setText(f"Game Dir: {self.game_dir}")
            self.log_terminal(f"Game directory set to: {self.game_dir}")
            self.load_folder(self.game_dir, is_parent=True)
            QMessageBox.information(self, "Success", f"Game directory set to:\n{self.game_dir}")
    
    def create_profile(self):
        profile_name, ok = QInputDialog.getText(self, "Create Profile", "Enter Profile Name:")
        if ok and profile_name:
            profile_dir = PROFILES_DIR / profile_name
            profile_dir.mkdir(exist_ok=True)
            profile_config = {"name": profile_name, "mods": [], "created": datetime.now().isoformat()}
            with open(profile_dir / "config.json", "w") as f:
                json.dump(profile_config, f, indent=4)
            self.update_profiles()
            self.log_terminal(f"Profile '{profile_name}' created")
            QMessageBox.information(self, "Success", f"Profile '{profile_name}' created")
    
    def update_profiles(self):
        self.profile_combo.clear()
        for profile_dir in PROFILES_DIR.iterdir():
            if profile_dir.is_dir() and (profile_dir / "config.json").exists():
                self.profile_combo.addItem(profile_dir.name)
    
    def deploy_profile(self):
        if not self.game_dir or not self.game_dir.exists():
            QMessageBox.warning(self, "Error", "Please set a valid game directory first")
            return
        task_id = self.create_task_card("Deploy Profile")
        self.update_task_card(task_id, 
                            log_message="Deploying mods...",
                            status="success",
                            status_message="Ready")
        QMessageBox.information(self, "Deploy", "Deploy functionality ready")
    
    def create_backup(self):
        # Determine what to backup based on current context
        if self.is_in_subfolder and self.selected_mod_path:
            # Depth 2: Backup the parent folder containing the selected mod
            backup_source = self.selected_mod_path.parent
            backup_type = "Character Folder"
            source_name = backup_source.name
            parent_path = str(self.parent_browse_path) if self.parent_browse_path else str(backup_source.parent)
        elif self.current_browse_path:
            # Depth 1: Backup current parent folder
            backup_source = self.current_browse_path
            backup_type = "Folder"
            source_name = self.current_browse_path.name
            parent_path = str(self.current_browse_path.parent)
        else:
            QMessageBox.warning(self, "Error", "No folder selected for backup")
            return
        
        if not backup_source.exists():
            QMessageBox.warning(self, "Error", "Selected folder does not exist")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_{source_name}_{timestamp}"
        backup_dir = BACKUPS_DIR / backup_name
        
        # Create metadata
        metadata = {
            "backup_name": backup_name,
            "backup_type": backup_type,
            "source_name": source_name,
            "source_path": str(backup_source),
            "parent_path": parent_path,
            "timestamp": timestamp,
            "created": datetime.now().isoformat()
        }
        
        task_id = self.create_task_card(f"Backup: {backup_type} - {source_name}")
        self.update_task_card(task_id, log_message=f"Backing up: {backup_source}")
        self.update_task_card(task_id, log_message=f"Destination: {backup_dir}")
        self.update_task_card(task_id, log_message="Please wait, this may take a while...")
        
        self.backup_worker = BackupWorker(backup_source, backup_dir, 'backup', metadata)
        self.backup_worker.progress.connect(lambda msg: self.update_task_card(task_id, log_message=msg))
        self.backup_worker.finished.connect(self.backup_worker.deleteLater)
        
        def on_backup_finished(success, message, size_mb):
            if success:
                self.update_task_card(task_id, log_message=f"{message} Size: {size_mb:.2f} MB",
                                    status="success", status_message="Complete")
                QMessageBox.information(self, "Success", 
                    f"{backup_type} backup created:\n{backup_dir}\n\nSize: {size_mb:.2f} MB")
            else:
                self.update_task_card(task_id, log_message=f"Backup failed: {message}",
                                    status="failed", status_message="Failed")
                QMessageBox.critical(self, "Error", f"Backup failed:\n{message}")
        
        self.backup_worker.finished.connect(on_backup_finished)
        self.backup_worker.start()

    def restore_backup(self):
        backups = []
        for item in BACKUPS_DIR.iterdir():
            if item.is_dir():
                metadata_file = BACKUPS_DIR / f"{item.name}_metadata.json"
                if metadata_file.exists():
                    try:
                        with open(metadata_file, 'r') as f:
                            metadata = json.load(f)
                        backups.append((item, metadata))
                    except:
                        backups.append((item, {"backup_name": item.name, "backup_type": "Unknown"}))
                else:
                    backups.append((item, {"backup_name": item.name, "backup_type": "Legacy"}))
        
        if not backups:
            QMessageBox.warning(self, "No Backups", "No backups found")
            return
        
        # Create display names with type and source info
        backup_choices = []
        for backup_dir, metadata in backups:
            backup_type = metadata.get('backup_type', 'Unknown')
            source_name = metadata.get('source_name', backup_dir.name)
            timestamp = metadata.get('timestamp', 'Unknown')
            display = f"[{backup_type}] {source_name} - {timestamp}"
            backup_choices.append(display)
        
        choice, ok = QInputDialog.getItem(self, "Restore Backup", 
                                        "Select backup to restore:", 
                                        backup_choices, 0, False)
        
        if ok and choice:
            selected_index = backup_choices.index(choice)
            backup_dir, metadata = backups[selected_index]
            
            # Determine restore destination
            backup_type = metadata.get('backup_type', 'Unknown')
            source_name = metadata.get('source_name')
            
            if backup_type in ["Character Folder", "Mod"]:  # Added "Character Folder" here
                # Restore character folder or mod to current parent folder or original parent
                if self.parent_browse_path:
                    restore_dest = self.parent_browse_path / source_name
                else:
                    parent_path = metadata.get('parent_path')
                    if parent_path and Path(parent_path).exists():
                        restore_dest = Path(parent_path) / source_name
                    else:
                        QMessageBox.warning(self, "Error", 
                            "Cannot determine restore location. Please navigate to the parent folder first.")
                        return
            elif backup_type == "Folder":
                # Restore folder to its parent location
                parent_path = metadata.get('parent_path')
                if parent_path and Path(parent_path).exists():
                    restore_dest = Path(parent_path) / source_name
                elif self.current_browse_path:
                    restore_dest = self.current_browse_path.parent / source_name
                else:
                    QMessageBox.warning(self, "Error", "Cannot determine restore location.")
                    return
            else:
                QMessageBox.warning(self, "Unknown Backup Type", 
                    f"This backup type is unknown. Please restore manually.")
                return
            
            reply = QMessageBox.question(self, "Confirm Restore",
                f"Restore '{metadata.get('backup_name')}'?\n\n"
                f"Type: {backup_type}\n"
                f"Source: {source_name}\n"
                f"Restore to: {restore_dest}\n\n"
                f"Existing files will be overwritten.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            
            if reply == QMessageBox.StandardButton.Yes:
                task_id = self.create_task_card(f"Restore: {source_name}")
                self.update_task_card(task_id, log_message=f"Restoring from {backup_dir}...")
                self.update_task_card(task_id, log_message=f"Target: {restore_dest}")
                
                self.backup_worker = BackupWorker(backup_dir, restore_dest, 'restore')
                self.backup_worker.progress.connect(
                    lambda msg, task_id=task_id: self.update_task_card(task_id, log_message=msg)
                )
                
                # Capture all needed variables with default arguments
                def on_restore_finished(success, message, size_mb, 
                                    task_id=task_id, source_name=source_name):
                    if success:
                        self.update_task_card(task_id, log_message=message, 
                                            status="success", status_message="Complete")
                        QMessageBox.information(self, "Success", "Backup restored successfully!")
                        if self.current_browse_path and self.current_browse_path.exists():
                            self.load_folder(self.current_browse_path, is_parent=not self.is_in_subfolder)
                    else:
                        self.update_task_card(task_id, log_message=f"Restore failed: {message}", 
                                            status="failed", status_message="Failed")
                        QMessageBox.critical(self, "Error", f"Restore failed:\n{message}")
                
                self.backup_worker.finished.connect(on_restore_finished)
                self.backup_worker.start()
    
    def run_script(self, script_name):
        # Clean up old script runner if it exists
        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                              "Cannot run scripts while installation is in progress.\n"
                              "Please wait for the installation to complete.")
            return
        if hasattr(self, 'script_runner') and self.script_runner is not None:
            try:
                self.script_runner.output.disconnect()
                self.script_runner.error.disconnect()
                self.script_runner.finished.disconnect()
                self.script_runner.folder_detected.disconnect()
            except:
                pass
            
            if self.script_runner.isRunning():
                self.script_runner.quit()
                self.script_runner.wait(1000)
            
            self.script_runner.deleteLater()
            self.script_runner = None
        
        script_path = SCRIPTS_DIR / script_name
        
        if not script_path.exists():
            QMessageBox.warning(self, "Error", f"Script not found: {script_name}")
            return
        
        if script_name == "KEY.PY" and is_locked():
            QMessageBox.warning(self, "Already Running", 
                              "Key Editor is already open!\nPlease close it first before opening another instance.")
            task_id = self.create_task_card("Key Editor")
            self.update_task_card(task_id, 
                                log_message="Key Editor already running",
                                status="warning",
                                status_message="Already open")
            return
        
        working_dir = SCRIPTS_DIR
        args = []
        task_description = script_name
        
        # Special handling for KEY.PY when a mod is selected (depth 3)
        if script_name == "KEY.PY" and self.selected_mod_path:
            args = [str(self.selected_mod_path)]
            working_dir = self.selected_mod_path
            task_description = f"Key Editor → {self.selected_mod_path.name}"
        
        # Other scripts with selected mod
        elif script_name in ["change_priority_for_all_V2.py", "find_priority.py", "All_Orfix_nodress.py"] and self.selected_mod_path:
            args = [str(self.selected_mod_path)]
            working_dir = self.selected_mod_path
            task_description = f"{script_name} → {self.selected_mod_path.name}"
            
            if script_name == "find_priority.py":
                args.append("0")
        
        # Depth 2 (in subfolder, no specific mod selected)
        elif self.is_in_subfolder and self.current_browse_path:
            args = [str(self.current_browse_path)]
            working_dir = self.current_browse_path
            task_description = f"{script_name} in {self.current_browse_path.name}"
        
        # Depth 1 (parent folder)
        elif self.current_browse_path:
            args = [str(self.current_browse_path)]
            working_dir = self.current_browse_path
            task_description = f"{script_name} in {self.current_browse_path.name}"
        
        task_id = self.create_task_card(task_description)
        
        # Special handling for find_priority.py and Leak_Check.py
        is_find_priority = script_name == "find_priority.py"
        is_leak_check = script_name == "Leak_Check.py"
        is_orfix_nodress = script_name == "All_Orfix_nodress.py"
        priority_results = []
        leak_check_result = None
        
        self.script_runner = ScriptRunner(script_path, None, working_dir, *args)
        
        def handle_output(msg):
            nonlocal leak_check_result
            
            if is_find_priority:
                # Only collect priority results, don't show logs
                if "Priority:" in msg or "Path:" in msg:
                    priority_results.append(msg)
            elif is_leak_check:
                # Only show the final result message
                if "look good" in msg or "issues found" in msg or "error" in msg.lower():
                    leak_check_result = msg
            else:
                # Show all output for all other scripts including ORFIX
                self.update_task_card(task_id, log_message=msg)
        
        def on_script_finished():
            exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
            if exit_code == 0:
                if is_find_priority and priority_results:
                    # Format priority results in a more readable way
                    formatted_lines = []
                    current_priority = None
                    
                    for line in priority_results:
                        if "Priority:" in line:
                            if current_priority is not None:
                                formatted_lines.append("")  # Empty line between entries
                            current_priority = line.split("Priority:")[1].strip()
                            formatted_lines.append(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                            formatted_lines.append(f"🔢 Priority: {current_priority}")
                        elif "Path:" in line:
                            path = line.split("Path:")[1].strip()
                            # Extract just the folder name from the path
                            folder_name = Path(path).parent.name
                            file_name = Path(path).name
                            formatted_lines.append(f"📁 {folder_name} → {file_name}")
                    
                    formatted_results = "\n".join(formatted_lines)
                    priority_count = len([r for r in priority_results if 'Priority:' in r])
                    
                    self.update_task_card(task_id, 
                                        log_message=formatted_results,
                                        status="success",
                                        status_message=f"Found {priority_count} priorities")
                elif is_leak_check:
                    # Show leak check result
                    if leak_check_result:
                        self.update_task_card(task_id, 
                                            log_message=leak_check_result,
                                            status="success",
                                            status_message="Done")
                    else:
                        self.update_task_card(task_id, 
                                            log_message="Leak check completed",
                                            status="success",
                                            status_message="Complete")
                else:
                    self.update_task_card(task_id, 
                                        log_message="Completed successfully",
                                        status="success",
                                        status_message="Complete")
            else:
                self.update_task_card(task_id,
                                    log_message=f"Exited with exit code {exit_code}",
                                    status="failed",
                                    status_message=f"Failed (code {exit_code})")
            
            # Silently refresh without showing notification
            if self.current_browse_path:
                self.load_folder(self.current_browse_path, is_parent=not self.is_in_subfolder)
        
        self.script_runner.output.connect(handle_output)
        self.script_runner.error.connect(lambda msg, task_id=task_id: 
                                        self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        self.script_runner.finished.connect(on_script_finished)
        self.script_runner.start()
        
        if task_id in self.task_cards:
            card = self.task_cards[task_id]
            card.show_input_field()
            card.input_field.returnPressed.connect(
                lambda: self._send_card_input(task_id, card)
            )
    
    def run_ALL_ORFIX_script(self):
        """Handle ALL_ORFIX_Mod.py - automatic at depth 3, manual at depth 2"""

        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                              "Cannot run scripts while installation is in progress.\n"
                              "Please wait for the installation to complete.")
            return
        
        # Depth 3: Mod is selected - automatic deletion with confirmation
        if self.selected_mod_path:
            # Get the character folder (parent of selected mod)
            character_folder = self.selected_mod_path.parent
            
            # Get mod priority from any INI file in the mod folder
            mod_priority = None
            try:
                for ini_file in self.selected_mod_path.rglob("*.ini"):
                    if ini_file.name.lower() != "desktop.ini" and not ini_file.name.lower().startswith("disabled"):
                        with open(ini_file, 'r', encoding='utf-8') as f:
                            for line in f:
                                if line.lower().startswith("match_priority ="):
                                    try:
                                        mod_priority = int(line.split("=")[1].strip())
                                        break
                                    except ValueError:
                                        pass
                        if mod_priority is not None:
                            break
            except Exception as e:
                pass
            
            if mod_priority is None:
                QMessageBox.warning(self, "Priority Not Found", 
                                  "Could not find priority value in the selected mod.\n"
                                  "Please ensure the mod has valid INI files.")
                return
            
            # Confirmation dialog
            mod_name = self.selected_mod_path.name
            char_name = character_folder.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Mod FIX",
                f"Are you sure you want to Apply Orfix Fix?\n\n"
                f"Mod: {mod_name}\n"
                f"Character: {char_name}\n"
                f"Priority: {mod_priority}\n\n"
                f"Path: {self.selected_mod_path}\n\n"
                f"This will:\n"
                f"  • Update the INI\n\n"
                f"This action cannot be undone!",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return
            
            # Run the delete script with automatic inputs
            script_path = SCRIPTS_DIR / "All_Orfix_nodress.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "All_Orfix not found")
                return
            
            task_id = self.create_task_card(f"Fix Mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Fixing mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Character folder: {char_name}")
            self.update_task_card(task_id, log_message=f"Priority: {mod_priority}")
            
            # Create script runner that auto-answers prompts
            self.script_runner = ScriptRunner(script_path, None, character_folder, str(character_folder))
            
            # Track if we've sent inputs
            priority_sent = False
            confirm_sent = False
            
            def handle_output(msg):
                nonlocal priority_sent, confirm_sent
                self.update_task_card(task_id, log_message=msg)
                
                # Auto-answer the priority input prompt
                if "Enter priority number (0 for all" in msg and not priority_sent:
                    priority_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input(str(mod_priority)))
                    self.update_task_card(task_id, log_message=f"Auto-input: {mod_priority}")
                
                elif "Enter priority number" in msg and not confirm_sent:
                    confirm_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input("/"))
                    self.update_task_card(task_id, log_message="Auto-input: y (confirmed)")
            
            self.script_runner.output.connect(handle_output)
            self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
            
            def on_delete_finished():
                exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message=f"Mod '{mod_name}' Fixed successfully",
                                        status="success",
                                        status_message="Fixed")
                    
                    # Clear selection and refresh
                    self.selected_mod_path = None
                    self.selected_card = None
                    
                    # Navigate back to character folder
                    if character_folder.exists():
                        self.load_folder(character_folder, is_parent=False)
                    else:
                        # Character folder was deleted, go back to parent
                        self.browser_back()
                    
                    self.show_toast(f"✓ Fixed: {mod_name}", success=True)
                else:
                    self.update_task_card(task_id,
                                        log_message=f"Failed to Fix mod (exit code {exit_code})",
                                        status="failed",
                                        status_message="Failed")
                    QMessageBox.critical(self, "Fix Failed", 
                                       f"Failed to Fix mod '{mod_name}'\nCheck the task log for details.")
            
            self.script_runner.finished.connect(on_delete_finished)
            self.script_runner.start()

        else:
            if not self.current_browse_path:
                QMessageBox.warning(self, "Error", "No character folder selected")
                return
            
            script_path = SCRIPTS_DIR / "All_Orfix_nodress.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "All_Orfix not found")
                return
            
            task_id = self.create_task_card(f"Fix Mod (Manual)")
            self.update_task_card(task_id, log_message=f"Running All_Orfix in: {self.current_browse_path.name}")
            self.update_task_card(task_id, log_message="Please enter the priority number when prompted...")
            
            # Run script normally - user will provide input manually
            self.script_runner = ScriptRunner(script_path, None, self.current_browse_path, str(self.current_browse_path))
            
            self.script_runner.output.connect(lambda msg: self.update_task_card(task_id, log_message=msg))
            self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
            
            def on_manual_delete_finished():
                exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message="Fix completed",
                                        status="success",
                                        status_message="Complete")
                    
                    # Refresh the current folder
                    if self.current_browse_path and self.current_browse_path.exists():
                        self.load_folder(self.current_browse_path, is_parent=False)
                    
                    self.show_toast("✓ Mod Fixed", success=True)
                else:
                    self.update_task_card(task_id,
                                        log_message=f"Process exited with code {exit_code}",
                                        status="warning" if exit_code == 0 else "failed",
                                        status_message="Complete" if exit_code == 0 else "Failed")
            
            self.script_runner.finished.connect(on_manual_delete_finished)
            self.script_runner.start()
            
            # Enable input field for manual mode
            if task_id in self.task_cards:
                card = self.task_cards[task_id]
                card.show_input_field()
                card.input_field.returnPressed.connect(
                    lambda: self._send_card_input(task_id, card)
                )
    def open_master_ini(self):
        """Open the master INI file of the selected mod"""
        if not self.selected_mod_path:
            QMessageBox.warning(self, "No Mod Selected", "Please select a mod first")
            return
        
        # Look for the master INI file
        master_ini = None
        
        try:
            # Get all INI files, excluding desktop.ini, disabled, and icon files
            ini_files = list(self.selected_mod_path.glob("*.ini"))
            ini_files = [
                file for file in ini_files
                if file.name.lower() != "desktop.ini"
                and "disabled" not in file.name.lower()
                and "icon" not in file.name.lower()
            ]
            
            if not ini_files:
                QMessageBox.warning(self, "No INI Found", 
                                  f"No valid INI file found in:\n{self.selected_mod_path}")
                return
            
            # Look for the master INI file (marked with "; Merged Mod")
            for ini_file in ini_files:
                try:
                    with open(ini_file, 'r', encoding='utf-8') as f:
                        for line in f:
                            if line.strip().lower().startswith("; merged mod"):
                                master_ini = ini_file
                                break
                    if master_ini:
                        break
                except Exception:
                    continue
            
            # If no master INI found with marker, use the first valid INI
            if not master_ini and ini_files:
                master_ini = ini_files[0]
            
            if not master_ini:
                QMessageBox.warning(self, "No INI Found", 
                                  f"No valid INI file found in:\n{self.selected_mod_path}")
                return
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error searching for INI files:\n{e}")
            return
        
        # Open the INI file with the default text editor
        task_id = self.create_task_card(f"Open INI: {self.selected_mod_path.name}")
        self.update_task_card(task_id, log_message=f"Opening: {master_ini.name}")
        self.update_task_card(task_id, log_message=f"Path: {master_ini}")
        
        try:
            if sys.platform == 'win32':
                os.startfile(str(master_ini))
            elif sys.platform == 'darwin':  # macOS
                subprocess.run(['open', str(master_ini)])
            else:  # Linux
                subprocess.run(['xdg-open', str(master_ini)])
            
            self.update_task_card(task_id, 
                                log_message="INI file opened successfully",
                                status="success",
                                status_message="Opened")
        except Exception as e:
            self.update_task_card(task_id,
                                log_message=f"Failed to open INI: {e}",
                                status="failed",
                                status_message="Failed")
            QMessageBox.critical(self, "Error", f"Failed to open INI file:\n{e}")
    
    def run_delete_mod_script(self):
        """Handle Delete_Mod.py - automatic at depth 3, manual at depth 2"""
        
        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                              "Cannot run scripts while installation is in progress.\n"
                              "Please wait for the installation to complete.")
            return
        # Depth 3: Mod is selected - automatic deletion with confirmation
        if self.selected_mod_path:
            # Get the character folder (parent of selected mod)
            character_folder = self.selected_mod_path.parent
            
            # Get mod priority from any INI file in the mod folder
            mod_priority = None
            try:
                for ini_file in self.selected_mod_path.rglob("*.ini"):
                    if ini_file.name.lower() != "desktop.ini" and not ini_file.name.lower().startswith("disabled"):
                        with open(ini_file, 'r', encoding='utf-8') as f:
                            for line in f:
                                if line.lower().startswith("match_priority ="):
                                    try:
                                        mod_priority = int(line.split("=")[1].strip())
                                        break
                                    except ValueError:
                                        pass
                        if mod_priority is not None:
                            break
            except Exception as e:
                pass
            
            if mod_priority is None:
                QMessageBox.warning(self, "Priority Not Found", 
                                  "Could not find priority value in the selected mod.\n"
                                  "Please ensure the mod has valid INI files.")
                return
            
            # Confirmation dialog
            mod_name = self.selected_mod_path.name
            char_name = character_folder.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Mod Deletion",
                f"Are you sure you want to delete this mod?\n\n"
                f"Mod: {mod_name}\n"
                f"Character: {char_name}\n"
                f"Priority: {mod_priority}\n\n"
                f"Path: {self.selected_mod_path}\n\n"
                f"This will:\n"
                f"  • Delete the mod folder and all its contents\n"
                f"  • Remove it from the master INI file\n"
                f"  • Update the swapvar values\n\n"
                f"This action cannot be undone!",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return
            
            # Run the delete script with automatic inputs
            script_path = SCRIPTS_DIR / "Delete_Mod.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "Delete_Mod.py not found")
                return
            
            task_id = self.create_task_card(f"Delete Mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Deleting mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Character folder: {char_name}")
            self.update_task_card(task_id, log_message=f"Priority: {mod_priority}")
            
            # Create script runner that auto-answers prompts
            self.script_runner = ScriptRunner(script_path, None, character_folder, str(character_folder))
            
            # Track if we've sent inputs
            priority_sent = False
            confirm_sent = False
            
            def handle_output(msg):
                nonlocal priority_sent, confirm_sent
                self.update_task_card(task_id, log_message=msg)
                
                # Auto-answer the priority input prompt
                if "Enter the Mod index to remove" in msg and not priority_sent:
                    priority_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input(str(mod_priority)))
                    self.update_task_card(task_id, log_message=f"Auto-input: {mod_priority}")
                
                # Auto-answer the confirmation prompt
                elif "Do you want to delete" in msg and not confirm_sent:
                    confirm_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input("y"))
                    self.update_task_card(task_id, log_message="Auto-input: y (confirmed)")
            
            self.script_runner.output.connect(handle_output)
            self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
            
            def on_delete_finished():
                exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message=f"Mod '{mod_name}' deleted successfully",
                                        status="success",
                                        status_message="Deleted")
                    
                    # Clear selection and refresh
                    self.selected_mod_path = None
                    self.selected_card = None
                    
                    # Navigate back to character folder
                    if character_folder.exists():
                        self.load_folder(character_folder, is_parent=False)
                    else:
                        # Character folder was deleted, go back to parent
                        self.browser_back()
                    
                    self.show_toast(f"✓ Deleted: {mod_name}", success=True)
                else:
                    self.update_task_card(task_id,
                                        log_message=f"Failed to delete mod (exit code {exit_code})",
                                        status="failed",
                                        status_message="Failed")
                    QMessageBox.critical(self, "Deletion Failed", 
                                       f"Failed to delete mod '{mod_name}'\nCheck the task log for details.")
            
            self.script_runner.finished.connect(on_delete_finished)
            self.script_runner.start()
        
        # Depth 2: No mod selected - manual deletion (original behavior)
        else:
            if not self.current_browse_path:
                QMessageBox.warning(self, "Error", "No character folder selected")
                return
            
            script_path = SCRIPTS_DIR / "Delete_Mod.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "Delete_Mod.py not found")
                return
            
            task_id = self.create_task_card(f"Delete Mod (Manual)")
            self.update_task_card(task_id, log_message=f"Running Delete_Mod.py in: {self.current_browse_path.name}")
            self.update_task_card(task_id, log_message="Please enter the priority number when prompted...")
            
            # Run script normally - user will provide input manually
            self.script_runner = ScriptRunner(script_path, None, self.current_browse_path, str(self.current_browse_path))
            
            self.script_runner.output.connect(lambda msg: self.update_task_card(task_id, log_message=msg))
            self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
            
            def on_manual_delete_finished():
                exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message="Deletion completed",
                                        status="success",
                                        status_message="Complete")
                    
                    # Refresh the current folder
                    if self.current_browse_path and self.current_browse_path.exists():
                        self.load_folder(self.current_browse_path, is_parent=False)
                    
                    self.show_toast("✓ Mod deleted", success=True)
                else:
                    self.update_task_card(task_id,
                                        log_message=f"Process exited with code {exit_code}",
                                        status="warning" if exit_code == 0 else "failed",
                                        status_message="Complete" if exit_code == 0 else "Failed")
            
            self.script_runner.finished.connect(on_manual_delete_finished)
            self.script_runner.start()
            
            # Enable input field for manual mode
            if task_id in self.task_cards:
                card = self.task_cards[task_id]
                card.show_input_field()
                card.input_field.returnPressed.connect(
                    lambda: self._send_card_input(task_id, card)
                )
    
    def _send_card_input(self, task_id, card):
        if self.script_runner and self.script_runner.isRunning():
            text = card.input_field.text()
            if text:
                self.update_task_card(task_id, log_message=f"Input: {text}")
                self.script_runner.write_input(text)
                card.input_field.clear()
    
    def on_script_finished(self):
        """Legacy method for compatibility"""
        if self.current_browse_path:
            self.refresh_current_folder()
    
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()
    
    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if not urls:
            return
        
        valid_paths = []
        for url in urls:
            path = Path(url.toLocalFile())
            if not path.exists():
                continue
            
            if path.is_file() and path.suffix.lower() in ['.zip', '.rar', '.7z']:
                valid_paths.append(path)
            elif path.is_dir():
                valid_paths.append(path)
        
        if not valid_paths:
            QMessageBox.warning(self, "No Valid Files", 
                              "No valid ZIP files or folders were dropped.\n"
                              "Please drop ZIP files or mod folders.")
            return
        
        if not self.game_dir or not self.game_dir.exists():
            task_id = self.create_task_card("Mod Installation")
            self.update_task_card(task_id,
                                log_message="Game directory not set",
                                status="failed",
                                status_message="Please set game directory in Settings")
            QMessageBox.critical(self, "Game Directory Not Set", 
                               "Please set your game directory in Settings first.")
            return
        
        auto_installer_script = SCRIPTS_DIR / "auto_mod_installer.py"
        if not auto_installer_script.exists():
            task_id = self.create_task_card("Mod Installation")
            self.update_task_card(task_id,
                                log_message="auto_mod_installer.py not found",
                                status="failed",
                                status_message="Installation script missing")
            QMessageBox.critical(self, "Script Not Found", 
                               f"auto_mod_installer.py not found in:\n{SCRIPTS_DIR}")
            return
        
        if len(valid_paths) > 1:
            reply = QMessageBox.question(
                self,
                "Bulk Install Confirmation",
                f"Install {len(valid_paths)} mods?\n\n" + 
                "\n".join(f"• {p.name}" for p in valid_paths[:10]) +
                (f"\n... and {len(valid_paths) - 10} more" if len(valid_paths) > 10 else ""),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply != QMessageBox.StandardButton.Yes:
                return
        
        # DISABLE ALL SCRIPTS BEFORE STARTING
        self.is_installing = True
        self._set_scripts_enabled(False)
        
        mods_base_path = self.game_dir
        
        bulk_task_id = self.create_task_card(f"Bulk Install ({len(valid_paths)} mods)")
        self.update_task_card(bulk_task_id, 
                            log_message=f"Installing {len(valid_paths)} mod(s) to {mods_base_path}")
        self.update_task_card(bulk_task_id, 
                            log_message="⚠️ All scripts disabled during installation")
        
        self._bulk_install_queue = valid_paths.copy()
        self._bulk_install_current_index = 0
        self._bulk_install_destination = mods_base_path
        self._bulk_updated_folders = []
        self._bulk_task_id = bulk_task_id
        self._process_next_bulk_install()
        
        event.acceptProposedAction()
    
    def _process_next_bulk_install(self):
        if self._bulk_install_current_index >= len(self._bulk_install_queue):
            total = len(self._bulk_install_queue)
            self.update_task_card(self._bulk_task_id,
                                log_message=f"All {total} mod(s) processed",
                                status="success",
                                status_message=f"Installed {total} mod(s)")
            self.refresh_current_folder()
            
            # RE-ENABLE ALL SCRIPTS AFTER INSTALLATION COMPLETE
            self.is_installing = False
            self._set_scripts_enabled(True)
            self.update_task_card(self._bulk_task_id, 
                                log_message="✅ Scripts re-enabled")
            
            if self._bulk_updated_folders:
                self._launch_key_for_bulk_folders()
            
            return
        
        current_path = self._bulk_install_queue[self._bulk_install_current_index]
        total = len(self._bulk_install_queue)
        index = self._bulk_install_current_index + 1
        
        task_name = f"[{index}/{total}] {current_path.name}"
        task_id = self.create_task_card(task_name)
        self.update_task_card(task_id, log_message=f"Installing {current_path.name}...")
        
        self.update_task_card(self._bulk_task_id, 
                            log_message=f"Progress: {index}/{total} - Installing {current_path.name}")
        
        auto_installer_script = SCRIPTS_DIR / "auto_mod_installer.py"
        self.script_runner = ScriptRunner(
            auto_installer_script, 
            None,
            SCRIPTS_DIR,
            str(current_path),
            str(self._bulk_install_destination)
        )
        self.script_runner.output.connect(lambda msg: self.update_task_card(task_id, log_message=msg))
        self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        self.script_runner.folder_detected.connect(self._on_folder_detected_during_install)
        
        def on_single_install_finished():
            exit_code = self.script_runner.process.exitCode() if self.script_runner.process else 0
            if exit_code == 0:
                self.update_task_card(task_id,
                                    log_message="Installation complete",
                                    status="success",
                                    status_message="Installed")
            else:
                self.update_task_card(task_id,
                                    log_message=f"Failed with exit code {exit_code}",
                                    status="failed",
                                    status_message="Failed")
            
            self._bulk_install_current_index += 1
            QApplication.processEvents()
            self._process_next_bulk_install()
        
        self.script_runner.finished.connect(on_single_install_finished)
        self.script_runner.start()
    
    def _on_folder_detected_during_install(self, char_folder_name):
        if not hasattr(self, '_bulk_updated_folders'):
            self._bulk_updated_folders = []
        
        # Search for folders that end with the character name (handles any prefix)
        if self._bulk_install_destination.exists():
            for folder in self._bulk_install_destination.iterdir():
                if folder.is_dir() and folder.name.endswith(char_folder_name):
                    full_path_str = str(folder)
                    if full_path_str not in self._bulk_updated_folders:
                        self._bulk_updated_folders.append(full_path_str)
                        break
    
    def _launch_key_for_bulk_folders(self):
        key_script = SCRIPTS_DIR / "KEY.PY"
        
        if not key_script.exists():
            return
        
        updated_folders = getattr(self, '_bulk_updated_folders', [])
        
        if not updated_folders:
            return
        
        seen = set()
        unique_folders = []
        for folder in updated_folders:
            if folder not in seen:
                seen.add(folder)
                unique_folders.append(folder)
        
        key_task_id = self.create_task_card(f"Key Editor ({len(unique_folders)} folders)")
        self.update_task_card(key_task_id, 
                            log_message=f"Opening Key Editor for {len(unique_folders)} folder(s)")
        
        for i, folder in enumerate(unique_folders, 1):
            try:
                folder_name = Path(folder).name
                self.update_task_card(key_task_id, 
                                    log_message=f"[{i}/{len(unique_folders)}] Launching for: {folder_name}")
                
                if i == 1:
                    self.update_task_card(key_task_id,
                                        log_message="⏳ Starting Key Editor...")
                
                QApplication.processEvents()
                
                if not PYTHON310_PATH:
                    self.update_task_card(key_task_id,
                                        log_message="Python 3.10 not found",
                                        status="failed")
                    continue
                
                # Use CREATE_NO_WINDOW to hide console
                if "py" in PYTHON310_PATH and "-3.10" in PYTHON310_PATH:
                    process = subprocess.Popen(
                        ["py", "-3.10", str(key_script), str(folder)],
                        cwd=str(SCRIPTS_DIR),
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
                    )
                else:
                    process = subprocess.Popen(
                        [PYTHON310_PATH, str(key_script), str(folder)],
                        cwd=str(SCRIPTS_DIR),
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
                    )
                
                self.update_task_card(key_task_id,
                                    log_message=f"✓ Opened for {folder_name}")
                QApplication.processEvents()
                
                process.wait()
                
                self.update_task_card(key_task_id,
                                    log_message=f"✓ Closed for {folder_name}")
                QApplication.processEvents()
                        
            except Exception as e:
                self.update_task_card(key_task_id,
                                    log_message=f"Failed for {Path(folder).name}: {e}")
        
        self.update_task_card(key_task_id,
                            log_message="All sessions completed",
                            status="success",
                            status_message=f"Processed {len(unique_folders)} folder(s)")
        
    def closeEvent(self, event):
        """Clean up resources before closing"""
        if hasattr(self, 'gc_timer'):
            self.gc_timer.stop()
            self.gc_timer.deleteLater()
        
        # Stop running scripts
        if hasattr(self, 'script_runner') and self.script_runner:
            try:
                self.script_runner.output.disconnect()
                self.script_runner.error.disconnect()
                self.script_runner.finished.disconnect()
            except:
                pass
            
            if self.script_runner.isRunning():
                self.script_runner.quit()
                self.script_runner.wait(2000)
            self.script_runner.deleteLater()
        
        # Stop running backups
        if hasattr(self, 'backup_worker') and self.backup_worker:
            if self.backup_worker.isRunning():
                self.backup_worker.quit()
                self.backup_worker.wait(2000)
            self.backup_worker.deleteLater()
        
        # Stop animations
        if hasattr(self, 'search_animation') and self.search_animation:
            self.search_animation.stop()
            try:
                self.search_animation.finished.disconnect()
            except:
                pass
            self.search_animation.deleteLater()
        
        # Clear theme manager
        self.theme_manager.stop_theme_animation()
        
        # Clear all task cards
        for task_id, card in list(self.task_cards.items()):
            try:
                card.setParent(None)
                card.deleteLater()
            except:
                pass
        self.task_cards.clear()
        
        # Clear all folder cards
        for card in self.all_folder_cards:
            try:
                card.cleanup()
                card.setParent(None)
                card.deleteLater()
            except:
                pass
        self.all_folder_cards.clear()
        
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = ModManagerWindow()
    window.show()
    sys.exit(app.exec())