"""Event-driven pointer state for the live glass lens in the main Qt scene."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEvent, QObject, Property, Signal, Slot, Qt
from PySide6.QtGui import QCursor, QWindow
from PySide6.QtWidgets import QApplication


class GlassCursorState(QObject):
    positionChanged = Signal()
    visibleChanged = Signal()

    def __init__(self, app: QApplication):
        super().__init__(app)
        self._app = app
        self._window: QWindow | None = None
        self._x = 0.0
        self._y = 0.0
        self._inside = False
        self._visible = False
        self._blank_installed = False
        self._blank = QCursor(Qt.CursorShape.BlankCursor)
        app.installEventFilter(self)
        app.focusWindowChanged.connect(self._refresh)
        app.applicationStateChanged.connect(self._refresh)
        app.aboutToQuit.connect(self.restore)

    @Property(float, notify=positionChanged)
    def x(self) -> float:
        return self._x

    @Property(float, notify=positionChanged)
    def y(self) -> float:
        return self._y

    @Property(bool, notify=visibleChanged)
    def visible(self) -> bool:
        return self._visible

    @Slot(QObject)
    def attach(self, window: QObject) -> None:
        """Attach only the main window; dialogs keep their native cursors."""
        if not isinstance(window, QWindow):
            raise TypeError("The glass cursor requires a Qt window")
        self.restore()
        self._window = window
        window.destroyed.connect(self._detach)
        window.activeChanged.connect(self._refresh)
        window.visibleChanged.connect(self._refresh)
        window.xChanged.connect(self._refresh)
        window.yChanged.connect(self._refresh)
        self._refresh()

    def _detach(self, *_args) -> None:
        self.restore()
        self._window = None

    def _position(self, point) -> None:
        x, y = float(point.x()), float(point.y())
        if x != self._x or y != self._y:
            self._x, self._y = x, y
            self.positionChanged.emit()
        window = self._window
        self._inside = bool(window and 0 <= x < window.width() and 0 <= y < window.height())

    def _show(self, visible: bool) -> None:
        if visible == self._visible:
            return
        self._visible = visible
        if visible and not self._blank_installed:
            self._app.setOverrideCursor(self._blank)
            self._blank_installed = True
        elif not visible and self._blank_installed:
            self._app.restoreOverrideCursor()
            self._blank_installed = False
        self.visibleChanged.emit()

    @Slot()
    def restore(self) -> None:
        self._inside = False
        self._show(False)

    def _refresh(self, *_args) -> None:
        window = self._window
        if window is None:
            self._show(False)
            return
        self._position(window.mapFromGlobal(QCursor.pos()))
        allowed = (window.isVisible() and window.isActive()
                   and self._app.applicationState() == Qt.ApplicationState.ApplicationActive
                   and self._app.focusWindow() is window
                   and self._app.activeModalWidget() is None
                   and self._app.activePopupWidget() is None)
        self._show(bool(allowed and self._inside))

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._window:
            kind = event.type()
            if kind in (QEvent.Type.MouseMove, QEvent.Type.HoverMove,
                        QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                        QEvent.Type.Enter):
                self._position(event.position())
                window = self._window
                allowed = (window.isActive() and self._app.focusWindow() is window
                           and self._app.activeModalWidget() is None
                           and self._app.activePopupWidget() is None)
                self._show(bool(allowed and self._inside))
            elif kind in (QEvent.Type.Leave, QEvent.Type.WindowDeactivate,
                          QEvent.Type.Hide, QEvent.Type.Close):
                self.restore()
            elif kind in (QEvent.Type.WindowActivate, QEvent.Type.Resize):
                self._refresh()
        # Observe without grabbing, accepting or altering any input event.
        return False


def install_app_cursor(app: QApplication, resources: Path) -> GlassCursorState:
    """Create one controller; native hiding starts only after attach and entry."""
    installed = getattr(app, "_verso_cursor", None)
    if installed is None:
        installed = GlassCursorState(app)
        app._verso_cursor = installed
    return installed
