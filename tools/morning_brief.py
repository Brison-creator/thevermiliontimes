#!/usr/bin/env python3
"""Vermilion Morning: the daily brief (Brison, Dec. 5, 2026: "We need weather as well",
death notices and a mosquito report).

    python3 tools/morning_brief.py            # today's brief (Central time)
    python3 tools/morning_brief.py --dry-run  # print, write nothing

Writes articles/YYYY-MM-DD-vermilion-morning-<month>-<day>.md and the card
img/social/vermilion-morning-YYYY-MM-DD.png, then prints a Facebook caption.

Weather: National Weather Service (Lake Charles office), public domain, from
api.weather.gov for Abbeville and Kaplan, plus active alerts for Vermilion Parish
and Pecan Island. Nothing is invented: if the NWS call fails, the script stops.

Death notices and mosquito spraying come ONLY from data/notices.json, which the
desk fills from notices that funeral homes, families or Vermilion Parish Mosquito
Control send to news@thevermiliontimes.com (never scraped from funeral home sites;
several block AI tools in robots.txt). Format:

    [{"date": "2026-12-06", "type": "death", "name": "Jane Doe", "age": 88,
      "town": "Kaplan", "died": "Dec. 4", "services": "Mass Tuesday, 10 a.m., St. Joseph",
      "home": "Vincent Funeral Home", "link": "https://..."},
     {"date": "2026-12-06", "type": "spray", "text": "Trucks will spray in Erath after dark."}]

Entries are shown on their "date" only.
"""
import argparse, datetime, html, json, os, subprocess, sys, urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'VermilionTimes/1.0 (https://thevermiliontimes.com; news@thevermiliontimes.com)'
TOWNS = [('Abbeville', 'LCH/101,84'), ('Kaplan', 'LCH/95,85')]
ALERTS = ['https://api.weather.gov/alerts/active?zone=LAC113,LAZ252,LAZ152',
          'https://api.weather.gov/alerts/active?point=29.6466,-92.4532']
CHROME = '/opt/pw-browsers/chromium-1243/chrome-linux64/chrome'

def get(url):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/geo+json'})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)

DAYS = {'Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'}
def pname(p):
    n = p['name']
    return n if n.split()[0] in DAYS else n.lower()

