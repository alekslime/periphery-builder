#!/usr/bin/env python3
"""Draws Periphery's app icons: one shape, one light, simple white pictures.

Every icon is a 128x128 SVG. Apps we don't draw keep their own icon.
Usage: make-icons.py
"""
import base64
import math
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "overlay/usr/share/icons/Periphery/scalable/apps"


def squircle(size=128, margin=6, power=5, steps=96):
    """A square whose sides flow into the corners, instead of a rounded rectangle."""
    half, points = size / 2, []
    for i in range(steps):
        angle = 2 * math.pi * i / steps
        x, y = (math.copysign(abs(v) ** (2 / power), v) * (half - margin) + half for v in (math.cos(angle), math.sin(angle)))
        points.append(f"{x:.1f} {y:.1f}")
    return "M" + "L".join(points) + "Z"


SHAPE = squircle()
W = 'fill="#fff"'


def line(d, color="#fff", width=7):
    return (f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" '
            'stroke-linecap="round" stroke-linejoin="round"/>')


def dots(xs, ys, r, color):
    return f'<g fill="{color}">' + "".join(f'<circle cx="{x}" cy="{y}" r="{r}"/>' for x in xs for y in ys) + "</g>"



def logo(name):
    """Someone else's logo, unchanged, on our white tile."""
    data = base64.b64encode((Path(__file__).parent / "logos" / name).read_bytes()).decode()
    return f'<image x="25" y="25" width="78" height="78" href="data:image/png;base64,{data}"/>'


WHITE, SILVER = ("#FFFFFF", "#E9EAEE"), ("#B4B8C0", "#70757F")
BLUE, GREEN, INK = ("#6BB8F7", "#1F74E0"), ("#5FA98A", "#2F6B55"), ("#3A3D42", "#141518")
ORANGE, VIOLET, RED = ("#FFB04A", "#F0761C"), ("#8C7CF0", "#5443C4"), ("#FF7A8A", "#E0344E")
TEAL, INDIGO, SKY = ("#4FC3B0", "#1B8577"), ("#6F7BF2", "#3E49C0"), ("#67C7F5", "#1E86E5")

GEAR = ('<g fill="none" stroke="#fff" stroke-width="9"><circle cx="64" cy="64" r="22"/>'
        '<circle cx="64" cy="64" r="34" stroke-dasharray="10.7 16"/></g>')
SHEET = f'<path d="M40 28h34l16 16v56H40z" {W}/><path d="M74 28v16h16" fill="#00000026"/>'


def paper(color):
    return SHEET + line("M52 60h26M52 72h26M52 84h16", color, 5)


