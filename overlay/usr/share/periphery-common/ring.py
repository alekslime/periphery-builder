"""Periphery's ring: a thin circle that fills up, with the dot travelling along it. Shared by our apps."""
import math

import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
from gi.repository import Adw, Gtk  # noqa: E402

TOP = -math.pi / 2


class Ring(Gtk.Overlay):
    """The line takes the text colour of this widget's "ring" style, the faint circle that of the window."""

    def __init__(self, child, size=230, moved=None):
        super().__init__(halign=Gtk.Align.CENTER)
        self.shown = 0.0
        self.moved = moved or (lambda _shown: None)
        self.area = Gtk.DrawingArea(content_width=size, content_height=size, css_classes=["ring"])
        self.area.set_draw_func(self._draw)
        self.set_child(self.area)
        child.set_halign(Gtk.Align.CENTER)
        child.set_valign(Gtk.Align.CENTER)
        self.add_overlay(child)
        target = Adw.CallbackAnimationTarget.new(self._move)
        self.spring = Adw.SpringAnimation.new(self, 0, 0, Adw.SpringParams.new(1, 1, 22), target)
        self.spring.set_epsilon(0.0005)
        self.steady = Adw.TimedAnimation.new(self, 0, 0, 1000, target)
        self.steady.set_easing(Adw.Easing.LINEAR)

    def set(self, done, steady=False):
        """Glide to a value from 0 to 1. Steady takes exactly a second, for clocks that tick."""
        self.spring.pause()
        self.steady.pause()
        glide = self.steady if steady else self.spring
        glide.set_value_from(self.shown)
        glide.set_value_to(done)
        glide.play()

    def _move(self, value):
        self.shown = min(1.0, max(0.0, value))
        self.moved(self.shown)
        self.area.queue_draw()

    def _draw(self, area, cr, width, height):
        ink, line = self.get_color(), area.get_color()
        radius, end = min(width, height) / 2 - 12, TOP + 2 * math.pi * self.shown
        cr.translate(width / 2, height / 2)
        cr.set_line_width(5)
        cr.set_line_cap(1)      # round
        cr.set_source_rgba(ink.red, ink.green, ink.blue, 0.10)
        cr.arc(0, 0, radius, 0, 2 * math.pi)
        cr.stroke()
        if self.shown <= 0:
            return
        cr.set_source_rgba(line.red, line.green, line.blue, line.alpha)
        cr.arc(0, 0, radius, TOP, end)
        cr.stroke()
        cr.arc(math.cos(end) * radius, math.sin(end) * radius, 9, 0, 2 * math.pi)
        cr.fill()
