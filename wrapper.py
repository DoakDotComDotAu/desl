#!/usr/bin/env python3
"""
wrapper.py

PyQt6 equivalent of the provided PHP boot-loader.
Folder structure expected:
  ./temp/   (will be created if missing)
  wrapper.py

Features implemented:
- Detects removable / CD-ROM drives on Windows (uses PowerShell Get-Volume)
- Lists drives that contain appname.txt
- Shows loading text animation then switches to the main selector
- "Boots" selected drive by either copying index.php -> ./temp/app.php (unless index.php is listed in noCache.txt on the drive)
  and loading it into a QWebEngineView, or directly loads the file:// URL when copy is disabled
- Supports Eject (PowerShell COM call) and Exit (clean temp and go back)
- Keyboard navigation: Up/Down, Enter to boot, Esc to cancel, F9 to exit to selection screen

Dependencies:
- PyQt6
- PyQt6-WebEngine

Install (Windows):
  pip install PyQt6 PyQt6-WebEngine

Run:
  python wrapper.py

Note: this is targeted at Windows, due to use of PowerShell for drive enumeration/eject.
"""

import sys
import os
import shutil
import subprocess
import time
from pathlib import Path
from functools import partial

from PyQt6.QtCore import Qt, QUrl, QTimer
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QLabel, QPushButton, QListWidget,
    QListWidgetItem, QHBoxLayout, QMessageBox, QFileDialog, QCheckBox
)
from PyQt6.QtGui import QKeySequence

# QWebEngine imports initialize the WebEngine
try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
except Exception as e:
    raise RuntimeError("PyQt6 WebEngine is required. Install PyQt6-WebEngine. Error: {}".format(e))

# ---------- Configuration ----------
BASE_DIR = Path(__file__).resolve().parent
TEMP_DIR = BASE_DIR / 'temp'
APP_TEMP_FILE = TEMP_DIR / 'app.php'
LOADING_ITEMS = [
    "Wait a moment..."
]
LOADING_DELAY_MS = 1
LAST_EXTRA_DELAY_MS = 0

# ---------- Helpers ----------

def ensure_temp():
    TEMP_DIR.mkdir(parents=True, exist_ok=True)


def rrmdir(path: Path):
    if not path.exists():
        return
    if path.is_file():
        path.unlink()
        return
    for child in path.iterdir():
        if child.is_dir():
            rrmdir(child)
        else:
            child.unlink()
    try:
        path.rmdir()
    except Exception:
        pass


def powershell_get_volumes():
    """Return list of dicts with keys: DriveLetter, FileSystemLabel, DriveType, SizeRemaining, Size
       Uses PowerShell Get-Volume and ConvertTo-Csv to get machine-parsable output.
    """
    cmd = [
        "powershell", "-NoProfile", "-Command",
        "Get-Volume | Where-Object {$_.DriveType -eq 'Removable' -or $_.DriveType -eq 'CDRom'} | "
        "Select-Object DriveLetter,FileSystemLabel,DriveType,SizeRemaining,Size | ConvertTo-Csv -NoTypeInformation"
    ]
    try:
        raw = subprocess.check_output(cmd, stderr=subprocess.DEVNULL, text=True, shell=False)
    except subprocess.CalledProcessError:
        return []

    lines = [l.strip() for l in raw.splitlines() if l.strip()]
    out = []
    for line in lines:
        if line.lower().startswith('driveletter,'):
            continue
        # parse CSV line
        # PowerShell CSV uses double quotes if necessary; use simple split for 5 columns
        parts = []
        cur = ''
        inq = False
        for ch in line:
            if ch == '"':
                inq = not inq
            elif ch == ',' and not inq:
                parts.append(cur)
                cur = ''
            else:
                cur += ch
        parts.append(cur)
        # pad
        while len(parts) < 5:
            parts.append('')
        out.append({
            'DriveLetter': parts[0].strip().strip('"'),
            'FileSystemLabel': parts[1].strip().strip('"'),
            'DriveType': parts[2].strip().strip('"'),
            'SizeRemaining': parts[3].strip().strip('"'),
            'Size': parts[4].strip().strip('"')
        })
    return out


def eject_drive_powershell(drive_letter: str):
    """Attempt to eject a drive using the same PowerShell COM call from the PHP script."""
    # ensure drive_letter like 'E:'
    d = drive_letter.rstrip('\\/')
    if len(d) == 1:
        d = d + ':'
    elif d.endswith(':'):
        d = d
    cmd = f"powershell -NoProfile -Command \"(New-Object -ComObject Shell.Application).Namespace(17).ParseName('{d}').InvokeVerb('Eject')\""
    try:
        subprocess.Popen(cmd, shell=True)
        return True
    except Exception:
        return False