# icon name(s): (top colour, bottom colour), picture
ICONS = {
    "org.gnome.Nautilus": (BLUE, f'<path d="M28 44q0-7 7-7h19l9 9h30q7 0 7 7v36q0 7-7 7H35q-7 0-7-7z" {W}/>'
                                 '<path d="M28 58h72" stroke="#1F74E0" stroke-opacity=".35" stroke-width="3"/>'),
    "firefox": (WHITE, logo("firefox.png")),
    "org.gnome.Ptyxis utilities-terminal org.gnome.Terminal": (INK, line("M36 46l16 16-16 16M59 80h24", width=8)),
    "periphery-library": (ORANGE, f'<path d="M64 43c-9-6-20-8-32-6v46c12-2 23 0 32 6 9-6 20-8 32-6V37c-12-2-23 0-32 6z" {W}/>'
                                  + line("M64 45v42", "#F0761C", 4)),
    "periphery-stuck": (GREEN, f'<circle cx="64" cy="64" r="35" {W}/><circle cx="76" cy="51.500" r="8.500" fill="#2F6B55"/>'),
    "periphery-focus": (VIOLET, f'<path d="M79 79A32 32 0 1 1 58 34a26 26 0 0 0 34 35 32 32 0 0 1-13 10z" {W}/>'),
    "periphery-welcome": (WHITE, '<circle cx="64" cy="64" r="35" fill="#4B7C68"/><circle cx="76" cy="51.500" r="8.500" fill="#F1ECDE"/>'),
    "org.gnome.TextEditor": (WHITE, f'<clipPath id="c"><path d="{SHAPE}"/></clipPath><path d="M0 0h128v41H0z" fill="#F7C948" clip-path="url(#c)"/>'
                                    + line("M34 61h60M34 76h60M34 91h38", "#B3B7C0", 5)),
    "org.gnome.Calendar": (WHITE, f'<clipPath id="c"><path d="{SHAPE}"/></clipPath><path d="M0 0h128v41H0z" fill="#E5483D" clip-path="url(#c)"/>'
                                  + dots((40, 56, 72, 88), (58, 74, 90), 4.5, "#B3B7C0") + '<circle cx="72" cy="74" r="9" fill="#2F7D61"/>'),
    "org.gnome.clocks": (INK, f'<circle cx="64" cy="64" r="39" {W}/>' + line("M64 42v22l14 9", "#141518", 6) + '<circle cx="64" cy="64" r="4" fill="#F0761C"/>'),
    "org.gnome.Calculator": (("#8E939C", "#555A63"), dots((41, 64), (42, 64, 86), 8, "#fff") + dots((87,), (42, 64, 86), 8, "#FF9F2E")),
    "org.gnome.Settings preferences-system gnome-control-center": (SILVER, GEAR),
    "org.gnome.Software system-software-install": (TEAL, f'<path d="M36 53h56l-5 42H41z" {W}/>' + line("M50 53c0-24 28-24 28 0", width=7)),
    "system-software-update org.gnome.PackageUpdater": (TEAL, line("M64 36v40M47 61l17 17 17-17M40 93h48", width=8)),
    "org.gnome.Papers org.gnome.Papers-previewer org.gnome.Evince": (RED, paper("#E0344E")),
    "org.gnome.Loupe": (WHITE, '<path d="M26 92l25-37 18 24 11-14 22 27z" fill="#4FA685"/><circle cx="86" cy="42" r="10" fill="#F5A83B"/>'),
    "org.gnome.Showtime org.gnome.Totem": (INK, f'<path d="M50 40v48l40-24z" {W}/>'),
    "org.gnome.SystemMonitor net.nokyan.Resources": (INK, line("M26 68h16l9-26 15 46 11-32 7 12h18", "#6FCF9A", 6)),
    "org.gnome.FileRoller": (("#D9B98A", "#A87F49"), f'<path d="M34 46h60v48H34zM30 34h68v12H30z" {W}/>' + line("M55 60h18", "#A87F49", 6)),
    "org.gnome.DiskUtility": (SILVER, f'<rect x="38" y="28" width="52" height="72" rx="8" {W}/><rect x="38" y="82" width="52" height="18" rx="6" fill="#00000030"/><circle cx="80" cy="91" r="3" fill="#6FE0A0"/>'),
    "org.gnome.baobab": (INDIGO, f'<path d="M60 68V34a34 34 0 1 0 34 34z" {W}/><path d="M70 58V28a30 30 0 0 1 30 30z" fill="#ffffffb0"/>'),
    "org.gnome.Characters": (ORANGE, line("M43 90l21-54 21 54M50 72h28", width=8)),
    "org.gnome.font-viewer": (WHITE, line("M37 90l20-52 20 52M44 73h26", "#3A3D42", 7) + line("M93 62v28M93 76a11 11 0 1 1-22 0 11 11 0 0 1 22 0", "#1F74E0", 6)),
    "org.gnome.Extensions org.gnome.Shell.Extensions": (GREEN, f'<path d="M34 50h18a10 10 0 1 1 20 0h18v18a10 10 0 1 0 0 18v10H34V80a10 10 0 1 0 0-14z" {W}/>'),
    "org.gnome.Logs": (SILVER, paper("#70757F")),
    "org.gnome.Yelp help-browser": (SKY, line("M50 52c0-20 29-19 29-1 0 12-15 12-15 25", width=8) + f'<circle cx="64" cy="92" r="5.500" {W}/>'),
    "org.gnome.seahorse.Application": (("#F7C948", "#D9962B"), f'<g fill="none" stroke="#fff" stroke-width="8"><circle cx="48" cy="64" r="15"/></g>' + line("M63 64h34v14M84 64v11", width=8)),
    "libreoffice-writer": (SKY, paper("#1E86E5")),
    "libreoffice-calc": (("#6CCB7C", "#23873C"), f'<rect x="32" y="34" width="64" height="60" rx="5" {W}/>' + line("M32 54h64M32 74h64M54 34v60", "#23873C", 4)),
    "libreoffice-impress": (ORANGE, f'<rect x="28" y="38" width="72" height="46" rx="5" {W}/>' + line("M64 84v14M50 98h28", width=6) + line("M42 72l13-13 10 8 18-17", "#F0761C", 5)),
    "libreoffice-draw": (("#F7C948", "#D9962B"), f'<circle cx="52" cy="54" r="20" {W}/><rect x="58" y="60" width="38" height="34" rx="4" fill="#ffffffc8"/>'),
    "libreoffice-math": (RED, line("M34 68l9-4 12 26 15-50h26", width=7)),
    "libreoffice-startcenter": (WHITE, SHEET.replace("#fff", "#70757F")),
    "calamares org.periphery.Installer": (GREEN, line("M64 32v40M46 56l18 18 18-18M36 82v12h56V82", width=8)),
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for names, ((top, bottom), picture) in ICONS.items():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" width="128" height="128" viewBox="0 0 128 128">'
               f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{top}"/><stop offset="1" stop-color="{bottom}"/></linearGradient></defs>'
               f'<path d="{SHAPE}" transform="translate(0 2)" fill="#000" fill-opacity=".16"/>'
               f'<path d="{SHAPE}" fill="url(#g)"/>{picture}'
               f'<path d="{SHAPE}" fill="none" stroke="#fff" stroke-opacity=".2" stroke-width="1.500"/></svg>\n')
        for name in names.split():
            (OUT / f"{name}.svg").write_text(svg)
            count += 1
    print(f"{count} icons in {OUT}")


if __name__ == "__main__":
    main()
