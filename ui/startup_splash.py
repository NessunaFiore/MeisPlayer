import os

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QLinearGradient,
    QPainter,
    QPixmap,
    QImage,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from Conf_idioma.idioma_manager import tr
from ui.styles import THEME_DARK, resource_path


def _add_metallic_outline(pixmap, thickness=6):
    outline = QImage(
        pixmap.width() + thickness * 2,
        pixmap.height() + thickness * 2,
        QImage.Format.Format_ARGB32_Premultiplied,
    )
    outline.fill(Qt.GlobalColor.transparent)

    painter = QPainter(outline)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for offset_y in range(-thickness, thickness + 1):
        for offset_x in range(-thickness, thickness + 1):
            if offset_x * offset_x + offset_y * offset_y <= thickness * thickness:
                painter.drawPixmap(
                    thickness + offset_x,
                    thickness + offset_y,
                    pixmap,
                )

    gradient = QLinearGradient(0, 0, 0, outline.height())
    gradient.setColorAt(0.0, QColor(THEME_DARK["splash_outline_top"]))
    gradient.setColorAt(0.22, QColor(THEME_DARK["splash_outline_high"]))
    gradient.setColorAt(0.48, QColor(THEME_DARK["splash_outline_mid"]))
    gradient.setColorAt(0.72, QColor(THEME_DARK["splash_outline_low"]))
    gradient.setColorAt(1.0, QColor(THEME_DARK["splash_outline_bottom"]))
    painter.setCompositionMode(
        QPainter.CompositionMode.CompositionMode_SourceIn
    )
    painter.fillRect(outline.rect(), gradient)
    painter.setCompositionMode(
        QPainter.CompositionMode.CompositionMode_SourceOver
    )
    painter.drawPixmap(thickness, thickness, pixmap)
    painter.end()
    return QPixmap.fromImage(outline)


class MovingProgressBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)
        self._position = 0.0
        self._direction = 1
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._advance)

    def _advance(self):
        self._position += 0.05 * self._direction
        if self._position >= 1.0:
            self._position = 1.0
            self._direction = -1
        elif self._position <= 0.0:
            self._position = 0.0
            self._direction = 1
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        bar_rect = QRectF(self.rect())
        radius = bar_rect.height() / 2
        painter.setPen(Qt.PenStyle.NoPen)
        track_color = QColor(THEME_DARK["foreground"])
        track_color.setAlpha(60)
        painter.setBrush(track_color)
        painter.drawRoundedRect(bar_rect, radius, radius)

        chunk_width = max(40, bar_rect.width() * 0.26)
        travel = max(0, bar_rect.width() - chunk_width)
        chunk_rect = QRectF(
            self._position * travel,
            0,
            chunk_width,
            bar_rect.height(),
        )
        gradient = QLinearGradient(chunk_rect.topLeft(), chunk_rect.topRight())
        gradient.setColorAt(
            0.0,
            QColor(THEME_DARK["splash_progress_start"]),
        )
        gradient.setColorAt(
            0.5,
            QColor(THEME_DARK["splash_progress_highlight"]),
        )
        gradient.setColorAt(
            1.0,
            QColor(THEME_DARK["splash_progress_end"]),
        )
        painter.setBrush(gradient)
        painter.drawRoundedRect(chunk_rect, radius, radius)
        painter.end()

    def start(self):
        if not self._timer.isActive():
            self._timer.start()

    def stop(self):
        self._timer.stop()


class StartupSplash(QWidget):
    def __init__(self):
        flags = (
            Qt.WindowType.SplashScreen
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle(tr("app_titulo"))
        self.setFixedSize(390, 430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 20, 28, 18)
        layout.setSpacing(7)

        image_path = resource_path(
            os.path.join("recursos", "imagenes", "Mei.png")
        )
        pixmap = QPixmap(image_path)
        if pixmap.isNull():
            raise FileNotFoundError(f"No se pudo cargar la imagen: {image_path}")

        image = QLabel()
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        image.setStyleSheet("background: transparent;")
        scaled_pixmap = pixmap.scaled(
            300,
            300,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        outlined_pixmap = _add_metallic_outline(scaled_pixmap)
        image.setFixedSize(outlined_pixmap.size())
        image.setPixmap(outlined_pixmap)

        shadow = QGraphicsDropShadowEffect(image)
        shadow.setBlurRadius(18)
        shadow.setColor(QColor(0, 0, 0, 210))
        shadow.setOffset(0, 5)
        image.setGraphicsEffect(shadow)
        layout.addWidget(image, 0, Qt.AlignmentFlag.AlignCenter)

        self.status_label = QLabel(tr("splash_abriendo"))
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setWordWrap(True)
        self.status_label.setSizePolicy(
            QSizePolicy.Policy.Maximum,
            QSizePolicy.Policy.Preferred,
        )
        self.status_label.setStyleSheet(
            "QLabel {"
            f" color: {THEME_DARK['foreground']};"
            " background: transparent;"
            " padding: 5px 10px;"
            " font-size: 13pt;"
            " font-weight: 600;"
            "}"
        )
        text_shadow = QGraphicsDropShadowEffect(self.status_label)
        text_shadow.setBlurRadius(8)
        text_shadow.setColor(QColor(0, 0, 0, 230))
        text_shadow.setOffset(0, 2)
        self.status_label.setGraphicsEffect(text_shadow)
        layout.addWidget(
            self.status_label,
            0,
            Qt.AlignmentFlag.AlignCenter,
        )

        self.progress_bar = MovingProgressBar(self)
        layout.addWidget(self.progress_bar)

        self._elapsed = QElapsedTimer()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._elapsed.isValid():
            self._elapsed.start()
        self.progress_bar.start()
        screen = self.screen() or QApplication.primaryScreen()
        if screen is not None:
            self.move(screen.availableGeometry().center() - self.rect().center())

    def start_minimum_duration(self):
        self._elapsed.start()

    def remaining_duration_ms(self, minimum_duration_ms):
        if not self._elapsed.isValid():
            return minimum_duration_ms
        return max(0, minimum_duration_ms - self._elapsed.elapsed())

    def set_status(self, message):
        self.status_label.setText(message)

    def closeEvent(self, event):
        self.progress_bar.stop()
        super().closeEvent(event)