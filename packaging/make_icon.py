"""Rasterize the app's own vector icon for Windows packaging."""
from pathlib import Path
import sys
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer
from PIL import Image

root = Path(__file__).resolve().parent.parent
app = QGuiApplication(sys.argv)
bitmap = QImage(256, 256, QImage.Format_RGBA8888)
bitmap.fill(Qt.transparent)
painter = QPainter(bitmap)
painter.setRenderHint(QPainter.Antialiasing)
QSvgRenderer(str(root / "assets/verso-app.svg")).render(painter, QRectF(0, 0, 256, 256))
painter.end()
image = Image.frombytes("RGBA", (256, 256), bitmap.constBits().tobytes())
image.save(root / "assets/verso-app.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])
