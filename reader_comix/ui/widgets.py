"""Reusable Qt reading widgets extracted without changing their behavior."""
from time import monotonic
from ..reading.page_queue import planner
from bisect import bisect_right
from PySide6.QtCore import (Qt, QTimer, Signal, QRect, QRectF, QPropertyAnimation,
                            QEasingCurve, QAbstractAnimation)
from PySide6.QtGui import QPixmap, QPainter, QColor, QIcon
from PySide6.QtWidgets import (QApplication, QLabel, QFrame, QHBoxLayout,
                               QToolButton, QMenu, QAbstractScrollArea)
from ..formats.openers import TEXT_BOOKS
from ..runtime_log import page_failure
from .theme import HIGHLIGHT_COLORS, brand_colors

class SelectionPopup(QFrame):
    """Pequena barra contextual, aberta somente ao terminar a seleção."""
    def __init__(self, reader):
        super().__init__(reader, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.reader = reader
        self.setObjectName('selectionPopup')
        self.setStyleSheet('#selectionPopup {background: #292929; border: 1px solid #555; border-radius: 6px;}'
            'QToolButton {color: #eee; background: transparent; border: none; padding: 8px;}'
            'QToolButton:hover {background: #444; border-radius: 4px;}')
        row = QHBoxLayout(self)
        row.setContentsMargins(5, 3, 5, 3)
        row.setSpacing(2)
        self.buttons = {}
        for title, callback in [('Marcador', reader.bookmark_selection), ('Copiar', reader.copy_selection),
                                ('Comentário', reader.comment_selection)]:
            button = QToolButton(self)
            button.setText(title)
            button.clicked.connect(lambda checked=False, fn=callback: self.run_action(fn))
            row.addWidget(button)
            self.buttons[title] = button
        color = QToolButton(self)
        color.setText('Destacar')
        color.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(color)
        for name, value in HIGHLIGHT_COLORS.items():
            swatch = QPixmap(14,14)
            swatch.fill(QColor(value))
            action = menu.addAction(QIcon(swatch), name)
            action.triggered.connect(lambda checked=False, c=value: self.run_action(lambda: reader.highlight_selection(c)))
        menu.addSeparator()
        menu.addAction('Outra cor…', lambda: self.run_action(reader.choose_selection_color))
        color.setMenu(menu)
        row.insertWidget(1, color)
        self.buttons['Destacar'] = color

    def dismiss(self):
        was_visible = self.isVisible()
        self.hide()
        if was_visible:
            self.reader.activateWindow()
            (self.reader.flow if self.reader.continuous else self.reader.scroll).setFocus()

    def run_action(self, callback):
        self.dismiss()
        callback()

    def show_near(self, global_position):
        self.adjustSize()
        screen = QApplication.screenAt(global_position) or self.reader.screen()
        bounds = screen.availableGeometry()
        x = max(bounds.left(), min(global_position.x()-self.width()//2, bounds.right()-self.width()+1))
        y = global_position.y()+14
        if y+self.height() > bounds.bottom():
            y = global_position.y()-self.height()-14
        self.move(x, max(bounds.top(), y))
        self.show()
        self.raise_()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.dismiss()
        elif event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() in (Qt.Key.Key_C, Qt.Key.Key_H, Qt.Key.Key_D):
            callbacks = {Qt.Key.Key_C: self.reader.copy_selection, Qt.Key.Key_H: self.reader.highlight_selection,
                         Qt.Key.Key_D: self.reader.bookmark_selection}
            self.run_action(callbacks[event.key()])
        else:
            super().keyPressEvent(event)


class PageLabel(QLabel):
    """A imagem e as anotações usam a mesma transformação, em qualquer zoom."""
    def __init__(self, reader):
        super().__init__('Abra um CBZ, CBR, PDF ou EPUB para começar.\n\nCtrl+O')
        self.reader = reader

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.reader.book and not self.reader.continuous:
            painter = QPainter(self)
            for index, rect in self.reader.page_rectangles():
                self.reader.paint_annotations(painter, index, rect)
            painter.end()


class ContinuousView(QAbstractScrollArea):
    """Faixa vertical virtual: somente páginas próximas são decodificadas.

    As dimensões desconhecidas são estimadas. Ao descobrir o tamanho real,
    recalcula o layout mantendo a página e a posição relativa na tela.
    """
    positionChanged = Signal(int, float)

    def __init__(self):
        super().__init__()
        self.book = None
        self.overlay = lambda painter, index, rect: None
        self.animation = QPropertyAnimation(self.verticalScrollBar(), b'value', self)
        # Linear progress avoids the perceived stop at the end of every scroll
        # impulse produced by InOutCubic (which decelerates to zero each time).
        self.animation.setEasingCurve(QEasingCurve.Type.Linear)
        self.animation.setDuration(180)
        self.target_y = 0
        self.centered_target = None
        self.verticalScrollBar().sliderPressed.connect(self.stop_animation)
        self.sizes = []
        self.tops = []
        self.heights = []
        self.widths = []
        self.cache = {}
        # Bound prefetched raster memory, preserving pages currently on screen.
        import os
        self.cache_limit_bytes = (64 if os.getenv('CMX_CACHE_MIB') == '64' else 128) * 1024**2
        self.skipped_prefetch = set()
        self.transform = lambda pixmap: pixmap
        self.errors = {}
        self.mode = 'width'
        self.scale = 1.0
        self.busy = False
        self._next_page = planner()
        self._revision = 0
        self._quiet_at = 0
        self.loader = QTimer(self)
        self.loader.setSingleShot(True)
        self.loader.timeout.connect(self.load_nearby)
        self.verticalScrollBar().valueChanged.connect(self.scrolled)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def stop_animation(self):
        self.centered_target = None
        self.animation.stop()
        self.target_y = self.verticalScrollBar().value()

    def scroll_to(self, value, smooth=True):
        bar = self.verticalScrollBar()
        self.target_y = max(bar.minimum(), min(bar.maximum(), round(value)))
        if self.animation.state() == QAbstractAnimation.State.Running and self.animation.endValue() == self.target_y:
            return  # Do not reset a transition already travelling to this target.
        self.animation.stop()
        if smooth and self.target_y != bar.value():
            distance = abs(self.target_y - bar.value())
            # Use approximately consistent speed; short wheel steps are not
            # artificially stretched to the same time as entire-page jumps.
            self.animation.setDuration(max(70, min(210, round(distance / 2.8))))
            self.animation.setStartValue(bar.value())
            self.animation.setEndValue(self.target_y)
            self.animation.start()
        else:
            bar.setValue(self.target_y)

    def scroll_by(self, delta):
        self.centered_target = None
        base = (self.target_y if self.animation.state() == QAbstractAnimation.State.Running
                else self.verticalScrollBar().value())
        self.scroll_to(base + delta)

    def center_y(self, index):
        return round(self.tops[index] + self.heights[index] / 2 - self.viewport().height() / 2)

    def center_page_index(self):
        if not self.tops:
            return 0
        middle = self.verticalScrollBar().value() + self.viewport().height() / 2
        return max(0, min(len(self.tops)-1, bisect_right(self.tops, middle)-1))

    def _raster(self, index):
        from ..formats.comic import ComicArchive
        if self.mode == 'page' and type(self.book) is ComicArchive and self.book._local and not self.book.is_rar:
            pix, original = self.book.fitted_page(index, self.viewport().size() * self.devicePixelRatioF())
        else:
            pix = self.book.pixmap(index)
            original = (pix.width(), pix.height())
        factor = (8_000_000 / (pix.width() * pix.height())) ** 0.5
        if factor < 1:
            pix = pix.scaled(max(1, round(pix.width()*factor)), max(1, round(pix.height()*factor)),
                             Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return pix, original

    def navigate_page(self, direction):
        if not self.book or self.animation.state() == QAbstractAnimation.State.Running:
            return
        current = self.centered_target if self.centered_target is not None else self.center_page_index()
        target = max(0, min(len(self.tops)-1, current + direction))
        if target == current:
            return
        # Descobre o tamanho real antes de calcular o destino em quadrinhos.
        pixmap = self.cache.get(target)
        if pixmap is None and target not in self.errors:
            try:
                pinned = set(self.visible_indices())
                pinned.add(target)
                self.reserve_page(target, pinned)
                pixmap, self.sizes[target] = self._raster(target)
                self.cache[target] = self.transform(pixmap, target)
                self.enforce_cache_budget(pinned)
            except Exception as error:
                from ..cloud.remote_books import RemotePagePending
                if isinstance(error, RemotePagePending):
                    self.loader.start(150)
                else:
                    self.errors[target] = page_failure(error)
            self.relayout()
        self.centered_target = target
        self.horizontalScrollBar().setValue(self.horizontalScrollBar().maximum() // 2)
        self.scroll_to(self.center_y(target))

    def invalidate_requests(self):
        self._revision += 1
        self._quiet_at = monotonic() + 0.075

    def detach(self):
        self.invalidate_requests()
        self.stop_animation()
        self.loader.stop()
        self.book = None
        self.cache.clear()
        self.skipped_prefetch.clear()
        self.errors.clear()
        self.sizes = []
        self.tops = []
        self.heights = []
        self.widths = []
        self.busy = True
        self.verticalScrollBar().setRange(0, 0)
        self.horizontalScrollBar().setRange(0, 0)
        self.busy = False
        self.viewport().update()

    def attach(self, book, index, fraction, mode, scale):
        self.detach()
        self.book = book
        self.sizes = ([book.page_size(i) for i in book.pages] if isinstance(book, TEXT_BOOKS)
                      else [(800, 1200)] * len(book.pages))
        self.mode, self.scale = mode, scale
        self.relayout((index, fraction))
        self.loader.start(0)

    def anchor(self):
        if not self.tops:
            return (0, 0.0)
        value = self.verticalScrollBar().value()
        index = max(0, min(len(self.tops) - 1, bisect_right(self.tops, value) - 1))
        return index, min(0.999, max(0.0, (value - self.tops[index]) / self.heights[index]))

    def relayout(self, anchor=None):
        if not self.book:
            return
        if anchor is None:
            anchor = self.anchor()
        self.busy = True
        view_width = max(1, self.viewport().width() - 16)
        view_height = max(1, self.viewport().height() - 16)
        self.tops, self.widths, self.heights = [], [], []
        top = 0
        for width, height in self.sizes:
            factor = self.scale
            if self.mode == 'width':
                factor = view_width / width
            elif self.mode == 'page':
                factor = min(view_width / width, view_height / height)
            # Limites geométricos independentes da resolução do cache.
            factor = min(factor, 12000 / max(width, height))
            self.tops.append(top)
            self.widths.append(max(1, round(width * factor)))
            self.heights.append(max(1, round(height * factor)))
            top += self.heights[-1] + 12
        self.horizontalScrollBar().setRange(0, max(0, max(self.widths) + 16 - self.viewport().width()))
        self.horizontalScrollBar().setPageStep(self.viewport().width())
        self.verticalScrollBar().setRange(0, max(0, top - 12 - self.viewport().height()))
        self.verticalScrollBar().setPageStep(max(1, self.viewport().height() - 40))
        self.verticalScrollBar().setSingleStep(60)
        index, fraction = anchor
        index = min(max(0, index), len(self.tops) - 1)
        self.verticalScrollBar().setValue(round(self.tops[index] + fraction * self.heights[index]))
        self.busy = False
        self.viewport().update()

    def set_mode(self, mode, scale):
        self.invalidate_requests()
        self.stop_animation()
        if self.mode == 'page' and mode != 'page':
            self.cache.clear()
            self.skipped_prefetch.clear()
        self.mode, self.scale = mode, scale
        self.relayout()
        self.loader.start(0)

    def jump(self, index, fraction=0.0, smooth=False):
        self.centered_target = None
        if self.book:
            index = max(0, min(len(self.tops) - 1, index))
            self.scroll_to(self.tops[index] + fraction * self.heights[index], smooth)
            self.scrolled()

    def visible_indices(self):
        if not self.tops:
            return []
        first = self.anchor()[0]
        bottom = self.verticalScrollBar().value() + self.viewport().height()
        last = min(len(self.tops) - 1, bisect_right(self.tops, bottom))
        return list(range(first, last + 1))

    def enforce_cache_budget(self, visible):
        """Evict only off-screen pages; do not re-decode evicted prefetch forever.

        The QPixmap footprint is estimated at 4 bytes per pixel; actual Qt
        allocations may vary. Always preserve currently visible pages.
        """
        used = sum(pixmap.width() * pixmap.height() * 4 for pixmap in self.cache.values())
        if used <= self.cache_limit_bytes:
            return
        candidates = [i for i in self.cache if i not in visible]
        for index in candidates:
            if used <= self.cache_limit_bytes:
                break
            pixmap = self.cache.pop(index)
            used -= pixmap.width() * pixmap.height() * 4
            self.skipped_prefetch.add(index)

    def reserve_page(self, index, visible):
        # Reserve before decoding. Unknown comic dimensions use a conservative
        # estimate based on the largest currently displayed raster.
        sizes = {i: pix.width() * pix.height() * 4 for i, pix in self.cache.items()}
        width, height = self.sizes[index]
        estimate = min(32_000_000, max(width * height * 4, max(sizes.values(), default=0)))
        used = sum(sizes.values())
        if index not in visible and estimate + sum(sizes.get(i, 0) for i in visible) > self.cache_limit_bytes:
            return False
        for key, cost in sizes.items():
            if used + estimate <= self.cache_limit_bytes:
                break
            if key not in visible:
                del self.cache[key]
                self.skipped_prefetch.add(key)
                used -= cost
        return True

    def load_nearby(self):
        if not self.book or not self.isVisible() or self.window().isMinimized():
            return
        visible = self.visible_indices()
        if not visible:
            return
        first, last = visible[0], visible[-1]
        nearby = range(max(0, first - 1), min(len(self.sizes), last + 2))
        for key in list(self.cache):
            if key not in nearby:
                del self.cache[key]
        for key in visible:
            if key in self.cache:
                self.cache[key] = self.cache.pop(key)
        self.skipped_prefetch.intersection_update(nearby)
        blocked = [i for i in nearby if i in self.cache or i in self.errors
                   or (i in self.skipped_prefetch and not first <= i <= last)]
        delay = self._quiet_at - monotonic()
        moving = self.animation.state() == QAbstractAnimation.State.Running
        index = self._next_page(first, last, len(self.sizes), blocked, delay <= 0 and not moving)
        if index is not None:
            revision = self._revision
            if not self.reserve_page(index, visible):
                self.skipped_prefetch.add(index)
                self.loader.start(0)
                return
            anchor = self.anchor()
            size_changed = False
            try:
                pixmap, original = self._raster(index)
                if revision != self._revision:
                    return
                transformed = self.transform(pixmap, index)
                if revision != self._revision:
                    return
                size_changed = self.sizes[index] != original
                self.sizes[index] = original
                self.cache[index] = transformed
                self.skipped_prefetch.discard(index)
                self.enforce_cache_budget(set(visible))
            except Exception as error:
                if revision != self._revision:
                    return
                from ..cloud.remote_books import RemotePagePending
                if isinstance(error, RemotePagePending):
                    self.loader.start(150)
                    return
                self.errors[index] = page_failure(error)
            if size_changed:
                # Corrige estimativas mantendo o deslocamento restante da animação.
                remaining = self.target_y - self.verticalScrollBar().value()
                running = self.animation.state() == QAbstractAnimation.State.Running
                self.animation.stop()
                self.relayout(anchor)
                if self.centered_target is not None:
                    self.scroll_to(self.center_y(self.centered_target), smooth=running)
                elif running:
                    self.scroll_to(self.verticalScrollBar().value() + remaining)
            self.viewport().update()
            self.loader.start(0)
        else:
            if delay > 0 or moving:
                self.loader.start(max(16 if moving else 1, int(delay * 1000) + 1))
            self.viewport().update()

    def scrolled(self):
        if self.busy or not self.book:
            return
        self.invalidate_requests()
        self.positionChanged.emit(*self.anchor())
        self.viewport().update()
        if self.book:
            self.loader.start(0)

    def scrollContentsBy(self, dx, dy):
        self.viewport().update()

    def paintEvent(self, event):
        painter = QPainter(self.viewport())
        painter.fillRect(self.viewport().rect(), QColor(getattr(self, 'canvas_background', brand_colors()[0])))
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        y_offset = self.verticalScrollBar().value()
        for index in self.visible_indices():
            width, height = self.widths[index], self.heights[index]
            x = max(8, (self.viewport().width() - width) // 2) - self.horizontalScrollBar().value()
            rect = QRect(x, self.tops[index] - y_offset, width, height)
            if index in self.cache:
                painter.drawPixmap(rect, self.cache[index])
                self.overlay(painter, index, QRectF(rect))
            else:
                painter.fillRect(rect, QColor('#30343b'))
                painter.setPen(QColor('white'))
                message = (self.errors[index] if index in self.errors
                           else f"Carregando página {index + 1}…")
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, message)
        painter.end()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.stop_animation()
        self.relayout()
        if self.book:
            self.loader.start(0)
