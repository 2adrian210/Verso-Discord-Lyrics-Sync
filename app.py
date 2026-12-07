"""Verso — floating Qt Quick interface with GPU liquid-glass materials."""
from __future__ import annotations

import asyncio
import ctypes
import os
from pathlib import Path
import sys

def run_sync(preview=False):
    import lyrics
    lyrics.PREVIEW = preview
    lyrics.STOP_EVENT.clear()
    try:
        asyncio.run(lyrics.main_loop(lyrics.load_interval()))
    except KeyboardInterrupt:
        if not preview:
            lyrics.update_discord_status(None)


def main():
    if "--quit" in sys.argv or "--shutdown" in sys.argv:
        from PySide6.QtCore import QCoreApplication
        from verso_tray import request_existing_shutdown
        core = QCoreApplication.instance() or QCoreApplication([sys.argv[0]])
        request_existing_shutdown()
        return 0

    import lang
    import lyrics
    pref = lyrics.load_lang_pref() or os.environ.get("DISCORD_LYRICS_LANG", "")
    if pref:
        lang.set_lang(pref)
    if "--run-hidden" in sys.argv:
        run_sync(False)
        return
    if "--preview" in sys.argv:
        run_sync(True)
        return

    os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Basic")
    from PySide6.QtCore import QLocale, QTimer, QUrl
    from PySide6.QtGui import QFont, QFontDatabase, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuick import QQuickWindow
    from PySide6.QtWidgets import QApplication
    from verso_backend import Backend
    from verso_cursor import install_app_cursor
    from surface_input import SurfaceInput
    from verso_tray import SingleInstance, VersoTray

    resources = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    QQuickWindow.setDefaultAlphaBuffer(True)
    app = QApplication(sys.argv)
    app.setApplicationName("Verso")
    app.setOrganizationName("Verso")
    app.setWindowIcon(QIcon(str(resources / "assets/verso-app.ico")))
    from app_version import VERSION
    app.setApplicationVersion(VERSION)
    capture_mode = "--capture" in sys.argv
    background = "--background" in sys.argv and not capture_mode
    instance = None
    if not capture_mode:
        instance = SingleInstance(app)
        if not instance.acquire(background=background):
            return 0
        app.aboutToQuit.connect(instance.close)
    QLocale.setDefault(QLocale("pt_BR"))
    QFontDatabase.addApplicationFont(str(resources / "assets/fonts/DMSans.ttf"))
    app.setFont(QFont("DM Sans", 10))
    cursor_state = install_app_cursor(app, resources)
    backend = Backend(default_wallpaper=resources / "assets/wallpaper.jpg")
    surface_input = SurfaceInput(app)
    engine = QQmlApplicationEngine()
    engine.warnings.connect(lambda warnings: print("\n".join(w.toString() for w in warnings), file=sys.stderr, flush=True))
    engine.addImportPath(str(resources / "ui/vendor"))
    engine.rootContext().setContextProperty("backend", backend)
    engine.rootContext().setContextProperty("surfaceInput", surface_input)
    engine.rootContext().setContextProperty("cursorState", cursor_state)
    engine.load(QUrl.fromLocalFile(str(resources / "ui/Main.qml")))
    window = engine.rootObjects()[0] if engine.rootObjects() else None
    lifecycle = VersoTray(app, backend, window, enable_tray=not capture_mode)
    if window is None:
        QTimer.singleShot(0, lifecycle.request_exit)
        app.exec()
        return 1
    if instance is not None:
        instance.set_activation_handler(lifecycle.show_window)
        instance.set_shutdown_handler(lifecycle.request_exit)
    surface_input.attach(window)
    cursor_state.attach(window)
    screen = app.primaryScreen().availableGeometry()
    window.setPosition(screen.x() + (screen.width() - window.width()) // 2,
                       screen.y() + (screen.height() - window.height()) // 2)
    if os.name == "nt":
        try:
            rounded = ctypes.c_int(2)
            ctypes.windll.dwmapi.DwmSetWindowAttribute(int(window.winId()), 33,
                                                     ctypes.byref(rounded), ctypes.sizeof(rounded))
        except (AttributeError, OSError):
            pass
    if background:
        window.setProperty("startupVisible", False)
        if lifecycle.available:
            window.hide()
        else:
            # A visible fallback remains reachable if the desktop has no tray.
            lifecycle.show_window()
        if backend.tokenConfigured:
            QTimer.singleShot(0, backend.startStopSync)

    # Capture the rendered scene and shader status for local visual review.
    if "--capture" in sys.argv:
        output = str(Path(sys.argv[sys.argv.index("--capture") + 1]).resolve())
        if "--pane" in sys.argv:
            window.setProperty("startupVisible", False)
            window.setProperty("pane", sys.argv[sys.argv.index("--pane") + 1])
        def capture():
            window.capture(output)
            print(window.glassDiagnostics(), flush=True)
            if "--quit-after-capture" in sys.argv:
                QTimer.singleShot(600, lifecycle.request_exit)
        QTimer.singleShot(1800, capture)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main() or 0)
