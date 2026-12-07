"""Observe window pointer input without taking events away from Qt Quick controls."""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QEvent, QObject, QPointF, Qt, Signal, Slot
from PySide6.QtQuick import QQuickItem, QQuickWindow
import shiboken6


class SurfaceInput(QObject):
    pressed = Signal(float, float, bool)
    moved = Signal(float, float)
    released = Signal(float, float, bool)
    canceled = Signal()

    DRAG_THRESHOLD = 14.0

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._window: QQuickWindow | None = None
        self._mouse_down = False
        self._touch_id: int | None = None
        self._touch_grabber: QQuickItem | None = None
        self._origin = QPointF()
        self._max_distance = 0.0
        self._last_touch_time = -math.inf

    @Slot(QObject)
    def attach(self, window: QObject | None):
        """Attach to one Quick window; coordinates in signals are window DIPs."""
        if window is self._window:
            return
        self._cancel()
        if self._window is not None and shiboken6.isValid(self._window):
            self._window.removeEventFilter(self)
            self._window.destroyed.disconnect(self._window_destroyed)
        self._window = None
        if window is None:
            return
        if not isinstance(window, QQuickWindow):
            if not window.inherits("QQuickWindow"):
                raise TypeError("SurfaceInput.attach requires a QQuickWindow")
            window = shiboken6.wrapInstance(shiboken6.getCppPointer(window)[0], QQuickWindow)
        self._window = window
        window.installEventFilter(self)
        window.destroyed.connect(self._window_destroyed)

    @Slot()
    def cancelControlPress(self):
        """Cancel a child's pressed state once QML commits to stretching a panel."""
        window = self._window
        if window is None or not shiboken6.isValid(window):
            return
        grabber = window.mouseGrabberItem()
        if grabber is not None and shiboken6.isValid(grabber):
            grabber.ungrabMouse()
            grabber.ungrabTouchPoints()
        touch_grabber = self._touch_grabber
        if (touch_grabber is not None and touch_grabber is not grabber
                and shiboken6.isValid(touch_grabber)):
            touch_grabber.ungrabTouchPoints()

    def _window_destroyed(self, *_):
        self._window = None
        self._cancel()

    def _cancel(self):
        active = self._mouse_down or self._touch_id is not None
        self._mouse_down = False
        self._touch_id = None
        self._touch_grabber = None
        self._max_distance = 0.0
        if active:
            self.canceled.emit()

    def _begin(self, position: QPointF):
        self._origin = QPointF(position)
        self._max_distance = 0.0
        self.pressed.emit(position.x(), position.y(), True)

    def _record_distance(self, position: QPointF):
        delta = position - self._origin
        self._max_distance = max(self._max_distance, math.hypot(delta.x(), delta.y()))

    def _move(self, position: QPointF):
        self._record_distance(position)
        self.moved.emit(position.x(), position.y())

    def _release(self, position: QPointF):
        self._record_distance(position)
        dragged = self._max_distance >= self.DRAG_THRESHOLD
        self._mouse_down = False
        self._touch_id = None
        self._touch_grabber = None
        self._max_distance = 0.0
        self.released.emit(position.x(), position.y(), dragged)

    def _duplicate_touch_mouse(self, event):
        source = event.source()
        # Qt generates mouse events for touch-only MouseAreas. Keep real mouse,
        # touchpad/system and application-generated events when no touch preceded them.
        return source == Qt.MouseEventSource.MouseEventSynthesizedByQt or (
            source == Qt.MouseEventSource.MouseEventSynthesizedBySystem
            and (self._touch_id is not None or time.monotonic() - self._last_touch_time < 0.35)
        )

    def eventFilter(self, watched, event):
        if watched is not self._window:
            return False
        kind = event.type()
        if kind in (QEvent.Type.WindowDeactivate, QEvent.Type.Hide, QEvent.Type.TouchCancel):
            self._cancel()
        elif kind in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            if not self._duplicate_touch_mouse(event):
                position = event.position()
                if event.button() == Qt.MouseButton.LeftButton:
                    self._cancel()
                    self._mouse_down = True
                    self._begin(position)
                else:
                    self.pressed.emit(position.x(), position.y(), False)
        elif kind == QEvent.Type.MouseMove:
            if self._mouse_down and not self._duplicate_touch_mouse(event):
                if event.buttons() & Qt.MouseButton.LeftButton:
                    self._move(event.position())
                else:
                    self._cancel()
        elif kind == QEvent.Type.MouseButtonRelease:
            if (self._mouse_down and event.button() == Qt.MouseButton.LeftButton
                    and not self._duplicate_touch_mouse(event)):
                self._release(event.position())
        elif kind in (QEvent.Type.TouchBegin, QEvent.Type.TouchUpdate, QEvent.Type.TouchEnd):
            self._last_touch_time = time.monotonic()
            points = event.points()
            if kind == QEvent.Type.TouchBegin and self._touch_id is None and points:
                self._cancel()
                self._touch_id = points[0].id()
                self._begin(points[0].position())
            else:
                point = next((p for p in points if p.id() == self._touch_id), None)
                if point is not None:
                    grabber = event.exclusiveGrabber(point)
                    if isinstance(grabber, QQuickItem):
                        self._touch_grabber = grabber
                    elif grabber is not None and grabber.inherits("QQuickItem"):
                        self._touch_grabber = shiboken6.wrapInstance(
                            shiboken6.getCppPointer(grabber)[0], QQuickItem)
                    if point.state() == point.State.Released:
                        self._release(point.position())
                    else:
                        self._move(point.position())
                elif kind == QEvent.Type.TouchEnd:
                    self._cancel()
        return False
