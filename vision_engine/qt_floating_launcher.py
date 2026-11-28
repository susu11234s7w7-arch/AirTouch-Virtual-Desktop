"""PySide6 3D navy programming-HUD orbital launcher and camera preview windows."""

from PySide6.QtCore import (
    QEasingCurve,
    QFileInfo,
    QPoint,
    QRect,
    QTimer,
    QVariantAnimation,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygon,
    QRadialGradient,
    QRegion,
)
from PySide6.QtWidgets import (
    QFileIconProvider,
    QLabel,
    QMainWindow,
    QWidget,
)

from vision_engine.desktop_interaction import (
    DEFAULT_APPS,
    compute_arc_tile_layout,
)
from windows_command_executor import resolve_app_executable


def _application_path(tile_id):
    return resolve_app_executable(tile_id)


class FloatingLauncherWindow(QWidget):
    """Topmost deep-navy 3D orbital floating launcher with spring pop-out."""

    appSelected = Signal(str)
    exitRequested = Signal()

    def __init__(self, screen_geometry, parent=None):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        super().__init__(parent, flags)
        self.screen_geometry = screen_geometry
        self.screen_width = int(screen_geometry.width())
        self.screen_height = int(screen_geometry.height())
        self.setGeometry(screen_geometry)
        self.setWindowTitle("AirTouch 3D Virtual App Launcher")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)

        self._orbit_angle = 0.0
        self._last_mask_orbit = 0.0
        self.tile_rects, self._tile_depths = compute_arc_tile_layout(
            self.screen_width,
            self.screen_height,
            orbit_angle=self._orbit_angle,
        )
        header_w = min(660, max(360, self.screen_width - 280))
        header_x = (self.screen_width - header_w) // 2
        self.header_rect = QRect(header_x, 20, header_w, 54)
        self.exit_rect = QRect(max(12, self.screen_width - 126), 20, 108, 40)

        self.hovered_tile = None
        self.dwell_ready = False
        self.status = "Rotate palm to orbit apps • Point & raise thumb (THUMBS_UP) to click"
        self._icons = self._load_native_icons()

        self._open_progress = 1.0
        self._hover_levels = {app.tile_id: 0.0 for app in DEFAULT_APPS}

        self._build_window_region()

        self._pop_anim = QVariantAnimation(self)
        self._pop_anim.setDuration(420)
        self._pop_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._pop_anim.valueChanged.connect(self._on_pop_value)
        self._pop_anim.finished.connect(self._finish_pop_anim)

        self._hover_timer = QTimer(self)
        self._hover_timer.setInterval(16)
        self._hover_timer.timeout.connect(self._tick_hover_animations)

        self._hiding = False
        self.setWindowOpacity(0.0)
        self.hide()

    def _build_window_region(self):
        region = QRegion(self.exit_rect.adjusted(-4, -4, 6, 8))
        region = region.united(QRegion(self.header_rect.adjusted(-4, -4, 6, 8)))
        for rect in self.tile_rects.values():
            x1, y1, x2, y2 = rect
            region = region.united(
                QRegion(QRect(x1 - 16, y1 - 20, (x2 - x1) + 32, (y2 - y1) + 40))
            )
        self.setMask(region)

    def _load_native_icons(self):
        provider = QFileIconProvider()
        icons = {}
        for app in DEFAULT_APPS:
            path = _application_path(app.tile_id)
            if path:
                icon = provider.icon(QFileInfo(path))
                if not icon.isNull():
                    icons[app.tile_id] = icon
        return icons

    def set_orbit_angle(self, orbit_angle):
        """Revolve the 3D app cards around the elliptical orbital deck."""
        angle = float(orbit_angle)
        if abs(angle - self._orbit_angle) < 1e-4:
            return
        self._orbit_angle = angle
        self.tile_rects, self._tile_depths = compute_arc_tile_layout(
            self.screen_width,
            self.screen_height,
            orbit_angle=self._orbit_angle,
        )
        if abs(angle - self._last_mask_orbit) >= 0.02:
            self._last_mask_orbit = angle
            self._build_window_region()
        self.update()

    def show_animated(self):
        self._hiding = False
        self._pop_anim.stop()
        self._open_progress = 0.0
        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self._pop_anim.setDuration(440)
        self._pop_anim.setEasingCurve(QEasingCurve.Type.OutBack)
        self._pop_anim.setStartValue(0.0)
        self._pop_anim.setEndValue(1.0)
        self._pop_anim.start()
        if not self._hover_timer.isActive():
            self._hover_timer.start()
        self.update()

    def hide_animated(self):
        if not self.isVisible():
            self.setWindowOpacity(0.0)
            self._hover_timer.stop()
            return
        self._hiding = True
        self._pop_anim.stop()
        self._pop_anim.setDuration(200)
        self._pop_anim.setEasingCurve(QEasingCurve.Type.InCubic)
        self._pop_anim.setStartValue(self._open_progress)
        self._pop_anim.setEndValue(0.0)
        self._pop_anim.start()

    def _on_pop_value(self, value):
        self._open_progress = float(value)
        if self._hiding:
            self.setWindowOpacity(max(0.0, min(1.0, self._open_progress)))
        self.update()

    def _finish_pop_anim(self):
        if self._hiding:
            self.hide()
            self._hiding = False
            self._hover_timer.stop()

    def _tick_hover_animations(self):
        changed = False
        for tile_id, current in list(self._hover_levels.items()):
            target = 1.0 if tile_id == self.hovered_tile else 0.0
            if abs(current - target) > 0.01:
                step = 0.22 if target > current else -0.16
                self._hover_levels[tile_id] = max(0.0, min(1.0, current + step))
                changed = True
            elif current != target:
                self._hover_levels[tile_id] = target
                changed = True
        if changed:
            self.update()

    def set_air_state(self, hovered_tile, dwell_ready=False):
        if self.hovered_tile == hovered_tile and self.dwell_ready == bool(dwell_ready):
            return
        self.hovered_tile = hovered_tile
        self.dwell_ready = bool(dwell_ready)
        if self.isVisible() and not self._hover_timer.isActive():
            self._hover_timer.start()
        self.update()

    def set_status(self, text):
        text_str = str(text)
        if self.status == text_str:
            return
        self.status = text_str
        self.update()

    def closeEvent(self, event):
        self._hover_timer.stop()
        self._pop_anim.stop()
        super().closeEvent(event)

    def _draw_fallback_icon(self, painter, app, center, size_scale=1.0):
        painter.save()
        painter.setPen(QPen(QColor(224, 242, 254, 245), 2))
        font = QFont("Consolas", max(10, int(round(15 * size_scale))), QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(
            QRect(center.x() - 32, center.y() - 26, 64, 52),
            Qt.AlignmentFlag.AlignCenter,
            app.fallback_glyph.strip(),
        )
        painter.restore()

    def _draw_corner_brackets(self, painter, rect, color, size=8):
        painter.save()
        painter.setPen(QPen(color, 1.5))
        x1, y1, x2, y2 = rect.left(), rect.top(), rect.right(), rect.bottom()
        painter.drawLine(x1, y1 + size, x1, y1)
        painter.drawLine(x1, y1, x1 + size, y1)
        painter.drawLine(x2 - size, y1, x2, y1)
        painter.drawLine(x2, y1, x2, y1 + size)
        painter.drawLine(x1, y2 - size, x1, y2)
        painter.drawLine(x1, y2, x1 + size, y2)
        painter.drawLine(x2 - size, y2, x2, y2)
        painter.drawLine(x2, y2 - size, x2, y2)
        painter.restore()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)

        open_t = self._open_progress
        header_alpha = max(0.0, min(1.0, open_t))

        # 1. Floating Navy Programming Console Header
        painter.save()
        painter.setOpacity(header_alpha)
        hdr = self.header_rect.translated(0, int(round((1.0 - header_alpha) * -14)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 6, 18, 180))
        painter.drawRoundedRect(hdr.translated(4, 6), 14, 14)

        hdr_grad = QLinearGradient(hdr.topLeft(), hdr.bottomLeft())
        hdr_grad.setColorAt(0.0, QColor(11, 25, 61, 238))
        hdr_grad.setColorAt(1.0, QColor(5, 13, 34, 242))
        painter.setPen(QPen(QColor(56, 189, 248, 200), 1.5))
        painter.setBrush(hdr_grad)
        painter.drawRoundedRect(hdr, 14, 14)

        painter.setPen(QColor(56, 189, 248, 240))
        painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        painter.drawText(
            QRect(hdr.left() + 14, hdr.top() + 5, hdr.width() - 28, 18),
            Qt.AlignmentFlag.AlignCenter,
            "AIRTOUCH // 3D ORBITAL DESKTOP CONSOLE",
        )
        painter.setPen(QColor(226, 242, 255, 235))
        painter.setFont(QFont("Segoe UI", 9, QFont.Weight.Medium))
        painter.drawText(
            QRect(hdr.left() + 14, hdr.top() + 24, hdr.width() - 28, 22),
            Qt.AlignmentFlag.AlignCenter,
            self.status,
        )
        painter.restore()

        # 2. 3D Pop-Out & Depth-Sorted Orbital Cards
        arc_center_x = self.screen_width / 2.0
        arc_center_y = self.screen_height * 0.50
        total_cards = max(1, len(DEFAULT_APPS))

        indexed_apps = list(enumerate(DEFAULT_APPS))
        indexed_apps.sort(
            key=lambda pair: (
                1.0 if pair[1].tile_id == self.hovered_tile else 0.0,
                self._tile_depths.get(pair[1].tile_id, 0.5),
            )
        )

        for idx, app in indexed_apps:
            x1, y1, x2, y2 = self.tile_rects[app.tile_id]
            base_rect = QRect(x1, y1, x2 - x1, y2 - y1)
            depth = self._tile_depths.get(app.tile_id, 0.5)

            stagger_delay = (idx / total_cards) * 0.24
            if self._hiding:
                card_t = max(0.0, min(1.0, open_t))
            else:
                card_t = (
                    1.0
                    if open_t >= 0.999
                    else max(0.0, (open_t - stagger_delay) / max(0.01, 1.0 - stagger_delay))
                )
            if card_t <= 0.01:
                continue

            hover_amt = self._hover_levels.get(app.tile_id, 0.0)
            hovered = app.tile_id == self.hovered_tile

            depth_scale = 0.88 + 0.18 * depth
            scale = (0.48 + 0.52 * card_t) * depth_scale * (1.0 + 0.07 * hover_amt)
            pop_y_offset = (1.0 - min(1.15, card_t)) * 46.0 - (11.0 * hover_amt)
            dx_from_center = (base_rect.center().x() - arc_center_x) * (1.0 - min(1.0, card_t)) * 0.24
            dy_from_center = (base_rect.center().y() - arc_center_y) * (1.0 - min(1.0, card_t)) * 0.20

            card_w = int(round(base_rect.width() * scale))
            card_h = int(round(base_rect.height() * scale))
            cx = int(round(base_rect.center().x() - dx_from_center))
            cy = int(round(base_rect.center().y() - dy_from_center + pop_y_offset))
            rect = QRect(cx - card_w // 2, cy - card_h // 2, card_w, card_h)

            painter.save()
            depth_alpha = 0.85 + 0.15 * depth
            painter.setOpacity(max(0.0, min(1.0, card_t * depth_alpha)))

            # Multi-layer 3D drop shadow
            shadow_dx = int(round(4 + 4 * hover_amt + 2 * depth))
            shadow_dy = int(round(6 + 7 * hover_amt + 3 * depth))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(1, 4, 14, int(115 + 55 * hover_amt)))
            painter.drawRoundedRect(rect.translated(shadow_dx + 2, shadow_dy + 3), 20, 20)
            painter.setBrush(QColor(2, 8, 24, 195))
            painter.drawRoundedRect(rect.translated(shadow_dx, shadow_dy), 20, 20)

            # 3D extruded bottom depth rim
            depth_rect = rect.translated(0, int(round(4 + 2 * hover_amt)))
            painter.setBrush(
                QColor(
                    max(4, app.accent[0] // 5),
                    max(10, app.accent[1] // 4),
                    max(32, app.accent[2] // 3),
                    245,
                )
            )
            painter.drawRoundedRect(depth_rect, 20, 20)

            # Deep Navy Programming Gradient Body
            body_grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
            if hovered or hover_amt > 0.25:
                body_grad.setColorAt(0.0, QColor(14, 34, 82, 246))
                body_grad.setColorAt(0.55, QColor(9, 23, 56, 246))
                body_grad.setColorAt(1.0, QColor(5, 13, 35, 250))
            else:
                body_grad.setColorAt(0.0, QColor(10, 22, 54, 234))
                body_grad.setColorAt(0.6, QColor(7, 16, 40, 238))
                body_grad.setColorAt(1.0, QColor(4, 10, 26, 242))

            border_color = QColor(
                app.accent[0],
                app.accent[1],
                app.accent[2],
                255 if hovered else int(135 + 65 * depth),
            )
            painter.setPen(QPen(border_color, 2.2 if hovered else 1.3))
            painter.setBrush(body_grad)
            painter.drawRoundedRect(rect, 20, 20)

            # Specular top-glass highlight
            glass_path = QPainterPath()
            glass_rect = QRect(
                rect.left() + 4,
                rect.top() + 3,
                rect.width() - 8,
                max(10, rect.height() // 2 - 4),
            )
            glass_path.addRoundedRect(glass_rect, 16, 16)
            glass_grad = QLinearGradient(glass_rect.topLeft(), glass_rect.bottomLeft())
            glass_grad.setColorAt(0.0, QColor(147, 197, 253, 44 if hovered else 24))
            glass_grad.setColorAt(1.0, QColor(147, 197, 253, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glass_grad)
            painter.drawPath(glass_path)

            self._draw_corner_brackets(
                painter,
                rect.adjusted(6, 6, -6, -6),
                QColor(56, 189, 248, 220 if hovered else 90),
                size=7,
            )
            painter.setPen(QColor(125, 211, 252, 225 if hovered else 150))
            painter.setFont(QFont("Consolas", 8, QFont.Weight.Bold))
            painter.drawText(
                QRect(rect.left() + 10, rect.top() + 7, 40, 15),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"[{idx + 1:02d}]",
            )
            if hovered:
                painter.setPen(QColor(52, 211, 153, 245))
                painter.drawText(
                    QRect(rect.right() - 52, rect.top() + 7, 42, 15),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    "EXEC",
                )

            icon_center = QPoint(rect.center().x(), rect.top() + int(round(rect.height() * 0.44)))
            glow_radius = int(round((34 + 8 * hover_amt) * scale))
            rad_grad = QRadialGradient(icon_center, glow_radius)
            rad_grad.setColorAt(0.0, QColor(*app.accent, 150 if hovered else 78))
            rad_grad.setColorAt(0.65, QColor(*app.accent, 55 if hovered else 20))
            rad_grad.setColorAt(1.0, QColor(*app.accent, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(rad_grad)
            painter.drawEllipse(icon_center, glow_radius, glow_radius)

            socket_r = int(round((25 + 3 * hover_amt) * scale))
            painter.setBrush(QColor(4, 11, 29, 235))
            painter.setPen(QPen(QColor(*app.accent, 230 if hovered else 135), 1.6))
            painter.drawEllipse(icon_center, socket_r, socket_r)

            icon = self._icons.get(app.tile_id)
            if icon is not None:
                icon_px = int(round((34 + 4 * hover_amt) * scale))
                pixmap = icon.pixmap(icon_px, icon_px)
                painter.drawPixmap(
                    QRect(
                        icon_center.x() - icon_px // 2,
                        icon_center.y() - icon_px // 2,
                        icon_px,
                        icon_px,
                    ),
                    pixmap,
                )
            else:
                self._draw_fallback_icon(painter, app, icon_center, size_scale=scale)

            if hovered:
                ring_color = QColor(56, 224, 255, 245 if self.dwell_ready else 185)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.setPen(QPen(ring_color, 2.5 if self.dwell_ready else 1.8))
                painter.drawEllipse(icon_center, socket_r + 6, socket_r + 6)

            painter.setPen(QColor(236, 244, 255, 250))
            painter.setFont(
                QFont("Segoe UI", max(8, int(round(8.5 * scale))), QFont.Weight.DemiBold)
            )
            painter.drawText(
                QRect(rect.left() + 5, rect.bottom() - int(round(34 * scale)), rect.width() - 10, 30),
                Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                app.label,
            )

            painter.restore()

        # 3. Deep Navy 3D Exit Button
        painter.save()
        painter.setOpacity(header_alpha)
        ex = self.exit_rect
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(2, 6, 18, 190))
        painter.drawRoundedRect(ex.translated(3, 5), 12, 12)
        ex_grad = QLinearGradient(ex.topLeft(), ex.bottomLeft())
        ex_grad.setColorAt(0.0, QColor(15, 28, 62, 238))
        ex_grad.setColorAt(1.0, QColor(8, 16, 40, 244))
        painter.setPen(QPen(QColor(244, 114, 142, 215), 1.5))
        painter.setBrush(ex_grad)
        painter.drawRoundedRect(ex, 12, 12)
        painter.setPen(QColor(255, 228, 234, 245))
        painter.setFont(QFont("Consolas", 9, QFont.Weight.Bold))
        painter.drawText(ex, Qt.AlignmentFlag.AlignCenter, "×  EXIT UI")
        painter.restore()

        painter.end()

    def mousePressEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(event)
        point = event.position().toPoint()
        if self.exit_rect.contains(point):
            self.exitRequested.emit()
            return
        for tile_id, bounds in self.tile_rects.items():
            x1, y1, x2, y2 = bounds
            if QRect(x1, y1, x2 - x1, y2 - y1).contains(point):
                self.appSelected.emit(tile_id)
                return
        super().mousePressEvent(event)


class AirCursorWindow(QWidget):
    """Full-screen visual cursor that never intercepts desktop mouse input."""

    def __init__(self, screen_geometry, parent=None):
        flags = (
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowTransparentForInput
        )
        super().__init__(parent, flags)
        self.screen_geometry = screen_geometry
        self.setGeometry(screen_geometry)
        self.setWindowTitle("AirTouch Air Cursor")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.cursor_local = None
        self.hide()

    def set_cursor_position(self, cursor_xy):
        if cursor_xy is None:
            self.hide_cursor()
            return
        self.cursor_local = QPoint(
            int(cursor_xy[0] - self.screen_geometry.x()),
            int(cursor_xy[1] - self.screen_geometry.y()),
        )
        if not self.isVisible():
            self.show()
            self.raise_()
        self.update()

    def hide_cursor(self):
        self.cursor_local = None
        self.hide()

    def paintEvent(self, _event):
        if self.cursor_local is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = self.cursor_local
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(255, 207, 0, 62))
        painter.drawEllipse(center, 29, 29)
        painter.setBrush(QColor(255, 226, 92, 52))
        painter.drawEllipse(center, 21, 21)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        arrow = QPolygon(
            [
                center,
                center + QPoint(5, 30),
                center + QPoint(12, 23),
                center + QPoint(19, 35),
                center + QPoint(24, 32),
                center + QPoint(17, 20),
                center + QPoint(28, 18),
            ]
        )
        painter.setPen(QPen(QColor(74, 55, 0, 250), 2))
        painter.setBrush(QColor(255, 214, 0, 255))
        painter.drawPolygon(arrow)
        painter.end()


class CameraPreviewWindow(QMainWindow):
    """Foreground monitoring preview, hidden without stopping camera capture."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("AirTouch Virtual Desktop - Camera Monitoring")
        self.setMinimumSize(820, 500)
        self.resize(1040, 640)
        self.preview = QLabel("Starting camera…")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setStyleSheet(
            "QLabel { background: #071126; color: #dbeafe; font-size: 18px; }"
        )
        self.setCentralWidget(self.preview)

    def set_frame(self, image):
        pixmap = QPixmap.fromImage(image)
        if not pixmap.isNull():
            self.preview.setPixmap(
                pixmap.scaled(
                    self.preview.size(),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

    def set_message(self, text):
        self.preview.setText(str(text))

    def closeEvent(self, event):
        # Closing the preview is a visibility action, never a camera shutdown.
        event.ignore()
        self.hide()