# ---------- Main Window ----------

class BootLoader(QWidget):
    def __init__(self):
        super().__init__()
        ensure_temp()
        self.setWindowTitle('DDCDA Essential Software Launcher')
        self.setGeometry(200, 200, 1000, 700)
        self.desktopEnvPortableDrive = None  # equivalent to $_SESSION['desktopEnvPortableDrive']
        self.load_text_visible = True

        # Layouts
        self.main_layout = QVBoxLayout()
        self.setLayout(self.main_layout)

        # Loading container
        self.loading_label = QLabel()
        self.loading_label.setStyleSheet('font-family: monospace; color: #ccc; background: black;')
        self.loading_label.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.main_layout.addWidget(self.loading_label, stretch=1)

        # Final UI (hidden until loading done)
        self.final_widget = QWidget()
        self.final_layout = QVBoxLayout()
        self.final_widget.setLayout(self.final_layout)
        self.final_widget.hide()
        self.main_layout.addWidget(self.final_widget, stretch=10)

        header = QLabel('DESL (DDCDA Essential Software Launcher) for PyQt6')
        header.setStyleSheet('font-size: 14px;')
        self.final_layout.addWidget(header)

        boottype = QLabel('Click a drive twice to load.')
        boottype.setStyleSheet('color: #ffff66;')
        self.final_layout.addWidget(boottype)

        # Drive list
        self.drive_list = QListWidget()
        self.final_layout.addWidget(self.drive_list, stretch=5)

        # Options
        opts_layout = QHBoxLayout()
        self.final_layout.addLayout(opts_layout)

        #self.reload_btn = QPushButton('Restart loadDrive')
        #self.reload_btn.clicked.connect(self.reload_drives)
        #opts_layout.addWidget(self.reload_btn)

        #self.eject_btn = QPushButton('Eject Disk')
        #self.eject_btn.clicked.connect(self.on_eject)
        #opts_layout.addWidget(self.eject_btn)

        #self.no_loadtext_chk = QCheckBox('Hide loading text (Windows only)')
        #self.no_loadtext_chk.stateChanged.connect(self.on_hide_loading_changed)
        #opts_layout.addWidget(self.no_loadtext_chk)

        # Web / app view
        self.webview = QWebEngineView()
        self.webview.hide()
        self.main_layout.addWidget(self.webview, stretch=15)

        # Back button from app view
        back_layout = QHBoxLayout()
        self.back_btn = QPushButton('Exit to selection screen')
        self.back_btn.clicked.connect(self.exit_to_selection)
        back_layout.addWidget(self.back_btn)

        self.retry_btn = QPushButton('Retry Detection')
        self.retry_btn.clicked.connect(self.reload_drives)
        back_layout.addWidget(self.retry_btn)

        self.main_layout.addLayout(back_layout)

        # State
        self.drive_options = []

        # Keyboard focus
        self.drive_list.setFocus()
        self.drive_list.itemActivated.connect(self.on_boot_selected)

        # Start loading sequence
        self.start_loading_sequence()

    # ---------- Loading sequence ----------
    def start_loading_sequence(self):
        if not self.load_text_visible:
            self.show_final_ui()
            return

        self.loading_label.setText('')
        self.loading_index = 0
        self.loading_timer = QTimer(self)
        self.loading_timer.timeout.connect(self._loading_step)
        self.loading_timer.start(LOADING_DELAY_MS)

    def _loading_step(self):
        if self.loading_index < len(LOADING_ITEMS):
            text = LOADING_ITEMS[self.loading_index]
            existing = self.loading_label.text()
            self.loading_label.setText(existing + text + '\n')
            self.loading_index += 1
        else:
            self.loading_timer.stop()
            QTimer.singleShot(LAST_EXTRA_DELAY_MS, self.finish_loading)

    def finish_loading(self):
        self.loading_label.hide()
        self.show_final_ui()

    def show_final_ui(self):
        self.final_widget.show()
        self.reload_drives()

    # ---------- Drive detection & UI ----------
    def reload_drives(self):
        self.drive_list.clear()
        self.drive_options = []
        volumes = powershell_get_volumes() if os.name == 'nt' else []

        for vol in volumes:
            drive_letter = vol.get('DriveLetter')
            if not drive_letter:
                continue
            drive_path = Path(f"{drive_letter}:/")
            appname_file = drive_path / 'appname.txt'
            index_file = drive_path / 'index.php'
            if not appname_file.exists():
                continue
            try:
                appName = appname_file.read_text(encoding='utf-8').strip()
            except Exception:
                appName = '<Unreadable appname>'

            driveType = vol.get('DriveType', '')
            label = f"{driveType} >>> {drive_letter}:/ - {appName}"
            self.drive_options.append({
                'drive': str(drive_path),
                'label': label,
                'index_exists': index_file.exists()
            })

        if not self.drive_options:
            item = QListWidgetItem('No bootable drives found')
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.drive_list.addItem(item)
            return

        for opt in self.drive_options:
            item = QListWidgetItem(opt['label'])
            self.drive_list.addItem(item)

        # select first
        self.drive_list.setCurrentRow(0)

    # ---------- Boot logic ----------
    def on_boot_selected(self, item: QListWidgetItem):
        idx = self.drive_list.row(item)
        if idx < 0 or idx >= len(self.drive_options):
            return
        choice = self.drive_options[idx]
        drive = choice['drive']
        index_path = Path(drive) / 'index.php'
        if not index_path.exists():
            QMessageBox.critical(self, 'Error', 'There was an error loading the application file.\nMake sure the drive is inserted / connected to your device and contains index.php.')
            return

        # check noCache.txt on drive
        no_cache_file = Path(drive) / 'noCache.txt'
        should_copy = True
        if no_cache_file.exists():
            try:
                lines = [l.strip() for l in no_cache_file.read_text(encoding='utf-8').splitlines()]
                should_copy = 'index.php' not in [l for l in lines if l]
            except Exception:
                should_copy = True

        self.desktopEnvPortableDrive = drive

        if should_copy:
            try:
                shutil.copyfile(index_path, APP_TEMP_FILE)
            except Exception as e:
                QMessageBox.critical(self, 'Error', f'Failed to copy file to temp: {e}')
                return
            # load from temp
            url = QUrl.fromLocalFile(str(APP_TEMP_FILE))
        else:
            # load directly from drive file URL
            url = QUrl.fromLocalFile(str(index_path))

        # launch runtime.py to handle app.php in its own window
        try:
            subprocess.Popen(
                ["python", "runtime.py"],
                cwd=str(BASE_DIR),
                env={**os.environ, "DESKTOP_DRIVE": self.desktopEnvPortableDrive}
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to start runtime environment: {e}")

        self.close()

    # ---------- Exit / Eject ----------
    def exit_to_selection(self):
        # remove temp app file and temp/desktopEnv if exists
        if APP_TEMP_FILE.exists():
            try:
                APP_TEMP_FILE.unlink()
            except Exception:
                pass
        desktop_env_dir = TEMP_DIR / 'desktopEnv'
        if desktop_env_dir.exists() and desktop_env_dir.is_dir():
            rrmdir(desktop_env_dir)

        # hide webview and show selection
        self.webview.hide()
        self.reload_drives()

    def on_eject(self):
        if not self.desktopEnvPortableDrive:
            QMessageBox.information(self, 'Eject', 'No drive selected to eject.')
            return
        # expect format like 'E:/' or 'E:\'
        drive_letter = self.desktopEnvPortableDrive.strip().replace('\\', '/').rstrip('/')
        # pull single letter
        if len(drive_letter) >= 2 and drive_letter[1] == ':':
            drive_letter = drive_letter[:2]
        success = eject_drive_powershell(drive_letter)
        if not success:
            QMessageBox.warning(self, 'Eject', 'Eject command did not run successfully.')
        else:
            QMessageBox.information(self, 'Eject', f'Eject command sent to {drive_letter}.')
        # refresh list after short delay
        QTimer.singleShot(1500, self.reload_drives)

    # ---------- Loading text option ----------
    def on_hide_loading_changed(self, state):
        self.load_text_visible = (state != Qt.CheckState.Checked)

    # ---------- Keyboard handling ----------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_F9:
            # act like exitApp
            self.exit_to_selection()
        elif key == Qt.Key.Key_Up:
            cur = self.drive_list.currentRow()
            if cur > 0:
                self.drive_list.setCurrentRow(cur - 1)
        elif key == Qt.Key.Key_Down:
            cur = self.drive_list.currentRow()
            if cur < self.drive_list.count() - 1:
                self.drive_list.setCurrentRow(cur + 1)
        elif key == Qt.Key.Key_Return or key == Qt.Key.Key_Enter:
            item = self.drive_list.currentItem()
            if item:
                self.on_boot_selected(item)
        elif key == Qt.Key.Key_Escape:
            # mimic "Cancel" or go back
            self.exit_to_selection()
        else:
            super().keyPressEvent(event)

# ---------- Run ----------

def main():
    app = QApplication(sys.argv)
    window = BootLoader()
    window.show()
    sys.exit(app.exec())

if __name__ == '__main__':
    main()
