import sys
if sys.version_info < (3, 10):
    raise RuntimeError("Python 3.10 or newer is required.")

FROZEN = bool(getattr(sys, "frozen", False))      # True inside the packaged GamerModManager.exe


def _run_helper_script_mode():
    """Packaged exe only: the exe doubles as the Python that runs the helper scripts.
    `GamerModManager.exe [-u] some_script.py args...` runs that script and exits (no window of its own),
    so the existing [python, script, ...] calls work unchanged and users don't need Python installed."""
    args = sys.argv[1:]
    while args and args[0] in ("-u", "-B", "-X"):
        args = args[2:] if args[0] == "-X" else args[1:]
    if not args:
        return
    if args[0] in ("-m", "-c"):                        # e.g. "pip install": everything is bundled already
        sys.stderr and sys.stderr.write("Not available in the packaged app (all packages are built in).\n")
        sys.exit(1)
    script = os.path.abspath(args[0])
    if not (script.lower().endswith(".py") and os.path.isfile(script)):
        return
    # a windowed exe gets no sys.stdout; hook up the pipes/console the parent gave us
    if sys.platform == "win32":
        try:
            import ctypes, msvcrt
            for name, num, mode in (("stdin", -10, "r"), ("stdout", -11, "w"), ("stderr", -12, "w")):
                if getattr(sys, name) is None:
                    h = ctypes.windll.kernel32.GetStdHandle(num)
                    if h and h != -1:
                        fd = msvcrt.open_osfhandle(h, os.O_RDONLY if mode == "r" else os.O_WRONLY)
                        setattr(sys, name, open(fd, mode, encoding="utf-8", errors="replace",
                                                buffering=1 if mode == "w" else -1, closefd=False))
        except Exception:
            pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(line_buffering=True, encoding="utf-8", errors="replace")
        except Exception:
            pass
    import runpy
    app_dir = os.path.dirname(os.path.abspath(sys.executable))
    sys.argv = [script] + args[1:]
    for extra in (app_dir, os.path.dirname(script)):
        if extra not in sys.path:
            sys.path.insert(0, extra)
    code = 0
    try:
        runpy.run_path(script, run_name="__main__")
    except SystemExit as e:
        code = e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    except BaseException:
        import traceback
        traceback.print_exc()
        code = 1
    try:
        sys.stdout and sys.stdout.flush()
        sys.stderr and sys.stderr.flush()
    except Exception:
        pass
    os._exit(code)


import os
if FROZEN:
    # helper scripts, themes and character_info live as normal files next to the exe
    _APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    if _APP_DIR not in sys.path:
        sys.path.insert(0, _APP_DIR)
    _run_helper_script_mode()

