#!/usr/bin/env python3
"""Draws the start menu and Calamares images. The boot animation has its own: make-boot-images.py."""
from pathlib import Path

from PIL import Image, ImageDraw

OVERLAY = Path(__file__).resolve().parent.parent / "overlay"
CALAMARES = OVERLAY / "etc/calamares/branding/periphery"
GRUB = OVERLAY / "usr/share/grub/themes/periphery"
GREEN, CREAM, MINT = "#4A7A68", "#F1EEE4", "#4FA685"
SS = 8      # draw large, then shrink, for smooth edges


def box(width, height, radius, color):
    img = Image.new("RGBA", (width * SS, height * SS))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, width * SS - 1, height * SS - 1), radius * SS, fill=color)
    return img.resize((width, height), Image.LANCZOS)


def circle(size, color):
    return box(size, size, size / 2, color)


def logo(size):
    """Same numbers as periphery-logo.svg, without its margin."""
    img = circle(size, GREEN)
    dot = circle(round(size * 0.228), CREAM)
    img.alpha_composite(dot, (round(size * 0.721 - dot.width / 2), round(size * 0.306 - dot.height / 2)))
    return img


def main():
    side = Image.new("RGBA", (160, 160))        # the sidebar leaves no room around it
    side.alpha_composite(logo(104), (28, 30))
    side.save(CALAMARES / "logo.png")
    logo(160).save(CALAMARES / "banner.png")

    ring = Image.new("RGBA", (200 * SS, 200 * SS))      # the logo inside the ring from our apps, closed
    pen = ImageDraw.Draw(ring)
    pen.ellipse((10 * SS, 10 * SS, 190 * SS, 190 * SS), outline=MINT, width=3 * SS)
    pen.ellipse((92 * SS, 3 * SS, 108 * SS, 19 * SS), fill=MINT)
    ring = ring.resize((200, 200), Image.LANCZOS)
    ring.alpha_composite(logo(112), (44, 44))
    ring.save(GRUB / "logo.png")
    # GRUB stretches the middle of a box that is cut in nine pieces.
    selected = box(36, 36, 11, "#333336")
    for row, vertical in enumerate(("n", "", "s")):
        for column, horizontal in enumerate(("w", "", "e")):
            piece = selected.crop((column * 12, row * 12, column * 12 + 12, row * 12 + 12))
            piece.save(GRUB / f"select_{vertical + horizontal or 'c'}.png")


if __name__ == "__main__":
    main()
