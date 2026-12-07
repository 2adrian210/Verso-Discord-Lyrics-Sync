"""Verso's glass installer UI. Inno Setup owns installation and rollback."""
from __future__ import annotations

import ctypes
import json
import math
import os
from pathlib import Path
import sys
import uuid

from PySide6.QtCore import QObject, Property, QProcess, QTimer, QUrl, Signal, Slot


def resources_dir() -> Path:
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


def default_install_dir() -> Path:
    if os.name == "nt":
        import winreg
        key_name = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\{7BB7302F-ACD4-44ED-B925-EFD79D681942}_is1"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_name) as key:
                saved, _ = winreg.QueryValueEx(key, "InstallLocation")
                if isinstance(saved, str) and saved:
                    return Path(saved)
        except OSError:
            pass
    return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Programs/Verso"


class InstallerAppearance(QObject):
    """Material defaults only: the installer never opens account preferences."""
    @Property(bool, constant=True)
    def liquidGlassEnabled(self): return True
    @Property(bool, constant=True)
    def lightweightMode(self): return False
    @Property(int, constant=True)
    def waveIntensity(self): return 35
    @Property(int, constant=True)
    def stretchIntensity(self): return 0
    @Property(int, constant=True)
    def reflectionIntensity(self): return 100
    @Property(str, constant=True)
    def effectiveTheme(self): return "light"


class InstallerController(QObject):
    changed = Signal()
    requestWindowClose = Signal()

    def __init__(self, *, resources=None, install_dir=None, log_dir=None, parent=None):
        super().__init__(parent)
        self.resources = Path(resources or resources_dir())
        frozen = getattr(sys, "frozen", False)
        self.payload = self.resources if frozen else self.resources / "dist/Verso/_internal"
        self.binary = self.resources / "_installer/Verso.exe" if frozen else self.resources / "dist/Verso/Verso.exe"
        self.engine = self.resources / "_installer/VersoEngine.exe" if frozen else self.resources / "build/installer-engine/VersoEngine.exe"
        self._install_dir = Path(install_dir or default_install_dir())
        self._phase, self._progress = "ready", 0.0
        self._status, self._error = "Pronto para instalar", ""
        self._desktop = True
        self._process = None
        profile = Path(os.environ.get("VERSO_DATA_DIR") or Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "Verso")
        self.log_dir = Path(log_dir or profile / "installer-logs")
        self.log_file = self.progress_file = None
        self.poll = QTimer(self)
        self.poll.setInterval(120)
        self.poll.timeout.connect(self._read_progress)

    @Property(str, notify=changed)
    def phase(self): return self._phase
    @Property(float, notify=changed)
    def progress(self): return self._progress
    @Property(str, notify=changed)
    def statusText(self): return self._status
    @Property(str, notify=changed)
    def errorText(self): return self._error
    @Property(str, notify=changed)
    def installDir(self): return str(self._install_dir)
    @Property(bool, notify=changed)
    def desktopShortcut(self): return self._desktop
    @Property(bool, notify=changed)
    def canClose(self): return self._phase != "installing"
    @Property(bool, notify=changed)
    def isUpgrade(self): return (self._install_dir / "Verso.exe").is_file()

    @Slot(bool)
    def setDesktopShortcut(self, enabled):
        if self._phase in ("ready", "error"):
            self._desktop = enabled
            self.changed.emit()

    @Slot()
    def chooseInstallDir(self):
        if self._phase not in ("ready", "error"):
            return
        from PySide6.QtWidgets import QFileDialog
        chosen = QFileDialog.getExistingDirectory(None, "Onde instalar o Verso", str(self._install_dir))
        if chosen:
            self._install_dir = Path(chosen)
            self.changed.emit()

    def arguments(self, extra=()):
        return ["/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
                f"/DIR={self._install_dir}", f"/PAYLOADDIR={self.payload}", f"/APPBINARY={self.binary}",
                f"/PROGRESSFILE={self.progress_file}", f"/LOG={self.log_file}",
                "/TASKS=desktopicon" if self._desktop else "/TASKS=", *extra]

    @Slot()
    def startInstallation(self):
        if self._phase not in ("ready", "error"):
            return
        try:
            if not self.engine.is_file() or not self.binary.is_file() or not (self.payload / "python3.dll").is_file():
                raise OSError("Pacote de instalação incompleto.")
            self.log_dir.mkdir(parents=True, exist_ok=True)
            attempt = uuid.uuid4().hex
            self.log_file = self.log_dir / (attempt + ".log")
            self.progress_file = self.log_dir / (attempt + ".json")
            self._phase, self._progress, self._error = "installing", 0.0, ""
            self._status = "Preparando os arquivos…"
            self.changed.emit()
            job = QProcess(self)
            self._process = job
            job.finished.connect(lambda code, status, process=job: self._finished(process, code, status))
            job.errorOccurred.connect(lambda error, process=job: self._process_error(process, error))
            job.start(str(self.engine), self.arguments())
            self.poll.start()
        except OSError as error:
            self._fail(str(error))

    @Slot()
    def retry(self): self.startInstallation()

    def _read_progress(self):
        if self._phase != "installing" or self.progress_file is None:
            return
        try:
            value = json.loads(self.progress_file.read_text(encoding="utf-8-sig"))
            amount = float(value["progress"])
            if math.isfinite(amount) and amount >= 0:
                updated = max(self._progress, min(0.995, amount))
                if updated != self._progress:
                    self._progress = updated
                    self._status = "Instalando o Verso…"
                    self.changed.emit()
        except (OSError, ValueError, TypeError, KeyError):
            # The engine may still be replacing the small progress file.
            pass

    def _process_error(self, process, error):
        if process is self._process and error == QProcess.ProcessError.FailedToStart:
            self._fail("Não foi possível iniciar a instalação. Tente abrir o instalador novamente.")

    def _finished(self, process, code, status):
        if process is not self._process:
            return
        self.poll.stop()
        if code == 0 and status == QProcess.ExitStatus.NormalExit and (self._install_dir / "Verso.exe").is_file():
            self._phase, self._progress, self._status = "success", 1.0, "Tudo pronto."
            self.changed.emit()
        else:
            self._fail("Não foi possível concluir a instalação. Tente novamente ou abra os detalhes.")
        process.deleteLater()

    def _fail(self, message):
        self.poll.stop()
        self._phase, self._error, self._status = "error", message, "A instalação não foi concluída."
        self.changed.emit()

    @Slot()
    def requestClose(self):
        if self.canClose:
            self.requestWindowClose.emit()

    @Slot()
    def launchApp(self):
        if self._phase != "success":
            return
        executable = self._install_dir / "Verso.exe"
        result = QProcess.startDetached(str(executable), [], str(self._install_dir))
        started = result[0] if isinstance(result, tuple) else bool(result)
        if started:
            self.requestWindowClose.emit()
        else:
            self._fail("O Verso foi instalado, mas não abriu. Use o atalho na área de trabalho.")

    @Slot()
    def openLog(self):
        from PySide6.QtGui import QDesktopServices
        if self.log_file and self.log_file.is_file():
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.log_file)))


