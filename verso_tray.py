"""Native Qt tray, one GUI instance, and cooperative application shutdown."""
from __future__ import annotations

import hashlib

from PySide6.QtCore import QEvent, QLockFile, QObject, QTimer, Qt
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from app_paths import data_dir_path, runtime_path


def _server_name() -> str:
    identity = str(data_dir_path().resolve()).casefold().encode("utf-8")
    return "Verso-" + hashlib.sha256(identity).hexdigest()[:24]


def request_existing_shutdown(timeout_ms=12000) -> bool:
    """Send a fixed quit command; do nothing if this profile has no running app.

    The caller only needs QCoreApplication, so installers can request a clean
    exit without opening a window, loading accounts, or starting any workers.
    """
    socket = QLocalSocket()
    socket.connectToServer(_server_name())
    if not socket.waitForConnected(1000):
        return False
    socket.write(b"quit\n")
    socket.waitForBytesWritten(500)
    if socket.state() != QLocalSocket.LocalSocketState.UnconnectedState:
        socket.waitForDisconnected(timeout_ms)
    socket.close()
    return True


class SingleInstance(QObject):
    """Use a user-data lock and local IPC to activate the already open window."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.name = _server_name()
        self.lock = QLockFile(str(runtime_path("verso.lock")))
        self.lock.setStaleLockTime(0)
        self.server = QLocalServer(self)
        self.server.newConnection.connect(self._accept)
        self._activate = None
        self._pending = False
        self._shutdown = None
        self._pending_shutdown = False

    def acquire(self, background=False) -> bool:
        if self.lock.tryLock(0):
            # Holding the lock proves an old socket with this name is stale.
            QLocalServer.removeServer(self.name)
            if not self.server.listen(self.name):
                self.lock.unlock()
                raise RuntimeError("Não foi possível iniciar a comunicação local do Verso.")
            return True
        socket = QLocalSocket(self)
        socket.connectToServer(self.name)
        if socket.waitForConnected(1200):
            socket.write(b"background\n" if background else b"open\n")
            socket.waitForBytesWritten(500)
            socket.disconnectFromServer()
        socket.deleteLater()
        return False

    def set_activation_handler(self, handler):
        self._activate = handler
        if self._pending:
            self._pending = False
            handler()

    def set_shutdown_handler(self, handler):
        self._shutdown = handler
        if self._pending_shutdown:
            self._pending_shutdown = False
            handler()

    def _accept(self):
        while self.server.hasPendingConnections():
            socket = self.server.nextPendingConnection()
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(socket.deleteLater)
            if socket.bytesAvailable():
                self._read(socket)

    def _read(self, socket):
        # Only a fixed activation command is accepted; no paths or code are run.
        while socket.canReadLine():
            command = socket.readLine().data().strip()
            if command == b"open":
                if self._activate:
                    self._activate()
                else:
                    self._pending = True
            elif command == b"quit":
                if self._shutdown:
                    self._shutdown()
                else:
                    self._pending_shutdown = True

    def close(self):
        self.server.close()
        self.lock.unlock()


class VersoTray(QObject):
    """Own all close/quit paths so an invisible window never strands the app."""

    def __init__(self, app, backend, window, *, enable_tray=True, parent=None):
        super().__init__(parent or app)
        self.app, self.backend, self.window = app, backend, window
        self.shutting_down = self.finished = False
        self._transition = False
        self.available = bool(enable_tray and QSystemTrayIcon.isSystemTrayAvailable())
        self.tray = None
        self.menu = None
        self.pause_action = None
        self._shutdown_timer = QTimer(self)
        self._shutdown_timer.setInterval(50)
        self._shutdown_timer.timeout.connect(self._finish_shutdown)
        app.installEventFilter(self)
        if window is not None:
            window.installEventFilter(self)
        app.setQuitOnLastWindowClosed(False)
        if self.available:
            self.menu = QMenu()
            self.menu.addAction("Abrir Verso", self.show_window)
            self.pause_action = self.menu.addAction("Retomar sincronização", self.toggle_sync)
            self.menu.addSeparator()
            self.menu.addAction("Sair", self.request_exit)
            self.tray = QSystemTrayIcon(app.windowIcon(), self)
            self.tray.setContextMenu(self.menu)
            self.tray.activated.connect(self._activated)
            self.tray.show()
        backend.stateChanged.connect(self._state_changed)
        self._state_changed()

    def _state_changed(self):
        self._transition = False
        if self.pause_action:
            self.pause_action.setText("Pausar sincronização" if self.backend.running else "Retomar sincronização")
            self.pause_action.setEnabled(not self.shutting_down)
        if self.tray:
            state = "Sincronizando" if self.backend.running else "Sincronização pausada"
            self.tray.setToolTip("Verso — " + state)

    def _activated(self, reason):
        if reason in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.show_window()

    def show_window(self):
        if self.shutting_down or self.window is None:
            return
        if self.window.windowState() & Qt.WindowState.WindowMinimized:
            self.window.showNormal()
        else:
            self.window.show()
        self.window.raise_()
        self.window.requestActivate()

    def toggle_sync(self):
        if self.shutting_down or self._transition:
            return
        was_running = bool(self.backend.running)
        self.backend.startStopSync()
        if was_running and self.backend.running:
            self._transition = True
            if self.pause_action:
                self.pause_action.setText("Pausando sincronização…")
                self.pause_action.setEnabled(False)
        if not was_running and not self.backend.running:
            self.show_window()

    def eventFilter(self, watched, event):
        if event.type() == QEvent.Type.Quit and not self.finished:
            event.ignore()
            self.request_exit()
            return True
        if watched is self.window and event.type() == QEvent.Type.Close and not self.finished:
            event.ignore()
            if self.available and not self.shutting_down:
                self.window.hide()
            else:
                self.request_exit()
            return True
        return super().eventFilter(watched, event)

    def request_exit(self):
        if self.shutting_down:
            return
        self.shutting_down = True
        if self.menu:
            self.menu.setEnabled(False)
        if self.tray:
            self.tray.hide()
        if self.window is not None:
            self.window.hide()
        self._shutdown_timer.start()
        self._finish_shutdown()

    def _finish_shutdown(self):
        if not self.backend.shutdown():
            return
        self._shutdown_timer.stop()
        self.finished = True
        self.app.quit()
