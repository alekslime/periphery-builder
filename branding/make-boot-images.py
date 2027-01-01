#!/usr/bin/env python3
"""Draws the pieces of the boot animation. periphery.script moves them; the numbers marked "same" are in both."""
import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent.parent / "overlay/usr/share/plymouth/themes/periphery"
GREEN, CREAM, SAND, MINT = (74, 122, 104), (241, 238, 228), (224, 184, 120), (79, 199, 155)
R = 66                  # same
RING = 104              # same
TRAIL, SHOCKS, THREADS = 16, 12, 9      # same
SS = 4


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def shape(size, color, draw, blur=0.0, alpha=1.0):
    """One colour, with a soft or sharp mask drawn large and then shrunk."""
    mask = Image.new("L", (size * SS, size * SS))
    draw(ImageDraw.Draw(mask))
    mask = mask.filter(ImageFilter.GaussianBlur(blur * SS)).resize((size, size), Image.LANCZOS)
    img = Image.new("RGBA", (size, size), (*color, 0))
    img.putalpha(mask.point(lambda v: round(v * alpha)))
    return img


def ball(radius, color, blur=0.0, alpha=1.0):
    size = 2 * math.ceil(radius + 3 * blur + 1)
    c = size * SS / 2
    return shape(size, color, lambda d: d.ellipse([c - radius * SS, c - radius * SS, c + radius * SS, c + radius * SS],
                                                  fill=255), blur, alpha)


def circle(radius, width, color, blur=0.0, alpha=1.0):
    size = 2 * math.ceil(radius + width + 3 * blur + 1)
    c, r = size * SS / 2, (radius + width / 2) * SS
    return shape(size, color, lambda d: d.ellipse([c - r, c - r, c + r, c + r], outline=255, width=round(width * SS)),
                 blur, alpha)


def over(below, above):
    size = max(below.width, above.width)
    img = Image.new("RGBA", (size, size))
    for part in (below, above):
        img.alpha_composite(part, ((size - part.width) // 2, (size - part.height) // 2))
    return img


def turns(t):
    """Same: how far the dot has gone round while it weaves."""
    u = max(0.0, t - 0.25)
    return 0.4 * u + 1.3 * u * u


def weave(t):
    """Same: where the dot is on the ball it weaves."""
    a = 2 * math.pi * turns(t)
    grow = min(1.0, max(0.0, (t - 0.2) / 1.1))
    rad = R * grow * grow * (3 - 2 * grow)
    tilt, roll = 1.15 + 2.6 * t, 1.9 * t
    x, y = math.cos(a) * rad, math.sin(a) * rad * math.cos(tilt)
    return x * math.cos(roll) - y * math.sin(roll), x * math.sin(roll) + y * math.cos(roll)


def thread(start, end):
    """The line the dot leaves between two moments."""
    size = 2 * (R + 16)
    c = size / 2
    steps = [start + (end - start) * i / 60 for i in range(61)]
    points = [((c + x) * SS, (c + y) * SS) for x, y in map(weave, steps)]

    def draw(d):
        for p in points:
            d.ellipse([p[0] - 3 * SS, p[1] - 3 * SS, p[0] + 3 * SS, p[1] + 3 * SS], fill=255)
        d.line(points, fill=255, width=6 * SS, joint="curve")
    line = shape(size, mix(SAND, MINT, 0.25), draw, 1.3, 0.62)
    line.alpha_composite(shape(size, (255, 236, 200), draw, 0.4, 0.16))
    return line


def moment(half_turns):
    """When the dot has done this many half turns."""
    low, high = 0.25, 4.0
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if turns(middle) * 2 < half_turns else (low, middle)
    return low


def words(text, font, size, color):
    face = ImageFont.truetype(font, size * 2)
    try:
        face.set_variation_by_axes([14, 450])
    except (OSError, ValueError):
        pass
    left, top, right, bottom = (round(v) for v in face.getbbox(text))
    img = Image.new("RGBA", (right - left + 4, bottom - top + 4), (*color, 0))
    ImageDraw.Draw(img).text((2 - left, 2 - top), text, font=face, fill=(*color, 255))
    return img.resize((img.width // 2, img.height // 2), Image.LANCZOS)


def field(width, height, radius):
    img = Image.new("RGBA", (width * SS, height * SS))
    ImageDraw.Draw(img).rounded_rectangle((0, 0, width * SS - 1, height * SS - 1), radius * SS, fill=(46, 46, 49, 255),
                                          outline=(74, 74, 78, 255), width=SS)
    return img.resize((width, height), Image.LANCZOS)


def main(font):
    for old in OUT.glob("*.png"):
        old.unlink()
    ball(R, GREEN).save(OUT / "disc.png")
    ball(R, mix(GREEN, CREAM, 0.35)).save(OUT / "flash.png")
    over(ball(13, CREAM, 11, 0.30), ball(15, CREAM)).save(OUT / "dot.png")
    for i in range(TRAIL):
        age = (i + 1) / TRAIL
        ball(14.5 * (1 - age) + 2, mix(mix(CREAM, SAND, min(1, age * 2.5)), MINT, max(0, age - 0.5)),
             0.8 + 1.2 * age, 0.50 * (1 - age) ** 1.3 + 0.03).save(OUT / f"trail-{i}.png")
    # A soft light on the disc under the dot. It stays small enough never to leave the disc.
    ball(13, (170, 230, 205), 9, 0.55).save(OUT / "light.png")
    for i in range(THREADS):
        thread(moment(i), moment(i + 1)).save(OUT / f"thread-{i}.png")
    for i in range(SHOCKS):
        far = 1 - (1 - (i + 1) / SHOCKS) ** 2.2
        circle(R + 92 * far, 3 + 5 * far, MINT, 1 + 3.5 * far, 0.65 * (1 - i / SHOCKS) ** 1.4).save(OUT / f"shock-{i}.png")
    ball(1.7, SAND, 0.3).save(OUT / "sand.png")
    circle(RING, 2, CREAM, 0, 0.55).save(OUT / "ring.png")
    words("Enter your disk password", font, 17, (245, 245, 247)).save(OUT / "prompt.png")
    field(300, 42, 11).save(OUT / "entry.png")
    ball(4, (245, 245, 247)).save(OUT / "bullet.png")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "/usr/share/fonts/truetype/adwaita/AdwaitaSans-Regular.ttf")
