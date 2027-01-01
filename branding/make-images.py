#!/usr/bin/env python3
"""Draws the boot splash, GRUB, login and installer images, so they all share one logo."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OVERLAY = Path(__file__).resolve().parent.parent / "overlay"
PLYMOUTH = OVERLAY / "usr/share/plymouth/themes/periphery"
CALAMARES = OVERLAY / "etc/calamares/branding/periphery"
GRUB = OVERLAY / "usr/share/grub/themes/periphery"
GREEN, CREAM, SAND = "#4A7A68", "#F1EEE4", "#C8B08A"
FONT = "/usr/share/fonts/truetype/ubuntu/Ubuntu[wdth,wght].ttf"
SS = 8      # draw large, then shrink, for smooth edges


def box(width, height, radius, color, outline=None):
    img = Image.new("RGBA", (width * SS, height * SS))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, width * SS - 1, height * SS - 1), radius * SS, fill=color,
                                          outline=outline, width=SS * 2 if outline else 0)
    return img.resize((width, height), Image.LANCZOS)


def circle(size, color):
    return box(size, size, size / 2, color)


def logo(size):
    """Same numbers as periphery-logo.svg, without its margin."""
    img = circle(size, GREEN)
    dot = circle(round(size * 0.228), CREAM)
    img.alpha_composite(dot, (round(size * 0.721 - dot.width / 2), round(size * 0.306 - dot.height / 2)))
    return img


def text(words, size, color=CREAM, weight=500):
    font = ImageFont.truetype(FONT, size * 2)
    font.set_variation_by_axes([100, weight])
    left, top, right, bottom = (round(v) for v in font.getbbox(words))
    img = Image.new("RGBA", (right - left + 4, bottom - top + 4))
    ImageDraw.Draw(img).text((2 - left, 2 - top), words, font=font, fill=color)
    return img.resize((img.width // 2, img.height // 2), Image.LANCZOS)


def main():
    circle(132, GREEN).save(PLYMOUTH / "disc.png")
    circle(30, CREAM).save(PLYMOUTH / "dot.png")
    text("Periphery", 30).save(PLYMOUTH / "logo.png")
    box(320, 46, 12, "#22352D", SAND).save(PLYMOUTH / "entry.png")
    circle(9, CREAM).save(PLYMOUTH / "bullet.png")

    side = Image.new("RGBA", (160, 160))        # the sidebar leaves no room around it
    side.alpha_composite(logo(104), (28, 30))
    side.save(CALAMARES / "logo.png")
    logo(160).save(CALAMARES / "banner.png")

    logo(112).save(GRUB / "logo.png")
    # GRUB stretches the middle of a box that is cut in nine pieces.
    selected = box(36, 36, 10, SAND)
    for row, vertical in enumerate(("n", "", "s")):
        for column, horizontal in enumerate(("w", "", "e")):
            piece = selected.crop((column * 12, row * 12, column * 12 + 12, row * 12 + 12))
            piece.save(GRUB / f"select_{vertical + horizontal or 'c'}.png")

    word, mark = text("Periphery", 26), logo(40)
    login = Image.new("RGBA", (mark.width + 14 + word.width, 44))
    login.alpha_composite(mark, (0, 2))
    login.alpha_composite(word, (mark.width + 14, 9))
    login.save(OVERLAY / "usr/share/pixmaps/periphery-login.png")


if __name__ == "__main__":
    main()
