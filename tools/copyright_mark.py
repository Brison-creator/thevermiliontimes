#!/usr/bin/env python3
"""Stamp a small copyright notice on photos The Vermilion Times owns.

Usage: python tools/copyright_mark.py img/photos/a.jpg [img/photos/b.jpg ...] [--year 2026]

Style (publisher, Dec. 16, 2026): clean, thin, wide-spaced capitals, white, no box,
bottom-right. Only for photos taken by the Times (the publisher or staff). Never run
it on agency, Commons, NASA, SpaceX, submitted or any other photo the Times does not own.
Run it once, on an unstamped file. It also rewrites the -1280.webp and -640.webp copies.
"""
import sys, glob, os
from PIL import Image, ImageDraw, ImageFont, ImageFilter

def font(size):
    for pat in ('/usr/share/fonts/**/Inter-Medium.otf', '/usr/share/fonts/**/Inter-Regular.otf',
                '/usr/share/fonts/**/LiberationSans-Regular.ttf', '/usr/share/fonts/**/DejaVuSans.ttf'):
        hit = glob.glob(pat, recursive=True)
        if hit:
            return ImageFont.truetype(hit[0], size)
    return ImageFont.load_default()

def mark(path, year):
    im = Image.open(path).convert('RGBA')
    text = f'\u00a9 {year} THE VERMILION TIMES'
    size = max(12, im.width // 84)
    gap = size * 0.32
    f = font(size)
    d = ImageDraw.Draw(im)
    width = sum(d.textlength(c, font=f) + gap for c in text) - gap
    margin = max(14, im.width // 60)
    x0, y0 = im.width - width - margin, im.height - size - margin

    def draw(layer, dy, fill):
        dd = ImageDraw.Draw(layer); x = x0
        for c in text:
            dd.text((x, y0 + dy), c, font=f, fill=fill); x += dd.textlength(c, font=f) + gap

    shadow = Image.new('RGBA', im.size, (0, 0, 0, 0))
    draw(shadow, 1, (0, 0, 0, 220))
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, size // 6)))
    im = Image.alpha_composite(Image.alpha_composite(im, shadow), shadow)
    top = Image.new('RGBA', im.size, (0, 0, 0, 0))
    draw(top, 0, (255, 255, 255, 240))
    out = Image.alpha_composite(im, top).convert('RGB')
    out.save(path, quality=90)
    stem = os.path.splitext(path)[0]
    for w in (1280, 640):
        v = out if out.width <= w else out.resize((w, round(out.height * w / out.width)), Image.LANCZOS)
        v.save(f'{stem}-{w}.webp', quality=80)
    print('marked', path)

if __name__ == '__main__':
    args = sys.argv[1:]
    year = '2026'
    if '--year' in args:
        i = args.index('--year'); year = args[i + 1]; del args[i:i + 2]
    for p in args:
        mark(p, year)
