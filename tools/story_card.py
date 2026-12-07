#!/usr/bin/env python3
"""Make a Facebook Story card (1080x1920 PNG) from a story's feed card
(Brison, Dec. 6, 2026: "Do it", Stories for big local stories).

    python3 tools/story_card.py --slug <story-slug> [--top "NEW TONIGHT"]

Reads img/social/<slug>.png (make it first with tools/fb_card.py) and writes
img/social/story/<slug>.png, served at
https://thevermiliontimes.com/img/social/story/<slug>.png for create_photo_story.
The feed card is placed whole in the middle of a dark 9:16 frame, so its photo
credit and watermark rules carry over unchanged. Stories take no caption and no
link, so the frame tells readers where to find the full story.
"""
import argparse, html, json, os, subprocess, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHROME = '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome'
ap = argparse.ArgumentParser()
ap.add_argument('--slug', required=True)
ap.add_argument('--top', default='NEW FROM THE VERMILION TIMES')
a = ap.parse_args()
card = os.path.join(ROOT, 'img', 'social', a.slug + '.png')
if not os.path.exists(card):
    raise SystemExit(f'No feed card at {card}. Run tools/fb_card.py first.')
e = lambda s: html.escape(s, quote=True)
page = f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{width:1080px;height:1920px;background:#111;color:#fff;font-family:'Helvetica Neue',Helvetica,Arial,sans-serif;overflow:hidden;position:relative}}
.top{{position:absolute;top:0;left:0;right:0;height:285px;display:flex;align-items:flex-end;justify-content:center;padding-bottom:40px}}
.top span{{font-size:34px;font-weight:bold;letter-spacing:6px;color:#ff5a4f;text-align:center}}
.card{{position:absolute;top:285px;left:0;width:1080px;height:1350px;display:block}}
.bot{{position:absolute;bottom:0;left:0;right:0;height:285px;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px;text-align:center}}
.bot b{{font-size:40px;letter-spacing:.5px}}
.bot i{{font-style:normal;font-size:28px;color:#cfcfcf}}
</style></head><body>
<div class="top"><span>{e(a.top)}</span></div>
<img class="card" src="file://{card}">
<div class="bot"><b>Full story: thevermiliontimes.com</b><i>Or tap our page and open the latest post</i></div>
</body></html>"""
outdir = os.path.join(ROOT, 'img', 'social', 'story'); os.makedirs(outdir, exist_ok=True)
out = os.path.join(outdir, a.slug + '.png')
with tempfile.NamedTemporaryFile('w', suffix='.html', delete=False) as f:
    f.write(page); src = f.name
js = f"""const {{chromium}}=require('playwright');(async()=>{{const b=await chromium.launch({{executablePath:{json.dumps(CHROME)}}});
const p=await b.newPage({{viewport:{{width:1080,height:1920}}}});await p.goto('file://{src}');await p.waitForTimeout(400);
await p.screenshot({{path:{json.dumps(out)}}});await b.close()}})()"""
subprocess.run(['node', '-e', js], check=True, cwd='/tmp')
print(os.path.relpath(out, ROOT))
