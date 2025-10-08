# runtime.py
import sys
import os
import subprocess
import time
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QLabel, QVBoxLayout, QWidget
)
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtCore import QUrl, Qt, QTimer, QPropertyAnimation, pyqtProperty
from PyQt6.QtGui import QFont, QPalette, QColor, QLinearGradient, QBrush, QMovie

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PHP_EXE = os.path.join(BASE_DIR, "lib", "php", "php.exe")
TEMP_DIR = os.path.join(BASE_DIR, "temp")
APP_FILE = os.path.join(TEMP_DIR, "app.php")

class FadeWidget(QWidget):
    def __init__(self, child_widget):
        super().__init__()
        self._opacity = 1.0
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(child_widget)
        self.setLayout(layout)

    def setOpacity(self, value):
        self._opacity = value
        self.setWindowOpacity(value)

    def getOpacity(self):
        return self._opacity

    opacity = pyqtProperty(float, fget=getOpacity, fset=setOpacity)

class RuntimeWindow(QMainWindow):
    def __init__(self, server_process):
        super().__init__()
        self.server_process = server_process
        self.setWindowTitle("App Runtime Environment")
        self.setGeometry(200, 150, 1000, 700)

        self.view = QWebEngineView()
        self.loading_widget = self.create_loading_screen()
        self.stack = FadeWidget(self.loading_widget)
        self.setCentralWidget(self.stack)

        QTimer.singleShot(2000, self.show_app_page)

    def create_loading_screen(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        spinner = QLabel()
        spinner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        spinner_path = os.path.join(BASE_DIR, "res", "loading.gif")
        if os.path.exists(spinner_path):
            movie = QMovie(spinner_path)
            spinner.setMovie(movie)
            movie.start()
        else:
            spinner.setText("🔄")
            spinner.setFont(QFont("Segoe UI Emoji", 40))

        label = QLabel("Preparing your experience…")
        label.setFont(QFont("Segoe UI Variable Display", 16, QFont.Weight.Medium))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setStyleSheet("color: white; margin-top: 20px;")

        layout.addWidget(spinner)
        layout.addWidget(label)

        palette = QPalette()
        gradient = QLinearGradient(0, 0, 0, 800)
        gradient.setColorAt(0.0, QColor("#0078D7"))
        gradient.setColorAt(1.0, QColor("#005BA1"))
        palette.setBrush(QPalette.ColorRole.Window, QBrush(gradient))
        widget.setAutoFillBackground(True)
        widget.setPalette(palette)
        widget.setStyleSheet("QWidget { border-radius: 16px; }")
        return widget

    def show_app_page(self):
        self.view.setUrl(QUrl("http://localhost:8000/app.php"))
        self.stack.layout().removeWidget(self.loading_widget)
        self.stack.layout().addWidget(self.view)
        anim = QPropertyAnimation(self.stack, b"opacity")
        anim.setDuration(1000)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.start()

    def closeEvent(self, event):
        if self.server_process and self.server_process.poll() is None:
            self.server_process.terminate()
        event.accept()

def start_php_server():
    if not os.path.isdir(TEMP_DIR):
        os.makedirs(TEMP_DIR)
    if not os.path.isfile(PHP_EXE):
        raise FileNotFoundError(f"PHP executable not found at: {PHP_EXE}")

    command = [PHP_EXE, "-S", "localhost:8000", "-t", TEMP_DIR]
    process = subprocess.Popen(
        command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )
    print("[INFO] PHP server started on http://localhost:8000/")
    return process

def wait_for_server():
    time.sleep(1.2)

def main():
    app = QApplication(sys.argv)
    php_process = start_php_server()
    wait_for_server()
    window = RuntimeWindow(php_process)
    window.setStyleSheet("""
        QMainWindow {
            background-color: #f3f3f3;
            border-radius: 10px;
        }
    """)
    window.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