import os
import subprocess
from pathlib import Path
import threading
import queue
import re
def ensure_pyqt6_fast():
    """Quick PyQt6 check - only install if truly missing"""
    try:
        import importlib.util
        if importlib.util.find_spec("PyQt6") is not None:
            return True
        raise ImportError
    except ImportError:
        print("PyQt6 not found. Installing...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "PyQt6", "--only-binary=:all:", "-q"], 
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("✓ PyQt6 installed!")
            return True
        except Exception as e:
            print(f"✗ Failed to install PyQt6: {e}")
            sys.exit(1)

def ensure_pillow_fast():
    """Quick Pillow check"""
    try:
        import importlib.util
        if importlib.util.find_spec("PIL") is not None:
            return True
        raise ImportError
    except ImportError:
        print("Pillow not found. Installing...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "Pillow", "--only-binary=:all:", "-q"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print("✓ Pillow installed!")
        except:
            pass

if not FROZEN:                     # the exe has everything built in; never run pip from it
    ensure_pyqt6_fast()
    ensure_pillow_fast()


def ensure_all_dependencies_background():
    """Install optional dependencies in background - don't block startup"""
    dependencies = {
        'rarfile': 'rarfile',
        'py7zr': 'py7zr',
    }

    missing = []

    for module, package in dependencies.items():
        try:
            import importlib.util
            if importlib.util.find_spec(module) is None:
                missing.append(package)
        except (ImportError, ValueError, ModuleNotFoundError):
            missing.append(package)

    for package in missing:
        try:
            subprocess.check_call(
                [sys.executable, "-m", "pip", "install", package,
                 "--only-binary=:all:", "--disable-pip-version-check", "-q"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            print(f"✓ {package} installed!")
        except subprocess.CalledProcessError as e:
            # Not fatal: archive_support falls back to 7-Zip for .7z/.rar files
            print(f"✗ Could not install {package} (optional): {e}")


# Start background installation - don't wait for it
dep_thread = threading.Thread(target=ensure_all_dependencies_background, daemon=True)
dep_thread.start()
import json
from pathlib import Path
from PyQt6.QtCore import QRect, pyqtProperty, QMetaObject
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                             QPushButton, QFileDialog, QComboBox, QLabel, 
                             QMessageBox, QInputDialog, QTextEdit, QSplitter, QGroupBox,
                             QScrollArea, QGridLayout, QFrame, QLineEdit,
                             QGraphicsOpacityEffect, QDialog, QSplashScreen, QTabWidget, QCheckBox,
                             QTreeWidget, QTreeWidgetItem, QTextBrowser)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QPropertyAnimation, QEasingCurve, QTimer, QPoint
from PyQt6.QtGui import QFont, QColor, QDragEnterEvent, QDropEvent, QPainter, QFontDatabase
from PyQt6.QtCore import QEvent
import shutil
import uuid
from datetime import datetime

import gc
from collections import OrderedDict
gc.set_threshold(1000, 15, 15)  
gc.set_debug(0)                  
gc.enable() 

def _thread_running(t):
    """isRunning() that survives a QThread whose C++ object was already deleted."""
    try:
        return bool(t) and t.isRunning()
    except RuntimeError:
        return False

_RETIRED_THREADS = []

def _retire_thread(t):
    """Keep a replaced QThread alive until it has really stopped. ScriptRunner emits its "finished" signal from
    inside run(), so a handler that immediately replaces self.script_runner used to drop the last reference to a
    thread that was still running -> Qt aborts the whole app ("QThread: Destroyed while thread is still running")."""
    _RETIRED_THREADS[:] = [x for x in _RETIRED_THREADS if _thread_running(x)]
    if _thread_running(t):
        _RETIRED_THREADS.append(t)

def _is_admin():
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False

_PYTHON310_PATH_CACHE = None

def get_python310_path():
    """Locate Python 3.10+ executable - CACHED & OPTIMIZED"""
    global _PYTHON310_PATH_CACHE
    
    if _PYTHON310_PATH_CACHE is not None:
        return _PYTHON310_PATH_CACHE
    
    import re

    if FROZEN:                                         # the exe runs the scripts itself
        _PYTHON310_PATH_CACHE = sys.executable
        return _PYTHON310_PATH_CACHE

    if sys.version_info >= (3, 10):
        # We are already running on a good interpreter. pythonw.exe prints nothing for "--version" (so the probe
        # below would wrongly reject it): use its console twin python.exe for the helper scripts instead.
        exe = Path(sys.executable)
        twin = exe.with_name("python.exe")
        _PYTHON310_PATH_CACHE = str(twin if exe.name.lower() == "pythonw.exe" and twin.is_file() else exe)
        return _PYTHON310_PATH_CACHE

    current_python = sys.executable
    try:
        result = subprocess.run([current_python, "--version"], 
                              capture_output=True, text=True, timeout=0.5)
        match = re.search(r"Python (\d+)\.(\d+)", result.stdout)
        if match:
            major, minor = int(match.group(1)), int(match.group(2))
            if major == 3 and minor >= 10:
                _PYTHON310_PATH_CACHE = current_python
                return current_python
    except:
        pass

    for cmd in ['python', 'python3']:
        path = shutil.which(cmd)
        if path:
            try:
                result = subprocess.run([path, "--version"], 
                                      capture_output=True, text=True, timeout=0.5)
                match = re.search(r"Python (\d+)\.(\d+)", result.stdout)
                if match:
                    major, minor = int(match.group(1)), int(match.group(2))
                    if major == 3 and minor >= 10:
                        _PYTHON310_PATH_CACHE = path
                        return path
            except:
                continue

    common_paths = [
        r"C:\Python314\python.exe",
        r"C:\Python313\python.exe",
        r"C:\Python312\python.exe",
        r"C:\Python311\python.exe",
        r"C:\Python310\python.exe",
    ]
    
    for path in common_paths:
        if Path(path).exists():
            try:
                result = subprocess.run([path, "--version"], 
                                      capture_output=True, text=True, timeout=0.5)
                match = re.search(r"Python (\d+)\.(\d+)", result.stdout)
                if match:
                    major, minor = int(match.group(1)), int(match.group(2))
                    if major == 3 and minor >= 10:
                        _PYTHON310_PATH_CACHE = path
                        return path
            except:
                continue
    
    return None

SCRIPT_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
BASE_DIR = SCRIPT_DIR

THEMES_DIR = BASE_DIR / "themes"
MODS_DIR = BASE_DIR / "mods"
BACKUPS_DIR = BASE_DIR / "backups"
SCRIPTS_DIR = BASE_DIR / "scripts"
CONFIG_FILE = BASE_DIR / "config.json"

sys.path.insert(0, str(THEMES_DIR))

from themes.shared_theme_manager import ThemeManager, is_locked

# Get Python path (cached after first call)
PYTHON310_PATH = get_python310_path()

# ... (continue with your existing code from ScriptRunner onwards)

# Replace your ENTIRE ScriptRunner class with this simplified version:
from scripts.add_character_dialog import show_add_character_dialog
from scripts.remove_character_dialog import show_remove_character_dialog
import character_info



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
        self._is_cleaning_up = False
        self._stop_requested = False

    def cleanup(self):
        """Clean up process resources properly"""
        if self._is_cleaning_up:
            return
        
        self._is_cleaning_up = True
        self._stop_requested = True
        
        if self.process:
            try:
                self.process.terminate()
                try:
                    self.process.wait(timeout=3)
                except:
                    self.process.kill()
                    try:
                        self.process.wait(timeout=1)
                    except:
                        pass
            except:
                pass
            
            self.process = None
    
    def run(self):
        crash_log = BASE_DIR / "script_crash.log"
        try:                                    # keep the log from growing forever
            if crash_log.exists() and crash_log.stat().st_size > 512 * 1024:
                crash_log.replace(crash_log.with_suffix(".log.old"))
        except OSError:
            pass
        
        # ADD THIS: Output limiter
        MAX_LINES = 10000  # Stop processing after 1000 lines
        line_count = 0
        
        try:
            with open(crash_log, 'a', encoding='utf-8') as f:
                from datetime import datetime
                f.write(f"\n{'='*60}\n")
                f.write(f"Script: {self.script_path.name}\n")
                f.write(f"Time: {datetime.now()}\n")
                f.write(f"Args: {self.args}\n")
                f.write(f"Working Dir: {self.working_dir}\n")
                f.write(f"{'='*60}\n")
            
            try:
                if not PYTHON310_PATH:
                    self.error.emit("Python 3.10 or newer not found! Please install Python from python.org")
                    return
                
                self.output.emit(f"Running {self.script_path.name}...")
                
                # Prepare command
                cmd = [PYTHON310_PATH, "-u", str(self.script_path)] + list(self.args)
                
                # Set up environment
                env = os.environ.copy()
                env["PYTHONUNBUFFERED"] = "1"
                env["PYTHONIOENCODING"] = "utf-8:replace"
                env["PYTHONUTF8"] = "1"
                
                try:
                    self.process = subprocess.Popen(
                        cmd,
                        cwd=str(self.working_dir),
                        env=env,
                        stdout=subprocess.PIPE,
                        stderr=subprocess.PIPE,
                        stdin=subprocess.PIPE,
                        bufsize=0,
                        creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0,
                    )
                except Exception as e:
                    self.error.emit(f"Failed to start process: {str(e)}")
                    return
                
                # Use threading to read stdout and stderr simultaneously
                output_queue = queue.Queue()
                
                def read_stream(stream, stream_type):
                    """Read from stream and put in queue"""
                    try:
                        while not self._stop_requested:
                            line_bytes = bytearray()
                            while True:
                                byte = stream.read(1)
                                if not byte:
                                    break
                                line_bytes.extend(byte)
                                if byte == b'\n':
                                    break
                            
                            if not line_bytes:
                                break
                            
                            try:
                                line = line_bytes.decode('utf-8', errors='replace').rstrip('\n\r')
                            except:
                                line = line_bytes.decode('ascii', errors='replace').rstrip('\n\r')
                            
                            if line:
                                output_queue.put((stream_type, line))
                    except Exception as e:
                        pass
                    finally:
                        try:
                            stream.close()
                        except:
                            pass
                
                # Start reader threads
                stdout_thread = threading.Thread(target=read_stream, args=(self.process.stdout, 'stdout'), daemon=True)
                stderr_thread = threading.Thread(target=read_stream, args=(self.process.stderr, 'stderr'), daemon=True)
                
                stdout_thread.start()
                stderr_thread.start()
                
                # Process output while running
                while True:
                    if self._stop_requested:
                        break
                    
                    # ⚠️ NEW: Check line limit
                    if line_count >= MAX_LINES:
                        with open(crash_log, 'a', encoding='utf-8') as f:
                            f.write(f"⚠️ OUTPUT LIMIT REACHED ({MAX_LINES} lines)\n")
                            f.write(f"⚠️ KILLING PROCESS - INFINITE LOOP DETECTED\n")
                        
                        self.output.emit(f"⚠️ Output limit reached ({MAX_LINES} lines)")
                        self.output.emit(f"⚠️ Script appears to be in an infinite loop!")
                        self.output.emit(f"⚠️ Terminating process...")
                        
                        # Kill the runaway process
                        try:
                            self.process.terminate()
                            self.process.wait(timeout=3)
                        except:
                            self.process.kill()
                        
                        self.error.emit(f"Script killed: Output limit exceeded ({MAX_LINES} lines)")
                        break
                    
                    # Check if process finished
                    return_code = self.process.poll()
                    if return_code is not None:
                        # Wait for remaining output
                        stdout_thread.join(timeout=1)
                        stderr_thread.join(timeout=1)
                        
                        # Drain remaining output
                        while not output_queue.empty() and line_count < MAX_LINES:
                            try:
                                stream_type, line = output_queue.get_nowait()
                                self._emit_line(stream_type, line)
                                line_count += 1
                            except queue.Empty:
                                break
                        break
                    
                    # Process queued output
                    try:
                        stream_type, line = output_queue.get(timeout=0.1)
                        
                        # ⚠️ NEW: Only emit if under limit
                        if line_count < MAX_LINES:
                            self._emit_line(stream_type, line)
                        
                        line_count += 1
                        
                        # Log progress less frequently (every 100 lines)
                        if line_count % 100 == 0:
                            with open(crash_log, 'a', encoding='utf-8') as f:
                                f.write(f"📝 Processed {line_count} lines...\n")
                        
                    except queue.Empty:
                        continue
                
                exit_code = self.process.returncode if self.process else -1
                
                with open(crash_log, 'a', encoding='utf-8') as f:
                    f.write(f"✓ Total lines: {line_count}\n")
                    f.write(f"✓ Exit code: {exit_code}\n")
                
                if exit_code == 0:
                    self.output.emit(f"{self.script_path.name} completed successfully ({line_count} lines)")
                elif exit_code is not None and exit_code > 0:
                    self.output.emit(f"{self.script_path.name} exited with code {exit_code}")
                else:
                    self.output.emit(f"{self.script_path.name} crashed (code {exit_code})")
                    
            except Exception as e:
                with open(crash_log, 'a', encoding='utf-8') as f:
                    import traceback
                    f.write(f"❌ EXCEPTION:\n{e}\n")
                    f.write(traceback.format_exc())
                self.error.emit(f"Error running script: {str(e)}")
            finally:
                self.finished.emit()
                
        except Exception as e:
            with open(crash_log, 'a', encoding='utf-8') as f:
                import traceback
                f.write(f"❌ FATAL:\n{e}\n")
                f.write(traceback.format_exc())
            self.error.emit(f"Fatal error: {str(e)}")
    
    def _emit_line(self, stream_type, line):
        """Emit a line of output"""
        if self._is_cleaning_up:
            return
        
        try:
            if stream_type == 'stdout':
                self.output.emit(line)
                
                if self.is_auto_installer and "Copying" in line and "->" in line:
                    try:
                        parts = line.split("->")
                        if len(parts) > 1:
                            char_name = parts[1].strip().strip("'\"")
                            if not self._is_cleaning_up:
                                self.folder_detected.emit(char_name)
                    except:
                        pass
            else:  # stderr
                self.output.emit(f"WARNING: {line}")
        except (RuntimeError, AttributeError):
            pass
    
    def write_input(self, text):
        """Write input to process stdin"""
        if not self._is_cleaning_up and self.process and self.process.poll() is None:
            try:
                # Encode text as UTF-8 bytes
                self.process.stdin.write((text + "\n").encode('utf-8'))
                self.process.stdin.flush()
            except:
                pass

    
class InstallHintDialog(QDialog):
    """Simple dialog showing installation instructions"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("How to Install Mods")
        self.setMinimumSize(500, 300)
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        icon_label = QLabel("📦")
        icon_label.setStyleSheet("font-size: 64pt; border: none;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        title = QLabel("How to Install Mods")
        title.setStyleSheet("font-size: 16pt; font-weight: bold; border: none;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        instructions = QLabel(
            "🎯 <b>Drag & Drop Installation</b><br><br>"
            "1. Drag ZIP files or mod folders onto this window<br>"
            "2. Mods will be automatically extracted and organized<br>"
            "3. Key Editor will open for each installed mod<br><br>"
            "💡 <b>Supported Formats:</b><br>"
            "• ZIP files (.zip)<br>"
            "• RAR archives (.rar)<br>"
            "• 7-Zip files (.7z)<br>"
            "• Mod folders (directly)<br><br>"
            "⚡ <b>Bulk Install:</b> Drop multiple files at once!"
        )
        instructions.setWordWrap(True)
        instructions.setStyleSheet("font-size: 11pt; border: none;")
        layout.addWidget(instructions)
        
        layout.addStretch()

        close_btn = QPushButton("Got it!")
        close_btn.clicked.connect(self.accept)
        close_btn.setFixedHeight(40)
        close_btn.setFixedWidth(150)
        layout.addWidget(close_btn, alignment=Qt.AlignmentFlag.AlignCenter)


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
                # Copy the backup next to the target FIRST. The old order (delete everything, then copy) lost
                # the current mods whenever the backup was missing or the copy failed half way.
                if not self.source_dir.is_dir() or not any(self.source_dir.iterdir()):
                    self.finished.emit(False, f"Backup folder is missing or empty: {self.source_dir}", 0.0)
                    return
                staging = self.dest_dir.parent / f".restore_{self.dest_dir.name}_{uuid.uuid4().hex[:8]}"
                self.progress.emit("Copying backup files...")
                try:
                    shutil.copytree(str(self.source_dir), str(staging))
                except Exception:
                    shutil.rmtree(str(staging), ignore_errors=True)
                    raise                                   # nothing in the target was touched

                self.progress.emit("Clearing existing files...")
                self.dest_dir.mkdir(parents=True, exist_ok=True)
                for item in self.dest_dir.iterdir():
                    try:
                        if item.is_file() or item.is_symlink():
                            item.unlink()
                        elif item.is_dir():
                            shutil.rmtree(str(item))
                    except Exception as e:
                        self.progress.emit(f"Warning: Could not delete {item.name}: {e}")

                self.progress.emit("Moving restored files into place...")
                for item in staging.iterdir():
                    target = self.dest_dir / item.name
                    if target.exists():                      # could not be deleted above: merge over it
                        if item.is_dir():
                            shutil.copytree(str(item), str(target), dirs_exist_ok=True)
                        else:
                            shutil.copy2(str(item), str(target))
                    else:
                        shutil.move(str(item), str(target))
                shutil.rmtree(str(staging), ignore_errors=True)
                self.finished.emit(True, "Restore complete!", 0.0)
                
        except PermissionError as e:
            self.finished.emit(False, f"Permission denied: {e}", 0.0)
        except Exception as e:
            self.finished.emit(False, f"Error: {e}", 0.0)

class TaskCard(QFrame):
    def cleanup(self):
        """Clean up resources"""
        try:
            if hasattr(self, 'toggle_log_btn') and self.toggle_log_btn:
                self.toggle_log_btn.clicked.disconnect()
            if hasattr(self, 'close_btn') and self.close_btn:
                self.close_btn.clicked.disconnect()
            if hasattr(self, 'input_field') and self.input_field:
                self.input_field.returnPressed.disconnect()
        except:
            pass
        
        try:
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
        self.setProperty("status", "running")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 10, 10)
        layout.setSpacing(6)

        header_layout = QHBoxLayout()
        header_layout.setSpacing(8)
        self.status_icon = QLabel("●")
        self.status_icon.setFixedWidth(14)
        header_layout.addWidget(self.status_icon, 0, Qt.AlignmentFlag.AlignTop)

        self.title_label = QLabel(self.task_name)
        self.title_label.setObjectName("taskTitle")
        self.title_label.setWordWrap(True)
        header_layout.addWidget(self.title_label, 1)

        self.time_label = QLabel(datetime.now().strftime("%H:%M"))
        self.time_label.setObjectName("taskMeta")
        header_layout.addWidget(self.time_label, 0, Qt.AlignmentFlag.AlignTop)

        self.close_btn = QPushButton("✕")
        self.close_btn.setObjectName("ghost")
        self.close_btn.setFixedSize(24, 24)
        self.close_btn.setStyleSheet("padding: 0;")
        self.close_btn.setToolTip("Dismiss")
        self.close_btn.setVisible(False)
        self.close_btn.clicked.connect(lambda: self.setVisible(False))
        header_layout.addWidget(self.close_btn, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header_layout)

        self.status_label = QLabel("Running…")
        self.status_label.setObjectName("taskMeta")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.document().setMaximumBlockCount(500)  # never grow without bound
        self.log_text.setFixedHeight(110)
        layout.addWidget(self.log_text)

        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(6)
        self.toggle_log_btn = QPushButton("Hide log")
        self.toggle_log_btn.setObjectName("ghost")
        self.toggle_log_btn.clicked.connect(self.toggle_logs)
        btn_layout.addWidget(self.toggle_log_btn)

        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Type a reply and press Enter…")
        self.input_field.setVisible(False)
        btn_layout.addWidget(self.input_field, 1)
        btn_layout.addStretch()
        layout.addLayout(btn_layout)

        self.update_theme(self.theme)

    def toggle_logs(self):
        if self.log_text.maximumHeight() == 0:
            self.log_text.setFixedHeight(110)
            self.log_text.setVisible(True)
            self.toggle_log_btn.setText("Hide log")
        else:
            self.log_text.setFixedHeight(0)
            self.log_text.setVisible(False)
            self.toggle_log_btn.setText("Show log")

    _STATE_COLORS = {"success": "#4cc38a", "failed": "#ef5b5b", "warning": "#f0a84a"}

    def add_log(self, message):
        """Fixed-size circular buffer for logs"""
        if not hasattr(self, 'logs'):
            self.logs = []
        
        self.logs.append(message)
        
        # Keep only last 100 lines
        if len(self.logs) > 100:
            self.logs.pop(0)  # Remove oldest - O(n) but rare
            # Alternative O(1): self.logs = self.logs[-100:]
        
        self.log_text.append(message)  # O(1)
        
        # Only scroll if visible
        if self.log_text.maximumHeight() > 0:
            self.log_text.verticalScrollBar().setValue(
                self.log_text.verticalScrollBar().maximum()
            )
        
    def update_status(self, status, message=""):
        self.status = status
        if message:
            self.status_label.setText(message)
        self.update_theme(self.theme)
        if status in ["success", "failed", "warning"]:
            self.close_btn.setVisible(True)
            self.input_field.setVisible(False)
            self.time_label.setText(datetime.now().strftime("%H:%M"))

    def show_input_field(self):
        self.input_field.setVisible(True)
        self.input_field.setFocus()
    
    def update_theme(self, theme):
        self.theme = theme or {}
        color = self._STATE_COLORS.get(self.status, self.theme.get('accent', '#e6b45e'))
        self.status_icon.setStyleSheet(f"color: {color}; font-size: 11pt;")
        self.setProperty("status", self.status)
        _repolish(self)

# ── design helpers: colour maths + monochrome icons from the Windows icon font ─────────────
def _mix(a, b, t):
    """Blend colour a towards b by t (0..1)."""
    ca, cb = QColor(a), QColor(b)
    return QColor(round(ca.red() + (cb.red() - ca.red()) * t),
                  round(ca.green() + (cb.green() - ca.green()) * t),
                  round(ca.blue() + (cb.blue() - ca.blue()) * t)).name()


def _rgba(c, alpha):
    q = QColor(c)
    return f"rgba({q.red()}, {q.green()}, {q.blue()}, {alpha})"


_ICON_FAMILY = None
_ICON_COLORS = {"fg": "#e7e8ec", "accent_fg": "#1a1307", "muted": "#8b8f9a"}
_GLYPH_CACHE = {}


def _icon_family():
    """'Segoe Fluent Icons' (Windows 11) or 'Segoe MDL2 Assets' (Windows 10); '' elsewhere -> no icons."""
    global _ICON_FAMILY
    if _ICON_FAMILY is None:
        from PyQt6.QtGui import QFontDatabase
        fams = set(QFontDatabase.families())
        _ICON_FAMILY = next((f for f in ("Segoe Fluent Icons", "Segoe MDL2 Assets") if f in fams), "")
    return _ICON_FAMILY


def _glyph_icon(code, color, px=16):
    from PyQt6.QtGui import QIcon, QPixmap
    fam = _icon_family()
    if not fam or not code:
        return QIcon()
    key = (code, color, px)
    if key not in _GLYPH_CACHE:
        scale = 2
        pm = QPixmap(px * scale, px * scale)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        f = QFont(fam)
        f.setPixelSize(int(px * scale * 0.9))
        p.setFont(f)
        p.setPen(QColor(color))
        p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, chr(code))
        p.end()
        pm.setDevicePixelRatio(scale)
        _GLYPH_CACHE[key] = QIcon(pm)
    return _GLYPH_CACHE[key]


def set_glyph(button, code, role="fg"):
    """Give a button a monochrome icon that follows the theme (role: fg / accent_fg / muted)."""
    from PyQt6.QtCore import QSize
    button.setProperty("glyph", code)
    button.setProperty("glyphRole", role)
    button.setIcon(_glyph_icon(code, _ICON_COLORS.get(role, _ICON_COLORS["fg"])))
    button.setIconSize(QSize(16, 16))


def _refresh_glyphs(root):
    from PyQt6.QtWidgets import QAbstractButton
    for b in root.findChildren(QAbstractButton):
        code = b.property("glyph")
        if code:
            b.setIcon(_glyph_icon(code, _ICON_COLORS.get(b.property("glyphRole") or "fg", _ICON_COLORS["fg"])))


def _repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


def _chevron_file(color):
    """QSS can only draw images from files: render the chevron glyph to a small cached PNG."""
    import tempfile
    path = Path(tempfile.gettempdir()) / f"gmmui_chevron_{QColor(color).name()[1:]}.png"
    if not path.exists():
        icon = _glyph_icon(0xE70D, color, 12)
        if not icon.isNull():
            icon.pixmap(12, 12).save(str(path))
    return path.as_posix() if path.exists() else ""


def build_stylesheet(theme):
    """The whole app's look, derived from one palette (game-launcher style)."""
    t = lambda k, d="#000000": theme.get(k, d)
    bg, surface, field = t('bg'), t('card_bg'), t('entry_bg')
    control, hover, border = t('button_bg'), t('button_hover'), t('border')
    fg, accent = t('fg'), t('accent')
    accent2 = theme.get('accent2') or accent
    muted = theme.get('muted') or _mix(fg, bg, 0.45)
    accent_fg = theme.get('accent_fg') or "#ffffff"
    style = theme.get('style', 'select')
    radius = {"tactical": 0, "neon": 2, "relic": 2}.get(style, 3)
    accent_soft = _rgba(accent, 0.14)
    danger = "#ff5a5f"
    well = _mix(bg, "#000000", 0.35)
    disp = "'Bahnschrift SemiBold SemiCondensed', 'Bahnschrift', 'Segoe UI'"
    cond = "'Bahnschrift SemiBold Condensed', 'Bahnschrift', 'Segoe UI'"
    if style == "relic":
        disp = cond = SERIF_QSS
    _ICON_COLORS.update(fg=_mix(fg, bg, 0.08), accent_fg=accent_fg, muted=muted)
    glow_border = _mix(border, accent, 0.55)
    return f"""
    * {{ font-family: 'Segoe UI Variable Text', 'Segoe UI', Arial; font-size: 10pt; }}
    QDialog, QMessageBox, QInputDialog {{ background: {bg}; }}
    QWidget {{ color: {fg}; }}
    QLabel {{ background: transparent; border: none; }}
    QToolTip {{ background: {surface}; color: {fg}; border: 1px solid {accent}; padding: 6px 8px; }}

    QWidget#header {{ background: {_rgba(bg, 0.55)}; border-bottom: 1px solid {_rgba(accent, 0.35)}; }}
    QWidget#card {{ background: {_rgba(field, 0.85)}; border: 1px solid {border}; border-left: 3px solid {accent}; border-radius: {radius}px; }}
    QLabel#appTitle {{ font-family: {cond}; font-size: 17pt; letter-spacing: 2px; color: {fg}; }}
    QLabel#muted {{ color: {muted}; }}
    QLabel#version {{ color: {accent}; font-family: {cond}; font-size: 10pt; letter-spacing: 1px; }}
    QLabel#h1 {{ font-family: {cond}; font-size: 17pt; letter-spacing: 1px; }}
    QLabel#section {{ color: {accent}; font-family: {disp}; font-size: 9pt; letter-spacing: 2px; padding-top: 10px; padding-bottom: 2px; }}
    QLabel#danger {{ color: {danger}; font-family: {disp}; font-size: 9pt; letter-spacing: 2px; padding-top: 10px; }}

    /* buttons: sharp, condensed caps */
    QPushButton, QToolButton {{
        background: {_rgba(control, 0.9)}; color: {fg}; border: 1px solid {border};
        border-radius: {radius}px; padding: 7px 14px; font-family: {disp}; font-size: 10.5pt; letter-spacing: 1px;
    }}
    QPushButton:hover, QToolButton:hover {{ background: {hover}; border-color: {accent}; color: {fg}; }}
    QPushButton:pressed {{ background: {_mix(hover, accent, 0.25)}; }}
    QPushButton:checked {{ background: {accent_soft}; border-color: {accent}; color: {accent}; }}
    QPushButton:disabled {{ color: {_mix(muted, bg, 0.45)}; background: {_rgba(control, 0.4)}; border-color: {_mix(border, bg, 0.5)}; }}
    QPushButton#action {{
        text-align: left; padding: 9px 12px; background: transparent; border: none; border-left: 3px solid transparent;
        font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 10pt; letter-spacing: 0px; font-weight: 500;
    }}
    QPushButton#action:hover {{
        border-left: 3px solid {accent};
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {_rgba(accent, 0.20)}, stop:1 {_rgba(accent, 0.0)});
    }}
    QPushButton#action:disabled {{ color: {_mix(muted, bg, 0.4)}; background: transparent; }}
    QPushButton#primary {{
        background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {accent}, stop:1 {_mix(accent, accent2, 0.35)});
        color: {accent_fg}; border: 1px solid {accent}; padding: 10px 14px; font-family: {cond}; font-size: 12pt; letter-spacing: 2px;
    }}
    QPushButton#primary:hover {{ background: {_mix(accent, '#ffffff', 0.15)}; color: {accent_fg}; }}
    QPushButton#ghost {{ background: transparent; border-color: transparent; color: {muted}; }}
    QPushButton#ghost:hover {{ background: {_rgba(accent, 0.10)}; color: {accent}; border-color: transparent; }}
    QPushButton#danger {{ background: {_rgba(danger, 0.06)}; color: {danger}; border: 1px solid {_rgba(danger, 0.45)}; }}
    QPushButton#danger:hover {{ background: {_rgba(danger, 0.16)}; border-color: {danger}; color: {danger}; }}
    QPushButton#statusBtn {{ background: transparent; border: none; text-align: left; padding: 0 8px; color: {muted};
        font-family: 'Segoe UI'; font-size: 9pt; letter-spacing: 0px; }}
    QPushButton#statusBtn:hover {{ color: {accent}; }}

    /* inputs */
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{
        background: {_rgba(field, 0.9)}; color: {fg}; border: 1px solid {border}; border-radius: {radius}px;
        padding: 7px 10px; selection-background-color: {accent}; selection-color: {accent_fg};
    }}
    QLineEdit:hover, QComboBox:hover {{ border-color: {glow_border}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {accent}; background: {field}; }}
    QLineEdit:disabled {{ color: {muted}; }}
    QLineEdit:read-only {{ color: {muted}; }}
    QComboBox {{ padding-right: 28px; font-family: {disp}; font-size: 10.5pt; letter-spacing: 1px; }}
    QComboBox::drop-down {{ border: none; width: 24px; }}
    QComboBox::down-arrow {{ image: url("{_chevron_file(accent)}"); width: 12px; height: 12px; margin-right: 10px; }}
    QComboBox QAbstractItemView {{ background: {surface}; border: 1px solid {accent}; padding: 4px; outline: none;
        selection-background-color: {accent_soft}; selection-color: {accent}; }}
    QTextEdit {{
        background: {_rgba(well, 0.9)}; color: {_mix(fg, bg, 0.10)}; border: 1px solid {border}; border-radius: {radius}px;
        padding: 6px; font-family: 'Cascadia Mono', 'Consolas', monospace; font-size: 9pt;
        selection-background-color: {accent}; selection-color: {accent_fg};
    }}
    QCheckBox, QRadioButton {{ background: transparent; spacing: 8px; }}

    QListWidget, QTreeWidget, QTableWidget {{
        background: {_rgba(field, 0.85)}; border: 1px solid {border}; border-radius: {radius}px; padding: 4px; outline: none;
    }}
    QListWidget::item, QTreeWidget::item {{ padding: 4px 6px; }}
    QListWidget::item:hover, QTreeWidget::item:hover:!selected {{ background: {_rgba(accent, 0.08)}; }}
    QListWidget::item:selected, QTreeWidget::item:selected {{ background: {accent_soft}; color: {accent}; }}
    QHeaderView::section {{ background: {surface}; color: {muted}; border: none; padding: 6px; }}

    /* tabs: condensed caps, glowing underline */
    QTabWidget::pane {{ border: none; border-top: 1px solid {border}; background: transparent; top: -1px; }}
    QTabBar {{ background: transparent; qproperty-drawBase: 0; }}
    QTabBar::tab {{
        background: transparent; color: {muted}; border: none; border-bottom: 3px solid transparent;
        padding: 10px 14px 8px 14px; margin-right: 2px; font-family: {cond}; font-size: 12pt; letter-spacing: 2px;
    }}
    QTabBar::tab:hover:!selected {{ color: {fg}; }}
    QTabBar::tab:selected {{
        color: {accent}; border-bottom: 3px solid {accent};
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {_rgba(accent, 0.0)}, stop:1 {_rgba(accent, 0.16)});
    }}

    QGroupBox {{ border: 1px solid {border}; border-radius: {radius}px; margin-top: 14px; padding: 14px 10px 10px 10px;
        font-family: {disp}; color: {accent}; background: transparent; }}
    QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 4px; }}

    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 8px; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 8px; margin: 2px; }}
    QScrollBar::handle {{ background: {_rgba(accent, 0.35)}; min-height: 32px; min-width: 32px; }}
    QScrollBar::handle:hover {{ background: {accent}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QSplitter::handle {{ background: transparent; }}
    QSplitter::handle:hover {{ background: {_rgba(accent, 0.25)}; }}
    QStatusBar {{ background: {_rgba(bg, 0.7)}; border-top: 1px solid {_rgba(accent, 0.25)}; color: {muted}; }}
    QStatusBar::item {{ border: none; }}
    QMenu {{ background: {surface}; border: 1px solid {accent}; padding: 4px; }}
    QMenu::item {{ padding: 6px 18px; }}
    QMenu::item:selected {{ background: {accent_soft}; color: {accent}; }}
    QProgressBar {{ background: {field}; border: 1px solid {border}; text-align: center; height: 10px; }}
    QProgressBar::chunk {{ background: {accent}; }}

    QPushButton#chip {{ background: transparent; color: {muted}; border: 1px solid {_rgba(border, 0.9)}; border-radius: {radius}px;
        padding: 3px 6px; font-family: 'Segoe UI Variable Text', 'Segoe UI'; font-size: 8.5pt; letter-spacing: 0px; }}
    QPushButton#chip:hover {{ color: {fg}; border-color: {_rgba(accent, 0.6)}; background: {_rgba(accent, 0.06)}; }}
    QPushButton#chip:checked {{ color: {fg}; border-color: {accent}; background: {_rgba(accent, 0.16)}; }}
    QWidget#chipBar {{ background: transparent; }}

    TaskCard {{ background: {_rgba(field, 0.85)}; border: 1px solid {border}; border-left: 3px solid {accent}; border-radius: {radius}px; }}
    TaskCard[status="success"] {{ border-left-color: #4ade80; }}
    TaskCard[status="failed"] {{ border-left-color: {danger}; }}
    TaskCard[status="warning"] {{ border-left-color: #fbbf24; }}
    TaskCard QLabel#taskTitle {{ font-family: {disp}; font-size: 11pt; letter-spacing: 1px; }}
    TaskCard QLabel#taskMeta {{ color: {muted}; font-size: 9pt; }}
    TaskCard QTextEdit {{ font-size: 8.5pt; }}
    """ + (_relic_qss(theme) if style == "relic" else "")


SERIF_QSS = "'Palatino Linotype', 'Book Antiqua', Palatino, Georgia, serif"


def _relic_qss(theme):
    """'Relic' style: a dark hall with gold leaf. Hairline borders, small tracked caps labels,
    serif display type and a gold-gradient primary button. Applied on top of the base sheet."""
    t = lambda k, d="#000000": theme.get(k, d)
    bg, surface, field, border = t('bg'), t('card_bg'), t('entry_bg'), t('border')
    fg, muted, accent, accent_fg = t('fg'), t('muted'), t('accent'), t('accent_fg')
    body = _mix(fg, muted, 0.35)
    line_gold, line_gold_hi = _rgba(accent, 0.28), _rgba(accent, 0.60)
    g100, g300 = _mix(accent, '#ffffff', 0.78), _mix(accent, '#ffffff', 0.42)
    g700 = _mix(accent, '#000000', 0.32)
    ui = "'Segoe UI Variable Text', 'Segoe UI'"
    serif = SERIF_QSS
    return f"""
    QWidget {{ color: {body}; }}
    QToolTip {{ background: {surface}; color: {fg}; border: 1px solid {line_gold_hi}; }}
    QWidget#header {{ background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {_rgba(bg, 0.94)}, stop:1 {_rgba(bg, 0.78)});
        border-bottom: 1px solid {_rgba(border, 0.9)}; }}
    QLabel#appTitle {{ font-family: {serif}; font-weight: 700; font-size: 13pt; letter-spacing: 5px;
        color: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {g100}, stop:0.45 {accent}, stop:0.6 {g700}, stop:1 {g300}); }}
    QLabel#version {{ font-family: {ui}; font-weight: 600; font-size: 8pt; letter-spacing: 2px; color: {muted}; }}
    QLabel#h1 {{ font-family: {serif}; font-size: 16pt; letter-spacing: 1px; color: {fg}; }}
    QLabel#muted {{ color: {muted}; }}
    QLabel#section {{ font-family: {ui}; font-weight: 600; font-size: 8pt; letter-spacing: 2px; color: {accent};
        padding-top: 14px; padding-bottom: 4px; }}
    QLabel#danger {{ font-family: {ui}; font-weight: 600; font-size: 8pt; letter-spacing: 2px; }}
    QWidget#card {{ background: {_rgba(field, 0.7)}; border: 1px solid {border}; border-left: 1px solid {line_gold_hi}; }}

    QPushButton, QToolButton {{ background: transparent; color: {body}; border: 1px solid {border};
        font-family: {ui}; font-size: 10pt; letter-spacing: 0px; padding: 7px 14px; }}
    QPushButton:hover, QToolButton:hover {{ background: {_rgba(accent, 0.06)}; border-color: {line_gold_hi}; color: {fg}; }}
    QPushButton:pressed {{ background: {_rgba(accent, 0.12)}; }}
    QPushButton:checked {{ background: {_rgba(accent, 0.08)}; border-color: {line_gold_hi}; color: {g300}; }}
    QPushButton#action {{ color: {body}; border: none; border-left: 1px solid transparent; padding: 8px 12px; }}
    QPushButton#action:hover {{ color: {fg}; border-left: 1px solid {accent};
        background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {_rgba(accent, 0.12)}, stop:1 {_rgba(accent, 0.0)}); }}
    QPushButton#primary {{ border: none; color: {accent_fg}; padding: 11px 18px;
        font-family: {serif}; font-weight: 700; font-size: 10.5pt; letter-spacing: 3px;
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {g100}, stop:0.12 {g300}, stop:0.48 {accent}, stop:1 {g700}); }}
    QPushButton#primary:hover {{ color: {accent_fg};
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {_mix(g100, '#ffffff', 0.4)}, stop:0.12 {_mix(g300, '#ffffff', 0.12)},
                    stop:0.48 {_mix(accent, '#ffffff', 0.08)}, stop:1 {_mix(g700, '#ffffff', 0.06)}); }}
    QPushButton#primary:pressed {{ background: {g700}; }}
    QPushButton#ghost {{ border-color: transparent; color: {muted}; }}
    QPushButton#ghost:hover {{ color: {g300}; background: transparent; border-color: {line_gold}; }}

    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{ background: {_rgba(field, 0.85)}; border: 1px solid {border}; color: {fg}; }}
    QLineEdit:hover, QComboBox:hover {{ border-color: {line_gold}; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border-color: {line_gold_hi}; }}
    QComboBox {{ font-family: {ui}; font-size: 10pt; letter-spacing: 0px; }}
    QComboBox QAbstractItemView {{ border: 1px solid {line_gold}; selection-background-color: {_rgba(accent, 0.10)}; selection-color: {g300}; }}
    QTextEdit {{ border: 1px solid {border}; }}

    QTabWidget::pane {{ border-top: 1px solid {border}; }}
    QTabBar::tab {{ font-family: {serif}; font-size: 10.5pt; letter-spacing: 1px; color: {muted};
        padding: 10px 9px 9px 9px; border-bottom: 1px solid transparent; }}
    QTabBar::tab:hover:!selected {{ color: {fg}; }}
    QTabBar::tab:selected {{ color: {fg}; border-bottom: 1px solid {accent};
        background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {_rgba(accent, 0.0)}, stop:1 {_rgba(accent, 0.09)}); }}

    QListWidget::item:selected, QTreeWidget::item:selected {{ background: {_rgba(accent, 0.10)}; color: {g300}; }}
    QMenu {{ border: 1px solid {line_gold}; }}
    QMenu::item:selected {{ background: {_rgba(accent, 0.10)}; color: {g300}; }}
    QScrollBar::handle {{ background: {_rgba(accent, 0.22)}; }}
    QScrollBar::handle:hover {{ background: {line_gold_hi}; }}
    QStatusBar {{ background: {_rgba(bg, 0.85)}; border-top: 1px solid {border}; }}
    TaskCard {{ background: {_rgba(field, 0.75)}; border-left: 1px solid {accent}; }}
    TaskCard[status="success"] {{ border-left-color: #6be07f; }}
    TaskCard[status="failed"] {{ border-left-color: #ff6b76; }}
    TaskCard QLabel#taskTitle {{ font-family: {serif}; font-size: 11pt; letter-spacing: 0px; color: {fg}; }}
    """


# ── game-style painted widgets ──────────────────────────────────────────────────────────────
DISPLAY_FONT = "Bahnschrift SemiBold Condensed"     # ships with Windows 10/11; Qt falls back to Segoe UI


SERIF_FONT = "Palatino Linotype"
_DISPLAY_STYLE = {"style": "select"}           # set by apply_theme; relic uses the serif


_FONT_FAMILIES = None
_FONT_CACHE = {}


def _display_font(pt, family=None):
    global _FONT_FAMILIES
    if family is None:
        family = SERIF_FONT if _DISPLAY_STYLE["style"] == "relic" else DISPLAY_FONT
    key = (family, pt)
    if key not in _FONT_CACHE:
        if _FONT_FAMILIES is None:
            _FONT_FAMILIES = set(QFontDatabase.families())
        f = QFont(family)
        if family not in _FONT_FAMILIES:
            f = QFont("Segoe UI")
            f.setWeight(QFont.Weight.Bold)
        f.setPointSizeF(pt)
        _FONT_CACHE[key] = f
    return QFont(_FONT_CACHE[key])


def _chamfer_path(rect, c):
    """Rectangle with the top-right and bottom-left corners cut at 45° (the 'game UI' silhouette)."""
    from PyQt6.QtGui import QPainterPath
    from PyQt6.QtCore import QPointF
    x, y, w, h = rect.x(), rect.y(), rect.width(), rect.height()
    c = max(0.0, min(float(c), w / 3, h / 3))
    path = QPainterPath(QPointF(x, y))
    path.lineTo(x + w - c, y)
    path.lineTo(x + w, y + c)
    path.lineTo(x + w, y + h)
    path.lineTo(x + c, y + h)
    path.lineTo(x, y + h - c)
    path.closeSubpath()
    return path


def _qc(color, alpha=1.0):
    q = QColor(color)
    q.setAlphaF(max(0.0, min(1.0, alpha)))
    return q


class GameBackdrop(QWidget):
    """Window background: diagonal gradient, two soft colour glows, scanlines for neon / stripes for tactical.
    Rendered once per size/theme into a pixmap, so repaints cost one blit."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = {}
        self._cache = None

    def set_theme(self, theme):
        self.theme = theme
        self._cache = None
        self.update()

    def resizeEvent(self, event):
        self._cache = None
        super().resizeEvent(event)

    def _render(self):
        from PyQt6.QtGui import QPixmap, QLinearGradient, QRadialGradient
        t = self.theme
        w, h = max(1, self.width()), max(1, self.height())
        pm = QPixmap(w, h)
        p = QPainter(pm)
        if t.get('style') == 'relic':
            self._render_relic(p, w, h)
            p.end()
            return pm
        g = QLinearGradient(0, 0, w * 0.35, h)
        g.setColorAt(0, QColor(t.get('bg', '#060a14')))
        g.setColorAt(1, QColor(t.get('bg2', t.get('bg', '#0f1a33'))))
        p.fillRect(0, 0, w, h, g)
        for cx, cy, rad, col, a in ((w * 0.92, h * 0.02, max(w, h) * 0.55, t.get('accent2', '#4d7dff'), 0.16),
                                    (w * 0.05, h * 1.05, max(w, h) * 0.50, t.get('accent', '#f3c35f'), 0.09)):
            rg = QRadialGradient(cx, cy, rad)
            rg.setColorAt(0, _qc(col, a))
            rg.setColorAt(1, _qc(col, 0))
            p.fillRect(0, 0, w, h, rg)
        style = t.get('style', 'select')
        if style == 'neon':
            p.setPen(_qc('#000000', 0.22))
            for y in range(0, h, 3):
                p.drawLine(0, y, w, y)
        elif style == 'tactical':
            p.setPen(_qc(t.get('fg', '#ffffff'), 0.025))
            for x in range(-h, w, 14):
                p.drawLine(x, h, x + h, 0)
        else:
            p.setPen(_qc(t.get('fg', '#ffffff'), 0.035))          # faint star dust
            import random
            rnd = random.Random(7)
            for _ in range(w * h // 9000):
                p.drawPoint(rnd.randrange(w), rnd.randrange(h))
        p.end()
        return pm

    _GRAIN = None

    @classmethod
    def _grain_tile(cls):
        """220px tile of soft monochrome noise (film grain); made once."""
        if cls._GRAIN is None:
            from PyQt6.QtGui import QImage, QPixmap
            import random
            n = 220
            rnd = random.Random(11)
            img = QImage(n, n, QImage.Format.Format_ARGB32_Premultiplied)
            img.fill(0)
            for y in range(n):
                for x in range(n):
                    v = rnd.random()
                    if v < 0.18:
                        img.setPixelColor(x, y, QColor(255, 236, 190, 9))
                    elif v > 0.82:
                        img.setPixelColor(x, y, QColor(0, 0, 0, 22))
            cls._GRAIN = QPixmap.fromImage(img)
        return cls._GRAIN

    def _render_relic(self, p, w, h):
        """A dark hall: flat ink, warm light from above, a gold halo top-right, vignette, grain."""
        from PyQt6.QtGui import QLinearGradient, QRadialGradient
        t = self.theme
        accent = t.get('accent', '#e0b23e')
        p.fillRect(0, 0, w, h, QColor(t.get('bg', '#0a0908')))
        top = QLinearGradient(0, 0, 0, h * 0.45)                         # light from above
        top.setColorAt(0, _qc(_mix(accent, '#ffffff', 0.6), 0.055))
        top.setColorAt(1, _qc(accent, 0))
        p.fillRect(0, 0, w, h, top)
        halo = QRadialGradient(w * 0.82, h * 0.12, max(w, h) * 0.42)   # the relic's glow
        halo.setColorAt(0, _qc(accent, 0.075))
        halo.setColorAt(0.45, _qc(accent, 0.025))
        halo.setColorAt(1, _qc(accent, 0))
        p.fillRect(0, 0, w, h, halo)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.save()                                                         # faint geometric lattice inside the halo
        clip = QRadialGradient(w * 0.82, h * 0.12, max(w, h) * 0.30)
        clip.setColorAt(0, _qc(accent, 0.07))
        clip.setColorAt(1, _qc(accent, 0))
        from PyQt6.QtGui import QPen, QBrush
        p.setPen(QPen(QBrush(clip), 1))
        cw, ch = 56, 97
        x0 = int(w * 0.82 - max(w, h) * 0.3) // cw * cw
        for gx in range(x0, w + cw, cw):
            for gy in range(-ch, int(h * 0.12 + max(w, h) * 0.3) + ch, ch):
                p.drawLine(gx, gy, gx + cw, gy)
                p.drawLine(gx, gy, gx + cw // 2, gy + ch // 2)
                p.drawLine(gx + cw // 2, gy + ch // 2, gx + cw, gy)
                p.drawLine(gx, gy + ch, gx + cw // 2, gy + ch // 2)
                p.drawLine(gx + cw // 2, gy + ch // 2, gx + cw, gy + ch)
        p.restore()
        vig = QRadialGradient(w / 2, h / 2, max(w, h) * 0.72)            # vignette
        vig.setColorAt(0.55, _qc('#000000', 0))
        vig.setColorAt(1, _qc('#000000', 0.55))
        p.fillRect(0, 0, w, h, vig)
        p.drawTiledPixmap(0, 0, w, h, self._grain_tile())

    def paintEvent(self, event):
        if self._cache is None or self._cache.size() != self.size():
            self._cache = self._render()
        p = QPainter(self)
        p.drawPixmap(0, 0, self._cache)
        p.end()


class HudPanel(QWidget):
    """Translucent panel with cut corners and accent corner marks; holds normal child widgets."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.theme = {}

    def set_theme(self, theme):
        self.theme = theme
        self.update()

    def paintEvent(self, event):
        from PyQt6.QtCore import QRectF
        t = self.theme
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if t.get('style') == 'relic':
            self._paint_relic(r)
            return
        c = t.get('chamfer', 14) + 4
        path = _chamfer_path(r, c)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillPath(path, _qc(t.get('card_bg', '#0d1427'), 0.82))
        p.setPen(_qc(t.get('border', '#24365a'), 1.0))
        p.drawPath(path)
        from PyQt6.QtGui import QPen
        pen = QPen(_qc(t.get('accent', '#f3c35f'), 0.9), 2)
        p.setPen(pen)
        L = 18
        p.drawLine(int(r.left()) + 1, int(r.top()) + 1, int(r.left()) + L, int(r.top()) + 1)       # top-left mark
        p.drawLine(int(r.left()) + 1, int(r.top()) + 1, int(r.left()) + 1, int(r.top()) + L)
        p.drawLine(int(r.right()) - 1, int(r.bottom()) - 1, int(r.right()) - L, int(r.bottom()) - 1)  # bottom-right
        p.drawLine(int(r.right()) - 1, int(r.bottom()) - 1, int(r.right()) - 1, int(r.bottom()) - L)
        p.end()


    def _paint_relic(self, r):
        """Hairline frame, a gold rule along the top that fades at both ends, a small diamond in its middle."""
        from PyQt6.QtGui import QLinearGradient, QPen
        from PyQt6.QtCore import QPointF, QRectF
        t = self.theme
        accent = t.get('accent', '#e0b23e')
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(_qc(t.get('card_bg', '#12100c'), 0.80))
        p.setPen(QPen(_qc(t.get('border', '#2c2518'), 0.9), 1))
        p.drawRoundedRect(r, 2, 2)
        g = QLinearGradient(r.left(), 0, r.right(), 0)
        g.setColorAt(0, _qc(accent, 0))
        g.setColorAt(0.15, _qc(accent, 0.45))
        g.setColorAt(0.85, _qc(accent, 0.45))
        g.setColorAt(1, _qc(accent, 0))
        p.fillRect(QRectF(r.left(), r.top(), r.width(), 1), g)
        _draw_diamond(p, QPointF(r.center().x(), r.top() + 0.5), 3.2, QColor(accent))
        p.end()


def _draw_diamond(p, center, radius, color):
    from PyQt6.QtGui import QPolygonF
    from PyQt6.QtCore import QPointF
    x, y = center.x(), center.y()
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawPolygon(QPolygonF([QPointF(x, y - radius), QPointF(x + radius, y), QPointF(x, y + radius), QPointF(x - radius, y)]))
    p.restore()


class LogoMark(QWidget):
    def __init__(self, text="GM", parent=None):
        super().__init__(parent)
        self.text = text
        self.theme = {}
        self.setFixedSize(38, 34)

    def set_theme(self, theme):
        self.theme = theme
        self.update()

    def paintEvent(self, event):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QLinearGradient
        t = self.theme
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if t.get('style') == 'relic':                     # gold-leaf emblem: a diamond inside a diamond
            from PyQt6.QtGui import QPen, QRadialGradient
            accent = t.get('accent', '#e0b23e')
            c = r.center()
            halo = QRadialGradient(c, r.height() * 0.75)
            halo.setColorAt(0, _qc(accent, 0.30))
            halo.setColorAt(1, _qc(accent, 0))
            p.fillRect(self.rect(), halo)
            gold = QLinearGradient(0, r.top(), 0, r.bottom())
            gold.setColorAt(0, QColor(_mix(accent, '#ffffff', 0.75)))
            gold.setColorAt(0.45, QColor(accent))
            gold.setColorAt(1, QColor(_mix(accent, '#000000', 0.35)))
            from PyQt6.QtGui import QPolygonF
            from PyQt6.QtCore import QPointF
            R = r.height() / 2 - 1
            outer = QPolygonF([QPointF(c.x(), c.y() - R), QPointF(c.x() + R, c.y()), QPointF(c.x(), c.y() + R), QPointF(c.x() - R, c.y())])
            p.setPen(QPen(gold, 1.6))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(outer)
            _draw_diamond(p, c, R * 0.48, QColor(_mix(accent, '#ffffff', 0.25)))
            p.end()
            return
        g = QLinearGradient(0, 0, r.width(), r.height())
        g.setColorAt(0, QColor(t.get('accent', '#f3c35f')))
        g.setColorAt(1, QColor(_mix(t.get('accent', '#f3c35f'), t.get('accent2', '#4d7dff'), 0.55)))
        p.fillPath(_chamfer_path(r, 9), g)
        p.setPen(QColor(t.get('accent_fg', '#1b1303')))
        p.setFont(_display_font(13))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self.text)
        p.end()


def _fit_card_name(text, font, width, max_lines=2):
    """Split a name into at most max_lines lines that fit `width` pixels; the last line is elided."""
    from PyQt6.QtGui import QFontMetrics
    fm = QFontMetrics(font)
    lines, rest = [], text.strip()
    while rest and len(lines) < max_lines:
        if len(lines) == max_lines - 1 or fm.horizontalAdvance(rest) <= width:
            lines.append(fm.elidedText(rest, Qt.TextElideMode.ElideRight, width))
            break
        n = len(rest)
        while n > 1 and fm.horizontalAdvance(rest[:n]) > width:
            n -= 1
        cut = max(rest.rfind(c, 0, n) for c in " _-.")
        if cut > 0:
            n = cut + 1                          # break after the separator
        lines.append(rest[:n].strip())
        rest = rest[n:].lstrip()
    return "\n".join(lines)


_IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
_THUMB_CACHE = OrderedDict()          # (path, mtime, size, mode) -> QPixmap, so going Back doesn't decode again
_THUMB_CACHE_MAX = 600


def _first_image(folder):
    try:
        preferred = ("preview", "thumb", "cover", "screenshot", "showcase")
        images = sorted((p for p in Path(folder).iterdir()
                         if p.suffix.lower() in _IMAGE_EXTS and p.is_file()),
                        key=lambda p: (not any(k in p.name.lower() for k in preferred),
                                       _IMAGE_EXTS.index(p.suffix.lower()), p.name.lower()))
    except OSError:
        return []
    return images


_PORTRAITS = None


def _bundled_portrait(folder_name):
    """Portrait from Thumbnails/portraits (the ModDeck avatar pack) for a character folder, or None."""
    global _PORTRAITS
    if _PORTRAITS is None:
        _PORTRAITS = {}
        folder = BASE_DIR / "Thumbnails" / "portraits"
        try:
            manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
            for item in manifest["games"]["genshin-impact"]:
                if item.get("kind") != "character":
                    continue
                path = folder / Path(item["files"]["smooth"]).name
                if path.is_file():
                    for name in (item["en"], *item.get("aliases", []), path.stem):
                        _PORTRAITS.setdefault(character_info.canonical(name), path)
        except (OSError, ValueError, KeyError, TypeError):
            pass
    key = character_info.canonical(folder_name)
    if key in _PORTRAITS:
        return _PORTRAITS[key]
    if len(key) >= 4:
        hits = {p for k, p in _PORTRAITS.items() if k.endswith(key) or k.startswith(key)}
        if len(hits) == 1:
            return hits.pop()
    return None


def _character_portrait(folder, w, h):
    pm = _card_thumbnail(folder, w, h, cover=False)
    if pm is None:
        path = _bundled_portrait(Path(folder).name)
        if path is not None:
            pm = _card_thumbnail(folder, w, h, cover=False, paths=[path])
    return pm


def _card_thumbnail(folder, w, h, cover, paths=None):
    """Scaled picture for a card. cover=True: exactly w x h, cropped to fill (mod screenshots);
    cover=False: fits inside w x h (character portraits). Decoded at the small size by Qt, cached."""
    from PyQt6.QtGui import QImageReader, QPixmap
    from PyQt6.QtCore import QSize
    for path in (paths if paths is not None else _first_image(folder)):
        try:
            key = (str(path), path.stat().st_mtime_ns, w, h, cover)
        except OSError:
            continue
        if key in _THUMB_CACHE:
            _THUMB_CACHE.move_to_end(key)
            return _THUMB_CACHE[key]
        reader = QImageReader(str(path))
        reader.setAutoTransform(True)
        size = reader.size()
        if not size.isValid() or size.width() > 8000 or size.height() > 8000:
            continue
        # game textures that sit next to the INIs (shadow ramps 256x20, tiny masks) are not previews
        if min(size.width(), size.height()) < 64 or max(size.width(), size.height()) > 4 * min(size.width(), size.height()):
            continue
        scale = 2                                            # crisp on 200% displays
        tw, th = w * scale, h * scale
        fit = size.scaled(QSize(tw, th), Qt.AspectRatioMode.KeepAspectRatioByExpanding if cover
                          else Qt.AspectRatioMode.KeepAspectRatio)
        if fit.width() < size.width():
            reader.setScaledSize(fit)
        img = reader.read()
        if img.isNull():
            continue
        if img.size() != fit:
            img = img.scaled(fit, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        if cover:                                            # crop, keeping the upper part (faces)
            img = img.copy((img.width() - tw) // 2, int((img.height() - th) * 0.2), tw, th)
        pm = QPixmap.fromImage(img)
        pm.setDevicePixelRatio(scale)
        _THUMB_CACHE[key] = pm
        if len(_THUMB_CACHE) > _THUMB_CACHE_MAX:
            _THUMB_CACHE.popitem(last=False)
        return pm
    return None


def _element_path(element, cx, cy, r):
    from PyQt6.QtGui import QPainterPath
    from PyQt6.QtCore import QPointF, QRectF
    import math
    path = QPainterPath()
    if element == "Pyro":
        path.moveTo(cx, cy - r)
        path.cubicTo(cx + r * 0.95, cy - r * 0.1, cx + r * 0.8, cy + r, cx, cy + r)
        path.cubicTo(cx - r * 0.8, cy + r, cx - r * 0.95, cy - r * 0.1, cx, cy - r)
        path.moveTo(cx, cy - r * 0.15)
        path.cubicTo(cx + r * 0.45, cy + r * 0.3, cx + r * 0.35, cy + r * 0.8, cx, cy + r * 0.8)
        path.cubicTo(cx - r * 0.35, cy + r * 0.8, cx - r * 0.45, cy + r * 0.3, cx, cy - r * 0.15)
    elif element == "Hydro":
        path.moveTo(cx, cy - r)
        path.cubicTo(cx + r * 0.2, cy - r * 0.55, cx + r * 0.75, cy - r * 0.05, cx + r * 0.75, cy + r * 0.3)
        path.arcTo(QRectF(cx - r * 0.75, cy - r * 0.45, r * 1.5, r * 1.5), 0, -180)
        path.cubicTo(cx - r * 0.75, cy - r * 0.05, cx - r * 0.2, cy - r * 0.55, cx, cy - r)
    elif element == "Electro":
        pts = [(0.15, -1), (-0.55, 0.1), (-0.05, 0.1), (-0.2, 1), (0.55, -0.15), (0.05, -0.15)]
        path.moveTo(cx + pts[0][0] * r, cy + pts[0][1] * r)
        for x, y in pts[1:]:
            path.lineTo(cx + x * r, cy + y * r)
        path.closeSubpath()
    elif element == "Dendro":
        path.moveTo(cx - r * 0.75, cy + r * 0.75)
        path.cubicTo(cx - r * 0.9, cy - r * 0.4, cx - r * 0.1, cy - r * 0.95, cx + r * 0.8, cy - r * 0.8)
        path.cubicTo(cx + r * 0.95, cy + r * 0.1, cx + r * 0.4, cy + r * 0.9, cx - r * 0.75, cy + r * 0.75)
        path.moveTo(cx - r * 0.75, cy + r * 0.75)
        path.lineTo(cx + r * 0.5, cy - r * 0.5)
    elif element == "Cryo":
        for k in range(6):
            a = math.pi / 3 * k + math.pi / 2
            ex, ey = cx + math.cos(a) * r, cy - math.sin(a) * r
            path.moveTo(cx, cy)
            path.lineTo(ex, ey)
            for s in (-1, 1):
                bx, by = cx + math.cos(a) * r * 0.6, cy - math.sin(a) * r * 0.6
                path.moveTo(bx, by)
                path.lineTo(bx + math.cos(a + s * 0.7) * r * 0.3, by - math.sin(a + s * 0.7) * r * 0.3)
    elif element == "Anemo":
        for k in range(3):
            a0 = 120 * k
            rect = QRectF(cx - r * 0.55, cy - r * 0.55, r * 1.1, r * 1.1)
            path.arcMoveTo(rect, a0)
            path.arcTo(rect, a0, 70)
            outer = QRectF(cx - r, cy - r, r * 2, r * 2)
            path.arcMoveTo(outer, a0 + 40)
            path.arcTo(outer, a0 + 40, 75)
    elif element == "Geo":
        for k in range(6):
            a = math.pi / 3 * k + math.pi / 6
            pt = QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r)
            path.moveTo(pt) if k == 0 else path.lineTo(pt)
        path.closeSubpath()
        path.moveTo(cx, cy - r * 0.5)
        path.lineTo(cx + r * 0.45, cy)
        path.lineTo(cx, cy + r * 0.5)
        path.lineTo(cx - r * 0.45, cy)
        path.closeSubpath()
    else:
        for k in range(8):
            a = math.pi / 4 * k - math.pi / 2
            rr = r if k % 2 == 0 else r * 0.32
            pt = QPointF(cx + math.cos(a) * rr, cy + math.sin(a) * rr)
            path.moveTo(pt) if k == 0 else path.lineTo(pt)
        path.closeSubpath()
    return path


def _draw_card_placeholder(p, w, h, element, accent):
    from PyQt6.QtGui import QRadialGradient, QPen
    from PyQt6.QtCore import QRectF
    col = character_info.ELEMENT_COLORS.get(element, accent)
    cx, cy = w / 2, (h - 44) / 2 + 12
    glow = QRadialGradient(cx, cy, w * 0.55)
    glow.setColorAt(0, _qc(col, 0.34))
    glow.setColorAt(1, _qc(col, 0))
    p.fillRect(QRectF(0, 0, w, h), glow)
    path = _element_path(element, cx, cy, w * 0.27)
    p.setBrush(_qc(col, 0.10) if element not in ("Cryo", "Anemo") else Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_qc(col, 0.55), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(path)
    p.setPen(QPen(_qc(col, 0.22), 1))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QRectF(cx - w * 0.36, cy - w * 0.36, w * 0.72, w * 0.72))


def _off_name(name):
    return re.sub(r'^disabled[_\- ]?', '', name, flags=re.IGNORECASE)


_EQUIPPED_CACHE = {}


def _equipped_slots(game_dir):
    """Slot each character had on screen when the game last saved d3dx_user.ini: {'$\\furina\\master\\swapvar': 7}."""
    if not game_dir:
        return {}
    here = Path(game_dir)
    for folder in [here, *here.parents][:4]:
        f = folder / "d3dx_user.ini"
        try:
            stamp = f.stat().st_mtime
        except OSError:
            continue
        cached = _EQUIPPED_CACHE.get(str(f))
        if cached and cached[0] == stamp:
            return cached[1]
        found = {}
        try:
            for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
                key, sep, val = line.partition("=")
                if sep and key.strip().lower().endswith("\\swapvar"):
                    try:
                        found[key.strip().lower()] = int(float(val.strip()))
                    except ValueError:
                        pass
        except OSError:
            return {}
        _EQUIPPED_CACHE[str(f)] = (stamp, found)
        return found
    return {}


def _is_backup_dir(path):
    path = Path(path)
    if not path.name.upper().startswith("DISABLED"):
        return False
    base = _off_name(path.name)
    return (path.parent / base).is_dir() or (path.name[8:9] == "_" and (path.parent / ("DISABLED" + base)).is_dir())


def _count_off_mods(folder):
    n = 0
    try:
        with os.scandir(folder) as it:
            entries = [e for e in it if e.is_dir()]
    except OSError:
        return 0
    names = {e.name.lower() for e in entries}
    for e in entries:
        if e.name.upper().startswith("DISABLED") and _off_name(e.name).lower() not in names:
            n += 1
    return n


from PyQt6.QtCore import QObject


class _UpdateBridge(QObject):
    done = pyqtSignal(object)
    progress = pyqtSignal(object)


class FolderCard(QFrame):
    """Character-select style card, fully painted: art fills the card, name over a dark fade at the bottom."""
    clicked = pyqtSignal(str)
    context_requested = pyqtSignal(object, object)       # (card, global QPoint)
    toggle_requested = pyqtSignal(object)
    element = None                                       # characters: "Pyro" ... / None when unknown
    rarity = None                                        # 4 / 5 / None
    CARD_W, CARD_H = 172, 214

    def __init__(self, folder_name, folder_path, is_mod=False, theme=None, lazy_load=False):
        super().__init__()
        self.folder_path = folder_path
        self.folder_name = folder_name
        self.is_mod = is_mod
        self.is_selected = False
        self.theme = theme or {}
        self.thumbnail_pixmap = None
        self.lazy_load = lazy_load
        self._thumbnail_loaded = False
        self._hover = 0.0
        self._anim = None
        self._set_names(folder_name)
        self.off_count = 0
        self.slots = ()
        self.equipped = False
        self.is_backup = bool(is_mod and self.disabled_mod and _is_backup_dir(folder_path))
        self._fallback = None
        self.setup_ui()

    def _set_names(self, folder_name):
        self.folder_name = folder_name
        self.disabled_mod = folder_name.upper().startswith("DISABLED")
        shown = folder_name[8:].lstrip("_- ") if self.disabled_mod else folder_name
        self.display_name = (shown or folder_name)
        self._name_text = None

    def set_folder(self, folder_path):
        self.folder_path = str(folder_path)
        self._set_names(Path(folder_path).name)
        self.is_backup = bool(self.is_mod and self.disabled_mod and _is_backup_dir(folder_path))
        self.setToolTip(self.folder_name + ("  (disabled)" if self.disabled_mod else ""))
        self.update()

    def _toggle_rect(self):
        from PyQt6.QtCore import QRectF
        return QRectF(8, 8, 58 if self.disabled_mod else 26, 24)

    def _over_toggle(self, pos):
        return self.is_mod and not self.is_backup and self._toggle_rect().adjusted(-3, -3, 3, 3).contains(pos)

    def mouseMoveEvent(self, event):
        hot = self._over_toggle(event.position())
        if hot != getattr(self, '_toggle_hot', False):
            self._toggle_hot = hot
            self.setToolTip(("Turn this mod on" if self.disabled_mod else "Turn this mod off") if hot
                            else self.folder_name + ("  (disabled)" if self.disabled_mod else ""))
            self.update()
        super().mouseMoveEvent(event)

    def set_slots(self, slots, equipped):
        self.slots = tuple(sorted(slots))
        self.equipped = bool(equipped)
        if self.equipped:
            self.setToolTip(f"{self.folder_name}\nIn use: on screen when the game last saved")
        self.update()

    def _paint_slot_tag(self, p, c):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QFontMetricsF
        t = self.theme
        accent, bg = t.get('accent', '#f3c35f'), t.get('bg', '#060a14')
        s = self.slots
        num = "" if not s else (f"#{s[0]}" if len(s) == 1 else f"#{s[0]}\u2013{s[-1]}")
        label = f"IN USE  {num}".strip() if self.equipped else num
        f = _display_font(9.5)
        tw = QFontMetricsF(f).horizontalAdvance(label) + 16
        tag = QRectF(self.CARD_W - c - 8 - tw, 8, tw, 20)
        plate = _chamfer_path(tag, 5)
        if self.equipped:
            p.fillPath(plate, QColor(accent))
            p.setPen(QColor(bg))
        else:
            p.fillPath(plate, _qc('#000000', 0.62))
            p.setPen(_qc(t.get('fg', '#eef2fb'), 0.45 if self.disabled_mod else 0.85))
        p.setFont(f)
        p.drawText(tag, Qt.AlignmentFlag.AlignCenter, label)

    def _paint_toggle(self, p, hov):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QPen
        t = self.theme
        accent, fg, muted = t.get('accent', '#f3c35f'), t.get('fg', '#eef2fb'), t.get('muted', '#8b979f')
        off, hot = self.disabled_mod, getattr(self, '_toggle_hot', False)
        alpha = 1.0 if off or hot else hov
        if alpha <= 0.01:
            return
        r = self._toggle_rect()
        p.save()
        p.setOpacity(alpha)
        plate = _chamfer_path(r, 6)
        p.fillPath(plate, _qc('#000000', 0.72))
        edge = accent if hot else (muted if off else _mix(muted, accent, 0.5))
        p.setPen(QPen(_qc(edge, 0.9 if hot else 0.55), 1))
        p.drawPath(plate)
        fam = _icon_family()
        glyph_rect = QRectF(r.left(), r.top(), 26, r.height())
        color = QColor(accent if (hot and not off) else (muted if off and not hot else fg))
        p.setPen(color)
        if fam:
            f = QFont(fam)
            f.setPixelSize(13)
            p.setFont(f)
            p.drawText(glyph_rect, Qt.AlignmentFlag.AlignCenter, chr(0xE7E8))
        if off:
            p.setFont(_display_font(9))
            p.setPen(QColor(fg if hot else muted))
            p.drawText(QRectF(r.left() + 22, r.top(), r.width() - 26, r.height()),
                       Qt.AlignmentFlag.AlignCenter, "OFF")
        p.restore()

    def _load_thumbnail(self):
        if self.is_mod:
            pm = _card_thumbnail(self.folder_path, self.CARD_W, self.CARD_H, cover=True)
            if pm is None:          # no preview: use the character's portrait, drawn faded
                self._fallback = _character_portrait(str(Path(self.folder_path).parent),
                                                     self.CARD_W - 14, self.CARD_H - 52)
            return pm
        return _character_portrait(self.folder_path, self.CARD_W - 14, self.CARD_H - 52)

    def cleanup(self):
        self.thumbnail_pixmap = None
        if self._anim:
            self._anim.stop()
        try:
            self.setParent(None)
        except RuntimeError:
            pass

    def setup_ui(self):
        self.setFixedSize(self.CARD_W, self.CARD_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(self.folder_name + ("  (disabled)" if self.disabled_mod else "")
                        + "\nRight-click to change the card image")
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setMouseTracking(True)
        if not self.lazy_load:
            self.thumbnail_pixmap = self._load_thumbnail()

    def load_thumbnail_async(self):
        if self._thumbnail_loaded or not self.lazy_load:
            return
        self._thumbnail_loaded = True
        thumbnail = self._load_thumbnail()
        if thumbnail:
            self.thumbnail_pixmap = thumbnail
        self.update()

    def update_theme(self, theme):
        self.theme = theme or {}
        self._name_text = None
        self.update()

    def set_selected(self, selected):
        self.is_selected = bool(selected)
        self.update()

    # hover fades in/out over 140 ms
    def _animate_hover(self, target):
        from PyQt6.QtCore import QVariantAnimation
        if self._anim is None:
            self._anim = QVariantAnimation(self)
            self._anim.setDuration(140)
            self._anim.valueChanged.connect(self._set_hover)
        self._anim.stop()
        self._anim.setStartValue(float(self._hover))
        self._anim.setEndValue(float(target))
        self._anim.start()

    def _set_hover(self, v):
        self._hover = float(v)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            if self._over_toggle(event.position()):
                self.toggle_requested.emit(self)
                return
            self.clicked.emit(self.folder_path)

    def contextMenuEvent(self, event):
        self.context_requested.emit(self, event.globalPos())

    def set_category(self, element, rarity):
        self.element, self.rarity = element, rarity
        self.update()

    def enterEvent(self, event):
        if not self._thumbnail_loaded and self.lazy_load:      # preload the picture on hover
            try:
                self.load_thumbnail_async()
            except Exception:
                pass
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._animate_hover(0.0)
        super().leaveEvent(event)

    def _paint_badge(self, p):
        from PyQt6.QtCore import QRectF
        from PyQt6.QtGui import QFontMetricsF
        f = QFont("Segoe UI")
        f.setPixelSize(11)
        f.setBold(True)
        stars = f"{self.rarity}\u2605" if self.rarity else ""
        tw = QFontMetricsF(f).horizontalAdvance(stars) if stars else 0
        dot = 9 if self.element else 0
        wbox = 8 + dot + (5 if dot and stars else 0) + tw * 1.25 + 14
        box = QRectF(8, 8, wbox, 20)
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qc('#000000', 0.55))
        p.drawRoundedRect(box, 10, 10)
        x = box.left() + 8
        if self.element:
            col = character_info.ELEMENT_COLORS.get(self.element, '#ffffff')
            p.setBrush(_qc(col, 0.35))
            p.drawEllipse(QRectF(x - 2, box.center().y() - 6.5, 13, 13))
            p.setBrush(QColor(col))
            p.drawEllipse(QRectF(x, box.center().y() - 4.5, 9, 9))
            x += dot + 5
        if stars:
            p.setFont(f)
            p.setPen(QColor(character_info.RARITY_COLORS.get(self.rarity, '#ffffff')))
            p.drawText(QRectF(x, box.top(), tw * 1.25 + 4, box.height()), Qt.AlignmentFlag.AlignVCenter, stars)
        p.restore()

    def paintEvent(self, event):
        from PyQt6.QtCore import QRectF, QPointF
        from PyQt6.QtGui import QLinearGradient, QRadialGradient, QPen
        t = self.theme
        w, h = self.CARD_W, self.CARD_H
        accent, accent2 = t.get('accent', '#f3c35f'), t.get('accent2', '#4d7dff')
        surface, bg = t.get('card_bg', '#0d1427'), t.get('bg', '#060a14')
        fg, border = t.get('fg', '#eef2fb'), t.get('border', '#24365a')
        hov, sel = self._hover, self.is_selected
        c = t.get('chamfer', 14)

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        outer = QRectF(0.5, 0.5, w - 1, h - 1)
        path = _chamfer_path(outer, c)
        p.save()
        p.setClipPath(path)

        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, QColor(_mix(surface, accent2, 0.10)))
        g.setColorAt(1, QColor(_mix(surface, accent2, 0.28)))
        p.fillRect(QRectF(0, 0, w, h), g)

        pm = self.thumbnail_pixmap
        if not self.is_mod:
            glow = QRadialGradient(w / 2, h * 0.42, w * 0.62)          # light behind the portrait
            glow.setColorAt(0, _qc(accent, 0.30 + 0.15 * (hov or sel)))
            glow.setColorAt(1, _qc(accent, 0))
            p.fillRect(QRectF(0, 0, w, h), glow)
            if self.rarity in character_info.RARITY_COLORS:              # gold / purple floor, like the in-game cards
                floor = QLinearGradient(0, h, 0, h * 0.35)
                floor.setColorAt(0, _qc(character_info.RARITY_COLORS[self.rarity], 0.30))
                floor.setColorAt(1, _qc(character_info.RARITY_COLORS[self.rarity], 0))
                p.fillRect(QRectF(0, 0, w, h), floor)
        if pm:
            dpr = pm.devicePixelRatio()
            pw, ph = pm.width() / dpr, pm.height() / dpr
            if self.is_mod:
                p.drawPixmap(QRectF(0, 0, w, h), pm, QRectF(0, 0, pm.width(), pm.height()))
            else:
                p.drawPixmap(QRectF((w - pw) / 2, h - 44 - ph, pw, ph), pm, QRectF(0, 0, pm.width(), pm.height()))
        elif self._fallback is not None:
            fb = self._fallback
            dpr = fb.devicePixelRatio()
            pw, ph = fb.width() / dpr, fb.height() / dpr
            p.setOpacity(0.28)
            p.drawPixmap(QRectF((w - pw) / 2, h - 44 - ph, pw, ph), fb, QRectF(0, 0, fb.width(), fb.height()))
            p.setOpacity(1.0)
        else:
            # no picture: big faint glyph (mods) or initial (characters)
            p.setPen(_qc(fg, 0.16))
            if self.is_mod and _icon_family():
                f = QFont(_icon_family())
                f.setPixelSize(54)
                p.setFont(f)
                p.drawText(QRectF(0, 0, w, h - 40), Qt.AlignmentFlag.AlignCenter, chr(0xE7B8))
            elif self.is_mod:
                p.setFont(_display_font(54))
                letter = next((ch for ch in self.display_name if ch.isalnum()), "?").upper()
                p.drawText(QRectF(0, 0, w, h - 40), Qt.AlignmentFlag.AlignCenter, letter)
            else:
                p.save()
                _draw_card_placeholder(p, w, h, self.element, accent)
                p.restore()

        if self.disabled_mod:
            p.fillRect(QRectF(0, 0, w, h), _qc(bg, 0.62 if self.is_mod else 0.45))

        scrim = QLinearGradient(0, h * 0.48, 0, h)                        # dark fade under the name
        scrim.setColorAt(0, _qc(bg, 0))
        scrim.setColorAt(0.55, _qc(bg, 0.78))
        scrim.setColorAt(1, _qc(bg, 0.96))
        p.fillRect(QRectF(0, 0, w, h), scrim)
        if hov > 0:
            p.fillRect(QRectF(0, 0, w, h), _qc(accent, 0.07 * hov))

        # name: condensed uppercase, up to two lines, accent bar above
        serif = t.get('style') == 'relic'
        font = _display_font(11.5 if serif else 12)
        if self._name_text is None:                 # the serif reads best in its own case
            name = self.display_name
            if serif and not self.is_mod and name == name.lower():   # "arataki itto" -> "Arataki Itto"
                name = " ".join(part[:1].upper() + part[1:] for part in name.split(" "))
            self._name_text = _fit_card_name(name if serif else name.upper(), font, w - 22)
        lines = self._name_text.count("\n") + 1
        from PyQt6.QtGui import QFontMetricsF
        lh = QFontMetricsF(font).height()
        text_top = h - 10 - lh * lines
        relic = t.get('style') == 'relic'
        bar_w = 22 + 18 * (hov if not sel else 1)
        if relic:                                                          # diamond + fading gold rule
            rule = QLinearGradient(14, 0, 14 + 40 + 50 * max(hov, float(sel)), 0)
            rule.setColorAt(0, _qc(accent, 0.75))
            rule.setColorAt(1, _qc(accent, 0))
            p.fillRect(QRectF(19, text_top - 6, 40 + 50 * max(hov, float(sel)), 1), rule)
            _draw_diamond(p, QPointF(14, text_top - 5.5), 3.2, QColor(accent))
        else:
            p.fillRect(QRectF(11, text_top - 7, bar_w, 3),
                       _qc(accent, 0.35) if self.disabled_mod and self.is_mod else QColor(accent))
        p.setFont(font)
        p.setPen(QColor(_mix(accent, '#ffffff', 0.45)) if sel else
                 QColor(t.get('muted', '#8b979f')) if self.disabled_mod and self.is_mod else QColor(fg))
        p.drawText(QRectF(11, text_top, w - 20, lh * lines + 2), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop,
                   self._name_text)

        if not self.is_mod and (self.element or self.rarity):             # element + rarity badge
            self._paint_badge(p)
        if not self.is_mod and self.off_count:
            f = _display_font(9)
            from PyQt6.QtGui import QFontMetricsF
            label = f"{self.off_count} OFF"
            tw = QFontMetricsF(f).horizontalAdvance(label) + 16
            tag = QRectF(w - c - 8 - tw, 8, tw, 20)
            plate = _chamfer_path(tag, 5)
            p.fillPath(plate, _qc('#000000', 0.72))
            p.setPen(_qc(t.get('muted', '#8b979f'), 0.6))
            p.drawPath(plate)
            p.setFont(f)
            p.setPen(QColor(t.get('fg', '#eef2fb')))
            p.drawText(tag, Qt.AlignmentFlag.AlignCenter, label)

        if self.is_mod and (self.slots or self.equipped):
            self._paint_slot_tag(p, c)
        if self.is_mod and not self.is_backup:
            self._paint_toggle(p, hov)
        p.restore()

        # frame: inner glow + border; selection adds corner brackets
        strength = 1.0 if sel else max(hov, 0.55 if self.equipped else 0.0)
        if strength > 0:
            for width, alpha in ((7, 0.10), (4, 0.18)):
                p.setPen(QPen(_qc(accent, alpha * strength), width))
                p.save()
                p.setClipPath(path)
                p.drawPath(path)
                p.restore()
        if t.get('style') == 'relic':
            p.setPen(QPen(_qc(_mix(border, accent, 0.6 * strength), 1.0), 1))
            p.drawPath(path)
            if sel:                                                        # gold hairline + diamonds at the corners
                p.setPen(QPen(_qc(accent, 0.9), 1))
                p.drawPath(path)
                for cx, cy in ((3.5, 3.5), (w - 3.5, 3.5), (3.5, h - 3.5), (w - 3.5, h - 3.5)):
                    _draw_diamond(p, QPointF(cx, cy), 3.5, QColor(_mix(accent, '#ffffff', 0.3)))
            p.end()
            return
        p.setPen(QPen(QColor(_mix(border, accent, strength)), 2 if sel else 1))
        p.drawPath(path)
        if sel:
            p.setPen(QPen(QColor(accent), 3))
            L = 16
            p.drawLine(QPointF(2, 2), QPointF(2 + L, 2))
            p.drawLine(QPointF(2, 2), QPointF(2, 2 + L))
            p.drawLine(QPointF(w - 2, h - 2), QPointF(w - 2 - L, h - 2))
            p.drawLine(QPointF(w - 2, h - 2), QPointF(w - 2, h - 2 - L))
        p.end()


class ORFixChoiceDialog(QDialog):
    """Dialog to choose between ORFIX and NNFIX and enter priority"""
    
    def __init__(self, parent=None, show_priority_input=True):
        super().__init__(parent)
        self.setWindowTitle("Choose Fix Type")
        self.setMinimumSize(400, 300)
        self.selected_fix = None
        self.priority_input = None
        self.show_priority_input = show_priority_input  # NEW
        self.setup_ui()
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)

        icon_label = QLabel("🔧")
        icon_label.setStyleSheet("font-size: 48pt; border: none;")
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(icon_label)

        instruction = QLabel("Choose which fix to apply:")
        instruction.setStyleSheet("font-size: 12pt; border: none;")
        instruction.setAlignment(Qt.AlignmentFlag.AlignCenter)
        instruction.setWordWrap(True)
        layout.addWidget(instruction)
        
        btn_layout = QHBoxLayout()

        auto_btn = QPushButton("🔍 AUTO")
        auto_btn.setFixedWidth(150)
        auto_btn.setFixedHeight(50)
        auto_btn.setStyleSheet("font-size: 14pt; font-weight: bold;")
        auto_btn.setToolTip("Each part gets ORFIX if it has a normal map, otherwise NNFIX")
        auto_btn.clicked.connect(lambda: self.select_fix("AUTO"))
        btn_layout.addWidget(auto_btn)

        orfix_btn = QPushButton("⚙️ ORFIX")
        orfix_btn.setFixedWidth(150)
        orfix_btn.setFixedHeight(50)
        orfix_btn.setStyleSheet("font-size: 14pt; font-weight: bold;")
        orfix_btn.clicked.connect(lambda: self.select_fix("ORFIX"))
        btn_layout.addWidget(orfix_btn)
        
        nnfix_btn = QPushButton("🔩 NNFIX")
        nnfix_btn.setFixedWidth(150)
        nnfix_btn.setFixedHeight(50)
        nnfix_btn.setStyleSheet("font-size: 14pt; font-weight: bold;")
        nnfix_btn.clicked.connect(lambda: self.select_fix("NNFIX"))
        btn_layout.addWidget(nnfix_btn)
        
        layout.addLayout(btn_layout)
        
        # Only show priority input if requested (depth 2)
        if self.show_priority_input:
            layout.addSpacing(20)
            
            priority_label = QLabel("Enter Priority Number(s):")
            priority_label.setStyleSheet("font-size: 11pt; font-weight: bold; border: none;")
            layout.addWidget(priority_label)
            
            self.priority_field = QLineEdit()
            self.priority_field.setPlaceholderText("e.g., 1  or  1,5,9  or  0 (for all)")
            self.priority_field.setStyleSheet("font-size: 11pt; padding: 8px;")
            layout.addWidget(self.priority_field)
            
            hint_label = QLabel(
                "💡 Tip:\n"
                "• Single priority: 1\n"
                "• Multiple priorities: 1,5,9\n"
                "• All mods: 0"
            )
            hint_label.setStyleSheet("font-size: 9pt; color: #888; border: none;")
            hint_label.setWordWrap(True)
            layout.addWidget(hint_label)

        layout.addStretch()

        cancel_layout = QHBoxLayout()
        cancel_layout.addStretch()
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setFixedWidth(100)
        cancel_layout.addWidget(cancel_btn)
        layout.addLayout(cancel_layout)
    
    def select_fix(self, fix_type):
        """Validate and accept"""
        # Only validate priority if the input field is shown
        if self.show_priority_input:
            priority_text = self.priority_field.text().strip()
            
            if not priority_text:
                QMessageBox.warning(self, "Missing Priority", 
                                "Please enter a priority number.")
                return
            
            # Validate priority input
            priorities = []
            if ',' in priority_text:
                for p in priority_text.split(','):
                    p = p.strip()
                    if p.isdigit():
                        priorities.append(p)
            elif priority_text.isdigit():
                priorities.append(priority_text)
            
            if not priorities:
                QMessageBox.warning(self, "Invalid Priority", 
                                "Please enter valid priority number(s).\n"
                                "Examples: 1 or 1,5,9 or 0")
                return
            
            self.priority_input = priorities
        else:
            # Depth 3: No priority input needed
            self.priority_input = None
        
        self.selected_fix = fix_type
        self.accept()

class CustomSplashScreen(QSplashScreen):
    def __init__(self):
        from PyQt6.QtGui import QPixmap, QPainter, QLinearGradient, QBrush, QPen, QColor, QRadialGradient
        from PyQt6.QtCore import QRect, QPointF

        pixmap = QPixmap(800, 500)
        pixmap.fill(QColor("#000000"))
        
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bg_gradient = QLinearGradient(0, 0, 800, 500)
        bg_gradient.setColorAt(0, QColor("#0a0a0a"))
        bg_gradient.setColorAt(0.3, QColor("#1a0a2e"))
        bg_gradient.setColorAt(0.7, QColor("#16213e"))
        bg_gradient.setColorAt(1, QColor("#0f0f0f"))
        painter.fillRect(0, 0, 800, 500, QBrush(bg_gradient))

        glow1 = QRadialGradient(QPointF(400.0, 250.0), 300.0)
        glow1.setColorAt(0, QColor(233, 69, 96, 60))
        glow1.setColorAt(0.5, QColor(233, 69, 96, 20))
        glow1.setColorAt(1, QColor(233, 69, 96, 0))
        painter.fillRect(0, 0, 800, 500, QBrush(glow1))
        
        glow2 = QRadialGradient(QPointF(200.0, 100.0), 200.0)
        glow2.setColorAt(0, QColor(0, 217, 255, 40))
        glow2.setColorAt(0.5, QColor(0, 217, 255, 10))
        glow2.setColorAt(1, QColor(0, 217, 255, 0))
        painter.fillRect(0, 0, 800, 500, QBrush(glow2))

        painter.setPen(QPen(QColor("#ff0066"), 3))
        painter.drawRoundedRect(3, 3, 794, 494, 25, 25)

        neon_gradient = QLinearGradient(0, 0, 800, 0)
        neon_gradient.setColorAt(0, QColor("#ff0066"))
        neon_gradient.setColorAt(0.33, QColor("#00d9ff"))
        neon_gradient.setColorAt(0.66, QColor("#ff0066"))
        neon_gradient.setColorAt(1, QColor("#00d9ff"))
        painter.setPen(QPen(QBrush(neon_gradient), 6))
        painter.drawRoundedRect(8, 8, 784, 484, 20, 20)

        painter.setPen(QPen(QColor("#00d9ff"), 2))
        painter.drawRoundedRect(15, 15, 770, 470, 15, 15)

        corner_color = QColor("#00d9ff")
        painter.setPen(QPen(corner_color, 3))
        painter.drawLine(30, 30, 80, 30)
        painter.drawLine(30, 30, 30, 80)
        painter.drawLine(720, 30, 770, 30)
        painter.drawLine(770, 30, 770, 80)
        painter.drawLine(30, 420, 80, 420)
        painter.drawLine(30, 420, 30, 470)
        painter.drawLine(720, 470, 770, 470)
        painter.drawLine(770, 420, 770, 470)

        shadow_font = QFont("Impact", 56, QFont.Weight.Black)
        painter.setFont(shadow_font)

        for offset in [5, 4, 3, 2]:
            painter.setPen(QColor(233, 69, 96, 40))
            painter.drawText(QRect(0 + offset, 80 + offset, 800, 80), Qt.AlignmentFlag.AlignCenter, "🎮 GAMER MOD")

        title_gradient = QLinearGradient(0, 100, 800, 100)
        title_gradient.setColorAt(0, QColor("#ff0066"))
        title_gradient.setColorAt(0.5, QColor("#ffffff"))
        title_gradient.setColorAt(1, QColor("#00d9ff"))
        painter.setPen(QPen(QBrush(title_gradient), 2))
        painter.drawText(QRect(0, 80, 800, 80), Qt.AlignmentFlag.AlignCenter, "🎮 GAMER MOD")

        subtitle_font = QFont("Impact", 48, QFont.Weight.Black)
        painter.setFont(subtitle_font)

        painter.setPen(QColor(0, 217, 255, 60))
        painter.drawText(QRect(2, 157, 800, 60), Qt.AlignmentFlag.AlignCenter, "MANAGER")

        subtitle_gradient = QLinearGradient(0, 170, 800, 170)
        subtitle_gradient.setColorAt(0, QColor("#00d9ff"))
        subtitle_gradient.setColorAt(0.5, QColor("#ffffff"))
        subtitle_gradient.setColorAt(1, QColor("#ff0066"))
        painter.setPen(QPen(QBrush(subtitle_gradient), 2))
        painter.drawText(QRect(0, 155, 800, 60), Qt.AlignmentFlag.AlignCenter, "MANAGER")

        version_font = QFont("Consolas", 10, QFont.Weight.Bold)
        painter.setFont(version_font)
        painter.setPen(QColor("#00ff88"))
        painter.drawText(QRect(0, 225, 800, 20), Qt.AlignmentFlag.AlignCenter, "[ V1.0 • PYTHON 3.10+ READY ]")

        features = [
            ("🎯", "DRAG & DROP", "Instant Install"),
            ("⚡", "AUTO INSTALLER", "Zero Config"),
            ("🎨", "THEME ENGINE", "Visual Styles"),
            ("💾", "BACKUP PRO", "Never Lose Data")
        ]
        
        card_y = 280
        card_width = 180
        card_height = 80
        spacing = 10
        total_width = (card_width * 4) + (spacing * 3)
        start_x = (800 - total_width) // 2
        
        for i, (icon, title, subtitle) in enumerate(features):
            x = start_x + (i * (card_width + spacing))

            card_gradient = QLinearGradient(x, card_y, x, card_y + card_height)
            card_gradient.setColorAt(0, QColor("#1a1a2e"))
            card_gradient.setColorAt(1, QColor("#0f0f1e"))
            painter.setBrush(QBrush(card_gradient))
            painter.setPen(QPen(QColor("#00d9ff"), 2))
            painter.drawRoundedRect(x, card_y, card_width, card_height, 10, 10)

            icon_font = QFont("Segoe UI Emoji", 24)
            painter.setFont(icon_font)
            painter.setPen(QColor("#ff0066"))
            painter.drawText(QRect(x, card_y + 10, card_width, 30), Qt.AlignmentFlag.AlignCenter, icon)

            title_font = QFont("Arial", 10, QFont.Weight.Bold)
            painter.setFont(title_font)
            painter.setPen(QColor("#ffffff"))
            painter.drawText(QRect(x, card_y + 42, card_width, 15), Qt.AlignmentFlag.AlignCenter, title)

            subtitle_font = QFont("Arial", 8)
            painter.setFont(subtitle_font)
            painter.setPen(QColor("#888888"))
            painter.drawText(QRect(x, card_y + 58, card_width, 15), Qt.AlignmentFlag.AlignCenter, subtitle)

        accent_gradient = QLinearGradient(100, 430, 700, 430)
        accent_gradient.setColorAt(0, QColor(255, 0, 102, 0))
        accent_gradient.setColorAt(0.5, QColor(0, 217, 255, 200))
        accent_gradient.setColorAt(1, QColor(255, 0, 102, 0))
        painter.setPen(QPen(QBrush(accent_gradient), 3))
        painter.drawLine(100, 430, 700, 430)
        
        painter.end()

        super().__init__(pixmap, Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.FramelessWindowHint)

        self.showMessage("⚡ INITIALIZING SYSTEMS...", 
                        Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignCenter, 
                        QColor("#00ff88"))
    
    def drawContents(self, painter):
        """Override to draw message in a specific position"""
        message = self.message()
        if message:
            font = QFont("Impact", 18, QFont.Weight.Bold)
            painter.setFont(font)
            
            painter.setPen(QColor(0, 255, 136, 100))
            painter.drawText(QRect(2, 442, 800, 40), Qt.AlignmentFlag.AlignCenter, message)

            painter.setPen(QColor("#00ff88"))
            painter.drawText(QRect(0, 440, 800, 40), Qt.AlignmentFlag.AlignCenter, message)

    def showMessage(self, message, alignment=Qt.AlignmentFlag.AlignBottom, color=QColor("#00ff88")):
        """Override to show bigger, glowing messages"""
        big_font = QFont("Impact", 16, QFont.Weight.Bold)
        self.setFont(big_font)

        super().showMessage(message, alignment, color)

from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtCore import QCoreApplication

class SingleInstanceManager(QThread):
    """Modern single instance manager using Qt's local socket system"""
    
    window_focus_requested = pyqtSignal()
    
    def __init__(self, app_id="GamerModManager_Instance"):
        super().__init__()
        self.app_id = app_id
        self.server = None
        self.is_primary = False
        
    def check_and_acquire(self):
        """Check if already running using local socket"""
        # Try to connect to existing instance
        socket = QLocalSocket()
        socket.connectToServer(self.app_id)
        
        if socket.waitForConnected(500):
            # Another instance is running, send focus request
            socket.write(b"FOCUS")
            socket.flush()
            socket.waitForBytesWritten(1000)
            socket.disconnectFromServer()
            return False
        
        # No existing instance, become the primary
        # Remove any stale server
        QLocalServer.removeServer(self.app_id)
        
        # Create server
        self.server = QLocalServer()
        if not self.server.listen(self.app_id):
            # Fallback: force remove and try again
            QLocalServer.removeServer(self.app_id)
            if not self.server.listen(self.app_id):
                return True  # Continue anyway
        
        self.server.newConnection.connect(self._handle_new_connection)
        self.is_primary = True
        return True
    
    def _handle_new_connection(self):
        """Handle connection from another instance"""
        client = self.server.nextPendingConnection()
        if client:
            client.waitForReadyRead(1000)
            data = client.readAll().data()
            if data == b"FOCUS":
                # Emit signal to focus window
                self.window_focus_requested.emit()
            client.disconnectFromServer()
    
    def release(self):
        """Clean up server"""
        if self.server:
            self.server.close()
            QLocalServer.removeServer(self.app_id)

class TutorialDialog(QDialog):
    """Multi-page tutorial shown on first launch"""
    
    def __init__(self, parent=None, theme=None):
        super().__init__(parent)
        self.theme = theme or {}
        self.current_page = 0
        self.total_pages = 4
        self.setWindowTitle("Welcome to Gamer Mod Manager!")
        self.setMinimumSize(700, 620)
        self.setModal(True)
        
        self.setup_ui()
        self.load_page(0)
    
    def setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(20)
        layout.setContentsMargins(30, 30, 30, 30)
        
        # Title
        self.title_label = QLabel()
        self.title_label.setStyleSheet("""
            font-size: 20pt;
            font-weight: 600;
        """)
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.title_label)
        
        # Icon/Image area
        self.icon_label = QLabel()
        self.icon_label.setStyleSheet("""
            font-size: 48pt;
            padding: 6px;
        """)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.icon_label)
        
        # Content
        self.content_label = QLabel()
        self.content_label.setWordWrap(True)
        self.content_label.setStyleSheet("""
            font-size: 12pt; 
            border: none;
            line-height: 1.6;
        """)
        self.content_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.content_label)
        
        layout.addStretch()
        
        # Progress indicator
        self.progress_label = QLabel()
        self.progress_label.setObjectName("muted")
        self.progress_label.setStyleSheet("font-size: 9pt;")
        self.progress_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.progress_label)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        self.skip_btn = QPushButton("⏭ Skip Tutorial")
        self.skip_btn.setFixedHeight(40)
        self.skip_btn.setFixedWidth(140)
        self.skip_btn.clicked.connect(self.skip_tutorial)
        btn_layout.addWidget(self.skip_btn)
        
        btn_layout.addStretch()
        
        self.prev_btn = QPushButton("⬅ Previous")
        self.prev_btn.setFixedHeight(40)
        self.prev_btn.setFixedWidth(120)
        self.prev_btn.clicked.connect(self.prev_page)
        self.prev_btn.setVisible(False)
        btn_layout.addWidget(self.prev_btn)
        
        self.next_btn = QPushButton("Next ➡")
        self.next_btn.setFixedHeight(40)
        self.next_btn.setFixedWidth(120)
        self.next_btn.clicked.connect(self.next_page)
        btn_layout.addWidget(self.next_btn)
        
        layout.addLayout(btn_layout)
        
        # "Don't show again" checkbox
        self.dont_show_checkbox = QCheckBox("Don't show this tutorial again")
        self.dont_show_checkbox.setStyleSheet("font-size: 10pt; border: none;")
        layout.addWidget(self.dont_show_checkbox, alignment=Qt.AlignmentFlag.AlignCenter)
    
    def load_page(self, page_num):
        self.current_page = page_num
        
        pages = [
            {
                "title": "🎮 Welcome to Gamer Mod Manager!",
                "icon": "🎮",
                "content": (
                    "<center>"
                    "<b>Your all-in-one solution for game modding!</b><br><br>"
                    "This quick tutorial will show you how to:<br>"
                    "✅ Install mods in seconds<br>"
                    "✅ Manage your mod collection<br>"
                    "✅ Keep your mods organized<br>"
                    "✅ Never lose your work with backups<br><br>"
                    "<i>Let's get started!</i>"
                    "</center>"
                )
            },
            {
                "title": "📂 Step 1: Set Your Mod Folder",
                "icon": "📂",
                "content": (
                    "<center>"
                    "<b>First, tell us where your mods are!</b><br><br>"
                    "1. Open <b>Scripts › Tools › Set up folders</b><br>"
                    "2. Select your 3DMigoto folder (or its Mods folder)<br>"
                    "3. That's it!<br><br>"
                    "<i>Tip: This is in 3d-Migoto Folder<br>"
                    "where you keep character mods.</i>"
                    "</center>"
                )
            },
            {
                "title": "📦 Step 2: Install Mods (Super Easy!)",
                "icon": "📦",
                "content": (
                    "<center>"
                    "<b>Installing mods is as easy as drag & drop!</b><br><br>"
                    "🎯 <b>Method 1:</b> Drag ZIP files onto the window<br>"
                    "🎯 <b>Method 2:</b> Drag mod folders directly<br>"
                    "🎯 <b>Bulk Install:</b> Drag multiple files at once!<br><br>"
                    "The manager will:<br>"
                    "✓ Extract archives automatically<br>"
                    "<i>Supported: ZIP, RAR, 7z, and folders</i>"
                    "</center>"
                )
            },
            {
                "title": "🎯 Step 3: Manage Your Mods",
                "icon": "🎯",
                "content": (
                    "<center>"
                    "<b>Browse and manage your installed mods!</b><br><br>"
                    "📁 <b>Browse:</b> Click folders to navigate<br>"
                    "🔍 <b>Search:</b> Find mods quickly<br>"
                    "🔧 <b>Scripts:</b> Use tools to manage mods<br>"
                    "💾 <b>Backup:</b> Save before making changes<br><br>"
                    "<b>Pro Tips:</b><br>"
                    "• Select a mod to see available scripts<br>"
                    "• Use '❓ Script Guide' for help<br>"
                    "• Always backup before major changes!<br><br>"
                    "<i>You're all set! Have fun modding! 🎮</i>"
                    "</center>"
                )
            }
        ]
        
        page = pages[page_num]
        self.title_label.setText(page["title"])
        self.icon_label.setText(page["icon"])
        self.content_label.setText(page["content"])
        
        # Update progress
        self.progress_label.setText(f"Page {page_num + 1} of {self.total_pages}")
        
        # Update buttons
        self.prev_btn.setVisible(page_num > 0)
        
        if page_num == self.total_pages - 1:
            self.next_btn.setText("🚀 Get Started!")
        else:
            self.next_btn.setText("Next ➡")
    
    def next_page(self):
        if self.current_page < self.total_pages - 1:
            self.load_page(self.current_page + 1)
        else:
            self.finish_tutorial()
    
    def prev_page(self):
        if self.current_page > 0:
            self.load_page(self.current_page - 1)
    
    def skip_tutorial(self):
        self.finish_tutorial()
    
    def finish_tutorial(self):
        if self.dont_show_checkbox.isChecked():
            self.save_tutorial_preference()
        self.accept()
    
    def save_tutorial_preference(self):
        config_file = CONFIG_FILE
        try:
            if config_file.exists():
                with open(config_file, 'r') as f:
                    config = json.load(f)
            else:
                config = {}
            
            config['show_tutorial'] = False
            
            with open(config_file, 'w') as f:
                json.dump(config, f, indent=4)
        except:
            pass


