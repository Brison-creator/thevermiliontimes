#!/usr/bin/env python3
"""Stamp a small copyright notice on photos The Vermilion Times owns.

Usage: python tools/copyright_mark.py img/photos/a.jpg [img/photos/b.jpg ...] [--year 2026]

Only for photos taken by the Times (the publisher or staff). Never run it on
agency, Commons, NASA, SpaceX, submitted or any other photo the Times does not own.
Re-run tools/webp.py afterwards (delete the old -1280.webp/-640.webp first).
"""
import sys, glob
from PIL import Image, ImageDraw, ImageFont

def font(size):
    for p in glob.glob('/usr/share/fonts/**/DejaVuSans-Bold.ttf', recursive=True) + \
             glob.glob('/usr/share/fonts/**/LiberationSans-Bold.ttf', recursive=True):
        return ImageFont.truetype(p, size)
    return ImageFont.load_default()

def mark(path, year):
    im = Image.open(path).convert('RGB')
    text = f'\u00a9 {year} The Vermilion Times'
    size = max(14, im.width // 62)
    f = font(size)
    d = ImageDraw.Draw(im, 'RGBA')
    l, t, r, b = d.textbbox((0, 0), text, font=f)
    w, h = r - l, b - t
    pad = size // 2
    x, y = im.width - w - pad * 3, im.height - h - pad * 3
    d.rectangle((x - pad, y - pad, x + w + pad, y + h + pad * 2), fill=(0, 0, 0, 120))
    d.text((x - l, y - t + pad // 2), text, font=f, fill=(255, 255, 255, 235))
    im.save(path, quality=90)
    print('marked', path)

if __name__ == '__main__':
    args = sys.argv[1:]
    year = '2026'
    if '--year' in args:
        i = args.index('--year'); year = args[i + 1]; del args[i:i + 2]
    for p in args:
        mark(p, year)
