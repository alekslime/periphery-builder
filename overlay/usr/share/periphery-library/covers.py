"""Book covers, drawn here: the publishers' own covers are not ours to ship.

Each cover has a colour and one simple pattern, and always gets the same ones.
"""
import math

from gi.repository import Gtk, Pango

WIDTH, HEIGHT = 124, 170
# All dark enough for white text.
COLOURS = ["2F6DB5", "A3620F", "39705B", "7A3F6D", "B5483A", "34495E", "5B57A6", "1B7078", "8A4B2A", "A03A5B"]


def _rings(cr, w, h):
    for i in range(1, 7):
        cr.arc(w, h, i * w * 0.17, 0, 2 * math.pi)
        cr.stroke()


def _dots(cr, w, h):
    step = w / 8
    for row in range(8):
        for col in range(9):
            cr.arc(col * step, h - row * step, step * 0.30 * (1 - row / 8), 0, 2 * math.pi)
            cr.fill()


def _waves(cr, w, h):
    for i in range(7):
        y = h - i * h * 0.075
        cr.move_to(0, y)
        for x in range(0, int(w) + 4, 4):
            cr.line_to(x, y + math.sin(x / w * 2 * math.pi + i * 0.6) * h * 0.035)
        cr.stroke()


def _dunes(cr, w, h):
    for top, bend in ((0.62, -0.10), (0.74, 0.10), (0.86, -0.06)):
        cr.move_to(0, h * top)
        cr.curve_to(w * 0.35, h * (top + bend), w * 0.65, h * (top - bend), w, h * top)
        cr.line_to(w, h)
        cr.line_to(0, h)
        cr.fill()


def _steps(cr, w, h):
    for i in range(6):
        height = h * 0.07 * (i + 1)
        cr.rectangle(w * i / 6, h - height, w / 6 - 2, height)
        cr.fill()


def _net(cr, w, h):
    points = [(0.10, 0.92), (0.34, 0.66), (0.52, 0.90), (0.74, 0.60), (0.92, 0.84)]
    for i, (ax, ay) in enumerate(points):
        for bx, by in points[i + 1:i + 3]:
            cr.move_to(ax * w, ay * h)
            cr.line_to(bx * w, by * h)
            cr.stroke()
    for x, y in points:
        cr.arc(x * w, y * h, w * 0.045, 0, 2 * math.pi)
        cr.fill()


def _orbit(cr, w, h):
    cr.arc(w * 0.72, h * 0.74, w * 0.34, 0, 2 * math.pi)
    cr.fill()
    cr.arc(w * 0.72 + w * 0.34 * 0.442, h * 0.74 - w * 0.34 * 0.388, w * 0.34 * 0.228, 0, 2 * math.pi)
    cr.set_source_rgba(1, 1, 1, 0.55)
    cr.fill()


PATTERNS = [_rings, _dunes, _dots, _orbit, _waves, _steps, _net]


def _paint(_area, cr, w, h, colour, pattern):
    cr.set_source_rgb(*(int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4)))
    cr.paint()
    cr.set_source_rgba(1, 1, 1, 0.14)
    cr.set_line_width(w * 0.018)
    pattern(cr, w, h)
    cr.set_source_rgba(0, 0, 0, 0.16)   # the fold next to the spine
    cr.rectangle(w * 0.045, 0, w * 0.014, h)
    cr.fill()


def _text(text, style, lines, **kwargs):
    return Gtk.Label(label=text, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, lines=lines,
                     ellipsize=Pango.EllipsizeMode.END, max_width_chars=1, hexpand=True, css_classes=[style], **kwargs)


def cover(item, large=False):
    """The cover of a book, as a widget."""
    scale = 1.45 if large else 1
    area = Gtk.DrawingArea(content_width=round(WIDTH * scale), content_height=round(HEIGHT * scale))
    area.set_draw_func(_paint, COLOURS[item["look"] % len(COLOURS)], PATTERNS[item["look"] % len(PATTERNS)])
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
    words.append(_text(item["title"], "cover-title", 6))
    words.append(_text(item["author"], "cover-author", 2, vexpand=True, valign=Gtk.Align.END))
    book = Gtk.Overlay(child=area, css_classes=["cover"] + (["large"] if large else []), overflow=Gtk.Overflow.HIDDEN,
                       halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER)
    book.add_overlay(words)
    return book