def should_show_tutorial():
    config_file = CONFIG_FILE
    
    try:
        if config_file.exists():
            with open(config_file, 'r') as f:
                config = json.load(f)
            return config.get('show_tutorial', True)
        else:
            return True  # First launch
    except:
        return True

from PyQt6.QtCore import pyqtProperty

class ModernToggleSwitch(QWidget):
    toggled = pyqtSignal(bool)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(60, 30)
        self._checked = False
        self._state = "off"   # "off", "randomizing", "on"
        self._circle_position = 3
        self._animation = QPropertyAnimation(self, b"circle_position", self)
        self._animation.setDuration(200)
        self._animation.setEasingCurve(QEasingCurve.Type.InOutCubic)

    def set_state(self, state):
        self._state = state
        self._checked = (state == "on")
        self._circle_position = 33 if state == "on" else 3
        self.update()
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        track_rect = QRect(0, 0, 60, 30)
        if self._state == "on":
            painter.setBrush(getattr(self, "on_color", QColor("#4cc38a")))
        elif self._state == "randomizing":
            painter.setBrush(QColor("#f0a84a"))   # in progress
        else:
            painter.setBrush(getattr(self, "off_color", QColor("#2c2f38")))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(track_rect, 15, 15)
        
        painter.setBrush(QColor("#ffffff"))
        circle_rect = QRect(int(self._circle_position), 3, 24, 24)
        painter.drawEllipse(circle_rect)
        
        painter.end()
    
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.toggle()
    
    def toggle(self):
        self._checked = not self._checked
        
        if self._checked:
            self._animation.setStartValue(self._circle_position)
            self._animation.setEndValue(33)
        else:
            self._animation.setStartValue(self._circle_position)
            self._animation.setEndValue(3)
        
        self._animation.start()
        self.toggled.emit(self._checked)
    
    def setChecked(self, checked):
        self._checked = checked
        self._state = "on" if checked else "off"
        self._circle_position = 33 if checked else 3
        self.update()
    
    def isChecked(self):
        
        return self._checked
    
    # Define as Qt property - THIS IS THE FIX
    def get_circle_position(self):
        return self._circle_position
    
    def set_circle_position(self, pos):
        self._circle_position = pos
        self.update()
    
    circle_position = pyqtProperty(float, get_circle_position, set_circle_position)