def main():
    # Retain standard silent installer arguments for automation and upgrades.
    silent = any(arg.upper() in ("/VERYSILENT", "/SILENT") for arg in sys.argv[1:])
    if silent:
        import subprocess
        model = InstallerController()
        if not model.engine.is_file():
            return 2
        supplied = sys.argv[1:]
        model.log_dir.mkdir(parents=True, exist_ok=True)
        attempt = uuid.uuid4().hex
        paths = ["/VERYSILENT", f"/PAYLOADDIR={model.payload}", f"/APPBINARY={model.binary}"]
        if not any(arg.upper().startswith("/PROGRESSFILE=") for arg in supplied):
            paths.append(f"/PROGRESSFILE={model.log_dir / (attempt + '.json')}")
        if not any(arg.upper().startswith("/LOG=") for arg in supplied):
            paths.append(f"/LOG={model.log_dir / (attempt + '.log')}")
        return subprocess.run([str(model.engine), *supplied, *paths]).returncode

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    from PySide6.QtGui import QFontDatabase, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtWidgets import QApplication, QMessageBox
    from verso_cursor import install_app_cursor
    QQuickWindow.setDefaultAlphaBuffer(True)
    app = QApplication(sys.argv)
    resources = resources_dir()
    app.setApplicationName("Instalar Verso")
    app.setWindowIcon(QIcon(str(resources / "assets/verso-app.ico")))
    QFontDatabase.addApplicationFont(str(resources / "assets/fonts/DMSans.ttf"))
    controller = InstallerController()
    appearance = InstallerAppearance(app)
    cursor = install_app_cursor(app, resources)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(resources / "ui/vendor"))
    engine.rootContext().setContextProperty("backend", appearance)
    engine.rootContext().setContextProperty("setup", controller)
    engine.rootContext().setContextProperty("cursorState", cursor)
    engine.load(QUrl.fromLocalFile(str(resources / "ui/Installer.qml")))
    if not engine.rootObjects():
        QMessageBox.critical(None, "Verso", "Não foi possível abrir a instalação. Abra o instalador novamente.")
        return 1
    window = engine.rootObjects()[0]
    controller.requestWindowClose.connect(window.close)
    cursor.attach(window)
    screen = app.primaryScreen().availableGeometry()
    window.setPosition(screen.x() + (screen.width() - window.width()) // 2,
                       screen.y() + (screen.height() - window.height()) // 2)
    if os.name == "nt":
        preference = ctypes.c_int(2)
        try:
            ctypes.windll.dwmapi.DwmSetWindowAttribute(int(window.winId()), 33, ctypes.byref(preference), ctypes.sizeof(preference))
        except (AttributeError, OSError):
            pass
    if "--capture" in sys.argv:
        target = str(Path(sys.argv[sys.argv.index("--capture") + 1]).resolve())
        def capture():
            window.capture(target)
            if "--quit-after-capture" in sys.argv:
                QTimer.singleShot(500, app.quit)
        QTimer.singleShot(1500, capture)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main() or 0)
