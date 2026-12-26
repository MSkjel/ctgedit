"""Pixmaps drawn at the screen's own pixels.

A widget lays out in layout pixels; at 150 % one of them is 1.5 screen pixels. A pixmap made
in layout pixels is stretched on such a screen and looks soft: every pixmap of the UI is made
here with its ratio (or by an icon engine, which Qt gives the ratio)."""

from __future__ import annotations

from typing import Optional, Union

from PySide6 import QtCore, QtGui, QtWidgets


def ratio(widget: Optional[QtWidgets.QWidget] = None) -> float:
    """The screen pixels per layout pixel of ``widget``; without one, of the sharpest screen
    (a pixmap shared by windows)."""
    src = widget if widget is not None else QtGui.QGuiApplication.instance()
    if src is None:
        return 1.0
    return (src.devicePixelRatioF() if widget is not None else src.devicePixelRatio()) or 1.0


def blank(w: float, h: float, dpr: float, fill=QtCore.Qt.transparent) -> QtGui.QPixmap:
    """A pixmap of ``w`` x ``h`` layout pixels to paint on in layout pixels."""
    pm = QtGui.QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
    pm.setDevicePixelRatio(dpr)
    pm.fill(fill)
    return pm


def layout_size(pm: Union[QtGui.QPixmap, QtGui.QImage]) -> QtCore.QSize:
    """The size ``pm`` is drawn at, in layout pixels."""
    return pm.deviceIndependentSize().toSize()


def fixed_icon(pm: QtGui.QPixmap) -> QtGui.QIcon:
    """An icon of ``pm`` that keeps its colours on a selected row (Qt would tint it)."""
    ic = QtGui.QIcon(pm)
    ic.addPixmap(pm, QtGui.QIcon.Selected)
    return ic


def painted_icon(draw, w: int, h: int) -> QtGui.QIcon:
    """An icon of ``w`` x ``h`` layout pixels painted by ``draw(painter)``."""
    pm = blank(w, h, ratio())
    p = QtGui.QPainter(pm)
    p.setRenderHint(QtGui.QPainter.Antialiasing, True)
    try:
        draw(p)
    finally:
        p.end()
    return fixed_icon(pm)


def zoomed(pm, k: float, dpr: float):
    """``pm`` (a QPixmap or a QImage) with ``k`` screen pixels for each of its own, at the
    ratio ``dpr``. A whole-number growth keeps the pixels' edges."""
    size = QtCore.QSize(max(1, int(pm.width() * k + 1e-6)), max(1, int(pm.height() * k + 1e-6)))
    if size != pm.size():
        whole = k >= 2 and abs(k - round(k)) < 1e-6
        mode = QtCore.Qt.FastTransformation if whole else QtCore.Qt.SmoothTransformation
        pm = pm.scaled(size, QtCore.Qt.IgnoreAspectRatio, mode)
    elif pm.devicePixelRatio() != dpr:
        pm = pm.copy()
    pm.setDevicePixelRatio(dpr)
    return pm


def fit(pm, box: QtCore.QSize, dpr: float, max_upscale: float = 0.0):
    """``pm`` (a QPixmap or a QImage) scaled to fit ``box`` layout pixels, its aspect kept, at
    the screen's own pixels. ``max_upscale``: a small picture grows at most this many times
    its layout size (0: to the box)."""
    if pm.isNull():
        return pm
    own = pm.devicePixelRatio()
    k = min(box.width() * own / pm.width(), box.height() * own / pm.height())
    if max_upscale:
        k = min(k, max_upscale)
    return zoomed(pm, k * dpr / own, dpr)