class ModManagerWindow(QMainWindow):

    @property
    def script_runner(self):
        return self.__dict__.get('_script_runner_obj')

    @script_runner.setter
    def script_runner(self, value):
        old = self.__dict__.get('_script_runner_obj')
        if old is not None and old is not value:
            _retire_thread(old)
        self.__dict__['_script_runner_obj'] = value
    def __init__(self):
        super().__init__()

        icon_path = BASE_DIR / "lol.ico"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))
            
            # Force taskbar icon on Windows
            if sys.platform == 'win32':
                try:
                    import ctypes
                    myappid = 'anthropic.gamermodmanager.1.0'
                    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(myappid)
                except:
                    pass

        self.setWindowTitle("🎮 Gamer Mod Manager")
        self._fit_to_screen(1400, 800)
        self.setAcceptDrops(True)
        QApplication.instance().installEventFilter(self)
        self.is_installing = False
        self.game_dir = None
        self.script_runner = None
        self.backup_worker = None
        self.current_browse_path = None
        self.parent_browse_path = None
        self.is_in_subfolder = False
        
        self.selected_mod_path = None
        self.selected_card = None
        self.key_editor_processes = []
        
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
        # Ask the user to choose the skin mods folder on startup
        if not self.game_dir:
            QTimer.singleShot(500, self.prompt_for_mod_directory)


        
        if not PYTHON310_PATH:
            self.log_terminal("WARNING: Python 3.10+ not detected!")
            self.log_terminal("Please install Python 3.10 or higher from python.org")
            QMessageBox.warning(self, "Python 3.10+ Not Found", 
                            "Python 3.10 or higher could not be detected.\n"
                            "Please install Python 3.10+ to run scripts.\n\n"
                            "Download from: https://www.python.org/downloads/")
        
        
        self.is_installing = False
        QTimer.singleShot(4000, self._auto_update_check)
        self.gc_timer = QTimer()
        self.gc_timer.timeout.connect(self._periodic_gc)
        self.gc_timer.start(120000)
    
    def activate_window(self):
        # Show and restore if minimized
        if self.isMinimized():
            self.showNormal()
        
        # Raise and activate
        self.raise_()
        self.activateWindow()
        
        # Flash taskbar if window was hidden
        if sys.platform == 'win32':
            try:
                from PyQt6.QtWinExtras import QtWin
                QtWin.setWindowExcludedFromPeek(self.winId(), False)
            except:
                pass
        
        # Ensure it's visible and focused
        self.setWindowState((self.windowState() & ~Qt.WindowState.WindowMinimized) | Qt.WindowState.WindowActive)
        QApplication.setActiveWindow(self)

    _UPDATE_EVERY = 6 * 3600

    def _read_config(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            return config if isinstance(config, dict) else {}
        except (OSError, ValueError):
            return {}

    def _mark_update_button(self, names):
        btn = getattr(self, 'update_btn', None)
        if btn is None:
            return
        btn.setText(f"Update available ({len(names)})" if names else "Check for updates")
        btn.setToolTip(("New version out: " + ", ".join(names) + "\nClick to see what to download.") if names else
                       "Compare your loader DLL and GIMI core with the latest official releases\n"
                       "and show what to download and where to paste it.")

    def _auto_update_check(self):
        import time
        saved = self._read_config().get("update_check") or {}
        if isinstance(saved, dict) and time.time() - float(saved.get("time", 0) or 0) < self._UPDATE_EVERY:
            self._mark_update_button(list(saved.get("updates") or []))
            return
        self.check_loader_updates(quiet=True)

    def check_loader_updates(self, quiet=False):
        if getattr(self, '_update_checking', False):
            return
        self._update_checking = True
        self._update_quiet = quiet
        if not quiet and getattr(self, 'update_btn', None):
            self.update_btn.setEnabled(False)
            self.update_btn.setText("Checking\u2026")
        bridge = self._update_bridge = _UpdateBridge()
        bridge.done.connect(self._on_update_result)
        game_dir = self.game_dir

        def work():
            try:
                from scripts import loader_updates
                result = loader_updates.check(game_dir)
            except Exception as e:
                result = e
            bridge.done.emit(result)

        threading.Thread(target=work, daemon=True).start()

    def _on_update_result(self, results):
        import time
        self._update_checking = False
        quiet = getattr(self, '_update_quiet', False)
        if getattr(self, 'update_btn', None):
            self.update_btn.setEnabled(True)
        if isinstance(results, Exception):
            self._mark_update_button([])
            if not quiet:
                QMessageBox.warning(self, "Check for updates", f"The update check failed:\n{results}")
            return
        updates = [r for r in results if r["status"] in ("update", "launcher")]
        self._mark_update_button([r["name"] for r in updates])
        if not any(r["status"] == "error" for r in results):
            config = self._read_config()
            config["update_check"] = {"time": int(time.time()), "updates": [r["name"] for r in updates]}
            try:
                with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                    json.dump(config, f, indent=4)
            except OSError:
                pass
        if updates:
            self._set_status("  ·  ".join(f"{r['name']} {r['latest']} is out" for r in updates)
                             + "  ·  Scripts › Tools › Update available")
        if not quiet:
            self._show_update_dialog(results)

    def _show_update_dialog(self, results):
        from html import escape
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        t = self.theme_manager.get_theme_data(self.current_theme)
        accent, muted = t.get('accent', '#f3c35f'), t.get('muted', '#8b979f')
        dlg = QDialog(self)
        dlg.setWindowTitle("Loader & GIMI updates")
        dlg.setMinimumWidth(600)
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(22, 20, 22, 18)
        lay.setSpacing(12)
        states = {"current": ("\u2713 Up to date", "#5fd38d"), "update": ("\u25b2 Update available", accent),
                  "unknown": ("? Couldn't read the installed version", muted),
                  "launcher": ("\u25b2 New version: XXMI Launcher installs it", accent)}
        if any(r.get("launcher") for r in results):
            note = QLabel(f"<span style='color:{muted}'>This setup is run by <b>XXMI Launcher</b>, "
                          f"which keeps the loader and GIMI up to date on its own.</span>")
            note.setTextFormat(Qt.TextFormat.RichText)
            note.setWordWrap(True)
            lay.addWidget(note)

        def opener(url):
            return lambda: QDesktopServices.openUrl(QUrl(url))

        for i, r in enumerate(results):
            if i:
                line = QFrame()
                line.setFrameShape(QFrame.Shape.HLine)
                line.setStyleSheet(f"color: {muted};")
                lay.addWidget(line)
            label, col = states.get(r["status"], (f"\u2715 {r['error']}", "#e06c6c"))
            date = f" (released {r['published']})" if r.get("published") else ""
            head = QLabel(f"<span style='font-size:12pt; font-weight:600'>{escape(r['name'])}</span>"
                          f"&nbsp;&nbsp;<span style='color:{col}; font-weight:600'>{escape(label)}</span><br>"
                          f"<span style='color:{muted}'>Installed {escape(r['installed'])}  \u00b7  "
                          f"Latest {escape(r['latest'] or '?')}{escape(date)}  \u00b7  </span>"
                          f"<a href='{escape(r['page'])}' style='color:{accent}'>Release page</a>")
            head.setTextFormat(Qt.TextFormat.RichText)
            head.setOpenExternalLinks(True)
            head.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            lay.addWidget(head)
            if r["status"] == "current" and r.get("download"):
                where = escape(r["root"]) if r.get("root") else "your 3DMigoto folder"
                what = ("<span style='color:{m}'>XXMI Launcher installs this for you. File it uses: </span>"
                        "<a href='{d}' style='color:{a}'>{n}</a>" if r.get("launcher") else
                        "<span style='color:{m}'>To reinstall, download </span><a href='{d}' style='color:{a}'>{n}</a>"
                        "<span style='color:{m}'>, copy {c} out of it and paste into {w}. Don't copy {s}.</span>")
                tip = QLabel(what.format(m=muted, a=accent, d=escape(r["download"]), n=escape(r["asset"]),
                                         c=escape(r["copy"]), w=where, s=escape(r["skip"])))
                tip.setTextFormat(Qt.TextFormat.RichText)
                tip.setWordWrap(True)
                tip.setOpenExternalLinks(True)
                tip.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
                lay.addWidget(tip)
            if r["status"] in ("update", "unknown", "launcher") and r.get("latest"):
                lead = ("" if r.get("launcher") or r["status"] != "update" else
                        f"<span style='color:{muted}'>Click <b>Update now</b> and the manager does all of this for you, "
                        f"or do it by hand:</span>")
                steps = QLabel(lead + "<ol style='margin:0'>" + "".join(f"<li>{escape(s)}</li>" for s in r["steps"]) + "</ol>")
                steps.setTextFormat(Qt.TextFormat.RichText)
                steps.setWordWrap(True)
                steps.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
                lay.addWidget(steps)
                row = QHBoxLayout()
                if not r.get("launcher"):
                    if r["status"] == "update" and r.get("download") and r.get("root"):
                        go = QPushButton("Update now")
                        go.setDefault(True)
                        go.setStyleSheet(f"QPushButton {{ background: {accent}; color: {t.get('bg', '#060a14')}; "
                                         f"border: 1px solid {accent}; padding: 6px 16px; font-weight: 600; }}")
                        go.clicked.connect(lambda _=False, res=r: (dlg.accept(), self._run_loader_update(res)))
                        row.addWidget(go)
                    dl = QPushButton("Download manually" if r.get("asset") else "Open release page")
                    dl.setToolTip(r.get("asset") or "")
                    dl.clicked.connect(opener(r.get("download") or r["page"]))
                    row.addWidget(dl)
                notes = QPushButton("What's new")
                notes.clicked.connect(opener(r["page"]))
                row.addWidget(notes)
                row.addStretch(1)
                lay.addLayout(row)

        links = ", ".join(f"<a href='https://github.com/{escape(r['repo'])}/releases' style='color:{accent}'>"
                          f"{escape(r['repo'])}</a>" for r in results)
        root_dir = next((r["root"] for r in results if r.get("root")), None)
        from scripts import loader_updates
        kept = loader_updates.list_backups(root_dir)
        if kept:
            lay.addSpacing(4)
            bhead = QLabel(f"<span style='color:{muted}'>Backups from earlier updates</span>")
            bhead.setTextFormat(Qt.TextFormat.RichText)
            lay.addWidget(bhead)
            for name, size in kept:
                brow = QHBoxLayout()
                blabel = QLabel(f"{escape(loader_updates.backup_label(name))}"
                                f"<span style='color:{muted}'>  \u00b7  {size / 1e6:.1f} MB</span>")
                blabel.setTextFormat(Qt.TextFormat.RichText)
                brow.addWidget(blabel, 1)
                rb = QPushButton("Roll back")
                rb.setToolTip(f"Put {loader_updates.backup_label(name)} back in place")
                bd = QPushButton("Delete")
                bd.setObjectName("danger")
                bd.setToolTip("Delete this backup")

                def do_rollback(_=False, n=name, widgets=(blabel, rb, bd)):
                    if self._rollback_update(root_dir, n, dlg):
                        widgets[0].setText(f"<span style='color:{muted}'>Rolled back to "
                                           f"{escape(loader_updates.backup_label(n))}</span>")
                        widgets[1].hide()
                        widgets[2].hide()

                def do_delete(_=False, n=name, widgets=(blabel, rb, bd)):
                    if QMessageBox.question(dlg, "Delete backup",
                                            f"Delete the {loader_updates.backup_label(n)} backup?\n"
                                            f"You won't be able to roll back to it.") != QMessageBox.StandardButton.Yes:
                        return
                    try:
                        loader_updates.delete_backups(root_dir, n)
                    except (OSError, loader_updates.UpdateError) as e:
                        QMessageBox.warning(dlg, "Delete backup", f"Couldn't delete the backup:\n{e}")
                        return
                    widgets[0].setText(f"<span style='color:{muted}'>{escape(loader_updates.backup_label(n))} "
                                       f"backup deleted</span>")
                    widgets[1].hide()
                    widgets[2].hide()
                    self._set_status("Update backup deleted")

                rb.clicked.connect(do_rollback)
                bd.clicked.connect(do_delete)
                brow.addWidget(rb)
                brow.addWidget(bd)
                lay.addLayout(brow)

        foot = QLabel(f"<span style='color:{muted}'>Versions are read from the official GitHub releases: </span>"
                      f"{links}<span style='color:{muted}'>. Mods and your settings are not touched.</span>")
        foot.setWordWrap(True)
        foot.setTextFormat(Qt.TextFormat.RichText)
        foot.setOpenExternalLinks(True)
        foot.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        lay.addSpacing(4)
        lay.addWidget(foot)
        row = QHBoxLayout()
        root = next((r["root"] for r in results if r.get("root")), None)
        if root:
            open_btn = QPushButton("Open 3DMigoto folder")
            open_btn.clicked.connect(lambda: os.startfile(root))
            row.addWidget(open_btn)
        row.addStretch(1)
        close = QPushButton("Close")
        close.clicked.connect(dlg.accept)
        row.addWidget(close)
        lay.addLayout(row)
        dlg.exec()

    def _run_loader_update(self, r):
        from scripts import loader_updates
        if getattr(self, '_update_installing', False):
            return
        running = loader_updates.game_running()
        if running:
            QMessageBox.warning(self, "Update", f"Close the game first ({', '.join(running)} is running), then click Update again.")
            return
        msg = (f"Update {r['name']} {r['installed']} \u2192 {r['latest']}?\n\n"
               f"The manager will:\n"
               f"\u2022 download {r['asset']} from the official GitHub release\n"
               f"\u2022 check it against GitHub's checksum\n"
               f"\u2022 back up the files it replaces (into _update_backups)\n"
               f"\u2022 put the new {r['copy']} into\n   {r['root']}\n\n"
               f"Your mods, d3dx.ini and saved skin choices are not touched.\n"
               f"If anything fails, your old files are put back.")
        if QMessageBox.question(self, "Update", msg) != QMessageBox.StandardButton.Yes:
            return
        self._update_installing = True
        if getattr(self, 'update_btn', None):
            self.update_btn.setEnabled(False)
            self.update_btn.setText("Updating\u2026")
        bridge = self._install_bridge = _UpdateBridge()
        bridge.progress.connect(self._on_install_progress)
        bridge.done.connect(self._on_install_done)
        self._install_asset = r["asset"]
        last = {"pct": -1}

        def progress(done, total):
            pct = int(done * 100 / total) if total else -1
            if pct != last["pct"]:
                last["pct"] = pct
                bridge.progress.emit(pct)

        def work():
            try:
                result = loader_updates.install(r, progress)
            except Exception as e:
                result = e
            bridge.done.emit(result)

        self._set_status(f"Downloading {r['asset']}\u2026")
        threading.Thread(target=work, daemon=True).start()

    def _rollback_update(self, root, name, parent=None):
        from scripts import loader_updates
        parent = parent or self
        label = loader_updates.backup_label(name)
        if QMessageBox.question(parent, "Roll back",
                                f"Go back to {label}?\n\nThe files from that backup are put back and files the "
                                f"update added are removed. Your mods and d3dx.ini are not touched.") \
                != QMessageBox.StandardButton.Yes:
            return False
        try:
            res = loader_updates.rollback(root, name)
        except (OSError, loader_updates.UpdateError) as e:
            QMessageBox.warning(parent, "Roll back", str(e))
            return False
        self._set_status(f"Rolled back to {res['label']}")
        QMessageBox.information(parent, "Roll back",
                                f"Back on {res['label']} ({res['files']} files restored"
                                + (f", {res['removed']} new files removed" if res['removed'] else "") + ").\n\n"
                                f"Start the game to use it.")
        self.check_loader_updates(quiet=True)
        return True

    def _on_install_progress(self, pct):
        name = getattr(self, '_install_asset', 'update')
        self._set_status(f"Downloading {name}  {pct}%" if pct >= 0 else f"Downloading {name}\u2026")

    def _on_install_done(self, result):
        self._update_installing = False
        if getattr(self, 'update_btn', None):
            self.update_btn.setEnabled(True)
        if isinstance(result, Exception):
            self._set_status("Update failed")
            self._mark_update_button([])
            QMessageBox.warning(self, "Update failed", str(result))
            self.check_loader_updates(quiet=True)
            return
        self._set_status(f"{result['name']} updated to {result['version']}")
        box = QMessageBox(self)
        box.setWindowTitle("Update done")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"{result['name']} is now {result['version']} ({result['files']} files replaced).\n\n"
                    f"Your old files are backed up in:\n{result['backup']}\n\n"
                    f"Start the game to use it. If everything works, you can delete the backup.")
        keep = box.addButton("Keep backup", QMessageBox.ButtonRole.AcceptRole)
        undo = box.addButton("Undo update", QMessageBox.ButtonRole.ResetRole)
        drop = box.addButton("Delete backup", QMessageBox.ButtonRole.DestructiveRole)
        box.setDefaultButton(keep)
        box.exec()
        if box.clickedButton() is undo:
            self._rollback_update(result["root"], Path(result["backup"]).name)
        elif box.clickedButton() is drop:
            from scripts import loader_updates
            try:
                loader_updates.delete_backups(result["root"], Path(result["backup"]).name)
                self._set_status("Update backup deleted")
            except (OSError, loader_updates.UpdateError) as e:
                QMessageBox.warning(self, "Delete backup", f"Couldn't delete the backup:\n{e}")
        self.check_loader_updates(quiet=True)

    def show_script_guide(self):
        dialog = QDialog(self)
        dialog.setWindowTitle("Script Guide")
        dialog.resize(720, 600)

        layout = QVBoxLayout(dialog)
        layout.setSpacing(12)
        layout.setContentsMargins(20, 20, 20, 20)

        title = QLabel("What do you want to do?")
        title.setStyleSheet("font-size: 16pt; font-weight: bold;")
        layout.addWidget(title)

        # (tab name, [(icon, action, what happens, warning)], tip)
        pages = [
            ("🎲 Mix it up", [
                ("🎰", "Randomizer on", "Enables every character and picks one random mod for each. Run it again to reshuffle.",
                 "Let it finish. Don't force-close it."),
                ("⏪", "Randomizer off", "Restores your original INI files and turns all mods back on.", ""),
                ("✅", "Enable Specific Mods", "Keeps only the characters you type, like <b>mavuika, hu tao</b>.",
                 "Typing <b>All</b> disables everything."),
                ("⛔", "Disable Specific Mods", "Turns off only the characters you type. Everything else stays as it is.", ""),
                ("🔓", "Enable All", "Turns every disabled mod back on.", ""),
            ], "Separate names with spaces or commas. Use commas if a name has two words."),
            ("🔧 Tune a mod", [
                ("🔑", "Key Editor", "Change a mod's keybinds visually.", ""),
                ("🔄", "Change Priority", "Move a mod to a different number.", ""),
                ("🔍", "Find Priority", "Look up a number, or enter <b>0</b> to list all.", ""),
                ("📝", "Open INI", "Edit the master INI in your text editor.", ""),
                ("🗑️", "Delete Mod", "Removes a mod. Enter <b>1,5,9</b> to remove several.",
                 "Can't be undone. Back up first."),
            ], "Select a mod first, then pick an action."),
            ("🩹 Fix problems", [
                ("🔬", "Leak Check", "Scans INI files for memory leaks and syntax errors.", ""),
                ("🎯", "Texture Fixer", "Repairs face and reflection textures, for one mod or all of a character's.", ""),
                ("🔧", "ORFIX / NNFIX", "Applies the fix to the selected mod.", ""),
            ], "Not sure what's wrong? Start with Leak Check. Both fixers back up automatically."),
            ("💾 Manage", [
                ("📁", "Set up folders", "Choose your skin mods folder and create the character folders.", ""),
                ("⬆️", "Check for updates", "Compares your loader DLL and GIMI core with the latest official releases.", ""),
                ("➕", "Add Character", "Sets up a new character.", ""),
                ("➖", "Remove Character", "Removes a character from the mod system.",
                 "Deletes all their mods. Can't be undone."),
                ("📦", "Create Backup", "Saves a mod or character folder to <b>/backups</b>.", ""),
                ("♻️", "Restore Backup", "Brings back an earlier copy.", "Overwrites current files."),
                ("🖼️", "Card image", "Right-click any character or mod card and choose <b>Change card image</b>, "
                 "or put a picture named <b>preview.png</b> (or .jpg) in that folder yourself.", ""),
            ], "Drag a ZIP file onto the window to install it."),
        ]

        tabs = QTabWidget()
        for name, actions, tip in pages:
            rows = ""
            for icon, action, text, warning in actions:
                if warning:
                    text += f"<br><span style='color:#e0903a;'>⚠️ {warning}</span>"
                rows += (f"<tr><td width='40' style='font-size:18pt;'>{icon}</td>"
                         f"<td><b>{action}</b><br>{text}</td></tr>")
            page = QTextBrowser()
            page.setHtml(f"<table width='100%' cellpadding='8'>{rows}</table>"
                         f"<p>💡 <i>{tip}</i></p>")
            tabs.addTab(page, name)
        layout.addWidget(tabs)

        close = QPushButton("Got it")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)

        dialog.exec()

    def run_setup_script(self):
        """Launch the folder setup script"""
        setup_script = BASE_DIR / "setup_mod_folders.py"
        
        if not setup_script.exists():
            QMessageBox.warning(self, "Script Not Found", 
                            f"Setup script not found at:\n{setup_script}")
            return
        
        if getattr(self, '_setup_proc', None) and self._setup_proc.poll() is None:
            return
        try:
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
            self._setup_proc = subprocess.Popen([sys.executable, str(setup_script)], creationflags=flags)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to launch setup:\n{e}")
            return
        self._set_status("Set up folders is open")
        self._setup_before = self._config_stamp()
        timer = self._setup_timer = QTimer(self)
        timer.setInterval(500)
        timer.timeout.connect(self._check_setup_done)
        timer.start()

    @staticmethod
    def _config_stamp():
        try:
            return CONFIG_FILE.stat().st_mtime_ns
        except OSError:
            return None

    def _check_setup_done(self):
        proc = getattr(self, '_setup_proc', None)
        if proc is None or proc.poll() is not None:
            self._setup_timer.stop()
            self._setup_proc = None
            if self._config_stamp() == getattr(self, '_setup_before', None):
                self._set_status("Set up folders closed, nothing changed")
                return
            self.load_config()
            if self.game_dir:
                self._set_status(f"Skin mods folder: {self.game_dir}")
                self.parent_browse_path = None
                self.is_in_subfolder = False
                self.update_script_visibility()
                self.load_folder(self.game_dir, is_parent=True)

    def _patch_master_ini_after_mod_restore(self, mod_path, task_id=None):
        """After restoring a mod-level backup, make sure the master lists the mod's path and its slots."""
        from scripts import master_ini as mi

        def log(msg):
            if task_id:
                self.update_task_card(task_id, log_message=msg)

        mod_path = Path(mod_path)
        character_folder = mod_path.parent
        master = mi.find_master(character_folder)
        if not master:
            log("⚠️ No master INI found in character folder — skipping INI patch")
            return
        try:
            text = mi.read_text(master)
        except OSError as e:
            log(f"⚠️ Could not read {master.name}: {e}")
            return
        ns = mi.namespace(text)
        slots = mi.mod_slots(mod_path, ns) if ns else set()
        if not slots:
            log("⚠️ Could not find the mod's slot — skipping INI patch")
            return
        log(f"📝 {mod_path.name}: slot {', '.join(map(str, sorted(slots)))}")

        new_text = text if mi.is_off(mod_path.name) else mi.add_slots(text, slots)
        if f".\\{mod_path.name}\\".lower() not in new_text.lower():
            rx = mi.slot_re(ns)
            ini = next((f for f in sorted(mod_path.rglob("*.ini"))
                        if not mi.is_off(f.name) and rx.search(mi.read_text(f))), None)
            if ini:
                rel = ".\\" + os.path.relpath(str(ini), str(character_folder)).replace(os.sep, "\\")
                lines = new_text.splitlines(keepends=True)
                for i, line in enumerate(lines):
                    if mi.MERGED_RE.match(line):
                        body = line.rstrip("\r\n")
                        lines[i] = body + f", {rel}" + line[len(body):]
                        break
                new_text = "".join(lines)
        if new_text == text:
            log("✅ Master INI already has the mod — no patch needed")
            return
        try:
            mi.write_text(master, new_text)
            log("✅ Master INI patched")
        except OSError as e:
            log(f"❌ Failed to patch master INI: {e}")

    def _set_scripts_enabled(self, enabled):
        """Enable or disable all script buttons"""
        if hasattr(self, 'parent_scripts_group'):
            for child in self.parent_scripts_group.findChildren(QPushButton):
                child.setEnabled(enabled)

        if hasattr(self, 'subfolder_scripts_group'):
            for child in self.subfolder_scripts_group.findChildren(QPushButton):
                child.setEnabled(enabled)

        if hasattr(self, 'back_btn'):
            self.back_btn.setEnabled(enabled)
        if hasattr(self, 'refresh_btn'):
            self.refresh_btn.setEnabled(enabled)
        if hasattr(self, 'setup_btn'):
            self.setup_btn.setEnabled(enabled)


    def _periodic_gc(self):
        """Lazy cleanup - only when needed"""
        if not hasattr(self, 'log_counter'):
            self.log_counter = 0
        
        self.log_counter += 1
        
        # FAST: Quick gen-0 GC every cycle (~1-2ms)
        if self.log_counter % 1 == 0:
            gc.collect(0)  # Only generation 0 - very fast
        
        # SLOW: Full GC only every 10 minutes
        if self.log_counter % 20 == 0:
            gc.collect()  # Full collection - slower but rare
        
        # LAZY: Only cleanup if > 8 completed tasks
        completed_count = sum(1 for card in self.task_cards.values() 
                            if card.status in ["success", "failed", "warning"])
        
        if completed_count > 8:  # Only when threshold exceeded
            completed = [tid for tid, card in list(self.task_cards.items()) 
                        if card.status in ["success", "failed", "warning"]]
            
            # Keep last 3
            for tid in completed[:-3]:
                self.task_cards[tid].deleteLater()
                del self.task_cards[tid]
    
    def _check_memory(self):
        """Monitor and report memory usage"""
        try:
            import psutil
            import gc
            
            process = psutil.Process()
            memory_mb = process.memory_info().rss / 1024 / 1024
            
            if memory_mb > 500:
                print(f"⚠️ High memory usage: {memory_mb:.1f} MB")
                
                completed = [tid for tid, card in list(self.task_cards.items()) 
                            if card.status in ["success", "failed", "warning"]]
                
                for tid in completed[:-3]:
                    if tid in self.task_cards:
                        card = self.task_cards[tid]
                        card.cleanup()
                        card.setParent(None)
                        card.deleteLater()
                        del self.task_cards[tid]
                
                gc.collect()
                
                new_memory_mb = process.memory_info().rss / 1024 / 1024
                print(f"✓ After cleanup: {new_memory_mb:.1f} MB (freed {memory_mb - new_memory_mb:.1f} MB)")
        except ImportError:
            print("⚠️ psutil not installed - disabling memory monitoring")
            self.memory_monitor_timer.stop()
        except Exception as e:
            print(f"Memory monitoring error: {e}")

    def setup_directories(self):
        for directory in [BASE_DIR, MODS_DIR, BACKUPS_DIR, SCRIPTS_DIR]:
            directory.mkdir(parents=True, exist_ok=True)
    
    
    def load_config(self):
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                if not isinstance(config, dict): config = {}
            except (OSError, ValueError):
                config = {}                      # unreadable config: start clean instead of crashing

            game_dir = str(config.get("game_dir", "")).strip()

            if game_dir and Path(game_dir).is_dir():
                self.game_dir = Path(game_dir)
            else:
                self.game_dir = None
        else:
            self.game_dir = None
            self.save_config()

    
    def save_config(self):
        config = {}
        try:                                     # keep other keys (e.g. show_tutorial) instead of wiping them
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            if not isinstance(config, dict): config = {}
        except (OSError, ValueError):
            pass
        config["game_dir"] = str(self.game_dir) if self.game_dir else ""
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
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

        def t(key, default="#000000"):
            return theme.get(key, default)

        _DISPLAY_STYLE["style"] = theme.get('style', 'select')
        self.setStyleSheet(build_stylesheet(theme))
        _refresh_glyphs(self)
        for w in (getattr(self, 'backdrop', None), getattr(self, 'logo_mark', None),
                  getattr(self, 'browser_panel', None), getattr(self, 'right_panel_holder', None)):
            if w is not None:
                w.set_theme(theme)
        if hasattr(self, 'randomizer_toggle'):
            self.randomizer_toggle.on_color = QColor(t('accent'))
            self.randomizer_toggle.off_color = QColor(t('button_hover'))
            self.randomizer_toggle.update()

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
        """Animated accents were retired with the redesign (they restyled cards many times a second)."""
        return

    def init_ui(self):
        central_widget = GameBackdrop()
        self.backdrop = central_widget
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setSpacing(0)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        header = self.create_header()
        main_layout.addWidget(header)
        
        from PyQt6.QtWidgets import QSizePolicy
        
        # Browser on the left (full height) | tabs on the right (Scripts, Tasks, Backup, Installs).
        # The Task Monitor used to sit under the browser; on a 1280x800 screen that left room for barely
        # one task card and under two rows of characters.
        left_panel = self.create_browser_panel()
        self.terminal_panel = self.create_terminal_panel()
        right_panel = self.create_right_panel()

        inner_splitter = QSplitter(Qt.Orientation.Horizontal)
        inner_splitter.setChildrenCollapsible(False)
        inner_splitter.setHandleWidth(10)
        inner_splitter.addWidget(left_panel)
        inner_splitter.addWidget(right_panel)
        left_panel.setMinimumWidth(220)
        right_panel.setMinimumWidth(300)
        inner_splitter.setStretchFactor(0, 3)          # extra width goes to the browser
        inner_splitter.setStretchFactor(1, 1)
        w = max(self.width(), 800)
        inner_splitter.setSizes([int(w * 0.64), int(w * 0.36)])
        self.inner_splitter = inner_splitter
        body = QWidget()
        body_layout = QVBoxLayout(body)
        body_layout.setContentsMargins(12, 12, 12, 8)
        body_layout.addWidget(inner_splitter)
        main_layout.addWidget(body, 1)

        self._create_status_bar()
        self._restore_layout()

        
        self.log_terminal("Gamer Mod Manager initialized")
        self.log_terminal(f"Base Directory: {BASE_DIR}")
        if self.game_dir:
            self.log_terminal(f"Skin mods folder: {self.game_dir}")
            self.load_folder(self.game_dir, is_parent=True)
        else:
            self.log_terminal("No skin mods folder set - open Scripts › Tools › Set up folders")
        self.log_terminal("TIP: Drag & drop ZIP files or folders to auto-install mods")
        if _is_admin():
            self.log_terminal("WARNING: running as Administrator - Windows blocks drag & drop from a normal "
                              "Explorer window into an elevated app. Start the manager without 'Run as administrator'.")

    
    def create_header(self):
        header = QWidget()
        header.setObjectName("header")
        header.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 8, 12, 8)
        layout.setSpacing(10)

        self.logo_mark = LogoMark("GM")
        layout.addWidget(self.logo_mark)

        title = QLabel("GAMER MOD MANAGER")
        title.setObjectName("appTitle")
        layout.addWidget(title)
        version = QLabel("v3.0")
        version.setObjectName("version")
        layout.addWidget(version, 0, Qt.AlignmentFlag.AlignBottom)
        layout.addSpacing(6)

        self.game_dir_label = QLabel((self.game_dir.name if self.game_dir else "No skin mods folder yet").upper())
        self.game_dir_label.setObjectName("muted")
        self.game_dir_label.setToolTip(str(self.game_dir) if self.game_dir else "Open Scripts › Tools › Set up folders to choose it")
        layout.addWidget(self.game_dir_label)

        layout.addStretch()

        self.theme_combo = QComboBox()
        self.theme_combo.setMinimumWidth(140)
        self.theme_combo.setToolTip("Theme")
        self.populate_theme_combo()
        self.theme_combo.currentTextChanged.connect(self.on_theme_combo_changed)
        layout.addWidget(self.theme_combo)

        return header

    def _update_folder_button(self):
        btn = getattr(self, 'settings_btn', None)
        if btn is None:
            return
        btn.setObjectName("" if self.game_dir else "primary")      # stands out until a folder is chosen
        btn.setText("SKIN MODS FOLDER" if self.game_dir else "CHOOSE SKIN MODS FOLDER")
        btn.setToolTip("Choose the folder that holds your character folders\n"
                       "(3DMigoto \\ Mods \\ skin mods; picking the 3DMigoto or Mods folder also works).\n\n"
                       + (f"Current: {self.game_dir}" if self.game_dir else "Not chosen yet."))
        set_glyph(btn, 0xE838, "fg" if self.game_dir else "accent_fg")
        _repolish(btn)

    def clear_all_locks(self):
        from shared_theme_manager import remove_lock
        if remove_lock():
            self.log_terminal("All lock files cleared")
            QMessageBox.information(self, "Success", "Lock files cleared successfully")
        else:
            self.log_terminal("No lock files found or failed to clear")
            QMessageBox.information(self, "Info", "No lock files to clear")
    
    def create_browser_panel(self):
        panel = HudPanel()
        self.browser_panel = panel
        from PyQt6.QtWidgets import QSizePolicy
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(16, 12, 8, 10)
        layout.setSpacing(10)

        nav_layout = QHBoxLayout()
        nav_layout.setSpacing(6)

        self.back_btn = QPushButton("BACK")
        set_glyph(self.back_btn, 0xE72B)
        self.back_btn.setToolTip("Back to the character list (Backspace)")
        self.back_btn.clicked.connect(self.browser_back)
        self.back_btn.setVisible(False)
        nav_layout.addWidget(self.back_btn)

        self.browser_path_label = QLabel("Loading...")
        self.browser_path_label.setObjectName("h1")
        self.browser_path_label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.browser_path_label.setMinimumWidth(60)
        nav_layout.addWidget(self.browser_path_label, 1)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Search…   Ctrl+F")
        self.search_input.setClearButtonEnabled(True)
        self.search_input.addAction(_glyph_icon(0xE721, _ICON_COLORS["muted"]), QLineEdit.ActionPosition.LeadingPosition)
        self.search_input.textChanged.connect(self.filter_folders)
        self.search_input.setMinimumWidth(120)
        self.search_input.setMaximumWidth(240)
        nav_layout.addWidget(self.search_input, 1)

        # kept for older code paths; the search box is always visible now
        self.search_toggle_btn = QPushButton()
        self.search_toggle_btn.setCheckable(True)
        self.search_toggle_btn.setVisible(False)

        self.open_folder_btn = QPushButton()
        self.open_folder_btn.setObjectName("ghost")
        set_glyph(self.open_folder_btn, 0xE838)
        self.open_folder_btn.clicked.connect(self.open_current_folder_location)
        self.open_folder_btn.setToolTip("Open this folder in Explorer")
        nav_layout.addWidget(self.open_folder_btn)

        self.refresh_btn = QPushButton()
        self.refresh_btn.setObjectName("ghost")
        set_glyph(self.refresh_btn, 0xE72C)
        self.refresh_btn.clicked.connect(self.refresh_current_folder)
        self.refresh_btn.setToolTip("Refresh (F5)")
        nav_layout.addWidget(self.refresh_btn)

        layout.addLayout(nav_layout)
        layout.addWidget(self._create_filter_bar())

        self.char_hash_bar = QLabel("")
        self.char_hash_bar.setObjectName("muted")
        self.char_hash_bar.setWordWrap(True)
        self.char_hash_bar.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse |
                                                   Qt.TextInteractionFlag.TextSelectableByMouse)
        self.char_hash_bar.setStyleSheet("font-size: 9pt;")
        self.char_hash_bar.linkActivated.connect(self._copy_hash)
        self.char_hash_bar.setVisible(False)
        layout.addWidget(self.char_hash_bar)

        from PyQt6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.search_input.setFocus(), self.search_input.selectAll()))
        QShortcut(QKeySequence("F5"), self, activated=self.refresh_current_folder)
        for keys in ("Backspace", "Alt+Left"):
            QShortcut(QKeySequence(keys), self,
                      activated=lambda: self.back_btn.isVisible() and self.back_btn.isEnabled() and self.browser_back())
        QShortcut(QKeySequence("Escape"), self.search_input, activated=self.search_input.clear)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.browser_scroll_area = scroll

        self.cards_container = QWidget()
        self.cards_layout = QGridLayout(self.cards_container)
        self.cards_layout.setSpacing(12)
        self.cards_layout.setContentsMargins(0, 2, 8, 8)
        self.cards_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        scroll.setWidget(self.cards_container)
        layout.addWidget(scroll)

        return panel

    # ── character categories (element / rarity) ─────────────────────────
    def _create_filter_bar(self):
        """Chips under the toolbar: All | elements | 5★ 4★ | Unsorted. Element and rarity combine."""
        from PyQt6.QtWidgets import QButtonGroup
        from PyQt6.QtGui import QPixmap, QIcon
        self._cat_element = None
        self._cat_rarity = None
        self._chips = {}

        bar = QWidget()
        bar.setObjectName("chipBar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(4)

        def dot_icon(color):
            pm = QPixmap(24, 24)
            pm.fill(Qt.GlobalColor.transparent)
            pp = QPainter(pm)
            pp.setRenderHint(QPainter.RenderHint.Antialiasing)
            pp.setPen(Qt.PenStyle.NoPen)
            pp.setBrush(QColor(color))
            pp.drawEllipse(5, 5, 14, 14)
            pp.end()
            pm.setDevicePixelRatio(2)
            return QIcon(pm)

        def chip(key, text, tip, icon=None):
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            if icon is not None:
                b.setIcon(icon)
            b.clicked.connect(lambda checked, k=key: self._on_chip(k, checked))
            self._chips[key] = b
            row.addWidget(b)
            return b

        chip(("all", None), "All", "Show every character").setChecked(True)
        for el in character_info.ELEMENTS:
            chip(("element", el), el, f"Only {el} characters", dot_icon(character_info.ELEMENT_COLORS[el]))
        sep = QFrame()
        sep.setFixedSize(1, 18)
        sep.setStyleSheet("background: rgba(128,128,128,0.35);")
        row.addWidget(sep)
        chip(("rarity", 5), "5\u2605", "Only 5-star characters")
        chip(("rarity", 4), "4\u2605", "Only 4-star characters")
        chip(("element", "?"), "Unsorted",
             "Characters whose element or rarity isn't known.\nRight-click a character card to set them.")
        self._char_sep = sep
        sep2 = QFrame()
        sep2.setFixedSize(1, 18)
        sep2.setStyleSheet("background: rgba(128,128,128,0.35);")
        row.addWidget(sep2)
        self._off_sep = sep2
        chip(("offchars", None), "Mods off", "Only characters with mods you switched off")
        self._mod_filter = "all"
        self._mod_chips = {}
        for key, text, tip in (("all", "All", "Every mod"), ("on", "On", "Only mods that are on"),
                               ("off", "Off", "Only mods you switched off")):
            b = QPushButton(text)
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(tip)
            b.clicked.connect(lambda checked, k=key: self._set_mod_filter(k))
            self._mod_chips[key] = b
            row.addWidget(b)
        self._off_chars = False
        row.addStretch(1)

        area = QScrollArea()
        area.setWidget(bar)
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        area.setFixedHeight(bar.sizeHint().height() + 10)
        area.setStyleSheet("QScrollArea { background: transparent; }")
        self.filter_bar = area
        return area

    def _set_mod_filter(self, key):
        self._mod_filter = key
        for k, b in self._mod_chips.items():
            b.setChecked(k == key)
        self._apply_filters()

    def _update_mod_chip_counts(self):
        cards = self.all_folder_cards
        on = sum(1 for c in cards if not c.disabled_mod)
        off = sum(1 for c in cards if c.disabled_mod and not c.is_backup)
        for k, label, n in (("all", "All", len(cards)), ("on", "On", on), ("off", "Off", off)):
            self._mod_chips[k].setText(f"{label} {n}")
        show = off > 0 or self._mod_filter != "all"
        for b in self._mod_chips.values():
            b.setVisible(show)
        self._mod_chips["off"].setVisible(off > 0 or self._mod_filter == "off")
        self.filter_bar.setVisible(show)
        for k, b in self._mod_chips.items():
            b.setChecked(k == self._mod_filter)

    def _mark_slots(self):
        from scripts import master_ini as mi
        master = mi.find_master(self.current_browse_path) if self.current_browse_path else None
        ns = mi.namespace(mi.read_text(master)) if master else None
        if not ns:
            return
        worn = _equipped_slots(self.game_dir).get(f"$\\{ns}\\swapvar".lower())
        for card in self.all_folder_cards:
            s = mi.mod_slots(card.folder_path, ns)
            card.set_slots(s, worn is not None and worn in s)
        worn_cards = [c for c in self.all_folder_cards if c.equipped]
        if worn_cards:
            self.all_folder_cards[:] = worn_cards + [c for c in self.all_folder_cards if not c.equipped]
            cols = max(1, getattr(self, '_grid_cols', 1))
            for card in self.all_folder_cards:
                self.cards_layout.removeWidget(card)
            for i, card in enumerate(self.all_folder_cards):
                self.cards_layout.addWidget(card, i // cols, i % cols)

    def _show_selected(self):
        lbl = getattr(self, '_selected_label', None)
        if lbl is None:
            return
        path = self.selected_mod_path
        name = _off_name(path.name) if path else "none"
        if len(name) > 30:
            name = name[:29] + "\u2026"
        lbl.setText(f"SELECTED MOD  ·  {name.upper()}")
        lbl.setToolTip(str(path) if path else "Click a mod card to select it")

    def _set_chip_mode(self, is_parent):
        for (kind, value), b in self._chips.items():
            b.setVisible(is_parent)
        self._char_sep.setVisible(is_parent)
        if not is_parent:
            self._off_sep.setVisible(False)
        for b in self._mod_chips.values():
            b.setVisible(not is_parent)

    def _on_chip(self, key, checked):
        kind, value = key
        if kind == "offchars":
            self._off_chars = checked
            self._sync_chips()
            self._apply_filters()
            return
        if kind == "all":
            self._cat_element = self._cat_rarity = None
            self._off_chars = False
        elif kind == "element":
            self._cat_element = value if checked else None
        else:
            self._cat_rarity = value if checked else None
        self._sync_chips()
        self._apply_filters()

    def _sync_chips(self):
        for (kind, value), b in self._chips.items():
            if kind == "offchars":
                b.setChecked(self._off_chars)
            elif kind == "all":
                b.setChecked(self._cat_element is None and self._cat_rarity is None and not self._off_chars)
            elif kind == "element":
                b.setChecked(self._cat_element == value)
            else:
                b.setChecked(self._cat_rarity == value)

    def _character_overrides(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f).get("character_info", {})
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, AttributeError):
            return {}

    def _save_character_override(self, name, element=..., rarity=..., clear=False):
        config = {}
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            if not isinstance(config, dict):
                config = {}
        except (OSError, ValueError):
            pass
        info = config.get("character_info")
        if not isinstance(info, dict):
            info = {}
        if clear:
            info.pop(name, None)
        else:
            own = dict(info.get(name) or {})
            if element is not ...:
                own["element"] = element
            if rarity is not ...:
                own["rarity"] = rarity
            info[name] = own
        config["character_info"] = info
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4)

    def _save_new_character_category(self, name, element, rarity):
        """Called by the Add Character dialog. None = not set (falls back to the built-in table / Unsorted)."""
        self._save_character_override(name, element=element, rarity=rarity)

    def _categorize_cards(self):
        overrides = self._character_overrides()
        for card in self.all_folder_cards:
            card.set_category(*character_info.lookup(card.folder_name, overrides))
        self._update_chip_counts()

    def _update_chip_counts(self):
        cards = self.all_folder_cards
        for (kind, value), b in self._chips.items():
            if kind == "offchars":
                n = sum(1 for c in cards if c.off_count)
                b.setText(f"Mods off {n}")
                b.setVisible(n > 0 or self._off_chars)
                self._off_sep.setVisible(n > 0 or self._off_chars)
            elif kind == "all":
                n = len(cards)
                b.setText(f"All {n}")
            elif kind == "element" and value == "?":
                n = sum(1 for c in cards if c.element is None or c.rarity is None)
                b.setText(f"Unsorted {n}")
                b.setVisible(n > 0 or self._cat_element == "?")
            elif kind == "element":
                n = sum(1 for c in cards if c.element == value)
                b.setText(f"{value} {n}")
            else:
                n = sum(1 for c in cards if c.rarity == value)
                b.setText(f"{value}\u2605 {n}")

    def _card_matches(self, card, text):
        if text and text not in card.folder_name.lower():
            return False
        if self.is_in_subfolder:
            if self._mod_filter == "on":
                return not card.disabled_mod
            if self._mod_filter == "off":
                return card.disabled_mod and not card.is_backup
            return True
        if self._off_chars and not card.off_count:
            return False
        if self._cat_element == "?":
            if card.element is not None and card.rarity is not None:
                return False
        elif self._cat_element and card.element != self._cat_element:
            return False
        if self._cat_rarity and card.rarity != self._cat_rarity:
            return False
        return True

    def _apply_filters(self):
        text = self.search_input.text().lower().strip()
        shown = 0
        for card in self.all_folder_cards:
            ok = self._card_matches(card, text)
            card.setVisible(ok)
            shown += ok
        if self.current_browse_path is not None:
            total = len(self.all_folder_cards)
            self._set_browse_title(self.current_browse_path, total if shown == total else f"{shown} of {total}")
        self._reflow_cards(force=True)

    def _show_card_menu(self, card, pos):
        from PyQt6.QtWidgets import QMenu
        from scripts import character_hash_info
        menu = QMenu(self)
        menu.addAction("🖼️ Change card image…").triggered.connect(lambda: self._change_card_image(card))
        if self._card_preview_files(card):
            menu.addAction("Remove custom card image").triggered.connect(lambda: self._remove_card_image(card))
        if card.is_mod:
            menu.exec(pos)
            return
        menu.addSeparator()
        pos_hash = character_hash_info.master_position(card.folder_path)
        if pos_hash:
            menu.addAction(f"Copy position hash {pos_hash}").triggered.connect(
                lambda _=False, h=pos_hash: self._copy_hash(h))
            menu.addSeparator()
        el_menu = menu.addMenu("Element")
        for el in character_info.ELEMENTS:
            a = el_menu.addAction(el)
            a.setCheckable(True)
            a.setChecked(card.element == el)
            a.triggered.connect(lambda _=False, e=el: self._set_card_category(card, element=e))
        r_menu = menu.addMenu("Rarity")
        for r in (5, 4):
            a = r_menu.addAction(f"{r}\u2605")
            a.setCheckable(True)
            a.setChecked(card.rarity == r)
            a.triggered.connect(lambda _=False, v=r: self._set_card_category(card, rarity=v))
        menu.addSeparator()
        menu.addAction("Use the built-in info").triggered.connect(
            lambda: self._set_card_category(card, clear=True))
        menu.exec(pos)

    @staticmethod
    def _card_preview_files(card):
        try:
            return [f for f in Path(card.folder_path).iterdir()
                    if f.is_file() and f.stem.lower() == "preview" and f.suffix.lower() in _IMAGE_EXTS]
        except OSError:
            return []

    def _refresh_card_image(self, card):
        card._fallback = None
        card.thumbnail_pixmap = card._load_thumbnail()
        card.update()

    def _change_card_image(self, card):
        src, _ = QFileDialog.getOpenFileName(self, f"Card image for {card.display_name}", "",
                                             "Images (*.png *.jpg *.jpeg *.webp *.bmp *.gif)")
        if not src:
            return
        dest = Path(card.folder_path) / f"preview{Path(src).suffix.lower()}"
        try:
            for old in self._card_preview_files(card):
                if old.resolve() != Path(src).resolve():
                    old.unlink()
            if Path(src).resolve() != dest.resolve():
                shutil.copy2(src, dest)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't change the image", str(e))
            return
        self._refresh_card_image(card)
        self._set_status(f"Card image set for {card.display_name}")

    def _remove_card_image(self, card):
        try:
            for f in self._card_preview_files(card):
                f.unlink()
        except OSError as e:
            QMessageBox.warning(self, "Couldn't remove the image", str(e))
            return
        self._refresh_card_image(card)
        self._set_status(f"Custom card image removed for {card.display_name}")

    def _copy_hash(self, h):
        QApplication.clipboard().setText(h)
        self.log_terminal(f"Copied hash {h}")
        if hasattr(self, "_set_status"):
            self._set_status(f"Copied {h}")

    def _update_char_hash_bar(self, char_dir):
        bar = getattr(self, "char_hash_bar", None)
        if bar is None:
            return
        if char_dir is None:
            bar.setVisible(False)
            return
        from html import escape
        from scripts import character_hash_info
        try:
            info = character_hash_info.collect(char_dir)
        except OSError:
            bar.setVisible(False)
            return
        if not info["roles"]:
            bar.setVisible(False)
            return
        theme = self.theme_manager.get_theme_data(self.current_theme)
        accent = theme.get("accent", theme.get("primary", "#e0b354"))
        warn = "#e5a50a"
        bits, tips = [], [f"Hashes used by this character's {info['mods']} mods. Click a hash to copy it."]
        for r in info["roles"]:
            mark = f" <span style='color:{warn}'>⚠</span>" if r["others"] else ""
            bits.append(f"{escape(r['label'])} <a href='{r['hash']}' style='color:{accent}; text-decoration:none'>"
                        f"{r['hash']}</a>{mark}")
            if r.get("from_master"):
                tips.append(f"Position {r['hash']} is from the master INI; {r['count']} of {r['total']} mods match it.")
            for h, n, mods in r["others"]:
                names = ", ".join(mods[:4]) + (f" +{len(mods) - 4}" if len(mods) > 4 else "")
                tips.append(f"{r['label']}: {n} mod{'s' if n > 1 else ''} use {h} instead ({names})")
        text = " &nbsp;·&nbsp; ".join(bits)
        if info["parts"]:
            text += "<br>" + " &nbsp;·&nbsp; ".join(f"{escape(p)} {first}" for p, first, _ in info["parts"])
            tips.append("Second line: the model parts in the IB and their first index (match_first_index).")
        bar.setText(text)
        bar.setToolTip("\n".join(tips))
        bar.setVisible(True)

    def _set_card_category(self, card, element=..., rarity=..., clear=False):
        try:
            self._save_character_override(_off_name(card.folder_name), element, rarity, clear)
        except OSError as e:
            QMessageBox.warning(self, "Couldn't save", f"Couldn't save to config.json:\n{e}")
            return
        card.set_category(*character_info.lookup(card.folder_name, self._character_overrides()))
        self._update_chip_counts()
        self._apply_filters()

    def show_install_hint(self):
        """Show simple instruction popup"""
        dialog = InstallHintDialog(self)
        dialog.exec()
    
    def create_right_panel(self):
        """Tabs: Scripts | Tasks | Backup | Installs. Each tab scrolls on its own."""
        def scrolled(widget):
            area = QScrollArea()
            area.setWidgetResizable(True)
            area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            area.setWidget(widget)
            return area

        tabs = QTabWidget()
        tabs.setDocumentMode(True)
        tabs.addTab(scrolled(self.create_scripts_tab()), "SCRIPTS")
        self.tasks_tab_index = tabs.addTab(self.terminal_panel, "TASKS")
        tabs.addTab(scrolled(self.create_backup_tab()), "BACKUP")
        self.installs_tab = self.create_installs_tab()
        tabs.addTab(self.installs_tab, "INSTALLS")
        holder = HudPanel()
        self.right_panel_holder = holder
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(10, 6, 8, 10)
        hl.addWidget(tabs)
        self.right_tabs = tabs
        return holder

    def _action_button(self, text, glyph, tooltip="", handler=None):
        btn = QPushButton(text)
        btn.setObjectName("action")
        set_glyph(btn, glyph)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        if tooltip:
            btn.setToolTip(tooltip)
        if handler:
            btn.clicked.connect(handler)
        return btn

    @staticmethod
    def _section(text, name="section"):
        lbl = QLabel(text.upper())
        lbl.setObjectName(name)
        return lbl

    def create_scripts_tab(self):
        """Scripts: parent-folder actions, selected-mod actions, character management."""
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(2)
        layout.setContentsMargins(6, 10, 8, 10)

        self.kill_script_btn = QPushButton("STOP SCRIPT")
        self.kill_script_btn.setObjectName("danger")
        set_glyph(self.kill_script_btn, 0xE71A)
        self.kill_script_btn.clicked.connect(self.kill_current_script)
        self.kill_script_btn.setVisible(False)  # shown while a script runs
        layout.addWidget(self.kill_script_btn)

        # Group "boxes" are plain containers now: a small caption + a list of actions.
        self.parent_scripts_group = QWidget()
        parent_layout = QVBoxLayout(self.parent_scripts_group)
        parent_layout.setContentsMargins(0, 0, 0, 0)
        parent_layout.setSpacing(2)
        parent_layout.addWidget(self._section("All characters"))
        parent_layout.addWidget(self._action_button(
            "Enable specific mods", 0xE890,
            "Keep only the characters you name enabled (e.g. klee, keqing).",
            lambda: self.run_script("Disableini.py")))
        parent_layout.addWidget(self._action_button(
            "Disable specific mods", 0xE8D8,
            "Turn off only the characters you name (e.g. klee, keqing). Everything else stays as it is.",
            lambda: self.run_script("Disable_specific.py")))
        parent_layout.addWidget(self._action_button(
            "Enable all", 0xE73E, "Re-enable every disabled mod and INI.",
            lambda: self.run_script("enable_all.py")))

        randomizer_container = QWidget()
        randomizer_container.setObjectName("card")
        randomizer_container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        randomizer_layout = QHBoxLayout(randomizer_container)
        randomizer_layout.setContentsMargins(12, 10, 12, 10)
        randomizer_layout.setSpacing(10)

        randomizer_label_container = QVBoxLayout()
        randomizer_label_container.setSpacing(0)
        self.randomizer_title = QLabel("Randomizer")
        self.randomizer_title.setStyleSheet("font-weight: 600;")
        randomizer_label_container.addWidget(self.randomizer_title)
        self.randomizer_status = QLabel("Inactive")
        self.randomizer_status.setObjectName("muted")
        self.randomizer_status.setStyleSheet("font-size: 9pt;")
        randomizer_label_container.addWidget(self.randomizer_status)
        randomizer_layout.addLayout(randomizer_label_container)
        randomizer_layout.addStretch()

        self.randomizer_toggle = ModernToggleSwitch()
        self.randomizer_toggle.toggled.connect(self.on_randomizer_toggled)
        randomizer_layout.addWidget(self.randomizer_toggle)
        randomizer_container.setToolTip(
            "Off → On: enables all character folders, picks a random active mod for each\n"
            "and backs up every Master INI first.\n\n"
            "On → Off: restores the Master INIs from those backups.")
        parent_layout.addSpacing(6)
        parent_layout.addWidget(randomizer_container)
        layout.addWidget(self.parent_scripts_group)

        self.subfolder_scripts_group = QWidget()
        subfolder_layout = QVBoxLayout(self.subfolder_scripts_group)
        subfolder_layout.setContentsMargins(0, 0, 0, 0)
        subfolder_layout.setSpacing(2)
        self._selected_label = self._section("Selected mod  ·  none")
        self._selected_label.setToolTip("Click a mod card to select it")
        subfolder_layout.addWidget(self._selected_label)

        self.subfolder_buttons = {}
        subfolder_scripts = [
            ("Find priority", "find_priority.py", 0xE8FD, "Search for priority numbers. Enter 0 to list all."),
            ("Change priority", "change_priority_for_all_V2.py", 0xE8CB, "Change priority numbers / load order."),
            ("Apply fix (ORFIX / NNFIX)", "All_Orfix_nodress.py", 0xE90F, "Apply ORFIX or NNFIX to the INIs.",
             self.run_ALL_ORFIX_script),
            ("Texture fixer", "smart_ini_texture_fixer.py", 0xE7B5, "Fix texture slots (ps-t0 / ps-t1). Backs up first.",
             self.run_smart_ini_texture_fixer),
            ("Leak check", "Leak_Check.py", 0xE9D9, "Scan INIs for errors and leaks."),
            ("Key editor", "KEY.PY", 0xE765, "Edit the mod's toggle keys."),
            ("Open INI", None, 0xE70F, "Open the master INI in your editor.", self.open_master_ini),
            ("Delete mod", "Delete_Mod.py", 0xE74D, "Delete a mod and update the master INI. Bulk: 1,5,9",
             self.run_delete_mod_script),
        ]
        for item in subfolder_scripts:
            label, script, glyph, tip = item[:4]
            handler = item[4] if len(item) > 4 else (lambda checked=False, s=script: self.run_script(s))
            btn = self._action_button(label, glyph, tip, handler)
            if script == "Delete_Mod.py":
                btn.setStyleSheet("QPushButton { color: #ef5b5b; }")
            subfolder_layout.addWidget(btn)
            if script:
                self.subfolder_buttons[script] = btn
            else:
                self.open_ini_btn = btn
                btn.setVisible(False)

        self.subfolder_scripts_group.setVisible(False)
        layout.addWidget(self.subfolder_scripts_group)

        layout.addSpacing(8)
        layout.addWidget(self._section("Characters"))
        layout.addWidget(self._action_button(
            "Add character", 0xE710, "Register a new character with the installer and create its folder.",
            self.open_add_character_dialog))
        layout.addWidget(self._action_button(
            "Remove character", 0xE738, "Remove a character from the installer.\nThis can delete ALL its mods.",
            self.open_remove_character_dialog))

        layout.addSpacing(8)
        layout.addWidget(self._section("Tools"))
        self.setup_btn = self._action_button(
            "Set up folders", 0xE8B7,
            "Choose your skin mods folder (3DMigoto \\ Mods \\ skin mods)\n"
            "and create the character folders in it.", self.run_setup_script)
        layout.addWidget(self.setup_btn)
        layout.addWidget(self._action_button("Script guide", 0xE897,
                                             "What every script does.", self.show_script_guide))
        self.update_btn = self._action_button(
            "Check for updates", 0xE895,
            "Compare your loader DLL and GIMI core with the latest official releases\n"
            "and show what to download and where to paste it.",
            lambda: self.check_loader_updates())
        layout.addWidget(self.update_btn)
        layout.addStretch()
        return widget

    def create_backup_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(8)
        layout.setContentsMargins(8, 12, 8, 10)

        info = QLabel("Back up the current folder before big changes, or roll back to an earlier copy.")
        info.setObjectName("muted")
        info.setWordWrap(True)
        layout.addWidget(info)
        layout.addSpacing(4)

        backup_btn = QPushButton("CREATE BACKUP")
        backup_btn.setObjectName("primary")
        set_glyph(backup_btn, 0xE74E, "accent_fg")
        backup_btn.clicked.connect(self.create_backup)
        layout.addWidget(backup_btn)

        restore_btn = QPushButton("RESTORE A BACKUP")
        set_glyph(restore_btn, 0xE777)
        restore_btn.clicked.connect(self.restore_backup)
        layout.addWidget(restore_btn)

        layout.addSpacing(18)
        layout.addWidget(self._section("Danger zone", "danger"))
        clear_btn = QPushButton("DELETE ALL BACKUPS")
        clear_btn.setObjectName("danger")
        set_glyph(clear_btn, 0xE74D)
        clear_btn.clicked.connect(self.clear_all_backups)
        layout.addWidget(clear_btn)

        layout.addStretch()
        return widget

    # ── Installs panel: which characters got which mods, per bulk install ─────────────────
    INSTALL_HISTORY_FILE = BASE_DIR / "install_history.json"
    INSTALL_HISTORY_MAX = 20

    def create_installs_tab(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(8)
        layout.setContentsMargins(10, 10, 10, 10)

        top = QHBoxLayout()
        info = QLabel("Mods added by each install. Double-click a character or mod to open its folder.")
        info.setWordWrap(True)
        info.setObjectName("muted")
        info.setStyleSheet("font-size: 9pt;")
        top.addWidget(info, 1)
        clear_btn = QPushButton("Clear")
        clear_btn.setObjectName("ghost")
        clear_btn.setMinimumWidth(95)
        clear_btn.clicked.connect(self.clear_install_history)
        top.addWidget(clear_btn)
        layout.addLayout(top)

        self.installs_tree = QTreeWidget()
        self.installs_tree.setHeaderHidden(True)
        self.installs_tree.setUniformRowHeights(True)        # cheap layout for long histories
        self.installs_tree.setIndentation(16)
        self.installs_tree.itemDoubleClicked.connect(self._on_install_item_double_clicked)
        layout.addWidget(self.installs_tree, 1)

        self.installs_empty = QLabel("No installs yet — drag & drop mods onto the window.")
        self.installs_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.installs_empty.setStyleSheet("color: #888; border: none;")
        layout.addWidget(self.installs_empty)

        self._install_history = self._load_install_history()
        for session in reversed(self._install_history):      # stored newest-first; insert oldest first
            self._add_install_session_item(session, expand=False)
        if self.installs_tree.topLevelItemCount():
            self.installs_tree.topLevelItem(0).setExpanded(True)
        self._update_installs_empty()
        return widget

    def _load_install_history(self):
        try:
            with open(self.INSTALL_HISTORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            return [s for s in data if isinstance(s, dict)][:self.INSTALL_HISTORY_MAX] if isinstance(data, list) else []
        except (OSError, ValueError):
            return []

    def _save_install_history(self):
        try:
            with open(self.INSTALL_HISTORY_FILE, "w", encoding="utf-8") as f:
                json.dump(self._install_history, f, indent=1, ensure_ascii=False)
        except OSError:
            pass

    def _update_installs_empty(self):
        has = self.installs_tree.topLevelItemCount() > 0
        self.installs_tree.setVisible(has)
        self.installs_empty.setVisible(not has)

    def _add_install_session_item(self, session, expand=True):
        """Insert one session at the top of the tree (no full rebuild)."""
        chars = session.get("chars", {})
        failed = session.get("failed", [])
        n_mods = sum(len(v) for v in chars.values())
        title = f"🕒 {session.get('time', '?')}  —  {n_mods} mod(s) → {len(chars)} character(s)"
        if failed:
            title += f"  •  ❌ {len(failed)} failed"
        root = QTreeWidgetItem([title])
        bold = root.font(0); bold.setBold(True); root.setFont(0, bold)
        for char in sorted(chars, key=str.lower):
            mods = chars[char]
            char_item = QTreeWidgetItem(root, [f"👤 {char.title()}  ({len(mods)})"])
            char_item.setData(0, Qt.ItemDataRole.UserRole, char)
            char_item.setToolTip(0, "Double-click to open this character's folder")
            for mod in sorted(mods, key=lambda m: m["name"].lower()):
                tag = "🔄 updated" if mod.get("updated") else "✨ new"
                mod_item = QTreeWidgetItem(char_item, [f"{tag}:  {mod['name']}"])
                mod_item.setData(0, Qt.ItemDataRole.UserRole, char)
        if failed:
            fail_item = QTreeWidgetItem(root, [f"❌ Failed ({len(failed)})"])
            for item in failed:
                QTreeWidgetItem(fail_item, [item])
        if not chars and not failed:
            QTreeWidgetItem(root, ["No mods were installed"])
        self.installs_tree.insertTopLevelItem(0, root)
        for i in range(root.childCount()):           # only works once the item is in the tree
            root.child(i).setExpanded(True)
        root.setExpanded(expand)
        # keep the tree as small as the stored history
        while self.installs_tree.topLevelItemCount() > self.INSTALL_HISTORY_MAX:
            self.installs_tree.takeTopLevelItem(self.installs_tree.topLevelItemCount() - 1)

    def record_install_session(self, installed, updates, failed):
        """Called when a bulk install finishes: store it, show it, and bring the Installs tab forward."""
        session = {
            "time": datetime.now().strftime("%d %b %Y  %H:%M"),
            "chars": {char: [{"name": m, "updated": m in updates} for m in mods]
                      for char, mods in installed.items()},
            "failed": list(failed),
        }
        self._install_history.insert(0, session)
        del self._install_history[self.INSTALL_HISTORY_MAX:]
        self._save_install_history()
        for i in range(self.installs_tree.topLevelItemCount()):      # older sessions fold away
            self.installs_tree.topLevelItem(i).setExpanded(False)
        self._add_install_session_item(session, expand=True)
        self._update_installs_empty()
        if hasattr(self, "right_tabs"):
            self.right_tabs.setCurrentWidget(self.installs_tab)

    def clear_install_history(self):
        if not self._install_history:
            return
        if QMessageBox.question(self, "Clear Install History", "Clear the list of past installs?\n(Your mods are not touched.)",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            return
        self._install_history = []
        self._save_install_history()
        self.installs_tree.clear()
        self._update_installs_empty()

    def _find_character_folder(self, char):
        """Character folder in the mod directory (case-insensitive, DISABLED prefix allowed)."""
        if not self.game_dir or not self.game_dir.exists():
            return None
        want = char.strip().lower()
        for folder in self.game_dir.iterdir():
            name = re.sub(r'^disabled[_\- ]?', '', folder.name, flags=re.IGNORECASE).lower()
            if folder.is_dir() and name == want:
                return folder
        return None

    def _on_install_item_double_clicked(self, item, _column):
        char = item.data(0, Qt.ItemDataRole.UserRole)
        if not char:
            return
        folder = self._find_character_folder(char)
        if folder is None:
            QMessageBox.information(self, "Folder Not Found",
                                    f"The folder for '{char}' was not found in your skin mods folder.")
            return
        self.parent_browse_path = self.game_dir           # so ⬅ Back returns to the character list
        self.load_folder(folder, is_parent=False)

    def create_terminal_panel(self):
        panel = QWidget()                              # lives in the "Tasks" tab

        from PyQt6.QtWidgets import QSizePolicy
        panel.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(4, 6, 4, 4)
        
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
        
        clear_btn = QPushButton("Clear finished")
        clear_btn.setObjectName("ghost")
        clear_btn.clicked.connect(self.clear_completed_tasks)
        btn_layout.addWidget(clear_btn)
        
        btn_layout.addStretch()
        
        install_btn = QPushButton("How to install mods")
        set_glyph(install_btn, 0xE896)
        install_btn.clicked.connect(self.show_install_hint)
        btn_layout.addWidget(install_btn)
        
        layout.addLayout(btn_layout)
        
        return panel
    
    # ── window size / remembered layout ──────────────────────────────────
    def _fit_to_screen(self, want_w, want_h):
        screen = QApplication.primaryScreen()
        if screen is None:
            self.setGeometry(100, 50, want_w, want_h)
            return
        avail = screen.availableGeometry()
        w = min(want_w, int(avail.width() * 0.92))
        h = min(want_h, int(avail.height() * 0.90))
        self.resize(w, h)
        self.move(avail.x() + (avail.width() - w) // 2, avail.y() + (avail.height() - h) // 2)

    def _restore_layout(self):
        """Window size/position and panel sizes from last time (ignored if they no longer fit the screen)."""
        from PyQt6.QtCore import QByteArray
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                layout = json.load(f).get("layout", {})
        except (OSError, ValueError, AttributeError):
            return
        if not isinstance(layout, dict):
            return
        try:
            if layout.get("window"):
                self.restoreGeometry(QByteArray.fromHex(layout["window"].encode()))
                screen = self.screen() or QApplication.primaryScreen()
                if screen and not screen.availableGeometry().intersects(self.frameGeometry()):
                    self._fit_to_screen(1400, 800)          # saved on a monitor that is gone
            if layout.get("horizontal"):
                self.inner_splitter.restoreState(QByteArray.fromHex(layout["horizontal"].encode()))
        except Exception:
            pass

    def _save_layout(self):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
            if not isinstance(config, dict):
                config = {}
        except (OSError, ValueError):
            config = {}
        config["layout"] = {
            "window": bytes(self.saveGeometry().toHex()).decode(),
            "horizontal": bytes(self.inner_splitter.saveState().toHex()).decode(),
        }
        try:
            with open(CONFIG_FILE, "w", encoding="utf-8") as f:
                json.dump(config, f, indent=4)
        except OSError:
            pass

    def clear_completed_tasks(self):
        """Clear completed tasks immediately"""
        for task_id, card in list(self.task_cards.items()):
            if card.status in ["success", "failed", "warning"]:
                try:
                    card.close_btn.clicked.disconnect()
                    card.toggle_log_btn.clicked.disconnect()
                    card.input_field.returnPressed.disconnect()
                except:
                    pass

                card.log_text.clear()
                card.setParent(None)
                card.deleteLater()
                del self.task_cards[task_id]
        
        self._update_tasks_tab_title()

    def expand_terminal_if_needed(self):
        """Bring the Tasks tab forward so a new task is visible."""
        if hasattr(self, 'right_tabs'):
            self.right_tabs.setCurrentIndex(self.tasks_tab_index)

    # ── status bar + Tasks tab title ─────────────────────────────────────
    def _create_status_bar(self):
        bar = self.statusBar()
        bar.setSizeGripEnabled(True)
        self.status_btn = QPushButton("Ready")
        self.status_btn.setFlat(True)
        self.status_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.status_btn.setToolTip("Click to show the Tasks tab")
        self.status_btn.setObjectName("statusBtn")
        self.status_btn.clicked.connect(self.expand_terminal_if_needed)
        bar.addWidget(self.status_btn, 1)

    def _set_status(self, text):
        btn = getattr(self, 'status_btn', None)
        if btn is None:
            return
        text = " ".join(str(text).split())             # one line
        if len(text) > 160:
            text = text[:157] + "..."
        btn.setText(text)

    _STATUS_ICONS = {"running": "●", "success": "✓", "failed": "✕", "warning": "!"}

    def _update_tasks_tab_title(self):
        tabs = getattr(self, 'right_tabs', None)
        if tabs is None:
            return
        running = sum(1 for c in self.task_cards.values() if c.status == "running")
        tabs.setTabText(self.tasks_tab_index, f"TASKS · {running}" if running else "TASKS")

    def create_task_card(self, task_name, focus=True):
        if len(self.task_cards) > 6:
            completed = [tid for tid, card in list(self.task_cards.items()) 
                    if card.status in ["success", "failed", "warning"]]
            
            # Keep last 3
            for tid in completed[:-3]:
                self.task_cards[tid].deleteLater()
                del self.task_cards[tid]
        
        task_id = str(uuid.uuid4())
        card = TaskCard(task_id, task_name, self.theme_manager.get_theme_data(self.current_theme))
        self.task_cards[task_id] = card
        self.task_cards_layout.addWidget(card)
        
        if focus:                                    # info cards (mod selected, system log) don't steal the view
            self.expand_terminal_if_needed()
            self._set_status(f"▶ {task_name}")
        self._update_tasks_tab_title()
        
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

    def _pump_events(self, min_interval=0.05):
        """Let the UI repaint, but never re-enter itself.

        Calling QApplication.processEvents() from inside a slot that is itself
        fed by queued signals makes the next queued signal run *inside* the
        current one. A script that prints ~1000+ lines (e.g. Randomizer restore
        on a big library) then nests until Python's recursion limit is hit and
        the app dies. The guard + throttle keeps the depth at 1.
        """
        import time
        if getattr(self, "_pumping", False):
            return
        now = time.monotonic()
        if now - getattr(self, "_last_pump", 0.0) < min_interval:
            return
        self._pumping = True
        try:
            QApplication.processEvents()
        finally:
            self._pumping = False
            self._last_pump = time.monotonic()

    def _schedule_terminal_scroll(self):
        """Coalesce many scroll requests into a single one."""
        if getattr(self, "_scroll_pending", False):
            return
        self._scroll_pending = True

        def do_scroll():
            self._scroll_pending = False
            try:
                self._scroll_terminal_to_bottom()
            except RuntimeError:
                pass  # widget already closed
        QTimer.singleShot(30, do_scroll)

    def update_task_card(self, task_id, log_message=None, status=None, status_message=None):
        if task_id in self.task_cards:
            card = self.task_cards[task_id]
            if log_message:
                card.add_log(log_message)

                if self.auto_scroll_enabled:
                    self._pump_events()
                    self._schedule_terminal_scroll()
            
            if status:
                card.update_status(status, status_message or "")
                if task_id != getattr(self, 'info_task_id', None):
                    icon = self._STATUS_ICONS.get(status, "•")
                    self._set_status(f"{icon} {card.task_name}: {status_message or status}")
                self._update_tasks_tab_title()
                self._pump_events(min_interval=0.0)
                self._scroll_terminal_to_bottom()
    
    def send_terminal_input(self):
        pass
    
    def log_terminal(self, message):
        """Legacy method - now creates/updates a temporary info card"""
        # Add memory tracking for debugging
        if "crash" in message.lower() or "error" in message.lower():
            try:
                import psutil
                process = psutil.Process()
                memory_mb = process.memory_info().rss / 1024 / 1024
                message = f"{message} [Memory: {memory_mb:.1f}MB]"
            except:
                pass
        
        if not self.task_cards or all(card.status != "running" for card in self.task_cards.values()):
            if not hasattr(self, 'info_task_id') or self.info_task_id not in self.task_cards:
                self.info_task_id = self.create_task_card("System Info", focus=False)
                self.update_task_card(self.info_task_id, status="success", status_message="Ready")
            self.update_task_card(self.info_task_id, log_message=message)
            self._set_status(message)
        elif hasattr(self, 'info_task_id') and self.info_task_id in self.task_cards:
            self.update_task_card(self.info_task_id, log_message=message)
    
    def clear_all_backups(self):
        """Delete all backups in the backups directory"""
        if self._backup_busy():                  # don't delete a folder a backup is still being written into
            return
        if not BACKUPS_DIR.exists():
            QMessageBox.information(self, "No Backups", "Backup directory does not exist")
            return

        backup_items = [item for item in BACKUPS_DIR.iterdir() if item.is_dir() or item.suffix == '.json']
        
        if not backup_items:
            QMessageBox.information(self, "No Backups", "No backups found to delete")
            return

        backup_dirs = [item for item in backup_items if item.is_dir()]
        metadata_files = [item for item in backup_items if item.suffix == '.json']
        
        total_size = 0
        for backup_dir in backup_dirs:
            try:
                for file in backup_dir.rglob('*'):
                    if file.is_file():
                        total_size += file.stat().st_size
            except:
                pass
        
        size_mb = total_size / (1024 * 1024)
        
        reply = QMessageBox.question(
            self,
            "Confirm Delete All Backups",
            f"Are you sure you want to delete ALL backups?\n\n"
            f"📦 Backup folders: {len(backup_dirs)}\n"
            f"📄 Metadata files: {len(metadata_files)}\n"
            f"💾 Total size: {size_mb:.2f} MB\n\n"
            f"This will permanently delete:\n"
            f"  • All backup folders\n"
            f"  • All metadata files\n\n"
            f"⚠️ This action CANNOT be undone!",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        
        if reply != QMessageBox.StandardButton.Yes:
            return

        task_id = self.create_task_card("Clear All Backups")
        self.update_task_card(task_id, log_message=f"Deleting {len(backup_items)} backup item(s)...")
        
        deleted_count = 0
        failed_count = 0

        for backup_dir in backup_dirs:
            try:
                self.update_task_card(task_id, log_message=f"Deleting folder: {backup_dir.name}")
                shutil.rmtree(str(backup_dir))
                deleted_count += 1
            except Exception as e:
                self.update_task_card(task_id, log_message=f"Failed to delete {backup_dir.name}: {e}")
                failed_count += 1

        for metadata_file in metadata_files:
            try:
                self.update_task_card(task_id, log_message=f"Deleting metadata: {metadata_file.name}")
                metadata_file.unlink()
                deleted_count += 1
            except Exception as e:
                self.update_task_card(task_id, log_message=f"Failed to delete {metadata_file.name}: {e}")
                failed_count += 1

        if failed_count == 0:
            self.update_task_card(task_id,
                                log_message=f"Successfully deleted {deleted_count} item(s)",
                                status="success",
                                status_message=f"Deleted {deleted_count} items")
            self.log_terminal(f"✓ Cleared all backups ({size_mb:.2f} MB freed)")
            QMessageBox.information(self, "Success", 
                f"All backups cleared!\n\n"
                f"Deleted: {deleted_count} items\n"
                f"Space freed: {size_mb:.2f} MB")
        else:
            self.update_task_card(task_id,
                                log_message=f"Deleted {deleted_count} items, {failed_count} failed",
                                status="warning",
                                status_message=f"Completed with {failed_count} error(s)")
            QMessageBox.warning(self, "Partial Success",
                f"Backup cleanup completed with errors\n\n"
                f"Deleted: {deleted_count} items\n"
                f"Failed: {failed_count} items\n"
                f"Check the task log for details")
        
    def toggle_search_bar(self):
        self.search_input.setFocus()
        self.search_input.selectAll()

    def filter_folders(self, search_text=None):
        self._apply_filters()                   # search + element/rarity chips; packs the matches together

    # ── responsive card grid ─────────────────────────────────────────────
    CARD_W, CARD_SPACING = FolderCard.CARD_W, 12

    def _grid_columns(self):
        area = getattr(self, 'browser_scroll_area', None)
        width = area.viewport().width() if area else 0
        if width < 50:                          # not laid out yet: estimate from the window
            width = int(self.width() * 0.65)
        usable = width - 10                     # layout margins
        return max(1, (usable + self.CARD_SPACING) // (self.CARD_W + self.CARD_SPACING))

    def _grid_spacing(self, cols):
        area = getattr(self, 'browser_scroll_area', None)
        width = (area.viewport().width() if area else 0) - 10
        if cols < 2 or width < 50:
            return self.CARD_SPACING
        return max(self.CARD_SPACING, min((width - cols * self.CARD_W) // (cols - 1), 40))

    def _reflow_cards(self, force=False):
        """Re-place the existing cards for the current width; widgets are reused, nothing is recreated."""
        cards = [c for c in self.all_folder_cards if not c.isHidden()]
        cols = self._grid_columns()
        gap = self._grid_spacing(cols)
        if gap != self.cards_layout.horizontalSpacing():
            self.cards_layout.setHorizontalSpacing(gap)
        if not force and cols == getattr(self, '_grid_cols', 0):
            return
        self._grid_cols = cols
        for card in self.all_folder_cards:
            self.cards_layout.removeWidget(card)
        for i, card in enumerate(cards):
            self.cards_layout.addWidget(card, i // cols, i % cols)

    def _schedule_reflow(self):
        timer = getattr(self, '_reflow_timer', None)
        if timer is None:
            timer = self._reflow_timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(60)               # debounce while the user drags the window edge
            timer.timeout.connect(self._reflow_cards)
        timer.start()
    
    def update_script_visibility(self):
        self.parent_scripts_group.setVisible(not self.is_in_subfolder)
        self.subfolder_scripts_group.setVisible(self.is_in_subfolder)
        
        if self.is_in_subfolder and hasattr(self, "subfolder_buttons"):
            for name, btn in self.subfolder_buttons.items():
                btn.setVisible(True)
    
    def refresh_current_folder(self):
        if self.current_browse_path:
            self.load_folder(self.current_browse_path, is_parent=not self.is_in_subfolder)
            self.log_terminal("🔄 Folder Refreshed")
    
    def open_current_folder_location(self):
        """Open the current browsing folder in system file explorer"""
        if not self.current_browse_path or not self.current_browse_path.exists():
            QMessageBox.warning(self, "No Folder", 
                            "No valid folder is currently loaded.")
            return
        
        folder_to_open = self.current_browse_path
        
        try:
            if sys.platform == 'win32':
                # Windows: Open folder in Explorer
                os.startfile(str(folder_to_open))
            elif sys.platform == 'darwin':
                # macOS: Open folder in Finder
                subprocess.run(['open', str(folder_to_open)])
            else:
                # Linux: Open folder in default file manager
                subprocess.run(['xdg-open', str(folder_to_open)])
            
            self.log_terminal(f"📂 Opened folder: {folder_to_open}")
            
        except Exception as e:
            QMessageBox.critical(self, "Error", 
                            f"Failed to open folder:\n{e}")
            self.log_terminal(f"❌ Failed to open folder: {e}")
        
    def load_folder(self, folder_path, is_parent=False):
        """Efficient single-pass cleanup with SMOOTH ANIMATED thumbnail loading"""
        folder_path = Path(folder_path)
        
        # Single-pass cleanup - O(n)
        for card in self.all_folder_cards:
            card.thumbnail_pixmap = None
            card.deleteLater()
        
        self.all_folder_cards.clear()
        
        # Fast layout clear
        while self.cards_layout.count():
            item = self.cards_layout.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        
        # Single GC - fast gen-0 only
        gc.collect(0)
        
        if not folder_path.exists():
            QMessageBox.warning(self, "Error", "Folder does not exist")
            return

        # Save scroll position for parent folder
        if not is_parent and not self.is_in_subfolder:
            if self.browser_scroll_area:
                scroll_bar = self.browser_scroll_area.verticalScrollBar()
                self.saved_scroll_position = scroll_bar.value()

        # Reset scroll widget
        old_widget = self.browser_scroll_area.widget()
        if old_widget and old_widget != self.cards_container:
            old_widget.deleteLater()

        self.browser_scroll_area.setWidget(self.cards_container)
        
        self.all_folder_cards.clear()
        self.selected_mod_path = None
        self.selected_card = None
        self._show_selected()
        
        self.current_browse_path = folder_path
        self._set_browse_title(folder_path)
        if self.search_input.text():
            self.search_input.blockSignals(True)
            self.search_input.clear()
            self.search_input.blockSignals(False)
        
        if is_parent:
            self.parent_browse_path = folder_path
            self.is_in_subfolder = False
            self.back_btn.setVisible(False)

            if self.saved_scroll_position is not None and self.browser_scroll_area:
                QTimer.singleShot(100, self._restore_scroll_position)
        else:
            self.is_in_subfolder = True
            self.back_btn.setVisible(True)
        
        self.update_script_visibility()
        self._update_char_hash_bar(None if is_parent else folder_path)
        
        try:
            # Get folders list
            folders = [f for f in folder_path.iterdir() if f.is_dir()]
            folders.sort(key=lambda x: (x.name.upper().startswith("DISABLED"), _off_name(x.name).lower()))
            self._set_browse_title(folder_path, len(folders))
            
            # Show loading indicator for large folders
            loading_label = None
            if len(folders) > 20:
                loading_label = QLabel(f"⏳ Loading {len(folders)} folders...")
                loading_label.setStyleSheet("font-size: 12pt; padding: 20px;")
                loading_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
                self.cards_layout.addWidget(loading_label, 0, 0, 1, 5)
                QApplication.processEvents()
            
            row = 0
            col = 0
            max_cols = self._grid_columns()
            self._grid_cols = max_cols
            self.cards_layout.setHorizontalSpacing(self._grid_spacing(max_cols))
            
            current_theme = self.theme_manager.get_theme_data(self.current_theme)
            
            # Create ALL cards quickly (without thumbnails)
            for folder in folders:
                card = FolderCard(folder.name, str(folder), is_mod=not is_parent, 
                                theme=current_theme, lazy_load=True)
                card.clicked.connect(self.on_card_clicked)
                card.context_requested.connect(self._show_card_menu)
                if not is_parent:
                    card.toggle_requested.connect(self._toggle_mod)
                self.cards_layout.addWidget(card, row, col)
                self.all_folder_cards.append(card)
                
                col += 1
                if col >= max_cols:
                    col = 0
                    row += 1
            
            self.filter_bar.setVisible(True)
            self._set_chip_mode(is_parent)
            if is_parent:
                for card in self.all_folder_cards:
                    card.off_count = _count_off_mods(card.folder_path)
                self._categorize_cards()
                if self._cat_element or self._cat_rarity or self._off_chars:
                    self._apply_filters()
            else:
                self._mark_slots()
                self._mod_filter = "off" if self._off_chars else "all"
                self._update_mod_chip_counts()
                if self._mod_filter != "all":
                    self._apply_filters()

            # Remove loading indicator. (The old lookup at grid cell (0,0) found the first card instead,
            # so the label stayed behind the cards and its text peeked through the gaps.)
            if loading_label is not None:
                self.cards_layout.removeWidget(loading_label)
                loading_label.hide()                 # gone immediately, deleted on the next event-loop pass
                loading_label.deleteLater()
            
            QApplication.processEvents()
            
            if hasattr(self, '_thumbnail_timer'):
                self._thumbnail_timer.stop()
                self._thumbnail_timer.deleteLater()
            
            # Queue system: [visible_cards, non_visible_cards]
            self._thumbnail_queue = []
            self._thumbnail_loaded = set()
            
            def build_load_queue():
                """Build priority queue - O(n) but only once!"""
                viewport = self.browser_scroll_area.viewport()
                viewport_rect = viewport.rect()
                
                visible = []
                non_visible = []
                
                for card in self.all_folder_cards:
                    if id(card) in self._thumbnail_loaded:
                        continue
                    
                    # Quick visibility check
                    card_pos = card.mapTo(viewport, QPoint(0, 0))
                    card_rect = QRect(card_pos, card.size())
                    
                    if viewport_rect.intersects(card_rect):
                        visible.append(card)
                    else:
                        non_visible.append(card)
                
                # Priority: visible first, then non-visible
                self._thumbnail_queue = visible + non_visible
            
            # Build initial queue - O(n) ONCE
            build_load_queue()
            
            self._thumbnail_timer = QTimer()
            self._thumbnail_timer.setSingleShot(False)
            self._thumbnail_timer.setInterval(8)  # 8ms = very smooth continuous flow
            
            def load_next_thumbnail():
                """Continuous loading - one per tick for fluid transition"""
                if not self._thumbnail_queue:
                    self._thumbnail_timer.stop()
                    self._thumbnail_loaded.clear()
                    return
                
                # Load exactly 1 thumbnail per tick - creates smooth flow
                card = self._thumbnail_queue.pop(0)
                
                try:
                    card.load_thumbnail_async()
                    self._thumbnail_loaded.add(id(card))
                except:
                    pass
            
            self._thumbnail_timer.timeout.connect(load_next_thumbnail)
            self._thumbnail_timer.start()
            
            # Rebuild queue on scroll - simplified (no interference)
            def on_scroll_changed(value):
                """Rebuild queue when user scrolls to new area"""
                # Don't interfere with scrolling - just rebuild queue
                if hasattr(self, '_last_scroll_value'):
                    # Only rebuild if scrolled significantly (>100px)
                    if abs(value - self._last_scroll_value) > 100:
                        self._last_scroll_value = value
                        build_load_queue()
                        if not self._thumbnail_timer.isActive():
                            self._thumbnail_timer.start()
                else:
                    self._last_scroll_value = value
            
            # One scroll handler at a time: the old code added another on every folder load, so after N
            # folder visits each scroll step rebuilt the thumbnail queue N times.
            scroll_bar = self.browser_scroll_area.verticalScrollBar()
            old_handler = getattr(self, '_scroll_handler', None)
            if old_handler is not None:
                try:
                    scroll_bar.valueChanged.disconnect(old_handler)
                except (TypeError, RuntimeError):
                    pass
            self._scroll_handler = on_scroll_changed
            scroll_bar.valueChanged.connect(on_scroll_changed)
                
        except PermissionError:
            QMessageBox.warning(self, "Error", "Permission denied to access this folder")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error loading folder:\n{str(e)}")

        # Update script visibility based on depth
        if self.is_in_subfolder and self.current_browse_path and self.parent_browse_path:
            try:
                folder_depth = len(self.current_browse_path.relative_to(self.parent_browse_path).parts)
            except ValueError:
                folder_depth = 0

            if hasattr(self, "open_ini_btn"):
                self.open_ini_btn.setVisible(False)

            if folder_depth > 1:
                allowed_scripts = ["change_priority_for_all_V2.py", "find_priority.py", 
                                "KEY.PY", "Delete_Mod.py", "All_Orfix_nodress.py", 
                                "smart_ini_texture_fixer.py"]
                for name, btn in self.subfolder_buttons.items():
                    if name in allowed_scripts:
                        btn.setVisible(True)
                    else:
                        btn.setVisible(False)
            else:
                for name, btn in self.subfolder_buttons.items():
                    btn.setVisible(name != "change_priority_for_all_V2.py")
                    
        if is_parent:
            self.update_randomizer_button_state()
        
    def _toggle_mod(self, card):
        from scripts.mod_toggle import toggle, ToggleError
        if self.is_installing:
            QMessageBox.warning(self, "Mod toggle", "Wait for the installation to finish.")
            return
        old = Path(card.folder_path)
        try:
            new, on, slots = toggle(old)
        except ToggleError as e:
            QMessageBox.warning(self, "Mod toggle", str(e))
            return
        card.set_folder(new)
        if self.selected_mod_path == old:
            self.selected_mod_path = new
            self._show_selected()
        self._update_mod_chip_counts()
        self._apply_filters()
        note = f"  ·  slot {', '.join(map(str, slots))} {'back in' if on else 'out of'} the cycle" if slots else ""
        self._set_status(f"{card.display_name} {'on' if on else 'off'}{note}")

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
            
            self._show_selected()
            card = self.selected_card
            slot = f"  ·  slot {', '.join(map(str, card.slots))}" if card and card.slots else ""
            self._set_status(f"Selected {_off_name(self.selected_mod_path.name)}{slot}")

            if hasattr(self, "subfolder_buttons"):
                self.subfolder_scripts_group.setVisible(True)
                
                try:
                    folder_depth = len(self.selected_mod_path.relative_to(self.parent_browse_path).parts)
                except ValueError:
                    folder_depth = 1
                
                if hasattr(self, "open_ini_btn"):
                    self.open_ini_btn.setVisible(folder_depth > 1)
                
                if folder_depth > 1:
                    allowed_scripts = ["change_priority_for_all_V2.py", "find_priority.py", "KEY.PY", "Delete_Mod.py", "All_Orfix_nodress.py", "smart_ini_texture_fixer.py"]
                    for name, btn in self.subfolder_buttons.items():
                        btn.setVisible(name in allowed_scripts)
                else:
                    for name, btn in self.subfolder_buttons.items():
                        btn.setVisible(name in ["change_priority_for_all_V2.py", "find_priority.py"])
    
    def _restore_scroll_position(self):
        if self.browser_scroll_area and self.saved_scroll_position is not None:
            scroll_bar = self.browser_scroll_area.verticalScrollBar()
            scroll_bar.setValue(self.saved_scroll_position)
            saved_pos = self.saved_scroll_position
            QTimer.singleShot(50, lambda pos=saved_pos, sb=scroll_bar: sb.setValue(pos))

    def _set_browse_title(self, folder_path, count=None):
        """'Characters  79' at the top level, the character's name inside it; full path in the tooltip."""
        folder_path = Path(folder_path)
        at_top = self.game_dir is not None and folder_path == Path(self.game_dir)
        name = ("Characters" if at_top else _off_name(folder_path.name)).upper()
        noun = ("characters" if at_top else "mods")
        muted = self.theme_manager.get_theme_data(self.current_theme).get('muted', '#8b8f9a')
        extra = f"&nbsp;&nbsp;<span style='color:{muted}; font-family:Segoe UI; font-size:9pt'>{count} {noun.upper()}</span>" \
            if count is not None else ""
        from html import escape
        if not at_top and _off_name(folder_path.name) != folder_path.name:
            extra = (f"&nbsp;&nbsp;<span style='color:{muted}; font-family:Segoe UI; font-size:9pt; "
                     f"font-weight:bold'>· OFF</span>") + extra
        self.browser_path_label.setText(f"{escape(name)}{extra}")
        self.browser_path_label.setToolTip(str(folder_path))

    def browser_back(self):
        if self.parent_browse_path:
            self.load_folder(self.parent_browse_path, is_parent=True)
    
    def clear_terminal(self):
        self.clear_completed_tasks()
    
    @staticmethod
    def _skin_mods_folder_for(selected_path):
        """Where the character folders go for the folder the user picked:
        - the 'skin mods' folder itself            -> used as it is
        - the 3DMigoto 'Mods' folder               -> Mods\\skin mods
        - the main 3DMigoto folder (has 'Mods')    -> Mods\\skin mods  (3DMigoto only loads mods from Mods)
        - anything else                            -> <picked>\\skin mods"""
        selected_path = Path(selected_path)
        if selected_path.name.lower() == "skin mods":
            return selected_path
        if selected_path.name.lower() != "mods":
            mods = next((c for c in selected_path.iterdir() if c.is_dir() and c.name.lower() == "mods"), None) \
                if selected_path.is_dir() else None
            if mods is not None:
                skin = next((c for c in mods.iterdir() if c.is_dir() and c.name.lower() == "skin mods"), None)
                return skin or mods / "skin mods"
        skin = next((c for c in selected_path.iterdir() if c.is_dir() and c.name.lower() == "skin mods"), None) \
            if selected_path.is_dir() else None
        return skin or selected_path / "skin mods"

    def open_settings(self):
        selected_dir = QFileDialog.getExistingDirectory(
            self, 
            "Select your 3DMigoto folder (or its Mods or 'skin mods' folder)",
            str(self.game_dir) if self.game_dir else ""
        )
        if selected_dir:
            selected_path = Path(selected_dir)
            
            skin_mods_folder = self._skin_mods_folder_for(selected_path)
            folder_existed = skin_mods_folder.exists() and skin_mods_folder.is_dir()
            
            if folder_existed:
                # Folder already exists, use it
                self.game_dir = skin_mods_folder
                self.log_terminal(f"Found existing 'skin mods' folder")
                status_message = "✓ Using existing skin mods folder"
            else:
                # Create the folder
                try:
                    skin_mods_folder.mkdir(parents=True, exist_ok=True)
                    self.game_dir = skin_mods_folder
                    self.log_terminal(f"Created 'skin mods' folder in: {skin_mods_folder.parent}")
                    status_message = "✓ Created skin mods folder"
                except Exception as e:
                    # If creation fails, use the selected directory
                    self.game_dir = selected_path
                    self.log_terminal(f"Could not create 'skin mods' folder: {e}")
                    self.log_terminal(f"Using selected directory instead: {selected_path}")
                    status_message = "⚠️ Using selected directory (could not create subfolder)"
            
            self.save_config()
            self.game_dir_label.setText(self.game_dir.name.upper())
            self.game_dir_label.setToolTip(str(self.game_dir))
            self._update_folder_button()
            self.log_terminal(f"Skin mods folder set to: {self.game_dir}")
            self.load_folder(self.game_dir, is_parent=True)
            QMessageBox.information(self, "Success", 
                f"Skin mods folder set to:\n{self.game_dir}\n\n{status_message}")
    
    def kill_current_script(self):
        """Safely kill the currently running script"""
        if not hasattr(self, 'script_runner') or not self.script_runner:
            QMessageBox.information(self, "No Script Running", "No script is currently running.")
            return
        
        if not self.script_runner.isRunning():
            QMessageBox.information(self, "No Script Running", "No script is currently running.")
            return
        
        # # Confirm before killing
        # reply = QMessageBox.question(
        #     self,
        #     "Confirm Kill Script",
        #     "⚠️ Are you sure you want to kill the current script?\n\n"
        #     "This will:\n"
        #     "• Terminate the running Python process\n"
        #     "• Stop all script output\n"
        #     "• May leave files in an incomplete state\n\n"
        #     "It's recommended to let scripts finish naturally when possible.",
        #     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        #     QMessageBox.StandardButton.No
        # )
        
        # if reply != QMessageBox.StandardButton.Yes:
        #     return
        
        # Find the active task card
        active_task_id = None
        for task_id, card in self.task_cards.items():
            if card.status == "running":
                active_task_id = task_id
                break
        
        # Kill the script
        try:
            self.script_runner.cleanup()
            
            if active_task_id:
                self.update_task_card(
                    active_task_id,
                    log_message="⛔ SCRIPT KILLED BY USER",
                    status="warning",
                    status_message="Killed"
                )
            
            self.log_terminal("⛔ Script terminated by user")
            
            # Hide kill button
            if hasattr(self, 'kill_script_btn'):
                self.kill_script_btn.setVisible(False)
            
            # Re-enable scripts if installation was killed
            if self.is_installing:
                self.is_installing = False
                self._set_scripts_enabled(True)
                self.log_terminal("✅ Scripts re-enabled after kill")
                
                # Clean up bulk install state
                if hasattr(self, '_bulk_install_queue'):
                    delattr(self, '_bulk_install_queue')
                if hasattr(self, '_bulk_install_current_index'):
                    delattr(self, '_bulk_install_current_index')
                if hasattr(self, '_bulk_install_destination'):
                    delattr(self, '_bulk_install_destination')
                if hasattr(self, '_bulk_updated_folders'):
                    delattr(self, '_bulk_updated_folders')
                if hasattr(self, '_bulk_task_id'):
                    delattr(self, '_bulk_task_id')
            
            self._cleanup_deletion_state()
            self._cleanup_fix_state()
            
            # QMessageBox.information(
            #     self,
            #     "Script Killed",
            #     "The script has been terminated.\n\n"
            #     "You can now run other scripts or perform other actions."
            # )
            
        except Exception as e:
            QMessageBox.critical(
                self,
                "Kill Failed",
                f"Failed to kill script:\n{e}\n\n"
                "The script may still be running in the background."
            )

    def _build_backup_metadata(self, source_path, backup_name, timestamp, origin="Manual"):
        """origin: "Manual" (Backup button) or "Auto - before <script>" (made by a script before it runs)."""
        if source_path == self.current_browse_path:
            backup_type = "Character Folder"
            parent_path = str(self.current_browse_path.parent)
        elif self.is_in_subfolder:
            backup_type = "Mod"
            parent_path = str(source_path.parent)
        else:
            backup_type = "Folder"
            parent_path = str(source_path.parent)
        
        return {
            "backup_name": backup_name,
            "backup_type": backup_type,
            "origin": origin,
            "source_name": source_path.name,
            "source_path": str(source_path),
            "parent_path": parent_path,
            "timestamp": timestamp,
            "created": datetime.now().isoformat()
        }

    def _backup_busy(self):
        """A backup/restore is copying files: refuse to start another (replacing the running QThread object
        destroyed it mid-copy, and quit() cannot stop a thread that has no event loop)."""
        if _thread_running(getattr(self, 'backup_worker', None)):
            QMessageBox.information(self, "Please wait", "A backup or restore is still running.")
            return True
        return False

    def create_backup(self):
        if self._backup_busy():
            return
        if hasattr(self, 'backup_worker') and self.backup_worker is not None:
            try:
                if self.backup_worker.isRunning():
                    self.backup_worker.quit()
                    self.backup_worker.wait(2000)
                self.backup_worker.deleteLater()
            except RuntimeError:
                pass
            finally:
                self.backup_worker = None
        if self.is_in_subfolder and self.selected_mod_path:
            backup_source = self.selected_mod_path
            backup_type = "Character Folder"
            source_name = backup_source.name
        elif self.current_browse_path:
            backup_source = self.current_browse_path
            backup_type = "Folder"
            source_name = self.current_browse_path.name
        else:
            QMessageBox.warning(self, "Error", "No folder selected for backup")
            return
        
        if not backup_source.exists():
            QMessageBox.warning(self, "Error", "Selected folder does not exist")
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_name = f"backup_{source_name}_{timestamp}"
        backup_dir = BACKUPS_DIR / backup_name

        metadata = self._build_backup_metadata(backup_source, backup_name, timestamp)
        
        task_id = self.create_task_card(f"Backup: {backup_type} - {source_name}")
        self.update_task_card(task_id, log_message=f"Backing up: {backup_source}")
        self.update_task_card(task_id, log_message=f"Destination: {backup_dir}")
        self.update_task_card(task_id, log_message="Please wait, this may take a while...")
        
        self.backup_worker = BackupWorker(backup_source, backup_dir, 'backup', metadata)
        self.backup_worker.progress.connect(lambda msg: self.update_task_card(task_id, log_message=msg))
        # (no deleteLater here: the custom "finished" signal is emitted from inside run(), so deleting on it
        #  could destroy the QThread while it is still running. The next backup/restore releases the old one.)
        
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
        if self._backup_busy():
            return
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

        # newest first
        backups.sort(key=lambda b: str(b[1].get('timestamp', '')), reverse=True)

        backup_choices = []
        for backup_dir, metadata in backups:
            backup_type = metadata.get('backup_type', 'Unknown')
            source_name = metadata.get('source_name', backup_dir.name)
            timestamp = str(metadata.get('timestamp', 'Unknown'))
            try:
                when = datetime.strptime(timestamp, "%Y%m%d_%H%M%S").strftime("%d %b %Y  %H:%M")
            except ValueError:
                when = timestamp
            origin = metadata.get('origin')
            if not origin:
                tag = "OLD (manual or auto - not recorded)"
            elif origin.lower().startswith("auto"):
                reason = origin.split("-", 1)[1].strip() if "-" in origin else ""
                tag = f"AUTO ({reason})" if reason else "AUTO"
            else:
                tag = "MANUAL"
            display = f"{tag}   |   {source_name}   |   {backup_type}   |   {when}"
            backup_choices.append(display)

        choice, ok = QInputDialog.getItem(self, "Restore Backup",
                                        "Select backup to restore (newest first):\n"
                                        "MANUAL = made with the Backup button\n"
                                        "AUTO = made by a script before it changed your files",
                                        backup_choices, 0, False)
        
        if ok and choice:
            selected_index = backup_choices.index(choice)
            backup_dir, metadata = backups[selected_index]

            backup_type = metadata.get('backup_type', 'Unknown')
            source_name = metadata.get('source_name')
            
            if backup_type in ["Character Folder", "Mod"]:
                source_path = metadata.get('source_path')
                if source_path:
                    restore_dest = Path(source_path)
                else:
                    QMessageBox.warning(self, "Error", 
                        "Cannot determine restore location. Please navigate to the parent folder first.")
                    return
            elif backup_type == "Folder":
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

                def on_restore_finished(success, message, size_mb, 
                    task_id=task_id, source_name=source_name, 
                    backup_type=backup_type, restore_dest=restore_dest):
                    if success:
                        self.update_task_card(task_id, log_message=message, 
                                            status="success", status_message="Complete")

                        if backup_type == "Mod":
                            self._patch_master_ini_after_mod_restore(restore_dest, task_id)
                        
                        # NEW: Check if this is a character folder restore
                        if backup_type in ["Character Folder", "Folder"]:
                            installer_path = SCRIPTS_DIR / "auto_mod_installer.py"
                            
                            # Check if character exists in installer
                            if installer_path.exists():
                                try:
                                    with open(installer_path, 'r', encoding='utf-8') as f:
                                        content = f.read()
                                    
                                    # Check DEST_CHARACTER_FOLDERS
                                    char_name_normalized = source_name.lower().replace(" ", "").replace("_", "")
                                    
                                    # If NOT in installer, offer to re-add
                                    # registered = listed with either quote style (the old "or" nagged
                                    # about characters that were registered)
                                    if f"'{char_name_normalized}'" not in content and \
                                    f'"{char_name_normalized}"' not in content:
                                        
                                        reply = QMessageBox.question(
                                            self,
                                            "Character Not in Installer",
                                            f"The character '{source_name}' was restored but is NOT registered in auto_mod_installer.py.\n\n"
                                            f"This means mods won't be auto-installed to this folder.\n\n"
                                            f"Would you like to add it to the installer now?\n\n"
                                            f"(You can also do this manually later using 'Add New Character')",
                                            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                                            QMessageBox.StandardButton.Yes
                                        )
                                        
                                        if reply == QMessageBox.StandardButton.Yes:
                                            # Open Add Character dialog pre-filled
                                            self.open_add_character_dialog_prefilled(
                                                char_name=char_name_normalized,
                                                folder_path=restore_dest
                                            )
                                
                                except Exception as e:
                                    self.update_task_card(task_id, 
                                                        log_message=f"⚠️ Could not check installer: {e}")
                        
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
        # IMMEDIATE SAFETY CHECK #1: Installation state
        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                            "Cannot run scripts while installation is in progress.\n"
                            "Please wait for the installation to complete.")
            return
        
        # IMMEDIATE SAFETY CHECK #2: Already running
        if hasattr(self, 'script_runner') and self.script_runner and self.script_runner.isRunning():
            QMessageBox.warning(
                self, 
                "Script Already Running", 
                "A script is already running. Please wait for it to complete "
                "or use the '⛔ Kill Script' button to stop it first."
            )
            return
        
        # CRITICAL: Add this safety check for randomizer.py
        if script_name == "randomizer.py":
            print("🔍 SAFETY CHECK: Randomizer second run detected")
            
            # Check if this is second run by looking for backup files
            if self.current_browse_path:
                backup_count = len(list(self.current_browse_path.glob("*/randomizer_backup_*.txt")))
                print(f"🔍 Found {backup_count} existing backups")
                
                if backup_count > 0:
                    reply = QMessageBox.question(
                        self,
                        "⚠️ Backups Detected",
                        f"Found {backup_count} existing randomizer backup(s).\n\n"
                        "This indicates the randomizer has been run before.\n\n"
                        "Do you want to:\n"
                        "• YES: Re-randomize (safe, backups won't be overwritten)\n"
                        "• NO: Cancel and check logs",
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.Yes
                    )
                    
                    if reply != QMessageBox.StandardButton.Yes:
                        print("❌ User cancelled second randomization")
                        return
                    else:
                        print("✅ User confirmed second randomization")
        
        # Rest of your existing run_script code...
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

        if script_name != "KEY.PY" and not self.current_browse_path and not self.selected_mod_path:
            # Without a folder these scripts would run on the manager's own scripts/ directory
            # (Enable/Disable would rename folders there).
            QMessageBox.warning(self, "No Folder", "Choose your skin mods folder first (Scripts › Tools › Set up folders).")
            return

        if script_name == "KEY.PY" and self.selected_mod_path:
            args = [str(self.selected_mod_path)]
            working_dir = self.selected_mod_path
            task_description = f"Key Editor → {self.selected_mod_path.name}"

        elif script_name in ["change_priority_for_all_V2.py", "find_priority.py", "All_Orfix_nodress.py", "Leak_Check.py"] and self.selected_mod_path:
            args = [str(self.selected_mod_path)]
            working_dir = self.selected_mod_path
            task_description = f"{script_name} → {self.selected_mod_path.name}"
            
            if script_name == "find_priority.py":
                args.append("0")

        elif self.is_in_subfolder and self.current_browse_path:
            args = [str(self.current_browse_path)]
            working_dir = self.current_browse_path
            task_description = f"{script_name} in {self.current_browse_path.name}"

        elif self.current_browse_path:
            args = [str(self.current_browse_path)]
            working_dir = self.current_browse_path
            task_description = f"{script_name} in {self.current_browse_path.name}"
        
        task_id = self.create_task_card(task_description)

        if hasattr(self, 'kill_script_btn'):
            self.kill_script_btn.setVisible(True)

        is_find_priority = script_name == "find_priority.py"
        is_leak_check = script_name == "Leak_Check.py"
        priority_results = []
        leak_check_results = []

        self.script_runner = ScriptRunner(script_path, None, working_dir, *args)

        def handle_output(msg):
            if is_find_priority:
                # Log welcome and input prompt
                if "Welcome!" in msg:
                    self.update_task_card(task_id, log_message="Welcome! 😊\nEnter the priority number to find or 0 to print all priority numbers:")
                # Log when using command-line priority
                elif "Using priority:" in msg:
                    self.update_task_card(task_id, log_message=msg)
                # Log scanning progress
                elif "Scanning folder:" in msg or "Looking for priority:" in msg:
                    self.update_task_card(task_id, log_message=msg)
                # Log scan completion
                elif "Scanned" in msg and "INI files" in msg:
                    self.update_task_card(task_id, log_message=msg)
                # Log found count
                elif "Found" in msg and "INI file(s)" in msg:
                    self.update_task_card(task_id, log_message=msg)
                # Capture priority results for final formatting
                elif "Priority:" in msg or "Path:" in msg:
                    priority_results.append(msg)
                # Log warnings/errors immediately
                elif "⚠" in msg or "❌" in msg or "Error" in msg or "[Output contains unsupported characters]" in msg:
                    self.update_task_card(task_id, log_message=msg)
            elif is_leak_check:
                leak_check_results.append(msg)
            else:
                # For other scripts, log progress messages
                if "Processed" in msg or "Scanned" in msg or "Found" in msg:
                    self.update_task_card(task_id, log_message=msg)
                else:
                    self.update_task_card(task_id, log_message=msg)
        
        def on_script_finished():
            if hasattr(self, 'kill_script_btn'):
                self.kill_script_btn.setVisible(False)
            exit_code = self.script_runner.process.returncode if self.script_runner and self.script_runner.process else 0
            
            # Handle leak check FIRST (works for both exit code 0 and 1)
            if is_leak_check:
                if leak_check_results:
                    full_output = "\n".join(leak_check_results)
                    # Don't duplicate output if already logged line by line
                    # self.update_task_card(task_id, log_message=full_output)
                    
                    if exit_code == 0:
                        if "look good" in full_output.lower() or "no issues" in full_output.lower():
                            self.update_task_card(task_id,
                                                log_message="ALL INI LOOKS GOOD ✅", 
                                                status="success",
                                                status_message="No issues found ✅")
                        else:
                            # exit 0 without the all-clear line: show what the check printed instead of a false "good"
                            self.update_task_card(task_id,
                                                log_message=full_output,
                                                status="warning",
                                                status_message="Check complete - review output")
                    elif exit_code == 1:
                        # Exit code 1 means issues were found (this is expected behavior)
                        self.update_task_card(task_id,
                                            log_message=full_output,
                                            status="warning",
                                            status_message="Issues found ⚠️")
                    else:
                        # Any other exit code is an actual error
                        self.update_task_card(task_id,
                                            status="failed",
                                            status_message=f"Error (code {exit_code})")
                else:
                    self.update_task_card(task_id, 
                                        log_message="No output from leak check",
                                        status="warning",
                                        status_message="No output")
            
            # Handle other scripts
            elif exit_code == 0:
                if is_find_priority and priority_results:
                    formatted_lines = []
                    current_priority = None
                    
                    for line in priority_results:
                        if "Priority:" in line:
                            if current_priority is not None:
                                formatted_lines.append("")
                            current_priority = line.split("Priority:")[1].strip()
                            formatted_lines.append(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                            formatted_lines.append(f"🔢 Priority: {current_priority}")
                        elif "Path:" in line:
                            path = line.split("Path:")[1].strip()
                            folder_name = Path(path).parent.name
                            file_name = Path(path).name
                            formatted_lines.append(f"📁 {folder_name} → {file_name}")
                    
                    formatted_results = "\n".join(formatted_lines)
                    priority_count = len([r for r in priority_results if 'Priority:' in r])
                    
                    self.update_task_card(task_id, 
                                        log_message=formatted_results,
                                        status="success",
                                        status_message=f"Found {priority_count} priorities")
                else:
                    self.update_task_card(task_id, 
                                        log_message="Completed successfully",
                                        status="success",
                                        status_message="Complete")
            else:
                # Non-zero exit code for non-leak-check scripts
                self.update_task_card(task_id,
                                    log_message=f"Exited with exit code {exit_code}",
                                    status="failed",
                                    status_message=f"Failed (code {exit_code})")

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

    def on_randomizer_toggled(self, checked):
        self.randomizer_toggle.blockSignals(True)
        is_active = self.check_randomizer_active()
        if checked != is_active:
            self.run_randomizer_internal(restore=is_active)  # if active→restore, if not→randomize
        else:
            self.randomizer_toggle.setChecked(is_active)
        self.randomizer_toggle.blockSignals(False)

    def check_randomizer_active(self):
        """Check if randomizer is currently active (backups exist)"""
        if not self.current_browse_path:
            return False
        
        try:
            backup_count = len(list(self.current_browse_path.glob("*/randomizer_backup_*.ini.txt")))
            return backup_count > 0
        except:
            return False

    def run_randomizer_internal(self, restore=False):
        # same safety checks as run_script(): replacing a running ScriptRunner destroyed its thread mid-run
        if self.is_installing or _thread_running(getattr(self, 'script_runner', None)):
            QMessageBox.warning(self, "Busy", "Please wait for the running script or installation to finish.")
            self.update_randomizer_button_state()
            return
        if not self.current_browse_path:
            QMessageBox.warning(self, "No Folder", "Open your mod folder first.")
            self.update_randomizer_button_state()
            return

        script_path = SCRIPTS_DIR / "randomizer.py"
        
        if not script_path.exists():
            QMessageBox.warning(self, "Error", "randomizer.py not found")
            return
        
        action = "Restore Randomizer Backups" if restore else "Enable Randomizer"

        task_id = self.create_task_card(f"{action} in {self.current_browse_path.name}")

        args = [str(self.current_browse_path)]
        if restore:
            args.append("restore")

        self.script_runner = ScriptRunner(script_path, None, self.current_browse_path, *args)
        
        def handle_output(msg):
            self.update_task_card(task_id, log_message=msg)
        
        def on_finished():
            try:
                exit_code = 0
                if self.script_runner and self.script_runner.process:
                    exit_code = self.script_runner.process.returncode or 0
                
                if exit_code == 0:
                    status_msg = "Restored" if restore else "Enabled"
                    log_msg = "All backups restored successfully" if restore else "Randomizer enabled successfully"
                    self.update_task_card(task_id, log_message=log_msg, status="success", status_message=status_msg)
                else:
                    self.update_task_card(task_id,
                                        log_message=f"{'Restore' if restore else 'Randomizer'} failed (exit code {exit_code})",
                                        status="failed",
                                        status_message="Failed")
                
                self.update_randomizer_button_state()
                self.selected_mod_path = None
                self.selected_card = None
                if self.current_browse_path and self.current_browse_path.exists():
                    self.load_folder(self.current_browse_path, is_parent=not self.is_in_subfolder)

            except Exception as e:
                import traceback
                print("=" * 60)
                print("CRASH in on_finished:")
                traceback.print_exc()
                print("=" * 60)
        
        self.script_runner.output.connect(handle_output)
        self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        self.script_runner.finished.connect(on_finished)

        self.randomizer_toggle.blockSignals(True)
        self.randomizer_toggle.set_state("randomizing")
        self.randomizer_toggle.blockSignals(False)

        status_text = "Restoring..." if restore else "Randomizing..."
        self.randomizer_status.setText(status_text)
        self.randomizer_status.setStyleSheet("font-size: 9pt; color: #f0a84a;")
        self.randomizer_title.setStyleSheet("font-weight: 600;")

        self.script_runner.start()

    def update_randomizer_button_state(self):
        if not hasattr(self, 'randomizer_toggle'):
            return
        
        is_active = self.check_randomizer_active()
        
        self.randomizer_toggle.blockSignals(True)
        self.randomizer_toggle.set_state("on" if is_active else "off")
        self.randomizer_toggle.blockSignals(False)
        
        if is_active:
            self.randomizer_status.setText("Active")
            self.randomizer_status.setStyleSheet("font-size: 9pt; color: #4cc38a;")
            self.randomizer_title.setStyleSheet("font-weight: 600;")
        else:
            self.randomizer_status.setText("Inactive")
            self.randomizer_status.setStyleSheet("font-size: 9pt;")
            self.randomizer_title.setStyleSheet("font-weight: 600;")
        
    def run_ALL_ORFIX_script(self):
        """Handle ALL_ORFIX_Mod.py - automatic at depth 3, manual at depth 2"""

        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                            "Cannot run scripts while installation is in progress.\n"
                            "Please wait for the installation to complete.")
            return

        if _thread_running(getattr(self, 'script_runner', None)):
            QMessageBox.warning(self, "Script Running",
                            "Another script is already running. Please wait for it to complete.")
            return

        # Determine if we need priority input (depth 2) or not (depth 3)
        show_priority = not bool(self.selected_mod_path)
        
        choice_dialog = ORFixChoiceDialog(self, show_priority_input=show_priority)
        if choice_dialog.exec() != QDialog.DialogCode.Accepted or not choice_dialog.selected_fix:
            return
        
        fix_type = choice_dialog.selected_fix

        if self.selected_mod_path:
            from scripts import master_ini as mi
            character_folder = mi.char_dir_of(self.selected_mod_path) or self.selected_mod_path.parent
            mod_top = character_folder / self.selected_mod_path.relative_to(character_folder).parts[0] \
                if self.selected_mod_path != character_folder else self.selected_mod_path
            master = mi.find_master(character_folder)
            ns = mi.namespace(mi.read_text(master)) if master else None
            slots = sorted(mi.mod_slots(mod_top, ns)) if ns else []
            mod_priority = ", ".join(map(str, slots)) if slots else "none"

            mod_name = self.selected_mod_path.name
            char_name = character_folder.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Mod FIX",
                f"Are you sure you want to Apply {fix_type} Fix?\n\n"
                f"Mod: {mod_name}\n"
                f"Character: {char_name}\n"
                f"Slot: {mod_priority}\n"
                f"Fix Type: {fix_type}\n\n"
                f"Path: {mod_top}\n\n"
                f"This will:\n"
                f"  • Update the INI\n\n"
                f"The Backup will be created in the backup folder!",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return     

            try:
                # synchronous: the old async create_backup() let the fix edit the INIs while they were
                # still being copied, so the "backup" could already contain the fixed files
                self._create_backup_sync(self.selected_mod_path, origin="Auto - before ORFix")
            except Exception as e:
                reply2 = QMessageBox.question(self, "Backup Failed", 
                                f"Failed to create backup: {e}\n\nContinue anyway?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply2 != QMessageBox.StandardButton.Yes:
                    return
                
            script_path = SCRIPTS_DIR / "All_Orfix_nodress.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "All_Orfix not found")
                return
            
            task_id = self.create_task_card(f"Fix Mod ({fix_type}): {mod_name}")
            self.update_task_card(task_id, log_message=f"Fixing mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Character folder: {char_name}")
            self.update_task_card(task_id, log_message=f"Priority: {mod_priority}")
            self.update_task_card(task_id, log_message=f"Fix Type: {fix_type}")

            self.script_runner = ScriptRunner(script_path, None, character_folder,
                                            str(mod_top), "0", fix_type)

            priority_sent = False
            confirm_sent = False
            
            def handle_output(msg):
                nonlocal priority_sent, confirm_sent
                self.update_task_card(task_id, log_message=msg)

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
                if hasattr(self, 'kill_script_btn'):
                    self.kill_script_btn.setVisible(False)
                exit_code = self.script_runner.process.returncode if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message=f"Mod '{mod_name}' Fixed successfully with {fix_type}",
                                        status="success",
                                        status_message="Fixed")

                    self.selected_mod_path = None
                    self.selected_card = None

                    if character_folder.exists():
                        self.load_folder(character_folder, is_parent=False)
                    else:
                        self.browser_back()
                    
                    self.log_terminal(f"✓ Fixed ({fix_type}): {mod_name}")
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
            
            # Get priorities from dialog
            priorities = choice_dialog.priority_input
            
            if not priorities:
                return
            
            # Create task
            task_id = self.create_task_card(f"Fix Mod ({fix_type})")
            self.update_task_card(task_id, log_message=f"Running {fix_type} in: {self.current_browse_path.name}")
            
            if len(priorities) > 1:
                self.update_task_card(task_id, 
                                    log_message=f"📋 Queue: {len(priorities)} mod(s) to fix: {', '.join(priorities)}")
            else:
                self.update_task_card(task_id, 
                                    log_message=f"Priority: {priorities[0]}")

            # Back up BEFORE the fix starts (the old code copied while the script was already editing, and found
            # the mod folder by splitting the log line on "to", which broke for names like "Stockings").
            try:
                targets = self._mod_folders_for_priorities(self.current_browse_path, priorities)
            except Exception as e:
                targets = [self.current_browse_path]
                self.update_task_card(task_id, log_message=f"⚠️ Could not match priorities ({e}); backing up whole folder")
            if not targets:
                self.update_task_card(task_id, log_message="⚠️ No mod found with those priorities", status="warning",
                                      status_message="Nothing to fix")
                return
            for target in targets:
                try:
                    self._create_backup_sync(target, task_id, origin="Auto - before ORFix")
                except Exception as e:
                    reply2 = QMessageBox.question(self, "Backup Failed",
                                    f"Failed to back up {target.name}: {e}\n\nContinue anyway?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                    if reply2 != QMessageBox.StandardButton.Yes:
                        self.update_task_card(task_id, log_message="Cancelled", status="warning", status_message="Cancelled")
                        return

            # Store fix queue at instance level
            self._fix_queue = priorities
            self._fix_index = 0
            self._fix_task_id = task_id
            self._fix_folder = self.current_browse_path
            self._fix_type = fix_type

            # Start processing
            self._start_next_fix()
    
    def run_smart_ini_texture_fixer(self):
        # Safety check - ensure we're not in a bad state
        if not hasattr(self, 'theme_manager') or not self.theme_manager:
            QMessageBox.critical(self, "Error", "Application not fully initialized")
            return
        
        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                            "Cannot run scripts while installation is in progress.\n"
                            "Please wait for the installation to complete.")
            return
        
        # Prevent concurrent texture fixer operations
        if hasattr(self, 'script_runner') and self.script_runner and self.script_runner.isRunning():
            QMessageBox.warning(self, "Script Running", 
                            "Another script is already running. Please wait for it to complete.")
            return

        # Depth 3: Selected mod
        if self.selected_mod_path:
            character_folder = self.selected_mod_path.parent
            mod_name = self.selected_mod_path.name
            char_name = character_folder.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Texture Slot Fix",
                f"Apply Smart Texture Fixer to this mod?\n\n"
                f"Mod: {mod_name}\n"
                f"Character: {char_name}\n\n"
                f"Path: {self.selected_mod_path}\n\n"
                f"This will:\n"
                f"  • Create a backup of the mod\n"
                f"  • Fix texture slot assignments (ps-t0/ps-t1)\n"
                f"  • Fix FaceHeadDiffuse sections\n"
                f"  • Fix CommandListReflectionTexture\n"
                f"  • Only modify files that need fixing\n\n"
                f"The backup will be created in the backup folder!",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return

            task_id = self.create_task_card(f"Texture Fixer: {mod_name}")
            self.update_task_card(task_id, log_message=f"Applying texture fixer to: {mod_name}")
            self.update_task_card(task_id, log_message=f"Character folder: {char_name}")

            # Create backup before running
            try:
                # Use synchronous backup for texture fixer
                self._create_backup_sync(self.selected_mod_path, task_id, origin="Auto - before Texture Fixer")
            except Exception as e:
                reply2 = QMessageBox.question(self, "Backup Failed", 
                                f"Failed to create backup: {e}\n\nContinue anyway?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply2 != QMessageBox.StandardButton.Yes:
                    return
            
            script_path = SCRIPTS_DIR / "smart_ini_texture_fixer.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "smart_ini_texture_fixer.py not found")
                return
            
            self.update_task_card(task_id, log_message=f"This will fix texture slot assignments")

            # Clean up any existing script runner
            self._cleanup_script_runner()
            
            self.script_runner = ScriptRunner(script_path, None, self.selected_mod_path)
            
            # Store reference to prevent garbage collection issues
            self._current_task_id = task_id
            
            def handle_output(msg):
                try:
                    if hasattr(self, '_current_task_id'):
                        self.update_task_card(self._current_task_id, log_message=msg)
                        QApplication.processEvents()
                except RuntimeError:
                    pass
            
            def handle_error(msg):
                try:
                    if hasattr(self, '_current_task_id'):
                        self.update_task_card(self._current_task_id, log_message=f"ERROR: {msg}")
                except RuntimeError:
                    pass
            
            self.script_runner.output.connect(handle_output)
            self.script_runner.error.connect(handle_error)
            
            def on_fixer_finished():
                try:
                    if hasattr(self, 'kill_script_btn'):
                        self.kill_script_btn.setVisible(False)
                    exit_code = self.script_runner.process.returncode if self.script_runner and self.script_runner.process else 0
                    
                    if exit_code == 0:
                        if hasattr(self, '_current_task_id'):
                            self.update_task_card(self._current_task_id, 
                                                log_message=f"Texture fixer completed for '{mod_name}'",
                                                status="success",
                                                status_message="Fixed")
                        
                        # Refresh view
                        if character_folder.exists():
                            QTimer.singleShot(500, lambda: self.load_folder(character_folder, is_parent=False))
                        
                        self.log_terminal(f"✓ Texture Fixer Applied: {mod_name}\nFor more detailed view see above task card!")
                    else:
                        if hasattr(self, '_current_task_id'):
                            self.update_task_card(self._current_task_id,
                                                log_message=f"Failed to apply texture fixer (exit code {exit_code})",
                                                status="failed",
                                                status_message="Failed")
                        QMessageBox.critical(self, "Fixer Failed", 
                                        f"Failed to apply texture fixer to '{mod_name}'\nCheck the task log for details.")
                except RuntimeError:
                    pass
                finally:
                    # Clean up
                    self._cleanup_script_runner()
                    if hasattr(self, '_current_task_id'):
                        delattr(self, '_current_task_id')
            
            self.script_runner.finished.connect(on_fixer_finished)
            self.script_runner.start()

        # Depth 2: Character folder
        else:
            if not self.current_browse_path:
                QMessageBox.warning(self, "Error", "No character folder selected")
                return
            
            char_name = self.current_browse_path.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Texture Slot Fix (All Mods)",
                f"Apply Smart Texture Fixer to ALL mods in this character folder?\n\n"
                f"Character: {char_name}\n"
                f"Path: {self.current_browse_path}\n\n"
                f"This will:\n"
                f"  • Create a backup of the entire character folder\n"
                f"  • Scan all mod subfolders recursively\n"
                f"  • Fix texture slot assignments where needed\n"
                f"  • Fix FaceHeadDiffuse sections\n"
                f"  • Fix CommandListReflectionTexture\n"
                f"  • Skip files that are already correct\n\n"
                f"The backup will be created in the backup folder!",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                return

            task_id = self.create_task_card(f"Texture Fixer (All): {char_name}")
            self.update_task_card(task_id, log_message=f"Applying texture fixer to all mods in: {char_name}")

            # Create backup before running
            try:
                self._create_backup_sync(self.current_browse_path, task_id, origin="Auto - before Texture Fixer")
            except Exception as e:
                reply2 = QMessageBox.question(self, "Backup Failed", 
                                f"Failed to create backup: {e}\n\nContinue anyway?",
                                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
                if reply2 != QMessageBox.StandardButton.Yes:
                    return
            
            script_path = SCRIPTS_DIR / "smart_ini_texture_fixer.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "smart_ini_texture_fixer.py not found")
                return
            
            self.update_task_card(task_id, log_message=f"Scanning all subfolders...")
            self.update_task_card(task_id, log_message=f"This may take a while depending on the number of mods")

            # Clean up any existing script runner
            self._cleanup_script_runner()
            
            self.script_runner = ScriptRunner(script_path, None, self.current_browse_path)
            
            self._current_task_id = task_id
            
            def handle_output(msg):
                try:
                    if hasattr(self, '_current_task_id'):
                        self.update_task_card(self._current_task_id, log_message=msg)
                        QApplication.processEvents()
                except RuntimeError:
                    pass
            
            def handle_error(msg):
                try:
                    if hasattr(self, '_current_task_id'):
                        self.update_task_card(self._current_task_id, log_message=f"ERROR: {msg}")
                except RuntimeError:
                    pass
            
            self.script_runner.output.connect(handle_output)
            self.script_runner.error.connect(handle_error)
            
            def on_fixer_all_finished():
                try:
                    if hasattr(self, 'kill_script_btn'):
                        self.kill_script_btn.setVisible(False)
                    exit_code = self.script_runner.process.returncode if self.script_runner and self.script_runner.process else 0
                    
                    if exit_code == 0:
                        if hasattr(self, '_current_task_id'):
                            self.update_task_card(self._current_task_id, 
                                                log_message=f"Texture fixer completed for all mods in '{char_name}'",
                                                status="success",
                                                status_message="Complete")
                        
                        # Refresh view
                        if self.current_browse_path and self.current_browse_path.exists():
                            QTimer.singleShot(500, lambda: self.load_folder(self.current_browse_path, is_parent=False))
                        
                        self.log_terminal(f"✓ Texture Fixer Applied to All: {char_name}\nFor more detailed view see above task card!")
                    else:
                        if hasattr(self, '_current_task_id'):
                            self.update_task_card(self._current_task_id,
                                                log_message=f"Process exited with code {exit_code}",
                                                status="warning" if exit_code == 0 else "failed",
                                                status_message="Complete" if exit_code == 0 else "Failed")
                except RuntimeError:
                    pass
                finally:
                    self._cleanup_script_runner()
                    if hasattr(self, '_current_task_id'):
                        delattr(self, '_current_task_id')
            
            self.script_runner.finished.connect(on_fixer_all_finished)
            self.script_runner.start()

    def _cleanup_script_runner(self):
        if hasattr(self, 'script_runner') and self.script_runner:
            try:
                # Disconnect all signals FIRST
                try:
                    self.script_runner.output.disconnect()
                except (RuntimeError, TypeError):
                    pass
                try:
                    self.script_runner.error.disconnect()
                except (RuntimeError, TypeError):
                    pass
                try:
                    self.script_runner.finished.disconnect()
                except (RuntimeError, TypeError):
                    pass
                try:
                    if hasattr(self.script_runner, 'folder_detected'):
                        self.script_runner.folder_detected.disconnect()
                except (RuntimeError, TypeError):
                    pass
            except:
                pass
            
            # Call cleanup to stop process
            try:
                self.script_runner.cleanup()
            except (RuntimeError, AttributeError):
                pass
            
            # Wait for thread to finish
            try:
                if self.script_runner.isRunning():
                    self.script_runner.quit()
                    if not self.script_runner.wait(3000):
                        self.script_runner.terminate()
                        self.script_runner.wait(1000)
            except (RuntimeError, AttributeError):
                pass
            
            # Schedule deletion
            try:
                self.script_runner.deleteLater()
            except (RuntimeError, AttributeError):
                pass
            
            self.script_runner = None
            
            # Force cleanup
            import gc
            gc.collect()
            
            # Small delay to ensure cleanup completes
            QApplication.processEvents()
            QThread.msleep(50)

    def _create_backup_sync(self, source_path, parent_task_id=None, origin="Auto"):
        from datetime import datetime
        import json

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        source_name = source_path.name
        backup_name = f"backup_{source_name}_{timestamp}"
        backup_dir = BACKUPS_DIR / backup_name

        metadata = self._build_backup_metadata(source_path, backup_name, timestamp, origin)
        
        # Create backup task card or log to parent
        if parent_task_id:
            self.update_task_card(parent_task_id, log_message="━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            self.update_task_card(parent_task_id, log_message=f"💾 Creating Backup: {source_name}")
            self.update_task_card(parent_task_id, log_message=f"Destination: {backup_dir}")
        else:
            backup_task_id = self.create_task_card(f"Backup: {source_name}")
            self.update_task_card(backup_task_id, log_message=f"Backing up: {source_path}")
            self.update_task_card(backup_task_id, log_message=f"Destination: {backup_dir}")
        
        # Create backup
        try:
            backup_dir.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(str(source_path), str(backup_dir), dirs_exist_ok=True)
            
            # Save metadata
            metadata_file = backup_dir.parent / f"{backup_dir.name}_metadata.json"
            with open(metadata_file, 'w') as f:
                json.dump(metadata, f, indent=4)
            
            # Calculate size
            backup_size = sum(f.stat().st_size for f in backup_dir.rglob('*') if f.is_file())
            size_mb = backup_size / (1024 * 1024)
            
            if parent_task_id:
                self.update_task_card(parent_task_id, log_message=f"✅ Backup complete! Size: {size_mb:.2f} MB")
                self.update_task_card(parent_task_id, log_message="━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            else:
                self.update_task_card(backup_task_id, 
                                    log_message=f"Backup size: {size_mb:.2f} MB",
                                    status="success",
                                    status_message=f"Complete ({size_mb:.1f} MB)")
            
            self.log_terminal(f"✓ Backup created: {backup_name} ({size_mb:.2f} MB)")
            
        except Exception as e:
            error_msg = f"Backup failed: {e}"
            if parent_task_id:
                self.update_task_card(parent_task_id, log_message=f"⚠️ {error_msg}")
            else:
                self.update_task_card(backup_task_id, 
                                    log_message=error_msg,
                                    status="failed",
                                    status_message="Backup failed")
            raise
    def open_master_ini(self):
        """Open the master INI file of the selected mod"""
        if not self.selected_mod_path:
            QMessageBox.warning(self, "No Mod Selected", "Please select a mod first")
            return

        master_ini = None
        
        try:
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

            for ini_file in ini_files:
                try:
                    with open(ini_file, 'r', encoding='utf-8', errors='surrogateescape') as f:
                        for line in f:
                            if line.strip().lower().startswith("; merged mod"):
                                master_ini = ini_file
                                break
                    if master_ini:
                        break
                except Exception:
                    continue

            if not master_ini and ini_files:
                master_ini = ini_files[0]
            
            if not master_ini:
                QMessageBox.warning(self, "No INI Found", 
                                  f"No valid INI file found in:\n{self.selected_mod_path}")
                return
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error searching for INI files:\n{e}")
            return

        task_id = self.create_task_card(f"Open INI: {self.selected_mod_path.name}", focus=False)
        self.update_task_card(task_id, log_message=f"Opening: {master_ini.name}")
        self.update_task_card(task_id, log_message=f"Path: {master_ini}")
        
        try:
            if sys.platform == 'win32':
                os.startfile(str(master_ini))
            elif sys.platform == 'darwin':
                subprocess.run(['open', str(master_ini)])
            else:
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
        """Handle Delete_Mod.py - supports multiple priority deletion"""

        if _thread_running(getattr(self, 'script_runner', None)):
            QMessageBox.warning(self, "Script Running",
                            "Another script is already running. Please wait for it to complete.")
            return

        if self.is_installing:
            QMessageBox.warning(self, "Installation In Progress", 
                            "Cannot run scripts while installation is in progress.\n"
                            "Please wait for the installation to complete.")
            return

        if self.selected_mod_path:
            from scripts import master_ini as mi
            character_folder = mi.char_dir_of(self.selected_mod_path) or self.selected_mod_path.parent
            mod_top = character_folder / self.selected_mod_path.relative_to(character_folder).parts[0] \
                if self.selected_mod_path != character_folder else self.selected_mod_path
            master = mi.find_master(character_folder)
            ns = mi.namespace(mi.read_text(master)) if master else None
            slots = sorted(mi.mod_slots(mod_top, ns)) if ns else []
            mod_priority = ", ".join(map(str, slots)) if slots else "none"

            mod_name = self.selected_mod_path.name
            char_name = character_folder.name
            
            reply = QMessageBox.question(
                self, 
                "Confirm Mod Deletion",
                f"Are you sure you want to delete this mod?\n\n"
                f"Mod: {mod_name}\n"
                f"Character: {char_name}\n"
                f"Slot: {mod_priority}\n\n"
                f"Path: {mod_top}\n\n"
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

            script_path = SCRIPTS_DIR / "Delete_Mod.py"
            if not script_path.exists():
                QMessageBox.warning(self, "Error", "Delete_Mod.py not found")
                return
            
            task_id = self.create_task_card(f"Delete Mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Deleting mod: {mod_name}")
            self.update_task_card(task_id, log_message=f"Character folder: {char_name}")
            self.update_task_card(task_id, log_message=f"Slot: {mod_priority}")

            self.script_runner = ScriptRunner(script_path, None, character_folder, str(character_folder),
                                              "--mod", str(mod_top))

            priority_sent = False
            confirm_sent = False
            
            def handle_output(msg):
                nonlocal priority_sent, confirm_sent
                self.update_task_card(task_id, log_message=msg)

                if "Enter the Mod index to remove" in msg and not priority_sent:
                    priority_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input(str(mod_priority)))
                    self.update_task_card(task_id, log_message=f"Auto-input: {mod_priority}")

                elif "Do you want to delete" in msg and not confirm_sent:
                    confirm_sent = True
                    QTimer.singleShot(100, lambda: self.script_runner.write_input("y"))
                    self.update_task_card(task_id, log_message="Auto-input: y (confirmed)")
            
            self.script_runner.output.connect(handle_output)
            self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
            
            def on_delete_finished():
                if hasattr(self, 'kill_script_btn'):
                    self.kill_script_btn.setVisible(False)
                exit_code = self.script_runner.process.returncode if self.script_runner.process else 0
                if exit_code == 0:
                    self.update_task_card(task_id, 
                                        log_message=f"Mod '{mod_name}' deleted successfully",
                                        status="success",
                                        status_message="Deleted")

                    self.selected_mod_path = None
                    self.selected_card = None

                    if character_folder.exists():
                        self.load_folder(character_folder, is_parent=False)
                    else:
                        self.browser_back()
                    
                    self.log_terminal(f"✓ Deleted: {mod_name}")
                else:
                    self.update_task_card(task_id,
                                        log_message=f"Failed to delete mod (exit code {exit_code})",
                                        status="failed",
                                        status_message="Failed")
                    QMessageBox.critical(self, "Deletion Failed", 
                                    f"Failed to delete mod '{mod_name}'\nCheck the task log for details.")
            
            self.script_runner.finished.connect(on_delete_finished)
            self.script_runner.start()

        # Depth 2: Character folder - Multiple deletion mode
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
            self.update_task_card(task_id, log_message="💡 TIP: You can enter multiple priorities separated by commas")
            self.update_task_card(task_id, log_message="Example: 1,5,9 to delete priorities 1, 5, and 9")
            self.update_task_card(task_id, log_message="Please enter priority number(s) when prompted...")

            # Store deletion queue at instance level to persist across script restarts
            self._deletion_queue = []
            self._deletion_index = 0
            self._deletion_task_id = task_id
            self._deletion_folder = self.current_browse_path

            self._start_next_deletion()

    def open_add_character_dialog(self):
        """Open dialog to add a new character"""

        installer_path = SCRIPTS_DIR / "auto_mod_installer.py"
        
        if not installer_path.exists():
            QMessageBox.warning(
                self,
                "Installer Not Found",
                f"auto_mod_installer.py not found at:\n{installer_path}\n\n"
                "Please ensure the installer script exists in the scripts folder."
            )
            return

        theme = self.theme_manager.get_theme_data(self.current_theme)

        success = show_add_character_dialog(
            parent=self,
            installer_path=installer_path,
            game_dir=self.game_dir,
            theme=theme,
            save_category=self._save_new_character_category
        )
        
        if success:
            self.log_terminal("✓ New character added to mod system")

            if self.current_browse_path == self.game_dir:
                self.refresh_current_folder()
    
    def open_add_character_dialog_prefilled(self, char_name=None, folder_path=None):
        """Open Add Character dialog with pre-filled information"""
        installer_path = SCRIPTS_DIR / "auto_mod_installer.py"
        
        if not installer_path.exists():
            QMessageBox.warning(
                self,
                "Installer Not Found",
                f"auto_mod_installer.py not found at:\n{installer_path}"
            )
            return
        
        theme = self.theme_manager.get_theme_data(self.current_theme)
        
        # Import the dialog
        from scripts.add_character_dialog import AddCharacterDialog
        
        dialog = AddCharacterDialog(
            parent=self,
            installer_path=installer_path,
            game_dir=self.game_dir,
            theme=theme,
            save_category=self._save_new_character_category
        )
        
        # Pre-fill the character name if provided
        if char_name:
            dialog.char_name_input.setText(char_name)
            # Trigger the auto-fill for alias
            dialog.on_char_name_changed(char_name)
        
        # Show dialog
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self.log_terminal(f"✓ Restored character '{char_name}' added back to mod system")
            
            # Refresh folder browser
            if self.current_browse_path == self.game_dir:
                self.refresh_current_folder()

    def open_remove_character_dialog(self):
        """Open dialog to remove a character"""
        # Find auto_mod_installer.py path
        installer_path = SCRIPTS_DIR / "auto_mod_installer.py"
        
        if not installer_path.exists():
            QMessageBox.warning(
                self,
                "Installer Not Found",
                f"auto_mod_installer.py not found at:\n{installer_path}\n\n"
                "Please ensure the installer script exists in the scripts folder."
            )
            return
        
        # Get current theme
        theme = self.theme_manager.get_theme_data(self.current_theme)
        
        # Show dialog
        success = show_remove_character_dialog(
            parent=self,
            installer_path=installer_path,
            game_dir=self.game_dir,  # Your game directory
            theme=theme
        )
        
        if success:
            self.log_terminal("✓ Character removed from mod system")
            
            # Refresh folder browser if we're at the game directory
            if self.current_browse_path == self.game_dir:
                self.refresh_current_folder()

    def _cleanup_deletion_state(self):
        for attr in ('_deletion_queue', '_deletion_index', '_deletion_task_id', '_deletion_folder'):
            if hasattr(self, attr):
                delattr(self, attr)

    def _cleanup_fix_state(self):
        for attr in ('_fix_queue', '_fix_index', '_fix_task_id', '_fix_folder', '_fix_type'):
            if hasattr(self, attr):
                delattr(self, attr)

    def _start_next_deletion(self):
        """Internal method to handle sequential deletions"""
        if not hasattr(self, '_deletion_queue') or not hasattr(self, '_deletion_task_id'):
            return
        
        task_id = self._deletion_task_id
        
        # Check if queue is exhausted
        if hasattr(self, '_deletion_queue') and hasattr(self, '_deletion_index') and \
   self._deletion_queue and self._deletion_index >= len(self._deletion_queue):  
            total = len(self._deletion_queue)
            self.update_task_card(task_id, 
                                log_message=f"✅ All deletions complete!",
                                status="success",
                                status_message=f"Deleted {total} mod(s)")
            
            if hasattr(self, '_deletion_folder') and self._deletion_folder and self._deletion_folder.exists():
                self.load_folder(self._deletion_folder, is_parent=False)
            
            # Cleanup
            delattr(self, '_deletion_queue')
            delattr(self, '_deletion_index')
            delattr(self, '_deletion_task_id')
            delattr(self, '_deletion_folder')
            return
        
        script_path = SCRIPTS_DIR / "Delete_Mod.py"
        if hasattr(self, 'kill_script_btn'):

            self.kill_script_btn.setVisible(True)
        
        self.script_runner = ScriptRunner(script_path, None, self._deletion_folder, str(self._deletion_folder))
        
        waiting_for_priority = True
        priority_sent = False
        confirm_sent = False
        
        def handle_output(msg):
            nonlocal waiting_for_priority, priority_sent, confirm_sent
            
            self.update_task_card(task_id, log_message=msg)
            
            # Initial prompt for priority
            if "Enter the Mod index to remove" in msg and waiting_for_priority:
                waiting_for_priority = False
                
                # If queue not initialized, wait for manual input
                if not self._deletion_queue:
                    self.update_task_card(task_id, log_message="💡 Enter single priority or multiple (e.g., 1,5,9): ")
                # If queue exists, auto-send next priority
                elif not priority_sent:
                    priority_sent = True
                    current_priority = self._deletion_queue[self._deletion_index]
                    QTimer.singleShot(200, lambda: self.script_runner.write_input(str(current_priority)))
                    self.update_task_card(task_id, 
                                        log_message=f"Auto-input [{self._deletion_index+1}/{len(self._deletion_queue)}]: {current_priority}")
            
            # Confirmation prompt
            elif "Do you want to delete" in msg and not confirm_sent:
                confirm_sent = True
                
                # If queue exists, auto-confirm
                if hasattr(self, '_deletion_queue') and self._deletion_queue:
                    QTimer.singleShot(200, lambda: self.script_runner.write_input("y"))
                    self.update_task_card(task_id, log_message="Auto-input: y (confirmed)")
                else:
                    self.update_task_card(task_id, log_message="Confirm deletion (y/n): ")
        
        self.script_runner.output.connect(handle_output)
        self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        
        def on_deletion_finished():
            if hasattr(self, 'kill_script_btn'):
                self.kill_script_btn.setVisible(False)
            
            # Safe exit code retrieval
            exit_code = 0
            if self.script_runner and hasattr(self.script_runner, 'process') and self.script_runner.process:
                exit_code = self.script_runner.process.returncode if self.script_runner.process.returncode is not None else -1
            
            if exit_code == -1:
                self.update_task_card(task_id,
                                    log_message="Script was terminated by user",
                                    status="warning",
                                    status_message="Killed")
                
                self._cleanup_fix_state()

            if exit_code == 0:
                # Increment counter and start next deletion if queue exists
                if hasattr(self, '_deletion_queue') and self._deletion_queue:
                    self._deletion_index += 1
                    self.update_task_card(task_id, 
                                        log_message=f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                    # Start next deletion
                    QTimer.singleShot(500, self._start_next_deletion)
                else:
                    # Single deletion complete
                    self.update_task_card(task_id, 
                                        log_message="Deletion completed",
                                        status="success",
                                        status_message="Complete")

                    if hasattr(self, '_deletion_folder') and self._deletion_folder and self._deletion_folder.exists():
                        self.load_folder(self._deletion_folder, is_parent=False)
                    
                    # Cleanup
                    if hasattr(self, '_deletion_queue'):
                        delattr(self, '_deletion_queue')
                    if hasattr(self, '_deletion_index'):
                        delattr(self, '_deletion_index')
                    if hasattr(self, '_deletion_task_id'):
                        delattr(self, '_deletion_task_id')
                    if hasattr(self, '_deletion_folder'):
                        delattr(self, '_deletion_folder')
            else:
                self.update_task_card(task_id,
                                    log_message=f"Process exited with code {exit_code}",
                                    status="failed",
                                    status_message="Failed")
                
                # Cleanup on error
                if hasattr(self, '_deletion_queue'):
                    delattr(self, '_deletion_queue')
                if hasattr(self, '_deletion_index'):
                    delattr(self, '_deletion_index')
                if hasattr(self, '_deletion_task_id'):
                    delattr(self, '_deletion_task_id')
                if hasattr(self, '_deletion_folder'):
                    delattr(self, '_deletion_folder')
        
        self.script_runner.finished.connect(on_deletion_finished)
        self.script_runner.start()

        # Enhanced input handler - only for first run
        if not self._deletion_queue:
            if task_id in self.task_cards:
                card = self.task_cards[task_id]
                card.show_input_field()
                
                def send_enhanced_input():
                    if self.script_runner and self.script_runner.isRunning():
                        text = card.input_field.text().strip()
                        if not text:
                            return
                        
                        # Check for comma-separated priorities
                        if ',' in text:
                            try:
                                priorities = [p.strip() for p in text.split(',')]
                                # Validate all are numbers
                                priorities = [p for p in priorities if p.isdigit()]
                                # Highest first: Delete_Mod.py moves every slot above a deleted one
                                # down by 1, so deleting low numbers first would shift the rest of the queue.
                                priorities = sorted(set(priorities), key=int, reverse=True)

                                if priorities:
                                    self._deletion_queue = priorities
                                    self._deletion_index = 0
                                    self.update_task_card(task_id, 
                                                        log_message=f"📋 Queue: {len(priorities)} mod(s) to delete: {', '.join(priorities)}")
                                    
                                    # Send first priority
                                    first_priority = self._deletion_queue[0]
                                    self.update_task_card(task_id, 
                                                        log_message=f"Input [1/{len(priorities)}]: {first_priority}")
                                    self.script_runner.write_input(first_priority)
                                    card.input_field.clear()
                                    card.input_field.setVisible(False)  # Hide input after queue setup
                                    return
                            except:
                                pass
                        
                        # Single priority
                        self.update_task_card(task_id, log_message=f"Input: {text}")
                        self.script_runner.write_input(text)
                        card.input_field.clear()
                
                card.input_field.returnPressed.connect(send_enhanced_input)
    
    @staticmethod
    def _mod_folders_for_priorities(char_folder, priorities):
        """Top-level mod folders (inside char_folder) that use one of these slots. 0 means everything."""
        from scripts import master_ini as mi
        char_folder = Path(char_folder)
        wanted = {int(p) for p in priorities}
        if 0 in wanted:
            return [char_folder]
        master = mi.find_master(char_folder)
        ns = mi.namespace(mi.read_text(master)) if master else None
        if not ns:
            return []
        return [d for d, s in mi.top_mods(char_folder, ns) if not mi.is_off(d.name) and s & wanted]

    def _start_next_fix(self):
        """Internal method to handle sequential ORFIX/NNFIX applications"""
        if not hasattr(self, '_fix_queue') or not hasattr(self, '_fix_task_id'):
            return
        
        task_id = self._fix_task_id
        if not hasattr(self, '_fix_type'):
            return
        fix_type = self._fix_type
        
        # Check if queue is exhausted
        if hasattr(self, '_fix_queue') and hasattr(self, '_fix_index') and \
            self._fix_queue and self._fix_index >= len(self._fix_queue):
            total = len(self._fix_queue)
            self.update_task_card(task_id, 
                                log_message=f"✅ All fixes complete!",
                                status="success",
                                status_message=f"Fixed {total} mod(s) with {fix_type}")
            
            if hasattr(self, '_fix_folder') and self._fix_folder and self._fix_folder.exists():
                self.load_folder(self._fix_folder, is_parent=False)
            
            self._cleanup_fix_state()
            return

        script_path = SCRIPTS_DIR / "All_Orfix_nodress.py"

        # Safe access to _fix_folder
        if not hasattr(self, '_fix_folder'):
            return  # Exit if folder doesn't exist
        
        if not hasattr(self, '_fix_queue') or not hasattr(self, '_fix_index'):
            return
        # Get current priority from the queue
        current_priority = self._fix_queue[self._fix_index]
        self.script_runner = ScriptRunner(script_path, None, self._fix_folder, 
                                        str(self._fix_folder), str(current_priority), fix_type)
        
        waiting_for_priority = True
        priority_sent = False
        confirm_sent = False
        backup_created = True       # backups are now made up front in run_ALL_ORFIX_script()
        
        def create_silent_backup(source_path, task_id):
            """Create backup without creating a new task card"""
            try:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                source_name = source_path.name
                backup_name = f"backup_{source_name}_{timestamp}"
                backup_dir = BACKUPS_DIR / backup_name
                
                if source_path == self._fix_folder:
                    backup_type = "Character Folder"
                    parent_path = str(self._fix_folder.parent)
                else:
                    backup_type = "Mod"
                    parent_path = str(source_path.parent)
                
                metadata = {
                    "backup_name": backup_name,
                    "backup_type": backup_type,
                    "origin": f"Auto - before {fix_type}",
                    "source_name": source_name,
                    "source_path": str(source_path),
                    "parent_path": parent_path,
                    "timestamp": timestamp,
                    "created": datetime.now().isoformat()
                }
                
                self.update_task_card(task_id, log_message=f"💾 Backing up: {source_name}")
                
                backup_dir.parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(str(source_path), str(backup_dir), dirs_exist_ok=True)
                
                metadata_file = backup_dir.parent / f"{backup_dir.name}_metadata.json"
                with open(metadata_file, 'w') as f:
                    json.dump(metadata, f, indent=4)
                
                backup_size = sum(f.stat().st_size for f in backup_dir.rglob('*') if f.is_file())
                size_mb = backup_size / (1024 * 1024)
                
                self.update_task_card(task_id, log_message=f"✅ Backup complete ({size_mb:.2f} MB)")
                
            except Exception as e:
                self.update_task_card(task_id, log_message=f"⚠️ Backup failed: {e}")
        
        def handle_output(msg):
            nonlocal waiting_for_priority, priority_sent, confirm_sent, backup_created
            
            self.update_task_card(task_id, log_message=msg)
            
            # Initial prompt for priority
            if "Enter priority number (0 for all" in msg and waiting_for_priority:
                waiting_for_priority = False
                
                # If queue not initialized, wait for manual input
                if not self._fix_queue:
                    self.update_task_card(task_id, log_message="💡 Enter single priority or multiple (e.g., 1,5,9): ")
                # If queue exists, auto-send next priority
                elif not priority_sent:
                    priority_sent = True
                    current_priority = self._fix_queue[self._fix_index]
                    QTimer.singleShot(200, lambda: self.script_runner.write_input(str(current_priority)))
                    self.update_task_card(task_id, 
                                        log_message=f"Auto-input [{self._fix_index+1}/{len(self._fix_queue)}]: {current_priority}")
            
            # Backup detection
            if "Target priority: ALL" in msg and not backup_created:
                backup_created = True
                self.update_task_card(task_id, log_message=f"💾 Priority 0 detected - backing up entire character folder")
                create_silent_backup(self._fix_folder, task_id)
            
            if ("Applying ORFIX to" in msg or "Applying NNFIX to" in msg) and not backup_created:
                backup_created = True
                
                try:
                    ini_path = msg.split("Applying")[1].split("to")[1].split("(Priority:")[0].strip()
                    mod_folder = Path(ini_path).parent
                    
                    self.update_task_card(task_id, log_message=f"💾 Backing up specific mod: {mod_folder.name}")
                    create_silent_backup(mod_folder, task_id)
                    
                except Exception as e:
                    self.update_task_card(task_id, log_message=f"⚠️ Backup error: {e}")
            
            # Confirmation prompt (if needed by the script)
            if "Enter priority number" in msg and not confirm_sent and priority_sent:
                confirm_sent = True
                # Auto-send "/" to exit the script after applying fix
                QTimer.singleShot(200, lambda: self.script_runner.write_input("/"))
                self.update_task_card(task_id, log_message="Auto-input: / (exit)")
        
        self.script_runner.output.connect(handle_output)
        self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        
        def on_fix_finished():
            if hasattr(self, 'kill_script_btn'):
                self.kill_script_btn.setVisible(False)
            
            # Safe exit code retrieval
            exit_code = 0
            if self.script_runner and hasattr(self.script_runner, 'process') and self.script_runner.process:
                exit_code = self.script_runner.process.returncode if self.script_runner.process.returncode is not None else -1
            
            if exit_code == 0:
                # Increment counter and start next fix if queue exists
                if hasattr(self, '_fix_queue') and self._fix_queue:
                    self._fix_index += 1
                    self.update_task_card(task_id, 
                                        log_message=f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
                    # Start next fix
                    QTimer.singleShot(500, self._start_next_fix)
                else:
                    # Single fix complete
                    self.update_task_card(task_id, 
                                        log_message=f"{fix_type} fix completed",
                                        status="success",
                                        status_message="Complete")
                    
                    if hasattr(self, '_fix_folder') and self._fix_folder and self._fix_folder.exists():
                        self.load_folder(self._fix_folder, is_parent=False)
                    
                    # Cleanup
                    if hasattr(self, '_fix_queue'):
                        delattr(self, '_fix_queue')
                    if hasattr(self, '_fix_index'):
                        delattr(self, '_fix_index')
                    if hasattr(self, '_fix_task_id'):
                        delattr(self, '_fix_task_id')
                    if hasattr(self, '_fix_folder'):
                        delattr(self, '_fix_folder')
                    if hasattr(self, '_fix_type'):
                        delattr(self, '_fix_type')
            else:
                self.update_task_card(task_id,
                                    log_message=f"Process exited with code {exit_code}",
                                    status="failed",
                                    status_message="Failed")
                
                # Cleanup on error
                if hasattr(self, '_fix_queue'):
                    delattr(self, '_fix_queue')
                if hasattr(self, '_fix_index'):
                    delattr(self, '_fix_index')
                if hasattr(self, '_fix_task_id'):
                    delattr(self, '_fix_task_id')
                if hasattr(self, '_fix_folder'):
                    delattr(self, '_fix_folder')
                if hasattr(self, '_fix_type'):
                    delattr(self, '_fix_type')
        
        self.script_runner.finished.connect(on_fix_finished)
        self.script_runner.start()

        # Enhanced input handler - only for first run
        if not hasattr(self, '_fix_queue') or not self._fix_queue:
            if task_id in self.task_cards:
                card = self.task_cards[task_id]
                card.show_input_field()
                
                def send_enhanced_input():
                    if self.script_runner and self.script_runner.isRunning():
                        text = card.input_field.text().strip()
                        if not text:
                            return
                        
                        # Check for comma-separated priorities
                        if ',' in text:
                            try:
                                priorities = [p.strip() for p in text.split(',')]
                                # Validate all are numbers
                                priorities = [p for p in priorities if p.isdigit()]
                                
                                if priorities:
                                    self._fix_queue = priorities
                                    self._fix_index = 0
                                    self.update_task_card(task_id, 
                                                        log_message=f"📋 Queue: {len(priorities)} mod(s) to fix: {', '.join(priorities)}")
                                    
                                    # Send first priority
                                    first_priority = self._fix_queue[0]
                                    self.update_task_card(task_id, 
                                                        log_message=f"Input [1/{len(priorities)}]: {first_priority}")
                                    self.script_runner.write_input(first_priority)
                                    card.input_field.clear()
                                    card.input_field.setVisible(False)  # Hide input after queue setup
                                    return
                            except:
                                pass
                        
                        # Single priority
                        self.update_task_card(task_id, log_message=f"Input: {text}")
                        self.script_runner.write_input(text)
                        card.input_field.clear()
                
                card.input_field.returnPressed.connect(send_enhanced_input)
    def _send_card_input(self, task_id, card):
        if self.script_runner and self.script_runner.isRunning():
            text = card.input_field.text()
            if text:
                self.update_task_card(task_id, log_message=f"Input: {text}")
                self.script_runner.write_input(text)
                card.input_field.clear()
    
    def on_script_finished(self):
        if self.current_browse_path:
            self.refresh_current_folder()
    
    # ---- drag & drop ----------------------------------------------------------------------------
    # Child widgets (log boxes, search field, scroll areas...) used to swallow the drag, so dropping only worked
    # on bare window background. An application-wide filter routes every drag over this window to the handlers below.
    _DND_TYPES = (QEvent.Type.DragEnter, QEvent.Type.DragMove, QEvent.Type.Drop)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.Resize:
            area = self.__dict__.get('browser_scroll_area')
            if area is not None and obj is area.viewport():
                self._schedule_reflow()
            return False
        if event.type() in self._DND_TYPES and isinstance(obj, QWidget) and obj.window() is self:
            if event.type() == QEvent.Type.Drop: self.dropEvent(event)
            else: self.dragEnterEvent(event)
            return True
        return super().eventFilter(obj, event)

    def dragEnterEvent(self, event):
        if event.mimeData().hasUrls() and not self.is_installing:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        self.dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        if not urls or self.is_installing:
            event.ignore(); return
        paths = [Path(u.toLocalFile()) for u in urls if u.isLocalFile()]
        event.acceptProposedAction()
        # Handle the drop after this event returns: the dialogs below are modal and would freeze Explorer's drag.
        QTimer.singleShot(0, lambda: self._install_dropped(paths))

    def _install_dropped(self, paths):
        valid_paths = []
        for path in paths:
            if not path.exists():
                continue
            if path.is_file() and path.suffix.lower() in ['.zip', '.rar', '.7z']:
                valid_paths.append(path)
            elif path.is_dir():
                valid_paths.append(path)

        if not valid_paths:
            QMessageBox.warning(self, "No Valid Files",
                              "No valid ZIP/RAR/7z files or folders were dropped.\n"
                              "Please drop archives or mod folders.")
            return

        if not self.game_dir or not self.game_dir.exists():
            task_id = self.create_task_card("Mod Installation")
            self.update_task_card(task_id,
                                log_message="Skin mods folder not set",
                                status="failed",
                                status_message="Open Scripts › Tools › Set up folders")
            QMessageBox.critical(self, "Skin Mods Folder Not Set", 
                               "Please choose your skin mods folder first:\nopen Scripts › Tools › Set up folders.")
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
        
        # Check the randomizer ONCE here. The installer also checks, but it runs once per dropped file,
        # so a multi-file drop showed the "Randomizer Is Active" popup again for every file.
        try:
            randomizer_on = next(Path(self.game_dir).glob("*/randomizer_backup_*.ini.txt"), None) is not None
        except OSError:
            randomizer_on = False
        if randomizer_on:
            task_id = self.create_task_card("Mod Installation")
            self.update_task_card(task_id, log_message="⛔ Randomizer is active - installation blocked",
                                  status="failed", status_message="Turn off the Randomizer first")
            QMessageBox.warning(self, "Randomizer Is Active",
                                "The Randomizer is currently ON.\n\n"
                                "Installing mods while it is active can break the randomizer restore.\n\n"
                                "👉 Turn OFF the Randomizer first, then drop the mods again.\n"
                                f"({len(valid_paths)} item(s) were not installed.)")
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
        self._bulk_installed_mods = {}          # character folder (lowercase) -> installed mod folder names
        self._bulk_update_names = set()         # mods that replaced an existing version
        self._bulk_failed_installs = []
        self._bulk_task_id = bulk_task_id
        self._process_next_bulk_install()
    
    def _process_next_bulk_install(self):
        if self._bulk_install_current_index >= len(self._bulk_install_queue):
            total = len(self._bulk_install_queue)
            self.update_task_card(self._bulk_task_id, log_message=f"All {total} item(s) processed")
            n_chars, n_mods = self._log_bulk_summary(self._bulk_task_id)
            try:
                self.record_install_session(getattr(self, '_bulk_installed_mods', {}),
                                            getattr(self, '_bulk_update_names', set()),
                                            getattr(self, '_bulk_failed_installs', []))
            except Exception as e:                       # the panel must never break an install
                self.log_terminal(f"⚠️ Could not update Installs panel: {e}")
            self.update_task_card(self._bulk_task_id,
                                status="success" if n_mods else "warning",
                                status_message=(f"{n_mods} mod(s) → {n_chars} character(s)" if n_mods
                                                else "No mods were installed"))
            self.refresh_current_folder()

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
        install_failure_reasons = []
        def handle_install_output(msg):
            self.update_task_card(task_id, log_message=msg)

            # remember which mods went into which character, so the Key Editor can highlight them
            u = re.match(r"\s*User chose to update: '(.+)'\s*$", msg)
            if u:
                self._bulk_update_names.add(u.group(1))
            m = re.match(r"\s*Copying '(.+)' -> '(.+)'\s*$", msg)
            if m:
                mods = self._bulk_installed_mods.setdefault(m.group(2).strip().lower(), [])
                if m.group(1) not in mods:
                    mods.append(m.group(1))

            if "No mods detected" in msg or "Found 0 mod(s)" in msg:
                reason = "No compatible mods detected"
                if reason not in install_failure_reasons:
                    install_failure_reasons.append(reason)

        self.script_runner.output.connect(handle_install_output)

        self.script_runner.error.connect(lambda msg: self.update_task_card(task_id, log_message=f"ERROR: {msg}"))
        self.script_runner.folder_detected.connect(self._on_folder_detected_during_install)
        
        def on_single_install_finished():
            if hasattr(self, 'kill_script_btn'):
                self.kill_script_btn.setVisible(False)
            exit_code = self.script_runner.process.returncode if self.script_runner.process else 0

            if exit_code != 0 or install_failure_reasons:
                reason = "; ".join(install_failure_reasons)

                if not reason:
                    reason = f"exit code {exit_code}"

                self._bulk_failed_installs.append(
                    f"{current_path.name} ({reason})"
                )

                self.update_task_card(
                    task_id,
                    log_message=f"Installation failed: {reason}",
                    status="failed",
                    status_message="Failed"
                )
            else:
                self.update_task_card(
                    task_id,
                    log_message="Installation complete",
                    status="success",
                    status_message="Installed"
                )


            
            self._bulk_install_current_index += 1
            QApplication.processEvents()
            self._process_next_bulk_install()
        
        self.script_runner.finished.connect(on_single_install_finished)
        self.script_runner.start()
    
    def _log_bulk_summary(self, task_id):
        """After a bulk install: list which characters got which mods (and what failed)."""
        installed = getattr(self, '_bulk_installed_mods', {})
        updates = getattr(self, '_bulk_update_names', set())
        failed = getattr(self, '_bulk_failed_installs', [])
        n_mods = sum(len(v) for v in installed.values())
        line = "━" * 46
        self.update_task_card(task_id, log_message=line)
        self.update_task_card(task_id, log_message=f"📋 SUMMARY: {n_mods} mod(s) for {len(installed)} character(s)")
        for char in sorted(installed):
            self.update_task_card(task_id, log_message=f"👤 {char.title()}")
            for mod in sorted(installed[char], key=str.lower):
                tag = "🔄 updated" if mod in updates else "✨ new"
                self.update_task_card(task_id, log_message=f"     {tag}: {mod}")
        if not installed:
            self.update_task_card(task_id, log_message="No mods were installed.")
        if failed:
            self.update_task_card(task_id, log_message=f"❌ Failed ({len(failed)}):")
            for item in failed:
                self.update_task_card(task_id, log_message=f"     {item}")
        self.update_task_card(task_id, log_message=line)
        if installed:
            self.log_terminal("📋 New mods for: " + ", ".join(c.title() for c in sorted(installed)))
        return len(installed), n_mods

    def _on_folder_detected_during_install(self, char_folder_name):
        if not hasattr(self, '_bulk_updated_folders'):
            self._bulk_updated_folders = []

        if self._bulk_install_destination.exists():
            want = char_folder_name.strip().lower()
            for folder in self._bulk_install_destination.iterdir():
                # exact, case-insensitive match (Windows paths are case-insensitive), allowing a DISABLED prefix;
                # the old endswith() missed "ayaka" vs "Ayaka" and could pick "Mona Lisa" for "Lisa"
                name = re.sub(r'^disabled[_\- ]?', '', folder.name, flags=re.IGNORECASE).lower()
                if folder.is_dir() and name == want:
                    full_path_str = str(folder)
                    if full_path_str not in self._bulk_updated_folders:
                        self._bulk_updated_folders.append(full_path_str)
                        break
    
    def _launch_key_for_bulk_folders(self):
        """Open the Key Editor for each updated folder, one after another. Waits with a timer instead of
        process.wait(): the old blocking wait froze the whole manager ("Not Responding") while an editor was open."""
        key_script = SCRIPTS_DIR / "KEY.PY"
        if not key_script.exists():
            return

        updated_folders = getattr(self, '_bulk_updated_folders', [])
        if not updated_folders:
            return

        unique_folders = list(dict.fromkeys(updated_folders))
        key_task_id = self.create_task_card(f"Key Editor ({len(unique_folders)} folders)")
        self.update_task_card(key_task_id,
                            log_message=f"Opening Key Editor for {len(unique_folders)} folder(s)")
        self.update_task_card(key_task_id, log_message="⏳ Starting Key Editor...")

        state = {"i": 0, "proc": None, "characters": []}
        timer = QTimer(self)
        timer.setInterval(400)
        self._key_chain_timer = timer

        def launch_next():
            while state["i"] < len(unique_folders):
                folder = unique_folders[state["i"]]
                state["i"] += 1
                folder_name = Path(folder).name
                self.update_task_card(key_task_id,
                                    log_message=f"[{state['i']}/{len(unique_folders)}] Launching for: {folder_name}")
                if not PYTHON310_PATH:
                    self.update_task_card(key_task_id, log_message="Python 3.10 or newer not found", status="failed")
                    continue
                char_key = re.sub(r'^disabled[_\- ]?', '', folder_name, flags=re.IGNORECASE).lower()
                new_mods = getattr(self, '_bulk_installed_mods', {}).get(char_key, [])
                highlight_args = [arg for mod in new_mods for arg in ("--highlight", mod)]
                if new_mods:
                    self.update_task_card(key_task_id, log_message=f"   ✨ Highlighting: {', '.join(new_mods)}")
                try:
                    proc = subprocess.Popen([PYTHON310_PATH, str(key_script), str(folder)] + highlight_args,
                                            cwd=str(SCRIPTS_DIR))
                except Exception as e:
                    self.update_task_card(key_task_id, log_message=f"Failed for {folder_name}: {e}")
                    continue
                self.key_editor_processes.append(proc)
                state["proc"] = (proc, folder_name)
                state["characters"].append(folder_name)
                self.update_task_card(key_task_id, log_message=f"✓ Opened for {folder_name}")
                return True
            return False

        def finish():
            timer.stop()
            self._key_chain_timer = None
            cleaned = []
            for char_name in state["characters"]:
                cleaned_name = re.sub(r'^disabled', '', char_name, flags=re.IGNORECASE).strip('_- ').lower()
                if cleaned_name:
                    cleaned.append(cleaned_name)
            self.update_task_card(key_task_id, log_message="All sessions completed")
            self.update_task_card(key_task_id, log_message="-" * 60)
            self.update_task_card(key_task_id, log_message=f"Characters: {' '.join(cleaned) if cleaned else 'None'}")
            self.update_task_card(key_task_id, log_message="-" * 60)
            self.update_task_card(key_task_id, log_message="Failed mod installs:")
            failed_installs = getattr(self, "_bulk_failed_installs", [])
            for failed_mod in failed_installs:
                self.update_task_card(key_task_id, log_message=f"❌ {failed_mod}")
            if not failed_installs:
                self.update_task_card(key_task_id, log_message="None")
            self.update_task_card(key_task_id, log_message="-" * 60)
            self.update_task_card(key_task_id, log_message=None, status="success",
                                  status_message=f"Processed {len(unique_folders)} folder(s)")

        def poll():
            proc, folder_name = state["proc"]
            if proc.poll() is None:
                return
            try:
                self.key_editor_processes.remove(proc)
            except ValueError:
                pass
            self.update_task_card(key_task_id, log_message=f"✓ Closed for {folder_name}")
            if not launch_next():
                finish()

        timer.timeout.connect(poll)
        if launch_next():
            timer.start()
        else:
            finish()

    def _cleanup_thumbnail_timer(self):
        """Clean up thumbnail loading timer"""
        if hasattr(self, '_thumbnail_timer'):
            try:
                self._thumbnail_timer.stop()
                self._thumbnail_timer.deleteLater()
            except:
                pass
            self._thumbnail_timer = None
        self._thumbnail_index = 0
    
    
    def prompt_for_mod_directory(self):
        reply = QMessageBox.information(
            self,
            "Setup Required - Skin Mods Folder",
            "Welcome to Gamer Mod Manager!\n\n"
            "You haven't chosen your skin mods folder yet.\n\n"
            "Click OK to open Set up folders. There, choose where your mods live\n"
            "and create your character folders.",
            QMessageBox.StandardButton.Ok
            | QMessageBox.StandardButton.Cancel
        )

        if reply == QMessageBox.StandardButton.Ok:
            if (BASE_DIR / "setup_mod_folders.py").exists():
                self.run_setup_script()  # picks the location and creates the character folders
            else:
                self.open_settings()     # fallback: only chooses / creates 'skin mods'
        
    def closeEvent(self, event):
        # 1. Warn if scripts running
        if _thread_running(getattr(self, 'script_runner', None)):
            reply = QMessageBox.question(
                self,
                "⚠️ Script Running",
                "A script is currently running.\n\n"
                "Closing now will forcefully terminate it.\n"
                "This may leave files incomplete or corrupted.\n\n"
                "Do you want to close anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No
            )
            
            if reply != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
        
        print("🧹 Cleaning up...")
        self._save_layout()                    # window size + panel sizes for next launch
        
        # 2. Stop thumbnail loading
        self._cleanup_thumbnail_timer()
        
        # 3. Stop timers
        if hasattr(self, 'gc_timer'):
            self.gc_timer.stop()
            self.gc_timer.deleteLater()
        
        # 4. Stop theme animation
        self.theme_manager.stop_theme_animation()
        
        # 5. CRITICAL: Kill script processes properly
        if getattr(self, 'script_runner', None):
            if _thread_running(self.script_runner):
                print("⚠️ Killing running script process...")
                self.script_runner.cleanup()  # Kill the subprocess
                self.script_runner.quit()     # Stop the thread
                if not self.script_runner.wait(2000):
                    self.script_runner.terminate()
                    self.script_runner.wait(1000)
            try: self.script_runner.deleteLater()
            except RuntimeError: pass
        
        # 6. Kill backup operations
        if getattr(self, 'backup_worker', None):
            if _thread_running(self.backup_worker):
                print("⚠️ Cancelling backup operation...")
                if hasattr(self.backup_worker, 'cancel'):
                    self.backup_worker.cancel()
                self.backup_worker.quit()
                if not self.backup_worker.wait(3000):
                    self.backup_worker.terminate()
                    self.backup_worker.wait(1000)
            try: self.backup_worker.deleteLater()
            except RuntimeError: pass
        
        # 7. Kill any spawned Key Editor processes
        if hasattr(self, 'key_editor_processes'):
            print("⚠️ Terminating Key Editor processes...")
            for process in self.key_editor_processes:
                try:
                    if process.poll() is None:  # Still running
                        process.terminate()
                        try:
                            process.wait(timeout=1)
                        except:
                            process.kill()  # Force kill if terminate fails
                except:
                    pass
        
        # 8. Clean up UI components
        for task_id, card in list(self.task_cards.items()):
            try:
                card.cleanup()
                card.deleteLater()
            except:
                pass
        self.task_cards.clear()
        
        for card in self.all_folder_cards:
            try:
                card.cleanup()
                card.deleteLater()
            except:
                pass
        self.all_folder_cards.clear()
        
        # 9. Force garbage collection
        import gc
        gc.collect()
        
        print("✅ Cleanup complete")
        super().closeEvent(event)

if __name__ == "__main__":
    import traceback

    def _log_crash(title, exc_type, exc_value, exc_traceback):
        """Write the traceback to gui_crash.log. Must never raise or block:
        the app is normally launched with pythonw (no console / no stdin), and
        an exception inside sys.excepthook makes Qt abort the whole program."""
        try:
            from datetime import datetime
            with open(BASE_DIR / "gui_crash.log", "a", encoding="utf-8") as f:
                f.write(f"\n{'=' * 60}\n{title} - {datetime.now()}\n")
                traceback.print_exception(exc_type, exc_value, exc_traceback, file=f)
        except Exception:
            pass
        try:
            if sys.stderr:
                traceback.print_exception(exc_type, exc_value, exc_traceback)
        except Exception:
            pass

    def exception_hook(exc_type, exc_value, exc_traceback):
        _log_crash("UNCAUGHT EXCEPTION", exc_type, exc_value, exc_traceback)

    sys.excepthook = exception_hook

    try:
        # Create application FIRST (required for QLocalSocket)
        app = QApplication(sys.argv)
        import sys
        def qt_message_handler(mode, context, message):
            print(f"Qt: {mode} - {message}")

        from PyQt6.QtCore import qInstallMessageHandler, QtMsgType
        qInstallMessageHandler(qt_message_handler)

        import threading
        original_threading_excepthook = threading.excepthook
        def thread_excepthook(args):
            _log_crash("THREAD CRASH", args.exc_type, args.exc_value, args.exc_tb)
        threading.excepthook = thread_excepthook

        app.setQuitOnLastWindowClosed(True)
        
        # Create single instance manager
        instance_manager = SingleInstanceManager()
        
        # Check if already running
        if not instance_manager.check_and_acquire():
            # Another instance is running - focus request was sent, exit silently
            sys.exit(0)
        
        window = ModManagerWindow()
        instance_manager.window_focus_requested.connect(window.activate_window)
        window.show()

        if should_show_tutorial():
            tutorial = TutorialDialog(window, window.theme_manager.get_theme_data(window.current_theme))
            QTimer.singleShot(0, tutorial.exec)
        
        # Release lock on exit
        app.aboutToQuit.connect(instance_manager.release)
        
        sys.exit(app.exec())
    except Exception as e:
        print("CRASH:", e)
        traceback.print_exc()
        input("Press Enter to exit...")