def sentence(t):
    t = t.strip()
    return t[:1].upper() + t[1:].lower()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--dry-run', action='store_true'); a = ap.parse_args()
    now = datetime.datetime.now(ZoneInfo('America/Chicago')); day = now.date()
    pretty = now.strftime('%A, %B %-d, %Y'); short = now.strftime('%B %-d')
    towns = []
    for name, grid in TOWNS:
        p = get(f'https://api.weather.gov/gridpoints/{grid}/forecast')['properties']['periods']
        if p and p[0]['name'] == 'Overnight':  # before dawn, lead with today, not the overnight low
            p = p[1:]
        towns.append((name, p[:2]))
    alerts, seen = [], set()
    for u in ALERTS:
        for f in get(u).get('features', []):
            pr = f['properties']
            if pr['id'] in seen: continue
            seen.add(pr['id']); alerts.append(pr)
    notes = []
    npath = os.path.join(ROOT, 'data', 'notices.json')
    if os.path.exists(npath):
        notes = [n for n in json.load(open(npath)) if n.get('date') == day.isoformat()]
    deaths = [n for n in notes if n.get('type') == 'death']
    sprays = [n for n in notes if n.get('type') == 'spray']

    ab = towns[0][1][0]
    hi = f"{ab['temperature']}°"
    # ---- article
    L = []
    L.append(f"Good morning, Vermilion Parish. Here is what you need to know for {pretty}.")
    L.append('')
    L.append('## Weather')
    L.append('')
    for name, per in towns:
        for p in per:
            L.append(f"- **{name}, {pname(p)}:** {p['detailedForecast']}")
    L.append('')
    if alerts:
        L.append('**Weather alerts in effect:**')
        L.append('')
        for al in alerts:
            ends = al.get('ends') or al.get('expires') or ''
            try: ends = datetime.datetime.fromisoformat(ends).astimezone(ZoneInfo('America/Chicago')).strftime('%-I:%M %p %A').replace('AM', 'a.m.').replace('PM', 'p.m.')
            except Exception: pass
            L.append(f"- **{al['event']}** for {al.get('areaDesc','')}" + (f", until {ends}" if ends else '') + '.')
        L.append('')
    else:
        L.append('No National Weather Service watches, warnings or advisories were in effect for Vermilion Parish when this was published.')
        L.append('')
    L.append('Forecast from the [National Weather Service in Lake Charles](https://www.weather.gov/lch/). Check back for updates before you head out.')
    L.append('')
    L.append('## Death notices')
    L.append('')
    if deaths:
        for d in deaths:
            age = f", {d['age']}," if d.get('age') else ','
            svc = f" {d['services']}." if d.get('services') else ''
            home = f" Arrangements: {d['home']}." if d.get('home') else ''
            link = f" [Full obituary]({d['link']})." if d.get('link') else ''
            L.append(f"- **{d['name']}**{age} of {d.get('town','Vermilion Parish')}, died {d.get('died','')}.{svc}{home}{link}")
    else:
        L.append('No death notices were sent to us for today.')
    L.append('')
    L.append('*Funeral homes and families can send notices to news@thevermiliontimes.com. We run them free.*')
    L.append('')
    L.append('## Mosquito spraying')
    L.append('')
    if sprays:
        for s in sprays: L.append(f"- {s['text']}")
    else:
        L.append('No spraying notice was sent to us for today.')
    L.append('')
    body = '\n'.join(L)
    title = f"Vermilion Morning, {short}: The Weather" + (", Death Notices" if deaths else '') + (" and Spraying" if sprays else '')
    parts = ['the forecast for Abbeville and Kaplan'] + (['a ' + sorted({al['event'] for al in alerts})[0].lower()] if len({al['event'] for al in alerts}) == 1 else (['weather alerts'] if alerts else [])) + (['death notices'] if deaths else []) + (['mosquito spraying'] if sprays else [])
    deck = 'Today: ' + (parts[0] if len(parts) == 1 else ', '.join(parts[:-1]) + ' and ' + parts[-1]) + '.'
    slug = f"vermilion-morning-{now.strftime('%B-%-d').lower()}-{day.year}"
    card_rel = f"img/social/vermilion-morning-{day.isoformat()}.png"
    fm = [
        '---', f'title: "{title}"', f'deck: "{deck}"', 'section: local', f'date: {day.isoformat()}', f"time: {now.strftime('%H:%M')}",
        f'image: /{card_rel}',
        f'image_alt: "The Vermilion Morning card for {short}, with the forecast for Abbeville and Kaplan"',
        f'image_caption: "Today\'s forecast from the National Weather Service in Lake Charles."',
        'image_credit: "The Vermilion Times; forecast data: National Weather Service"',
        'sources:',
        f'- National Weather Service, Lake Charles, forecasts for Abbeville and Kaplan, {pretty} | https://www.weather.gov/lch/',
        f'- National Weather Service, active alerts for Vermilion Parish, {pretty} | https://alerts.weather.gov/',
        '---']
    art = '\n'.join(fm) + '\n' + body
    # ---- card
    def row(name, p):
        rain = (p.get('probabilityOfPrecipitation') or {}).get('value')
        if rain: rain = int(round(rain / 10.0) * 10)  # match the NWS text, which rounds to 10s
        return (f'<div class="row"><div class="n">{p["temperature"]}°</div><div class="t"><b>{html.escape(name)}, {html.escape(pname(p))}</b>'
                f'<i>{html.escape(sentence(p["shortForecast"]))}' + (f' · {rain}% rain' if rain else '') + '</i></div></div>')
    rows = ''.join(row(n, p) for n, per in towns for p in per)
    band = ('ALERT: ' + html.escape(alerts[0]['event'])) if alerts else 'No weather alerts this morning'
    extra = []
    if deaths: extra.append(f'{len(deaths)} death notice' + ('s' if len(deaths) > 1 else ''))
    if sprays: extra.append('mosquito spraying')
    sub = 'Weather for Abbeville and Kaplan' + ((' · ' + ', '.join(extra)) if extra else '')
    card = f"""<!doctype html><html><head><meta charset="utf-8"><style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:1080px;height:1350px;background:#0e0e0e;color:#fff;font-family:Georgia,serif;position:relative;overflow:hidden}}
.top{{padding:60px 64px 0}}.kick{{font-family:Arial,sans-serif;font-weight:800;letter-spacing:6px;color:#ff5a4f;font-size:25px}}
h1{{font-size:96px;line-height:1.02;margin:20px 0 0;letter-spacing:-1px}}h1 span{{color:#ff5a4f}}.sub{{font-style:italic;color:#d8d8d8;font-size:32px;margin-top:18px}}
.list{{margin:40px 64px 0;border-top:3px solid #b5121b}}.row{{display:grid;grid-template-columns:200px 1fr;align-items:center;border-bottom:1px solid #3a3a3a;padding:22px 0}}
.n{{font-family:Arial,sans-serif;font-weight:900;color:#ff5a4f;font-size:72px}}.t b{{display:block;font-family:Arial,sans-serif;font-size:34px}}.t i{{display:block;font-style:normal;font-family:Arial,sans-serif;color:#bdbdbd;font-size:26px;margin-top:6px}}
.band{{position:absolute;left:0;right:0;bottom:101px;background:{'#b5121b' if alerts else '#2a2a2a'};padding:22px 64px;font-family:Arial,sans-serif;font-size:28px;font-weight:800;letter-spacing:1.5px;text-transform:uppercase;text-align:center}}
.foot{{position:absolute;left:0;right:0;bottom:0;height:98px;background:#000;border-top:3px solid #b5121b;display:flex;align-items:center;justify-content:space-between;padding:0 58px}}.foot img{{height:66px}}.foot span{{font-family:Arial,sans-serif;font-size:22px;color:#ddd}}
</style></head><body><div class="top"><div class="kick">VERMILION MORNING · {html.escape(pretty.upper())}</div><h1>Good morning,<br><span>Vermilion.</span></h1><div class="sub">{html.escape(sub)}</div></div>
<div class="list">{rows}</div><div class="band">{band}</div>
<div class="foot"><img src="file://{ROOT}/img/brand/horizontal-white.png"><span>Forecast: National Weather Service</span></div></body></html>"""
    cap = [f"VERMILION MORNING, {short.upper()}", '',
           f"Abbeville {pname(ab)}: {ab['shortForecast'].lower()}, {'high' if ab.get('isDaytime') else 'low'} near {ab['temperature']}.",
           f"Kaplan {pname(towns[1][1][0])}: {towns[1][1][0]['shortForecast'].lower()}, {'high' if towns[1][1][0].get('isDaytime') else 'low'} near {towns[1][1][0]['temperature']}."]
    if alerts: cap.append('Weather alert: ' + '; '.join(sorted({al['event'] for al in alerts})) + '.')
    if deaths: cap.append(f"Death notices: {', '.join(d['name'] for d in deaths)}.")
    if sprays: cap.append('Mosquito spraying today. Details in the link.')
    cap += ['', f'https://thevermiliontimes.com/news/{slug}/']
    if a.dry_run:
        print(art); print('\nCAPTION:\n' + '\n'.join(cap)); return
    apath = os.path.join(ROOT, 'articles', f'{day.isoformat()}-{slug}.md')
    open(apath, 'w').write(art)
    hpath = '/tmp/vm_card.html'; open(hpath, 'w').write(card)
    out = os.path.join(ROOT, card_rel)
    js = ("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch({executablePath:%s});"
          "const p=await b.newPage({viewport:{width:1080,height:1350}});await p.goto('file://%s');"
          "await p.screenshot({path:%s});await b.close()})()") % (json.dumps(CHROME), hpath, json.dumps(out))
    subprocess.run(['node', '-e', js], check=True, cwd='/tmp')
    print(apath); print(out); print('\nCAPTION:\n' + '\n'.join(cap))

if __name__ == '__main__':
    main()
