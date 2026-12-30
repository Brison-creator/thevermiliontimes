#!/usr/bin/env python3
"""Builds The Vermilion Times: every page, the article pages, the news index,
the RSS feed and the sitemap. Run it after adding or editing a story:

    python3 build.py
"""
import email.utils, io, os, re, json, glob, html, datetime
from zoneinfo import ZoneInfo
CT=ZoneInfo('America/Chicago')
R=os.path.dirname(os.path.abspath(__file__))+'/'
SITE='https://thevermiliontimes.com'
EMAIL='news@thevermiliontimes.com'
FACEBOOK='https://www.facebook.com/profile.php?id=61596201236402'
TIKTOK='https://www.tiktok.com/@the_vermilion_times'
TAGLINE='Starbase Louisiana&rsquo;s Local News'  # the official tagline, everywhere
FONTS='https://fonts.googleapis.com/css2?family=Tinos:wght@700&family=Source+Serif+4:ital,opsz,wght@0,8..60,400;0,8..60,600;0,8..60,700;1,8..60,400&family=Inter:wght@500;600;700&display=swap'
ICON=("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 64 64'%3E%3Crect width='64' height='64' rx='10' fill='%23f3e9d4'/%3E"
      "%3Ctext x='32' y='47' font-family='UnifrakturMaguntia,serif' font-size='44' text-anchor='middle' fill='%237c1f1a'%3EV%3C/text%3E%3C/svg%3E")

SECTIONS=[('local','Local'),('government','Parish Government'),('safety','Public Safety'),('louisiana','Louisiana'),('world','Nation &amp; World'),('schools','Schools'),('sports','Sports'),('business','Business'),
          ('starbase','Starbase Louisiana'),('land-water','Land &amp; Water'),('faith','Faith &amp; Family'),('opinion','Opinion'),('obituaries','Obituaries')]

# ---------------------------------------------------------------- articles
# One story per file in articles/, named YYYY-MM-DD-slug.md:
#
#   ---
#   title: Headline in Title Case
#   deck: One-sentence summary under the headline.
#   section: government        (one of the SECTIONS keys)
#   date: 2026-10-31
#   updated: 2026-11-01        (optional)
#   disclosure: ...            (optional; required when a story touches the publisher's businesses)
#   sources:
#   - Name of source | https://example.com/page
#   ---
#   Body. Blank lines split paragraphs. "## " starts a subhead, "- " a list
#   item, "> " a quotation. Inline: **bold**, *italic*, [text](https://url), [text](/path).
MONTHS=['Jan.','Feb.','March','April','May','June','July','Aug.','Sept.','Oct.','Nov.','Dec.']
def ap_date(d): return f'{MONTHS[d.month-1]} {d.day}, {d.year}'
def ap_time(t):
    h=t.hour%12 or 12; m=f':{t.minute:02d}' if t.minute else ''
    return f'{h}{m} {"a.m." if t.hour<12 else "p.m."}'
def stamp(a,long=False):
    # Blue timestamp; times.js turns fresh ones into "2 hours ago" and adds the New tag.
    label=ap_date(a['d'])+(f', {ap_time(a["pub"])}' if long and a.get('has_time') else '')
    return f'<time class="ts" datetime="{a["pub"].isoformat()}" data-pub="{a["pub"].isoformat()}">{label}</time>'
SECTION_NAME=dict(SECTIONS)

def smart(t):
    # typographic quotes and apostrophes, leaving URLs alone
    parts=re.split(r'(\]\(https?://[^)\s]+\)|https?://\S+)',t)
    for i in range(0,len(parts),2):
        x=parts[i]
        x=re.sub(r'(^|[\s(\[\u2014-])"',lambda m:m.group(1)+'\u201c',x)
        x=x.replace('"','\u201d')
        x=re.sub(r"(^|[\s(\[\u2014-])'",lambda m:m.group(1)+'\u2018',x)
        x=x.replace("'",'\u2019')
        parts[i]=x
    return ''.join(parts)

def inline(t):
    t=html.escape(t,quote=False)
    t=re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)',lambda m:f'<a href="{m.group(2)}" rel="noopener">{m.group(1)}</a>',t)
    t=re.sub(r'\[([^\]]+)\]\((/[^)\s]*)\)',lambda m:f'<a href="{m.group(2)}">{m.group(1)}</a>',t)
    t=re.sub(r'\*\*(.+?)\*\*',r'<strong>\1</strong>',t)
    t=re.sub(r'(?<![*\w])\*(?!\s)(.+?)(?<!\s)\*(?![*\w])',r'<em>\1</em>',t)
    return t

def render_body(md):
    out=[]; first=True
    for block in re.split(r'\n\s*\n',md.strip()):
        lines=[l.rstrip() for l in block.strip().split('\n')]
        if lines[0].startswith('## '):
            out.append(f'<h2>{inline(lines[0][3:])}</h2>'); continue
        if all(l.startswith('- ') for l in lines):
            out.append('<ul>'+''.join(f'<li>{inline(l[2:])}</li>' for l in lines)+'</ul>'); continue
        if all(l.startswith('>') for l in lines):
            out.append('<blockquote><p>'+inline(' '.join(l.lstrip('> ').strip() for l in lines))+'</p></blockquote>'); continue
        cls=' class="dropcap"' if first else ''; first=False
        out.append(f'<p{cls}>{inline(" ".join(lines))}</p>')
    return '\n'.join(out)

def load_articles():
    arts=[]
    for f in sorted(glob.glob(os.path.join(R,'articles','*.md'))):
        raw=io.open(f,encoding='utf-8').read()
        m=re.match(r'---\n(.*?)\n---\n(.*)',raw,re.S)
        if not m: raise SystemExit(f'{f}: missing front matter')
        meta={'sources':[]}; key=None
        for line in m.group(1).split('\n'):
            if line.startswith('- ') and key=='sources':
                name,_,url=line[2:].partition('|'); meta['sources'].append((name.strip(),url.strip())); continue
            k,_,v=line.partition(':'); key=k.strip(); v=v.strip()
            if len(v)>1 and v[0]==v[-1] and v[0] in '"\'': v=v[1:-1]  # allow quoted values
            if key!='sources': meta[key]=v
        for need in ('title','deck','section','date'):
            if not meta.get(need): raise SystemExit(f'{f}: missing {need}')
        if meta['section'] not in SECTION_NAME: raise SystemExit(f'{f}: unknown section {meta["section"]}')
        if not meta['sources']: raise SystemExit(f'{f}: every story needs at least one source')
        for k in ('title','deck','disclosure'):
            if meta.get(k): meta[k]=smart(meta[k])
        slug=os.path.basename(f)[11:-3]
        d=datetime.date.fromisoformat(meta['date'])
        hh,mm=(int(x) for x in (meta.get('time') or '06:00').split(':'))
        pub=datetime.datetime(d.year,d.month,d.day,hh,mm,tzinfo=CT)
        body=smart(m.group(2))
        first_para=next(b for b in re.split(r'\n\s*\n',body.strip()) if not b.startswith(('## ','- ','>')))
        arts.append(dict(meta, slug=slug, d=d, pub=pub, has_time=bool(meta.get('time')), upd=datetime.date.fromisoformat(meta['updated']) if meta.get('updated') else None,
                         url=f'/news/{slug}/', body_html=render_body(body),
                         excerpt=re.sub(r'<[^>]+>','',inline(' '.join(first_para.split())))))
    arts.sort(key=lambda a:(a['pub'],a['slug']),reverse=True)
    return arts

ARTICLES=load_articles()
UPDATED=(f'<span class="updated">Updated <time class="ts-abs" datetime="{ARTICLES[0]["pub"].isoformat()}">{MONTHS[ARTICLES[0]["d"].month-1]} {ARTICLES[0]["d"].day}, {ap_time(ARTICLES[0]["pub"])}</time></span>' if ARTICLES else '')

# ---------------------------------------------------------------- images
# A story may carry a freely licensed photo (see tools/commons.py):
#   image: /img/photos/slug.jpg   image_alt: ...   image_caption: ...
#   image_credit: Author / Wikimedia Commons, CC BY 2.0   image_source: https://commons...
# Without one it shows its section's engraving from img/cuts/ (or `illustration: <name>`).
# img/photos/pool.json: real file photos per section (each with image, alt, caption, credit, source)
try: POOL=json.load(io.open(os.path.join(R,'img','photos','pool.json'),encoding='utf-8'))
except OSError: POOL={}
def cut_title(name):
    try: return re.search(r'<title>(.*?)</title>',io.open(os.path.join(R,'img','cuts',name+'.svg'),encoding='utf-8').read()).group(1)
    except (OSError,AttributeError): return ''
for a in ARTICLES:
    if (a.get('image') or '').strip().lower()=='cut':
        name=a.get('illustration') or a['section']
        if not os.path.exists(os.path.join(R,'img','cuts',name+'.svg')): name='local'
        a['img']=f'/img/cuts/{name}.svg'; a['img_share']=f'/img/cuts/{name}.png'
        a['img_alt']=cut_title(name); a['img_caption']=''; a['img_credit']='Illustration: The Vermilion Times'
    elif a.get('image'):
        if not os.path.exists(R+a['image'].lstrip('/')): raise SystemExit(f'{a["slug"]}: image {a["image"]} not found')
        for need in ('image_alt','image_credit'):
            if not a.get(need): raise SystemExit(f'{a["slug"]}: a photo needs {need}')
        a['img']=a['image']; a['img_share']=a['image']; a['img_alt']=a['image_alt']
        a['img_caption']=smart(a.get('image_caption',''))
        cred=html.escape(a['image_credit'])
        a['img_credit']=f'<a href="{html.escape(a["image_source"])}" rel="noopener">{cred}</a>' if a.get('image_source') else cred
    elif POOL.get(a.get('illustration') or a['section']):
        # a real file photo of that exact topic, picked steadily by slug; never a
        # photo from another topic (an unrelated photo is worse than the engraving)
        pool=POOL[a.get('illustration') or a['section']]
        ph=pool[sum(map(ord,a['slug']))%len(pool)]
        a['img']=ph['image']; a['img_share']=ph['image']; a['img_alt']=ph['alt']
        a['img_caption']='File photo: '+smart(ph['caption'])
        cred=html.escape(ph['credit'])
        a['img_credit']=f'<a href="{html.escape(ph["source"])}" rel="noopener">{cred}</a>'
    else:
        name=a.get('illustration') or a['section']
        if not os.path.exists(os.path.join(R,'img','cuts',name+'.svg')): name='local'
        a['img']=f'/img/cuts/{name}.svg'; a['img_share']=f'/img/cuts/{name}.png'
        a['img_alt']=cut_title(name); a['img_caption']=''; a['img_credit']='Illustration: The Vermilion Times'

def img_size(path):
    # width and height of a JPEG or PNG, so pages reserve the right space
    f=io.open(R+path.lstrip('/'),'rb'); d=f.read(); f.close()
    if d[:8]==b'\x89PNG\r\n\x1a\n': return int.from_bytes(d[16:20],'big'),int.from_bytes(d[20:24],'big')
    i=2
    while i<len(d):
        if d[i]!=0xFF: i+=1; continue
        m=d[i+1]
        if m in (0xC0,0xC1,0xC2): return int.from_bytes(d[i+7:i+9],'big'),int.from_bytes(d[i+5:i+7],'big')
        i+=2+int.from_bytes(d[i+2:i+4],'big')
    return 640,400

def figure(a,cls='story-art',w=None,h=None,lazy=True,caption=True):
    if w is None: w,h=img_size(a['img']) if a['img'].endswith(('.jpg','.jpeg','.png')) else (640,400)
    cap=''
    if caption:
        cap=f'<figcaption>{inline(a["img_caption"])} <span class="credit">{a["img_credit"]}</span></figcaption>'
    load=' loading="lazy"' if lazy else ' fetchpriority="high"'
    sizes={'story-art':'(max-width: 760px) 100vw, 736px','lead-art':'(max-width: 700px) 100vw, (max-width: 1000px) 50vw, 400px'}.get(cls,'(max-width: 1000px) 40vw, 200px')
    base=a['img'].rsplit('.',1)[0]
    src=''
    if a['img'].startswith('/img/photos/') and os.path.exists(R+base.lstrip('/')+'-640.webp') and os.path.exists(R+base.lstrip('/')+'-1280.webp'):
        src=f'<source type="image/webp" srcset="{base}-640.webp 640w, {base}-1280.webp 1280w" sizes="{sizes}">'
    img=f'<img src="{a["img"]}" alt="{html.escape(a["img_alt"])}" width="{w}" height="{h}"{load} decoding="async">'
    return f'<figure class="{cls}">' + (f'<picture>{src}{img}</picture>' if src else img) + f'{cap}</figure>'
def latest_in(sec): return next((a for a in ARTICLES if a['section']==sec and a.get('bury','').lower() not in ('yes','true','1')),None)

def map_embed(a, body):
    # [[map]] in a story becomes an OpenStreetMap map centered on map: lat,lon
    if not a.get('map') or '[[map]]' not in body: return body.replace('<p class="dropcap">[[map]]</p>','').replace('<p>[[map]]</p>','')
    lat,lon=(float(x) for x in a['map'].split(','))
    bbox=f'{lon-0.42:.4f},{lat-0.14:.4f},{lon+0.42:.4f},{lat+0.40:.4f}'
    fig=(f'<figure class="map-embed"><iframe title="Map of {html.escape(a["title"])}" loading="lazy" src="https://www.openstreetmap.org/export/embed.html?bbox={bbox}&amp;layer=mapnik&amp;marker={lat},{lon}"></iframe>'
         f'<figcaption>The marker shows the Pecan Island community. Map: <a href="https://www.openstreetmap.org/?mlat={lat}&amp;mlon={lon}#map=10/{lat}/{lon}" rel="noopener">&copy; OpenStreetMap contributors</a></figcaption></figure>')
    return body.replace('<p>[[map]]</p>',fig).replace('<p class="dropcap">[[map]]</p>',fig)

def inline_figures(body):
    # [[img: /img/photos/file.jpg | alt text | caption]] in a story becomes a full-width figure
    import re as _re
    def rep(m):
        parts=[x.strip() for x in m.group(1).split('|')]
        src,alt,cap=(parts+['',''])[:3]
        img=f'<img src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy" decoding="async" style="width:100%;height:auto;display:block;border:1px solid var(--rule)">'
        if src.startswith('/img/docs/'):
            # source documents: tap to open the full-size page
            img=f'<a href="{html.escape(src)}" title="Open the full-size page">{img}</a>'
            cap=(cap+' Tap to enlarge.').strip()
        return (f'<figure class="map-embed">{img}'
                f'<figcaption>{html.escape(cap)}</figcaption></figure>')
    return _re.sub(r'<p(?: class="dropcap")?>\[\[img:(.*?)\]\]</p>',rep,body)

def ad_after(body,n=3):
    # one labeled ad slot after the nth paragraph, only in longer stories; hidden unless an ad is active
    idx=-1
    for _ in range(n):
        idx=body.find('</p>',idx+1)
        if idx<0: return body
    if body.count('</p>')<n+3: return body
    idx+=4
    return body[:idx]+'\n<div class="ad-slot ad-wide ad-inline" data-ad-slot="in-article" aria-label="Advertisement"></div>'+body[idx:]

def byline_html(a,upd):
    """News runs under the paper's name only; signed columns keep the writer's name and photo (publisher, Dec. 29, 2026)."""
    b=a.get("byline") or "The Vermilion Times"
    if "McPhail" in b:
        return f'<p class="byline with-photo"><img class="pub-photo" src="/img/publisher.png" width="44" height="44" alt=""><span>By <a class="pub-name" href="/about/#publisher">{html.escape(b)}</a><br>{stamp(a,True)}{upd}</span></p>'
    return f'<p class="byline">By {html.escape(b)}<br>{stamp(a,True)}{upd}</p>'

def article_body(a):
    def src_item(n,u):
        if not u: return f'<li>{html.escape(n)}</li>'
        host=u.split('//',1)[-1].split('/',1)[0]
        return f'<li>{html.escape(n)} &mdash; <a href="{html.escape(u)}" rel="noopener">{html.escape(host)}</a></li>'
    src=''.join(src_item(n,u) for n,u in a['sources'])
    upd=f' &middot; Updated <time datetime="{a["upd"]}">{ap_date(a["upd"])}</time>' if a['upd'] else ''
    disc=f'<p class="disclose">{inline(a["disclosure"])}</p>' if a.get('disclosure') else ''
    more=''.join([f'<li><a href="{o["url"]}">{html.escape(o["title"])}</a> <span class="meta">{stamp(o)}</span></li>' for o in ARTICLES if o is not a][:5])
    more_html=f'<section class="more"><h2>More From the Times</h2><ul>{more}</ul></section>' if more else ''
    return f'''<article class="page article">
  <p class="kicker"><a href="/news/#{a["section"]}">{SECTION_NAME[a["section"]]}</a></p>
  <h1>{html.escape(a["title"])}</h1>
  <p class="deck">{inline(a["deck"])}</p>
  {byline_html(a,upd)}
  {figure(a,lazy=False)}
  <div class="ad-slot ad-side" data-ad-slot="article-sidebar" aria-label="Advertisement"></div>
  <div class="article-body">
{ad_after(inline_figures(map_embed(a, a["body_html"])))}
  </div>
  <img class="article-mark" src="/img/brand/mosquito-cane-mark.png" width="72" height="65" alt="" aria-hidden="true">
  {disc}
  <a class="fb-follow" href="{FACEBOOK}" rel="noopener"><svg viewBox="0 0 24 24" width="28" height="28" aria-hidden="true"><path fill="currentColor" d="M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.78-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12z"/></svg><span><b>Follow The Vermilion Times on Facebook</b><br>Breaking news, election results and Starbase Louisiana updates the minute they post.</span></a>
  <aside class="sources" aria-labelledby="src-h"><h2 id="src-h">Sources</h2><p>This report was compiled from the public sources below.</p><ul>{src}</ul></aside>
  {BRIEF}
  <p class="corrections">See an error? Email <a href="mailto:{EMAIL}?subject=Correction:%20{html.escape(a["slug"])}">{EMAIL}</a> and we will correct it.</p>
  {more_html}
</article>'''

LOGO={"@type":"ImageObject","url":SITE+"/img/brand/round-720.png","width":720,"height":720}
def article_ld(a):
    sec=re.sub('&amp;','&',SECTION_NAME[a['section']])
    art={"@context":"https://schema.org","@type":"NewsArticle","headline":re.sub('<[^>]+>','',html.unescape(a['title']))[:110],
         "description":re.sub('<[^>]+>','',inline(a['deck'])),"datePublished":a['pub'].isoformat(),
         "dateModified":str(a['upd']) if a['upd'] else a['pub'].isoformat(),"articleSection":sec,
         "mainEntityOfPage":{"@type":"WebPage","@id":SITE+a['url']},"url":SITE+a['url'],"isAccessibleForFree":True,"inLanguage":"en-US",
         "image":[SITE+a['img_share']],"author":{"@type":"Organization","name":"The Vermilion Times","url":SITE+"/"},
         "publisher":{"@type":"NewsMediaOrganization","name":"The Vermilion Times","url":SITE+"/","logo":LOGO},
         "contentLocation":{"@type":"Place","name":"Vermilion Parish, Louisiana"}}
    if a['section']=='starbase': art["keywords"]=["SpaceX Louisiana","Starbase Louisiana","Pecan Island","Vermilion Parish"]
    crumbs={"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Home","item":SITE+"/"},
        {"@type":"ListItem","position":2,"name":sec,"item":f"{SITE}/{a['section']}/"},
        {"@type":"ListItem","position":3,"name":re.sub('<[^>]+>','',html.unescape(a['title'])),"item":SITE+a['url']}]}
    return [art,crumbs]

def news_index_body():
    if not ARTICLES:
        return '<article class="page"><p class="kicker">The News</p><h1>Latest News</h1><p class="deck">The first stories are on their way.</p></article>'
    rows=''.join(f'''<li id="{a["slug"]}"><a href="{a["url"]}" tabindex="-1" aria-hidden="true" class="art-link">{figure(a,'thumb-art',caption=False)}</a><p class="kicker">{SECTION_NAME[a["section"]]}</p><h2 class="h-1"><a href="{a["url"]}">{html.escape(a["title"])}</a></h2>
      <p class="summary">{inline(a["deck"])}</p><p class="meta">{stamp(a)}</p></li>''' for a in ARTICLES)
    anchors=''.join(f'<span id="{k}"></span>' for k,_ in SECTIONS)
    return f'<article class="page news-index">{anchors}<p class="kicker">The News</p><h1>Latest News</h1><p class="deck">Every story in The Vermilion Times, newest first.</p><ol class="news-list">{rows}</ol></article>'


def page(path,title,desc,body,h1_is_plate=False,ld=None,image='/img/og-nameplate.png',art=None):
    cur_attr=' aria-current="page"'
    NAV=[('/news/','Latest Stories'),('/starbase/','Starbase'),('/government/','Government'),('/safety/','Public Safety'),('/world/','Nation &amp; World'),('/business/','Business'),('/sports/','Sports'),('/schools/','Schools'),('/local/','Community'),('/opinion/','Opinion'),('/advertise/','Advertise')]
    secnav=''.join(f'<li><a href="{h}"{cur_attr if path==h else ""}>{t}</a></li>' for h,t in NAV)
    np='The <span class="red">Vermilion</span> Times'
    plate=(f'<h1 class="nameplate"><a href="/">{np}</a></h1>' if h1_is_plate
           else f'<p class="nameplate"><a href="/">{np}</a></p>')
    lds=''.join(f'<script type="application/ld+json">\n{json.dumps(o,indent=1,ensure_ascii=True)}\n</script>\n' for o in (ld or []))
    def li(h,t):
        cur=' aria-current="page"' if h==path else ''
        return f'<li><a href="{h}"{cur}>{t}</a></li>'
    news=''.join(li(f'/{k}/',t) for k,t in SECTIONS[:7])
    life=''.join(li(f'/{k}/',t) for k,t in SECTIONS[7:])
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{SITE}{path}">
<meta name="theme-color" content="#000000">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1">
{('<meta property="og:type" content="article">'+f'<meta property="article:published_time" content="{art["pub"].isoformat()}"><meta property="article:section" content="{SECTION_NAME[art["section"]]}"><meta property="article:author" content="{html.escape(art.get("byline") or "The Vermilion Times")}">') if art else '<meta property="og:type" content="website">'}
<meta property="og:locale" content="en_US">
<meta property="og:site_name" content="The Vermilion Times">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{SITE}{path}">
<meta property="og:image" content="{SITE}{image}">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" type="image/png" sizes="32x32" href="/img/brand/icon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="/img/brand/icon-192.png">
<link rel="apple-touch-icon" href="/img/brand/icon-180.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="{FONTS}">
<link rel="stylesheet" href="/assets/times.css">
{lds}</head>
<body>
<a class="skip" href="#main">Skip to the news</a>
<div class="topbar"><div class="wrap topbar-in">
  <p class="tb-left"><span>{TAGLINE}</span><span class="tb-sep" aria-hidden="true">|</span><span id="today">Vermilion Parish, Louisiana</span></p>
  <nav class="tb-right" aria-label="Utility"><a href="/about/">About Us</a><a href="/#brief">Subscribe</a><a href="/about/#contact">Contact</a><a href="/advertise/">Advertise</a><a class="tb-fb" href="{FACEBOOK}" rel="noopener" aria-label="The Vermilion Times on Facebook"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.78-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12z"/></svg></a><a class="tb-fb" href="{TIKTOK}" rel="noopener" aria-label="The Vermilion Times on TikTok"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M16.6 5.82A4.28 4.28 0 0 1 15.54 3h-3.09v12.4a2.59 2.59 0 0 1-2.59 2.5c-1.42 0-2.6-1.16-2.6-2.6 0-1.72 1.66-3.01 3.37-2.48V9.66c-3.45-.46-6.47 2.22-6.47 5.64 0 3.33 2.76 5.7 5.69 5.7 3.14 0 5.69-2.55 5.69-5.7V9.01a7.35 7.35 0 0 0 4.3 1.38V7.3s-1.88.09-3.24-1.48z"/></svg></a></nav>
</div></div>
<header class="wrap mast">
  {plate}
  <p class="motto">{TAGLINE}</p>
</header>
<nav class="secnav" aria-label="Sections"><div class="wrap secnav-in">
  <ul>{secnav}</ul>
  <a class="search-btn" href="/search/" aria-label="Search the Times"><svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M15.5 15.5 21 21" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></a>
</div></nav>
<main id="main" class="wrap">
{body}
</main>
<footer class="site-foot">
  <div class="wrap">
    <div class="si-cols">
      <nav aria-label="News sections"><h3>News</h3><ul>{news}</ul></nav>
      <nav aria-label="Life sections"><h3>Life &amp; Opinion</h3><ul>{life}</ul></nav>
      <nav aria-label="Contribute"><h3>Contribute</h3><ul>{li('/send-news/','Send a Tip')}{li('/send-news/#announcements','Announcements')}{li('/send-news/#letters','Letters to the Editor')}{li('/send-news/#write','Write for the Times')}</ul></nav>
      <nav aria-label="Business"><h3>Business</h3><ul>{li('/advertise/','Advertise')}{li('/send-news/#advertise','Classifieds')}{li('/send-news/#advertise','Public Notices')}</ul></nav>
      <nav aria-label="About"><h3>The Times</h3><ul>{li('/about/','About Us')}{li('/about/#standards','Our Standards')}{li('/about/#corrections','Corrections')}{li('/about/#press','Press &amp; Credentials')}{li('/about/#contact','Contact')}</ul></nav>
    </div>
  </div>
  <div class="foot-bar"><div class="wrap foot-bar-in">
    <img class="foot-mark" src="/img/brand/icon-192.png" width="40" height="40" alt="" loading="lazy">
    <p>The Vermilion Times is an independent newsroom serving Vermilion Parish and the communities around Starbase Louisiana. <a href="mailto:{EMAIL}">{EMAIL}</a></p>
    <nav class="foot-links" aria-label="Legal"><a class="foot-fb" href="{FACEBOOK}" rel="noopener"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.78-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12z"/></svg> Facebook</a><a class="foot-fb" href="{TIKTOK}" rel="noopener"><svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M16.6 5.82A4.28 4.28 0 0 1 15.54 3h-3.09v12.4a2.59 2.59 0 0 1-2.59 2.5c-1.42 0-2.6-1.16-2.6-2.6 0-1.72 1.66-3.01 3.37-2.48V9.66c-3.45-.46-6.47 2.22-6.47 5.64 0 3.33 2.76 5.7 5.69 5.7 3.14 0 5.69-2.55 5.69-5.7V9.01a7.35 7.35 0 0 0 4.3 1.38V7.3s-1.88.09-3.24-1.48z"/></svg> TikTok</a><a href="/about/#standards">Standards</a><a href="/about/#corrections">Corrections</a><a href="/privacy/">Privacy</a><span>&copy; <span id="year">2026</span> The Vermilion Times</span></nav>
  </div></div>
</footer>
<script src="/assets/times.js" defer></script>
<script src="/assets/ads.js" defer></script>
</body>
</html>
'''

TOWNS=' <span class="fleur" aria-hidden="true">&#x269C;</span> '.join(['Abbeville','Kaplan','Erath','Gueydan','Delcambre','Maurice','Perry','Meaux','Henry','Forked Island','Pecan Island','Intracoastal City'])

CARDS=[
 ('local','Local','Abbeville to the Gulf','The towns, the roads, the new businesses and the people of every community in the parish.'),
 ('government','Parish Government','Police Jury &amp; Courthouse','Police Jury, city councils and the school board: what was decided, what it costs and who voted how.'),
 ('safety','Public Safety','Sheriff, Police &amp; Courts','Arrests and charges from official releases, wrecks, fires and the courts, reported carefully and fairly.'),
 ('world','Nation &amp; World','The Big Stories, Close to Home','National and world news that reaches Vermilion Parish: war, energy, Washington and the weather, verified before it runs.'),
 ('schools','Schools','Honor Rolls &amp; Graduations','Classrooms, teachers, awards and every honor roll the schools send us.'),
 ('sports','Sports','Friday Nights &amp; Beyond','Scores, standings and the athletes from Kaplan, Abbeville, Erath, Gueydan and North Vermilion.'),
 ('business','Business','Open for Business','Openings, closings, hiring and the people building things here.'),
 ('starbase','Starbase Louisiana','The Launch Site at Pecan Island','What the announced launch site means for jobs, roads, housing and the coast, reported plainly so readers can decide for themselves.'),
 ('land-water','Land &amp; Water','Rice, Crawfish &amp; Cattle','Harvests and prices, the marsh and the coast, hunting and fishing seasons, and the weather that rules all of it.'),
 ('faith','Faith &amp; Family','Churches, Festivals &amp; Fish Fries','Church news, festivals, club meetings, births, weddings and anniversaries.'),
]
def card(k,label,head,txt,extra=''):
    a=latest_in(k)
    status=(f'<p class="card-latest"><span class="meta">Latest &middot; {stamp(a)}</span><a href="{a["url"]}">{html.escape(a["title"])}</a></p>'
            if a else '<span class="status">Coming Soon</span>')
    return f'''<article id="{k}">
      <p class="kicker"><a href="/{k}/">{label}</a></p>
      <h3 class="h-2"><a href="/{k}/">{head}</a></h3>
      <p>{txt}</p>{extra}
      {status}
    </article>'''
DISCLOSE='\n      <p class="disclose">Disclosure: Brison McPhail, publisher of the Times, is also developing Rocket Farm, rental cabins for workers planned near Kaplan. Stories that touch it say so.</p>'
GRID=''.join(card(*c) for c in CARDS)

# The Edge of X newsletter signup (BRIEF). BRIEF_ACTION is unused now:
# (Buttondown, Mailchimp...) to collect addresses there; until then the button
# opens an email to the Times asking to be added.
BRIEF_ACTION=''
# Forms (The Edge of X, tips, contact) post through FormSubmit to the
# publisher's inbox. After FormSubmit is activated, FORM_TO can be swapped for
# the random alias it emails back, so no address appears in the page source.
FORM_TO='8a5f14580c67544eae266279d353d98c'  # FormSubmit alias for news@thevermiliontimes.com (activated Nov. 10, 2026)
FORM_URL=f'https://formsubmit.co/{FORM_TO}'
def form_hidden(subject):
    return (f'<input type="hidden" name="_subject" value="{subject}"><input type="hidden" name="_template" value="table">'
            f'<input type="hidden" name="_next" value="{SITE}/thanks/"><input type="text" name="_honey" class="hp" tabindex="-1" autocomplete="off" aria-hidden="true">')
BRIEF=f'''<div class="box brief" id="brief"><p class="kicker">Newsletter</p><h3 class="h-2">The Edge of X</h3><p>Your direct feed for Starbase Louisiana. 10,000 launches. $100B spaceport. Zero fluff. Delivered fresh to your inbox.</p>
  <form class="vt-form" action="{FORM_URL}" method="post">{form_hidden('New subscriber: The Edge of X')}<label class="sr" for="brief-email">Email address</label><input id="brief-email" type="email" name="email" required placeholder="you@example.com"><input type="hidden" name="list" value="The Edge of X"><button class="btn" type="submit">Subscribe Free</button><p class="form-msg" role="status" hidden></p></form></div>'''
SEC_TEXT={k:(head,txt) for k,_,head,txt in CARDS}
SEC_TEXT['starbase']=('SpaceX Louisiana: Starbase Louisiana News, Jobs, Map and Timeline','Everything about SpaceX&rsquo;s planned Starbase Louisiana launch site at Pecan Island: the jobs, the location, the money, the decisions and the open questions, reported plainly so readers can decide for themselves.')
SEC_TEXT['opinion']=('Letters, Columns &amp; the Editorial Board','Signed letters from readers, guest columns about the parish and the paper\'s own positions, always labeled as opinion.')
SEC_TEXT['obituaries']=('Remembering Our Neighbors','Obituaries as sent by families and funeral homes, with service details.')
SEC_TITLE={'world':'Nation and World News for Vermilion Parish','starbase':'SpaceX Louisiana and Starbase Louisiana News, Jobs, Map','safety':'Vermilion Parish Crime and Public Safety News','government':'Vermilion Parish Government News',
           'sports':'Vermilion Parish High School Sports','schools':'Vermilion Parish Schools News','local':'Vermilion Parish Local News'}
def story_list(arts):
    return ''.join(f'''<li id="{a["slug"]}"><a href="{a["url"]}" tabindex="-1" aria-hidden="true" class="art-link">{figure(a,'thumb-art',caption=False)}</a><p class="kicker">{SECTION_NAME[a["section"]]}<span class="new-tag" data-pub="{a["pub"].isoformat()}" hidden>New</span></p><h2 class="h-1"><a href="{a["url"]}">{html.escape(a["title"])}</a></h2>
      <p class="summary">{inline(a["deck"])}</p><p class="meta">{stamp(a)}</p></li>''' for a in arts)

# ---------------------------------------------------------------- Starbase Watch live data
# Snapshots are saved to data/ at every build (so the page has content without
# JavaScript and for search engines); assets/watch.js refreshes them live and
# assets/sky.js works out the night sky over Pecan Island in the browser.
import urllib.request as _ur
PECAN=(29.6466076,-92.4531922)
_YEAR=datetime.datetime.now(CT).year
FEEDS={
 'launches':'https://ll.thespacedevs.com/2.3.0/launches/upcoming/?lsp__name=SpaceX&limit=12&mode=normal',
 'recent':f'https://ll.thespacedevs.com/2.3.0/launches/previous/?lsp__name=SpaceX&limit=5&mode=normal&net__gte={_YEAR}-01-01',
 'jobs':'https://boards-api.greenhouse.io/v1/boards/spacex/jobs',
 'weather':'https://api.weather.gov/gridpoints/LCH/89,69/forecast',
 'alerts':f'https://api.weather.gov/alerts/active?point={PECAN[0]:.4f},{PECAN[1]:.4f}',
}
def _snapshot(name,url,shrink):
    f=os.path.join(R,'data',name+'.json')
    try:
        raw=json.loads(_ur.urlopen(_ur.Request(url,headers={'User-Agent':'VermilionTimes/1.0 (news@thevermiliontimes.com)','Accept':'application/json'}),timeout=25).read())
        data={'fetched':datetime.datetime.now(CT).isoformat(timespec='minutes'),**shrink(raw)}
        io.open(f,'w',encoding='utf-8').write(json.dumps(data,ensure_ascii=False))
    except Exception as e:
        print(f'note: {name} feed unavailable ({e.__class__.__name__}); keeping the last snapshot')
    try: return json.load(io.open(f,encoding='utf-8'))
    except OSError: return {'fetched':'','items':[]}
def _launch(l):
    return {'name':l['name'],'net':l['net'],'precision':(l.get('net_precision') or {}).get('name',''),'status':l['status']['abbrev'],
            'status_name':l['status']['name'],'rocket':l['rocket']['configuration']['name'],'pad':l['pad']['name'],'site':l['pad']['location']['name'],
            'mission':((l.get('mission') or {}).get('description') or '')[:240],'orbit':(((l.get('mission') or {}).get('orbit')) or {}).get('abbrev',''),
            'wstart':l.get('window_start') or '','wend':l.get('window_end') or '','prob':l.get('probability'),'webcast':bool(l.get('webcast_live'))}
def _launches(raw): return {'items':[_launch(l) for l in raw.get('results',[])]}
def _recent(raw): return {'count':raw.get('count',0),'year':_YEAR,'items':[_launch(l) for l in raw.get('results',[])]}
def _jobs(raw):
    return {'items':[{'title':j['title'].strip(),'url':j['absolute_url']} for j in raw.get('jobs',[])
                     if 'pecan island' in j['location']['name'].lower() or 'louisiana' in j['title'].lower()]}
def _weather(raw):
    return {'items':[{'name':p['name'],'temp':p['temperature'],'unit':p['temperatureUnit'],'short':p['shortForecast'],'wind':f"{p['windSpeed']} {p['windDirection']}"}
            for p in raw['properties']['periods'][:6]]}
def _alerts(raw):
    return {'items':[{'event':a['properties']['event'],'headline':a['properties'].get('headline') or '','severity':a['properties'].get('severity') or '',
                      'ends':a['properties'].get('ends') or a['properties'].get('expires') or '','url':a['properties'].get('@id') or a.get('id','')}
                     for a in raw.get('features',[])]}
_SHRINK={'launches':_launches,'recent':_recent,'jobs':_jobs,'weather':_weather,'alerts':_alerts}
LIVE={k:_snapshot(k,u,_SHRINK[k]) for k,u in FEEDS.items()}

def _ct(iso):
    return datetime.datetime.fromisoformat(iso.replace('Z','+00:00')).astimezone(CT)
def _when(l):
    t=_ct(l['net']); p=(l.get('precision') or '').lower()
    u=datetime.datetime.fromisoformat(l['net'].replace('Z','+00:00'))  # coarse dates are set in UTC
    if 'year' in p: return f'Sometime in {u.year}'
    if 'quarter' in p or 'half' in p: return f'{(l.get("precision") or "").replace("Quarter ","Q")} {u.year}'
    if 'month' in p: return f'No earlier than {u.strftime("%B %Y")}'
    if p=='day' or 'week' in p: return f'No earlier than {MONTHS[u.month-1]} {u.day}'
    if 'hour' in p: return f'{t.strftime("%a.")} {MONTHS[t.month-1]} {t.day}, about {ap_time(t)} CT'
    return f'{t.strftime("%a.")} {MONTHS[t.month-1]} {t.day}, {ap_time(t)} CT'
def _precise(l): return (l.get('precision') or '').lower() in ('second','minute')
def _window(l):
    if not _precise(l) or not l.get('wstart') or not l.get('wend') or l['wstart']==l['wend']: return ''
    a,b=_ct(l['wstart']),_ct(l['wend'])
    return f'Window {ap_time(a)} to {ap_time(b)}'
def _badge(st):
    cls={'Go':'go','TBC':'tbc','TBD':'tbd','Success':'ok','Hold':'hold','In Flight':'go','Failure':'hold','Partial Failure':'tbc'}.get(st,'tbd')
    return f'<span class="lv-badge {cls}">{html.escape(st)}</span>'
def _extras(l):
    bits=[x for x in (_window(l), l.get('orbit') and f'Orbit: {l["orbit"]}', l.get('prob') is not None and f'Weather {l["prob"]}% go') if x]
    return f'<span class="lv-extra">{html.escape(" · ".join(bits))}</span>' if bits else ''
CD='<span class="lv-countdown"></span>'
def _row(l,count=True):
    net=f' data-net="{html.escape(l["net"])}"' if count and _precise(l) else ''
    live='<a class="lv-watchlive" href="https://www.spacex.com/launches/" rel="noopener">Live now: watch at SpaceX.com</a>' if l.get('webcast') else ''
    return (f'<li{net}><span class="lv-date">{html.escape(_when(l))}</span><span class="lv-name">{html.escape(l["name"])}</span>'
            f'<span class="lv-site">{html.escape(l["site"])}</span>{_badge(l["status"])}{_extras(l) if count else ""}{live}'
            f'{CD if count else ""}</li>')
def _stamp_ct(iso): return (lambda t:f'{MONTHS[t.month-1]} {t.day}, {ap_time(t)} CT')(_ct(iso)) if iso else ''
def watch_dashboard():
    L=LIVE['launches']['items']; P=LIVE['recent']; J=LIVE['jobs']['items']; W=LIVE['weather']['items']; A=LIVE['alerts']['items']
    now=datetime.datetime.now(datetime.timezone.utc)
    up=[l for l in L if _ct(l['net'])>now-datetime.timedelta(hours=3) and l['status']!='Success']
    ship=next((l for l in up if 'starship' in l['rocket'].lower() or 'starship' in l['name'].lower()),None)
    ship_html=(f'''<div class="lv-card lv-ship" data-net="{html.escape(ship['net'])}" data-precision="{html.escape(ship.get('precision',''))}">
      <p class="label">Next Starship Flight</p><h3 class="h-1">{html.escape(ship['name'])}</h3>
      <p class="lv-when">{html.escape(_when(ship))} {_badge(ship['status'])}</p>
      <p class="lv-countdown" aria-live="off"></p>
      <p class="meta">{html.escape(ship['pad'])}, {html.escape(ship['site'])}</p>
      {('<p class="summary">'+html.escape(ship['mission'])+'</p>') if ship['mission'] else ''}
    </div>''' if ship else '<div class="lv-card lv-ship"><p class="label">Next Starship Flight</p><p>No Starship flight is on the public schedule right now.</p></div>')
    rows=''.join(_row(l) for l in up[:8])
    recent=''.join(_row(l,False) for l in P.get('items',[]))
    jobs=''.join(f'<li><a href="{html.escape(j["url"])}" rel="noopener">{html.escape(j["title"])}</a></li>' for j in J)
    wx=''.join(f'''<li><b>{html.escape(w['name'])}</b><span class="lv-temp">{w['temp']}&deg;{w['unit']}</span><span>{html.escape(w['short'])}</span><span class="meta">Wind {html.escape(w['wind'])}</span></li>''' for w in W[:4])
    alerts=''.join(f'<li><a href="{html.escape(a["url"])}" rel="noopener"><b>{html.escape(a["event"])}</b></a> {html.escape(a["headline"])}</li>' for a in A)
    lat,lon=PECAN
    radar=(f'https://embed.windy.com/embed2.html?lat={lat:.3f}&amp;lon={lon:.3f}&amp;detailLat={lat:.3f}&amp;detailLon={lon:.3f}&amp;zoom=7&amp;level=surface'
           f'&amp;overlay=radar&amp;product=radar&amp;menu=&amp;message=true&amp;marker=true&amp;calendar=now&amp;pressure=&amp;type=map&amp;location=coordinates'
           f'&amp;detail=&amp;metricWind=mph&amp;metricTemp=%C2%B0F&amp;radarRange=-1')
    return f'''<section class="live-watch" id="live" aria-labelledby="live-h" data-fetched="{html.escape(LIVE['launches']['fetched'])}">
  <h2 id="live-h" class="label">Live: SpaceX Louisiana Watch</h2>
  <nav class="lv-jump" aria-label="On this page"><a href="#lv-launch-h">Launches</a><a href="#lv-radar-h">Radar</a><a href="#lv-sky-h">Night sky</a><a href="#lv-jobs-h">Jobs</a><a href="#lv-roads-h">Roads</a></nav>
  <div class="lv-alerts" id="lv-alerts"{'' if A else ' hidden'}><p class="label">Weather alerts for Pecan Island</p><ul>{alerts}</ul></div>
  <div class="lv-grid">
    <div class="lv-card lv-status"><p class="label">Louisiana Status</p>
      <p class="lv-big">No launches yet</p>
      <p>Construction at Pecan Island is expected to begin in 2027, with a first launch targeted for 2029, according to The Center Square. Launch times, viewing areas, parking and road closures for Louisiana launches will be posted here as soon as SpaceX and the state announce them.</p>
      <p class="lv-stat"><b id="lv-jobcount">{len(J)}</b> SpaceX job openings listed at Pecan Island</p></div>
    {ship_html}
  </div>
  <div class="lv-grid">
    <div class="lv-card"><h3 class="label" id="lv-launch-h">Upcoming SpaceX Launches</h3><ol class="lv-launches" id="lv-launches">{rows or '<li>No launches on the public schedule.</li>'}</ol>
      <p class="lv-src">Times in Central. Source: <a href="https://thespacedevs.com/llapi" rel="noopener">Launch Library 2, The Space Devs</a>. Schedules change often.</p></div>
    <div class="lv-card"><h3 class="label">SpaceX So Far This Year</h3>
      <p class="lv-big"><span id="lv-yearcount">{P.get('count',0)}</span> <span class="lv-big-sub">launches in <span id="lv-year">{P.get('year',_YEAR)}</span></span></p>
      <p class="label lv-sub">Latest results</p><ol class="lv-launches" id="lv-recent">{recent}</ol>
      <p class="lv-src">Counts every SpaceX launch attempt this year, including Starship test flights. Source: Launch Library 2.</p></div>
  </div>
  <div class="lv-card lv-wide lv-radar"><h3 class="label" id="lv-radar-h">Live Weather Radar: Pecan Island and the Gulf Coast</h3>
    <div class="lv-radar-frame"><iframe title="Live weather radar centered on Pecan Island, Louisiana" src="{radar}" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe></div>
    <p class="lv-src">Radar map by <a href="https://www.windy.com/?radar,{lat:.3f},{lon:.3f},7" rel="noopener">Windy.com</a>. Press play to loop the last hour. For official watches and warnings, follow the <a href="https://www.weather.gov/lch/" rel="noopener">National Weather Service in Lake Charles</a>.</p></div>
  <div class="lv-grid">
    <div class="lv-card"><h3 class="label">Pecan Island Forecast</h3><ul class="lv-wx" id="lv-wx">{wx}</ul>
      <p class="lv-src">From the <a href="https://forecast.weather.gov/MapClick.php?lat=29.6466&amp;lon=-92.4532" rel="noopener">National Weather Service, Lake Charles</a>.</p></div>
    <div class="lv-card"><h3 class="label" id="lv-roads-h">Getting Around: LA 82</h3>
      <p>LA 82 is the main road to Pecan Island. For live road conditions, closures and construction, check the state&rsquo;s official traveler system before you drive.</p>
      <p><a class="btn" href="https://www.511la.org/" rel="noopener">LA 511 Road Conditions</a></p>
      <p class="lv-src">The state is studying LA 82 improvements tied to the project; who pays has not been decided. <a href="/news/landry-donor-firm-spacex-dotd-contract/">Our story.</a></p></div>
  </div>
  <div class="lv-card lv-wide lv-sky" id="lv-sky" data-lat="{lat}" data-lon="{lon}"><h3 class="label" id="lv-sky-h">Tonight&rsquo;s Sky Over Pecan Island</h3>
    <div class="lv-sky-grid">
      <div><p class="label lv-sub">Sun and Moon</p><ul class="lv-skylist" id="lv-sunmoon"><li>Loading&hellip;</li></ul></div>
      <div><p class="label lv-sub">Planets tonight</p><ul class="lv-skylist" id="lv-planets"><li>Loading&hellip;</li></ul></div>
      <div><p class="label lv-sub">Coming up: alignments and sky events</p><ul class="lv-skylist" id="lv-events"><li>Loading&hellip;</li></ul></div>
    </div>
    <p class="lv-src">Calculated for Pecan Island with <a href="https://github.com/cosinekitty/astronomy" rel="noopener">Astronomy Engine</a>. &ldquo;Close pass&rdquo; means two objects appear within a few degrees of each other; a fist at arm&rsquo;s length covers about 10 degrees. Meteor shower peaks are approximate.</p>
    <noscript><p>Turn on JavaScript to see tonight&rsquo;s sky.</p></noscript></div>
  <div class="lv-card lv-wide"><h3 class="label" id="lv-jobs-h">SpaceX Jobs at Pecan Island</h3><ul class="lv-jobs lv-cols" id="lv-jobs">{jobs or '<li>No Louisiana openings listed right now.</li>'}</ul>
    <p class="lv-src">Live from <a href="https://boards.greenhouse.io/spacex" rel="noopener">SpaceX&rsquo;s job board</a>. <a href="/news/spacex-louisiana-jobs-pecan-island/">Our story on the first openings.</a></p></div>
  <p class="lv-updated meta">Data last refreshed <span id="lv-fetched">{html.escape(_stamp_ct(LIVE['launches']['fetched']))}</span>.</p>
</section>
<script src="/assets/watch.js" defer></script>
<script src="https://cdn.jsdelivr.net/npm/astronomy-engine@2.1.19/astronomy.browser.min.js" integrity="sha384-LTVHvxfbG3XHla4Lu0C0s9U18B2sBOuzJIeOoVHm2t05SOOORvMbBMEVjXrGau9g" crossorigin="anonymous" defer></script>
<script src="/assets/sky.js" defer></script>'''

def watch_teaser():
    # One-line live summary for the homepage band, from the build snapshot.
    now=datetime.datetime.now(datetime.timezone.utc)
    nxt=next((l for l in LIVE['launches']['items'] if _ct(l['net'])>now and l['status']!='Success'),None)
    bits=[f'<b>{len(LIVE["jobs"]["items"])}</b> SpaceX jobs open at Pecan Island',f'<b>{LIVE["recent"].get("count",0)}</b> SpaceX launches this year']
    if nxt: bits.append(f'Next SpaceX launch: {html.escape(nxt["name"].split(" | ")[-1])}, {html.escape(_when(nxt))}')
    return '<p class="lv-teaser">'+' &middot; '.join(bits)+'</p>'
def section_body(k):
    head,txt=SEC_TEXT.get(k,('',''))
    intro=''
    f=os.path.join(R,'sections',k+'.md')
    if os.path.exists(f):
        intro='<div class="section-intro article-body">'+render_body(smart(io.open(f,encoding='utf-8').read())).replace(' class="dropcap"','',1)+'</div>'
    arts=[a for a in ARTICLES if a['section']==k]
    lst=(f'<h2 class="list-head">Latest {SECTION_NAME[k]} Stories</h2><ol class="news-list">{story_list(arts)}</ol>' if arts else
         f'<p class="empty">No stories in this section yet. Know something we should report? <a href="/send-news/">Send us the news from your town</a>.</p>')
    disc=DISCLOSE if k=='starbase' else ''
    live=watch_dashboard() if k=='starbase' else ''
    return f'''<article class="page section-page"><p class="kicker">{SECTION_NAME[k]}</p><h1>{head}</h1><p class="deck">{txt}</p>{disc}
  {live}
  {intro}
  {lst}
  {BRIEF}
</article>'''

# bury: yes in a story's front matter keeps it off the front page and the Recent list
# (Brison, Dec. 2, 2026: "Just put it on the site bury it"). It still has its page and
# still shows in its section, the full news list, the feed and search.
FRONT=[a for a in ARTICLES if a.get('bury','').lower() not in ('yes','true','1')] or ARTICLES
def pick_featured():
    # The newest story leads the front page. A pinned (featured: yes) story only
    # takes the lead while it is fresh (under 24 hours old), so a pin can never
    # leave an old story sitting on top.
    newest=FRONT[0]
    now=datetime.datetime.now(newest['pub'].tzinfo) if newest['pub'].tzinfo else datetime.datetime.now()
    pinned=[a for a in FRONT if a.get('featured','').lower() in ('yes','true','1') and (now-a['pub']).total_seconds()<86400]
    return pinned[0] if pinned else newest
def rail_item(a):
    return f'''<li><p class="kicker">{SECTION_NAME[a["section"]]}<span class="new-tag" data-pub="{a["pub"].isoformat()}" hidden>New</span></p>
      <h3 class="rail-head"><a href="{a["url"]}">{html.escape(a["title"])}</a></h3><p class="meta">{stamp(a)}</p></li>'''
def top_item(a):
    return f'''<article class="ts-item"><a class="ts-img art-link" href="{a["url"]}" tabindex="-1" aria-hidden="true">{figure(a,'thumb-art',caption=False)}</a>
      <div><p class="kicker">{SECTION_NAME[a["section"]]}<span class="new-tag" data-pub="{a["pub"].isoformat()}" hidden>New</span></p>
      <h3 class="ts-head"><a href="{a["url"]}">{html.escape(a["title"])}</a></h3><p class="ts-dek">{inline(a["deck"])}</p><p class="meta">{stamp(a)}</p></div></article>'''
def home_body_html():
    if not ARTICLES:
        return '<p class="empty">The first stories are on their way.</p>'
    feat=pick_featured(); rest=[a for a in FRONT if a is not feat]
    rail=rest[:5]; top=rest[5:11]
    TOPS=(f'<section class="top-stories" aria-labelledby="top-h"><h2 id="top-h" class="label">More Stories</h2><div class="ts-grid">'+''.join(top_item(a) for a in top)+'</div></section>') if top else ''
    return f'''<div class="ad-slot ad-wide" data-ad-slot="home-banner" aria-label="Advertisement"></div>
<div class="front">
  <section class="featured" aria-labelledby="feat-h">
    <div class="feat-text">
      <p class="label">Latest</p>
      <h2 id="feat-h" class="h-lead"><a href="{feat["url"]}">{html.escape(feat["title"])}</a></h2>
      <p class="deck">{inline(feat["deck"])}</p>
      <p class="byline">By {html.escape(feat.get("byline") or "The Vermilion Times")} <span class="sep">|</span> {stamp(feat,True)}</p>
      <a class="more-link" href="{feat["url"]}">Read Full Story <span aria-hidden="true">&rarr;</span></a>
    </div>
    <a class="feat-img art-link" href="{feat["url"]}" tabindex="-1" aria-hidden="true">{figure(feat,'lead-art',lazy=False,caption=False)}</a>
  </section>
  <aside class="latest" aria-labelledby="latest-h">
    <h2 id="latest-h" class="label">Latest Stories</h2>
    <ol class="latest-list">{''.join(rail_item(a) for a in rail)}</ol>
    <a class="more-link" href="/news/">More Stories <span aria-hidden="true">&rarr;</span></a>
  </aside>
</div>
<section class="fb-band" aria-label="Follow us on Facebook">
  <a class="fb-band-in" href="{FACEBOOK}" rel="noopener"><svg viewBox="0 0 24 24" width="40" height="40" aria-hidden="true"><path fill="currentColor" d="M22 12a10 10 0 1 0-11.56 9.88v-6.99H7.9V12h2.54V9.8c0-2.5 1.49-3.89 3.78-3.89 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56V12h2.78l-.44 2.89h-2.34v6.99A10 10 0 0 0 22 12z"/></svg>
    <span class="fb-band-txt"><b>Follow The Vermilion Times on Facebook</b><span>Every story, breaking news and Starbase Louisiana updates in your feed the minute they post.</span></span>
    <span class="fb-band-btn">Follow</span>
  </a>
</section>
<section class="ad-slot ad-spotwrap" data-ad-slot="spotlight" aria-label="Sponsored business spotlight"></section>
{TOPS}
<section class="watch-band" aria-labelledby="watch-h">
  <div>
    <p class="label">Starbase Watch</p>
    <h2 id="watch-h" class="h-1"><a href="/starbase/">The timeline, the money and the open questions on SpaceX&rsquo;s Louisiana launch site</a></h2>
    <p>Every decision, number and unanswered question about Starbase Louisiana at Pecan Island, sourced and kept up to date.</p>
    {watch_teaser()}
    <a class="more-link" href="/starbase/#live">Open Starbase Watch <span aria-hidden="true">&rarr;</span></a>
  </div>
  {BRIEF}
</section>
<section class="sections-band" aria-labelledby="sections-h">
  <h2 id="sections-h" class="label">Sections</h2>
  <div class="grid4">{GRID}</div>
</section>
<section class="help-band" aria-labelledby="help-h">
  <h2 id="help-h" class="label">Be Part of the Paper</h2>
  <div class="grid3">
    <article><h3 class="h-2"><a href="/send-news/">Send a Tip</a></h3><p>Know something the parish should know? We read everything, and we will ask before we name you.</p></article>
    <article><h3 class="h-2"><a href="/send-news/#write">Write for the Times</a></h3><p>We want a correspondent in every town: meetings, scores, openings and the people behind them.</p></article>
    <article><h3 class="h-2"><a href="/advertise/">Advertise</a></h3><p>Get custom ads, sponsored mentions and business promotions. <a href="/advertise/">Request a free advertising proposal.</a></p></article>
  </div>
</section>'''
RECENT=''.join(f'<li><a href="{a["url"]}">{html.escape(a["title"])}</a> <span class="meta">{stamp(a)}</span></li>' for a in FRONT[:8])
about_body=f'''<article class="page">
  <p class="kicker">About the Times</p>
  <h1>Of the Parish, for the Parish</h1>
  <p class="deck">The Vermilion Times is an independent digital news outlet covering Vermilion Parish, Louisiana, and Starbase Louisiana: {TAGLINE}.</p>
  <h2 id="mission">Why We&rsquo;re Here</h2>
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Kalam:wght@400&display=swap">
  <style>.hand-note{{background:#fffdf6;border:1px solid #e3dcc6;box-shadow:0 2px 8px rgba(0,0,0,.08);padding:22px 24px 14px;margin:14px 0 30px;color:#1b2a4a}}.hand-note p{{font-family:'Kalam','Segoe Print','Bradley Hand',cursive;font-size:1.22rem;line-height:1.5;margin:0 0 .8em}}.hand-note .note-sig{{margin-top:1em}}</style>
  <div class="hand-note">
  <p>People,</p>
  <p>We want financial success for everyone willing to work for it. We want unity, not division. Most of us want the same things in life: to be happy, to prosper, and to have a chance to do something great or make a difference.</p>
  <p>We believe in the freedom to speak and write with conviction. Politics can be a lot of noise. What matters is the policies that are enacted and what they actually accomplish.</p>
  <p>A stronger community comes from knowing the facts, understanding them, and knowing what to do with them. We hope that, somewhere along the way, we get past our differences because we worked together.</p>
  <p>You have a voice, and you have power. You should never feel helpless about making a difference in your own community.</p>
  <p>Facts, with the paperwork provided. Opinions, labeled as such. It&rsquo;s really that simple.</p>
  <p>That&rsquo;s what we believe. That&rsquo;s why we&rsquo;re here.</p>
  <p class="note-sig">&mdash; Brison, The VT</p>
  </div>
  <p class="dropcap">We started this paper because Vermilion Parish deserves steady, local coverage: of its government, its schools, its businesses and its people. We are independent, we are not owned by any company or political group, and we answer to our readers.</p>
  <h2>What We Cover</h2>
  <p>Local government and public meetings, schools and sports, business, faith and community life, agriculture and the coast, and the changes coming to the parish, including the announced Starbase Louisiana launch site at Pecan Island.</p>
  <h2 id="standards">Our Standards</h2>
  <ul>
    <li><b>Accuracy first.</b> We check what we print, and we name our sources whenever we can.</li>
    <li id="corrections"><b>Corrections.</b> When we get something wrong, we fix it promptly and say so plainly. Send corrections to <a href="mailto:{EMAIL}">{EMAIL}</a>.</li>
    <li><b>News and opinion are kept apart.</b> Opinion is always labeled as opinion.</li>
    <li><b>Conflicts are disclosed.</b> When we report on a business or organization connected to the paper&rsquo;s publisher, Brison McPhail, including Rocket Farm, the worker cabins he is developing near Kaplan, we say so in the story.</li>
    <li><b>Advertising does not buy coverage.</b> Advertisers do not decide what we report.</li>
  </ul>
  <h2 id="publisher">The Publisher</h2>
  <p class="with-photo"><img class="pub-photo" src="/img/publisher.png" width="56" height="56" alt="Brison McPhail"><span><b>Brison McPhail</b> is the founder and editor of The Vermilion Times. He is a husband, a father of five and an entrepreneur. He grew up in poverty, in homeless shelters and moving from place to place, and he believes in hard work and opportunity.</span></p>
  <p>He lives in Arkansas. His family&rsquo;s American roots go back to 1774, mostly in Mississippi. He came to Vermilion Parish to build, fell for its culture, its people and the potential of its small towns, and started the Times after running into the same closed doors many residents meet when they ask their government simple questions.</p>
  <p>He is also the developer of Rocket Farm, rental cabins for workers planned near Kaplan. It is not built or open. The Times discloses that connection on its Starbase Watch page and at the top of any story that touches Rocket Farm, worker housing or his other interests.</p>
  <p>Read his own account: <a href="/news/who-is-behind-the-vermilion-times/">Who Is Behind The Vermilion Times?</a></p>
  <h3 class="h-2">How we work</h3>
  <ul>
    <li><b>Records first.</b> We file public records requests and read the minutes, budgets and audits ourselves.</li>
    <li><b>Everyone gets a chance to answer.</b> We contact the people we write about before we publish, and we say when they did not respond.</li>
    <li><b>Show our work.</b> Every story lists its sources so readers can check them.</li>
    <li><b>The right to publish.</b> The Louisiana Constitution, Article I, Section 7: &ldquo;No law shall curtail or restrain the freedom of speech or of the press. Every person may speak, write, and publish his sentiments on any subject, but is responsible for abuse of that freedom.&rdquo;</li>
  </ul>
  <h2 id="press">Newsroom &amp; Press</h2>
  <ul>
    <li><b>Outlet:</b> The Vermilion Times, an independent digital news outlet, established 2026.</li>
    <li><b>Coverage:</b> Vermilion Parish government, public safety, schools, sports, business, the coast, and SpaceX&rsquo;s Starbase Louisiana launch site at Pecan Island.</li>
    <li><b>Founder, editor and publisher:</b> Brison McPhail.</li>
    <li><b>Disclosure:</b> The publisher is also developing Rocket Farm, rental cabins for workers planned near Kaplan; stories that touch it or worker housing say so.</li>
    <li><b>Press and credential requests:</b> use the <a href="/about/#contact">contact form</a> or email <a href="mailto:{EMAIL}">{EMAIL}</a>.</li>
    <li><b>Publishing schedule:</b> new stories daily, each dated and sourced.</li>
  </ul>
  <h3 class="h-2">Recent Stories</h3>
  <ul class="recent">{RECENT}</ul>
  <h2 id="contact">Contact</h2>
  <form class="vt-form" action="{FORM_URL}" method="post">{form_hidden('Message to The Vermilion Times')}
    <div class="form-row"><div><label for="c-name">Name</label><input id="c-name" name="name" required autocomplete="name"></div>
    <div><label for="c-email">Email</label><input id="c-email" type="email" name="email" required autocomplete="email"></div></div>
    <label for="c-topic">About</label><select id="c-topic" name="topic"><option>News or a tip</option><option>A correction</option><option>Advertising</option><option>Press or credentials</option><option>Something else</option></select>
    <label for="c-msg">Message</label><textarea id="c-msg" name="message" rows="5" required></textarea>
    <button class="btn" type="submit">Send Message</button><p class="form-msg" role="status" hidden></p>
  </form>
  <p>Or email <a href="mailto:{EMAIL}">{EMAIL}</a>, or message us on <a href="{FACEBOOK}" rel="noopener">Facebook</a> or <a href="{TIKTOK}" rel="noopener">TikTok</a>.</p>
</article>'''

send_body=f'''<article class="page">
  <p class="kicker">Send Us News</p>
  <h1>Tell the Parish</h1>
  <p class="deck">The best stories come from the people who live them. Here is how to get yours into the Times.</p>
  <h2 id="news">News &amp; Tips</h2>
  <form class="vt-form tip-form" action="{FORM_URL}" method="post">{form_hidden('News tip for The Vermilion Times')}
    <label for="tip-msg">What happened? <span class="req">(required)</span></label><textarea id="tip-msg" name="message" rows="6" required placeholder="What happened, where and when, and who was involved."></textarea>
    <div class="form-row"><div><label for="tip-town">Town</label><input id="tip-town" name="town" placeholder="Kaplan, Abbeville, Erath..."></div>
    <div><label for="tip-name">Your name <span class="opt">(optional)</span></label><input id="tip-name" name="name" autocomplete="name"></div></div>
    <div class="form-row"><div><label for="tip-email">Email <span class="opt">(so we can follow up)</span></label><input id="tip-email" type="email" name="email" autocomplete="email"></div>
    <div><label for="tip-phone">Phone <span class="opt">(optional)</span></label><input id="tip-phone" name="phone" type="tel" autocomplete="tel"></div></div>
    <label class="check"><input type="checkbox" name="confidential" value="yes"> Keep my name confidential</label>
    <button class="btn" type="submit">Send the Tip</button><p class="form-msg" role="status" hidden></p>
  </form>
  <p>You can also email <a href="mailto:{EMAIL}">{EMAIL}</a> with what happened, where and when, who was involved, and how we can reach you. Photos are welcome; tell us who took them and who is in them.</p>
  <p>If you want to share something in confidence, say so at the top of your message before you give details.</p>
  <h2 id="announcements">Announcements</h2>
  <ul>
    <li><b>Births, weddings and anniversaries:</b> names, dates, towns and a photo if you have one.</li>
    <li><b>Obituaries:</b> sent by the family or the funeral home, with service details.</li>
    <li><b>School news:</b> honor rolls, awards, graduations and scores, from the school or coach.</li>
    <li><b>Church, club and festival news:</b> the event, the date, the place and a contact.</li>
  </ul>
  <h2 id="letters">Letters &amp; Columns</h2>
  <p>Letters to the editor should be signed with your name and town; we print them as written, trimmed only for length. Guest columns about the parish are welcome too: send a short pitch first.</p>
  <h2 id="write">Write for the Times</h2>
  <p>We want correspondents in every town in the parish. Email us with your name, your town, what you would like to cover and, if you have one, something you have written.</p>
  <h2 id="advertise">Advertise with The Vermilion Times</h2>
  <p class="deck">Your business. Our audience. Let&rsquo;s get the word out.</p>
  <p>Reach readers in Vermilion Parish and the communities around Starbase Louisiana. Whether you are opening a business, hiring, promoting a special or looking for long-term visibility, we can put together a campaign for you.</p>
  <p><b>184,918 Facebook content views in one day</b> (Dec. 9, 2026, publisher dashboard). Views include repeat views and are not a guarantee of future ad performance.</p>
  <h3 class="h-2">Ways to advertise</h3>
  <ul><li>Custom website and Facebook advertisements</li><li>Clearly labeled sponsored business mentions and spotlights</li><li>Hiring announcements, job listings, classifieds and events</li><li>Monthly business partnerships and sponsorships</li></ul>
  <p>No ad artwork? No problem. Tell us what you want to promote and what you want to spend. We will work up creative ideas, placement options and a personalized quote for your approval before anything runs. There is no obligation to purchase.</p>
  <h3 class="h-2">Request an advertising proposal</h3>
  <form class="vt-form" action="{FORM_URL}" method="post">{form_hidden('Advertising inquiry: The Vermilion Times')}
    <div class="form-row"><div><label for="ad-business">Business or organization name (required)</label><input id="ad-business" name="business" required autocomplete="organization" maxlength="160"></div>
    <div><label for="ad-name">Contact name (required)</label><input id="ad-name" name="name" required autocomplete="name" maxlength="120"></div></div>
    <div class="form-row"><div><label for="ad-email">Email (required)</label><input id="ad-email" type="email" name="email" required autocomplete="email" maxlength="254"></div>
    <div><label for="ad-phone">Phone (optional)</label><input id="ad-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div></div>
    <div class="form-row"><div><label for="ad-town">Town or service area (optional)</label><input id="ad-town" name="service_area" maxlength="160"></div>
    <div><label for="ad-site">Website or social page (optional)</label><input id="ad-site" name="website" maxlength="300"></div></div>
    <label for="ad-type">What are you interested in?</label><select id="ad-type" name="advertising_type"><option>Not sure &mdash; help me decide</option><option>Custom advertisement</option><option>Sponsored business mention or spotlight</option><option>Job listing or recruitment</option><option>Event or special promotion</option><option>Monthly advertising partnership</option><option>Classified or public notice</option></select>
    <div class="form-row"><div><label for="ad-budget">Estimated budget (optional)</label><select id="ad-budget" name="budget"><option>Not sure yet</option><option>Under $250</option><option>$250&ndash;$499</option><option>$500&ndash;$999</option><option>$1,000&ndash;$2,499</option><option>$2,500 or more</option></select></div>
    <div><label for="ad-date">Preferred start date (optional)</label><input id="ad-date" name="start_date" type="date"></div></div>
    <label for="ad-message">What would you like to promote? (required)</label><textarea id="ad-message" name="message" rows="5" required maxlength="4000" placeholder="Tell us about your business, offer, audience or goals."></textarea>
    <button class="btn" type="submit">Request My Advertising Proposal</button><p class="form-msg" role="status" hidden></p>
    <p class="meta">We use your information to respond to your request. See our <a href="/privacy/">Privacy Policy</a>.</p>
  </form>
  <p>Questions? Email <a href="mailto:{EMAIL}">{EMAIL}</a>. Paid placements are labeled as advertising or sponsored content. Advertising does not buy news coverage or influence editorial decisions.</p>
</article>'''

def advertise_body():
    ads=json.load(io.open(R+'data/ads.json',encoding='utf-8'))
    aud=json.load(io.open(R+'data/audience.json',encoding='utf-8'))
    e=html.escape
    stats=''.join(f'<div><b>{e(x["value"])}</b><span>{e(x["label"])}</span></div>' for x in aud['stats'])
    def pkg(p):
        per='/month' if p['per']=='month' else ' one-time'
        items=''.join(f'<li>{e(d)}</li>' for d in p['deliverables'])
        tag='<p class="pkg-tag">Recommended</p>' if p.get('featured') else ''
        btn=(f'<a class="btn" href="#ad-request" data-pick="{e(p["name"])}">Choose this package</a>' if p.get('available',True)
             else '<p class="pkg-sold">Currently unavailable</p>')
        return (f'<article class="pkg{" pkg-feat" if p.get("featured") else ""}" data-pkg="{e(p["id"])}">{tag}<h3>{e(p["name"])}</h3>'
                f'<p class="pkg-price">${p["price"]:,}<span>{per}</span></p><ul>{items}</ul>{btn}</article>')
    pk=''.join(pkg(x) for x in ads['packages'])
    opts=''.join(f'<option>{e(x["name"])}</option>' for x in ads['packages'])
    plc=''.join(f'<li><b>{e(x["name"])}</b>: {e(x["where"])}. <span class="meta">Creative: {e(x["size"])}</span></li>' for x in ads['placements'])
    note=f'{e(aud["period"])}, as of {ap_date(datetime.date.fromisoformat(aud["as_of"]))}. Source: {e(aud["source"])}. Views count each time content was shown and include repeat views; they are not a guarantee of ad results.'
    return f"""<article class="page adv" data-adv-page>
  <p class="kicker">Advertising</p>
  <h1>Advertise with The Vermilion Times</h1>
  <p class="deck">Put your business in front of Vermilion Parish and the communities around Starbase Louisiana.</p>
  <section class="aud" aria-label="Audience"><div class="aud-grid" data-aud>{stats}</div><p class="meta" data-aud-note>{note}</p></section>
  <h2 class="label">Packages</h2>
  <div class="pkgs" data-pkgs>{pk}</div>
  <p class="meta">Introductory rates. We guarantee the number of placements, not the number of views or clicks.</p>
  <h2 class="label">Where your ad appears</h2>
  <div class="mock" aria-label="Diagram of advertising placements">
    <figure class="mock-pane"><figcaption>Homepage</figcaption>
      <div class="mk-plate">The <span class="red">Vermilion</span> Times</div><div class="mk-nav"></div>
      <div class="mk-ad mk-banner" data-for="premium exclusive">Homepage banner</div>
      <div class="mk-row"><div class="mk-photo"></div><div class="mk-lines"><i></i><i></i><i></i><i></i></div></div>
      <div class="mk-ad mk-spot" data-for="spotlight premium exclusive">Sponsored business spotlight</div>
      <div class="mk-lines"><i></i><i></i><i></i></div>
    </figure>
    <figure class="mock-pane"><figcaption>Article</figcaption>
      <div class="mk-plate">The <span class="red">Vermilion</span> Times</div><div class="mk-nav"></div>
      <div class="mk-art"><div class="mk-col"><div class="mk-h"></div><div class="mk-photo"></div><div class="mk-lines"><i></i><i></i><i></i></div>
        <div class="mk-ad mk-banner" data-for="monthly premium exclusive">In-article banner</div><div class="mk-lines"><i></i><i></i><i></i></div></div>
        <div class="mk-ad mk-side" data-for="premium exclusive">Desktop sidebar</div></div>
    </figure>
    <figure class="mock-pane mock-phone"><figcaption>Mobile</figcaption>
      <div class="mk-plate sm">The <span class="red">Vermilion</span> Times</div><div class="mk-h"></div><div class="mk-photo"></div><div class="mk-lines"><i></i><i></i></div>
      <div class="mk-ad mk-banner" data-for="monthly premium exclusive">Mobile banner</div><div class="mk-lines"><i></i><i></i><i></i></div>
    </figure>
    <figure class="mock-pane mock-phone"><figcaption>Facebook</figcaption>
      <div class="mk-fb"><b>The Vermilion Times</b><span>Sponsored</span></div><div class="mk-photo tall"></div>
      <div class="mk-ad mk-banner" data-for="fb-post spotlight monthly premium exclusive">Sponsored post and story</div>
    </figure>
  </div>
  <p class="meta">Tap a package above to highlight its placements. Every placement is labeled &ldquo;Advertisement&rdquo; or &ldquo;Sponsored.&rdquo;</p>
  <ul class="plc">{plc}</ul>
  <h2 class="label" id="ad-request">Request advertising</h2>
  <form class="vt-form" action="{FORM_URL}" method="post" enctype="multipart/form-data">{form_hidden('Advertising request: The Vermilion Times')}
    <div class="form-row"><div><label for="ad-business">Business name (required)</label><input id="ad-business" name="business" required autocomplete="organization" maxlength="160"></div>
    <div><label for="ad-name">Contact name (required)</label><input id="ad-name" name="name" required autocomplete="name" maxlength="120"></div></div>
    <div class="form-row"><div><label for="ad-email">Email (required)</label><input id="ad-email" type="email" name="email" required autocomplete="email" maxlength="254"></div>
    <div><label for="ad-phone">Phone (optional)</label><input id="ad-phone" name="phone" type="tel" autocomplete="tel" maxlength="40"></div></div>
    <div class="form-row"><div><label for="ad-package">Package</label><select id="ad-package" name="package"><option>Not sure, help me decide</option>{opts}</select></div>
    <div><label for="ad-date">Preferred start date (optional)</label><input id="ad-date" name="start_date" type="date"></div></div>
    <label for="ad-site">Website or social page (optional)</label><input id="ad-site" name="website" maxlength="300">
    <label for="ad-file">Logo or ad creative (optional; JPG, PNG or PDF, up to 5 MB)</label><input id="ad-file" name="attachment" type="file" accept=".jpg,.jpeg,.png,.pdf,image/jpeg,image/png,application/pdf">
    <label for="ad-message">What would you like to promote? (required)</label><textarea id="ad-message" name="message" rows="5" required maxlength="4000"></textarea>
    <button class="btn" type="submit">Send My Request</button><p class="form-msg" role="status" hidden></p>
    <p class="meta">We reply with a proposal before anything runs. No obligation. See our <a href="/privacy/">Privacy Policy</a>.</p>
  </form>
  <h2 class="label" id="separation">Advertising and the newsroom</h2>
  <p>Advertising is sold separately from our reporting. Advertisers do not get coverage, review stories before they run, or influence what we report, including about themselves. Every paid placement is labeled &ldquo;Advertisement&rdquo; or &ldquo;Sponsored.&rdquo; We decline ads that are misleading, and we may decline any ad.</p>
  <p>Questions? Email <a href="mailto:{EMAIL}">{EMAIL}</a>.</p>
</article>"""

nf_body='''<article class="page" style="text-align:center">
  <p class="kicker">Page Not Found</p>
  <h1>This Page Has Gone to Press Elsewhere</h1>
  <p class="deck">The page you were looking for is not in this edition.</p>
  <p><a href="/">Return to the Front Page &rarr;</a></p>
</article>'''

org={"@context":"https://schema.org","@type":"NewsMediaOrganization","name":"The Vermilion Times","url":SITE+"/",
     "slogan":"Starbase Louisiana\u2019s Local News","sameAs":[FACEBOOK,TIKTOK],"email":EMAIL,"logo":SITE+"/img/brand/round-720.png","foundingDate":"2026","founder":{"@type":"Person","name":"Brison McPhail","jobTitle":"Founder and Editor"},"areaServed":{"@type":"AdministrativeArea","name":"Vermilion Parish, Louisiana"},
     "publishingPrinciples":SITE+"/about/","correctionsPolicy":SITE+"/about/","ethicsPolicy":SITE+"/about/"}
files={
 'index.html':page('/','The Vermilion Times | Starbase Louisiana&rsquo;s Local News',
   'Starbase Louisiana&rsquo;s Local News: The Vermilion Times covers Vermilion Parish, from SpaceX at Pecan Island to Abbeville, Kaplan, Erath and the coast.',home_body_html(),True,[org]),
 'about/index.html':page('/about/','About the Times | The Vermilion Times',
   'About The Vermilion Times, an independent newspaper for Vermilion Parish, Louisiana: what we cover, our standards, corrections and how to reach us.',about_body),
 'send-news/index.html':page('/send-news/','Send Us News | The Vermilion Times',
   'Send news, tips, announcements and obituaries to The Vermilion Times, write for the paper as a town correspondent, or advertise with us.',send_body),
 'advertise/index.html':page('/advertise/','Advertise | The Vermilion Times',
   'Advertise with The Vermilion Times: packages, pricing and placements on the website and Facebook, for businesses in Vermilion Parish and around Starbase Louisiana.',advertise_body()),
 '404.html':page('/404.html','Page Not Found | The Vermilion Times','That page is not in this edition of The Vermilion Times.',nf_body),
 'news/index.html':page('/news/','Latest News | The Vermilion Times',
   'The latest news from Vermilion Parish, Louisiana, from The Vermilion Times: government, schools, sports, business, the coast and Starbase Louisiana.',news_index_body()),
}
for k,_ in SECTIONS:
    head,txt=SEC_TEXT.get(k,('',''))
    files[f'{k}/index.html']=page(f'/{k}/',f'{SEC_TITLE.get(k,re.sub("&amp;","&",SECTION_NAME[k])+" News")} | The Vermilion Times'.replace('&','&amp;').replace('&amp;amp;','&amp;'),
        re.sub('<[^>]+>','',txt)[:158],section_body(k),False,None,next((x['img_share'] for x in ARTICLES if x['section']==k and '/img/cuts/' not in x['img_share']),'/img/photos/downtown-abbeville-state-street-1995.jpg'))
# search: a small JSON index the search page filters in the browser
io.open(R+'search.json','w',encoding='utf-8').write(json.dumps([{'t':re.sub('<[^>]+>','',html.unescape(x['title'])),'d':re.sub('<[^>]+>','',inline(x['deck'])),
    's':re.sub('&amp;','&',SECTION_NAME[x['section']]),'u':x['url'],'p':ap_date(x['d']),'b':re.sub('<[^>]+>',' ',x['body_html'])[:4000]} for x in ARTICLES],ensure_ascii=False))
files['search/index.html']=page('/search/','Search | The Vermilion Times','Search every story in The Vermilion Times, Starbase Louisiana&rsquo;s Local News.','''<article class="page"><p class="kicker">Search</p><h1>Search the Times</h1>
  <form class="search-box" role="search" onsubmit="return false"><label class="sr" for="q">Search stories</label><input id="q" type="search" placeholder="Starbase, Police Jury, Kaplan..." autocomplete="off"></form>
  <p id="search-status" class="meta" aria-live="polite"></p><ol id="results" class="news-list"></ol>
  <noscript><p>Search needs JavaScript. Browse <a href="/news/">every story</a> instead.</p></noscript>
</article>
<script src="/assets/search.js" defer></script>''')
files['thanks/index.html']=page('/thanks/','Thank You | The Vermilion Times','Thanks for writing to The Vermilion Times.','''<article class="page"><p class="kicker">Thank You</p><h1>Got it. Thank you.</h1>
  <p class="deck">Your message is on its way to the Times. If you subscribed to The Edge of X, you are on the list.</p><p><a href="/">Back to the front page</a></p></article>''')
files['privacy/index.html']=page('/privacy/','Privacy Policy | The Vermilion Times','How The Vermilion Times handles the information readers send and what the website collects.','''<article class="page article-body"><p class="kicker">Privacy</p><h1>Privacy Policy</h1>
  <p class="deck">The Vermilion Times is a news website. We collect as little about readers as we can.</p>
  <h2>What you send us</h2>
  <p>When you use a form on this site (newsletter sign-up, news tips, contact and advertising inquiries), the information you type, such as your name, email address and message, is delivered to the newsroom by email through the form service FormSubmit. We use it only to answer you, to send the newsletter you asked for, or to report a story. We do not sell or rent it. Ask us at <a href="mailto:news@thevermiliontimes.com">news@thevermiliontimes.com</a> and we will delete what you sent.</p>
  <p>News tips are handled with care. We do not publish a tipster&rsquo;s name or contact information without permission.</p>
  <h2>What the website collects</h2>
  <p>We do not run advertising trackers or sell data. The site stores a few settings in your own browser (for example, cached Starbase Watch data) so pages load faster; that information stays on your device. Some pages load content from other services, which receive your device&rsquo;s IP address as part of delivering it: Google Fonts (typefaces), jsDelivr (a code library for the night-sky calculator), Windy.com (the radar map), OpenStreetMap (maps), and public data from Launch Library 2, SpaceX&rsquo;s job board and the National Weather Service. Our host, GitHub Pages, keeps standard server logs.</p>
  <h2>Facebook</h2>
  <p>We share our stories on our Facebook Page. Our publishing tool only posts the paper&rsquo;s own headlines and links to that Page; it does not read or collect information about people who see or interact with the posts.</p>
  <h2>Questions</h2>
  <p>Write to <a href="mailto:news@thevermiliontimes.com">news@thevermiliontimes.com</a>. This policy took effect Nov. 1, 2026.</p></article>''')
def meta_desc(t):
    t=re.sub(r'<[^>]+>','',t).replace('"','&quot;')
    return t if len(t)<=158 else t[:155].rsplit(' ',1)[0]+'...'
for a in ARTICLES:
    files[a['url'].strip('/')+'/index.html']=page(a['url'],f'{html.escape(a["title"])} | The Vermilion Times',meta_desc(inline(a['deck'])),article_body(a),False,article_ld(a),a['img_share'],a)
# drop pages for stories that were removed
for d in glob.glob(R+'news/*/'):
    if d[len(R):]+'index.html' not in files:
        import shutil; shutil.rmtree(d)
for p,s in files.items():
    os.makedirs(os.path.dirname(R+p) or R,exist_ok=True); io.open(R+p,'w',encoding='utf-8').write(s)
io.open(R+'robots.txt','w').write(f'User-agent: *\nAllow: /\nDisallow: /admin/\n\nSitemap: {SITE}/sitemap.xml\nSitemap: {SITE}/news-sitemap.xml\n')
# Google News sitemap: stories from the last 48 hours (Google's rule), newest first
_now=datetime.datetime.now(CT)
_recent=[x for x in ARTICLES if (_now-x['pub']).total_seconds()<48*3600] or ARTICLES[:1]
io.open(R+'news-sitemap.xml','w',encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:news="http://www.google.com/schemas/sitemap-news/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'+
  ''.join(f'  <url><loc>{SITE}{x["url"]}</loc><news:news><news:publication><news:name>The Vermilion Times</news:name><news:language>en</news:language></news:publication><news:publication_date>{x["pub"].isoformat()}</news:publication_date><news:title>{html.escape(re.sub("<[^>]+>","",html.unescape(x["title"])))}</news:title></news:news><image:image><image:loc>{SITE}{x["img_share"]}</image:loc></image:image></url>\n' for x in _recent)+'</urlset>\n')
TODAY=str(ARTICLES[0]['d']) if ARTICLES else '2026-10-30'
urls=[('/',TODAY),('/news/',TODAY)]+[(f'/{k}/',TODAY) for k,_ in SECTIONS]+[('/about/','2026-10-31'),('/send-news/','2026-10-31')]+[(a['url'],str(a['upd'] or a['d'])) for a in ARTICLES]
io.open(R+'sitemap.xml','w').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'+
  ''.join(f'  <url><loc>{SITE}{u}</loc><lastmod>{d}</lastmod></url>\n' for u,d in urls)+'</urlset>\n')
def rfc822(t): return t.strftime('%a, %d %b %Y %H:%M:%S %z')
items=''.join(f'''  <item><title>{html.escape(a["title"])}</title><link>{SITE}{a["url"]}</link><guid>{SITE}{a["url"]}</guid><pubDate>{rfc822(a["pub"])}</pubDate><category>{html.escape(re.sub("&amp;","&",SECTION_NAME[a["section"]]))}</category><description>{html.escape(re.sub(r"<[^>]+>","",inline(a["deck"])))}</description></item>
''' for a in ARTICLES[:30])
io.open(R+'feed.xml','w',encoding='utf-8').write(f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom"><channel><title>The Vermilion Times</title><link>{SITE}/</link><description>Starbase Louisiana's Local News</description><language>en-us</language>
<atom:link href="{SITE}/feed.xml" rel="self" type="application/rss+xml"/><lastBuildDate>{email.utils.format_datetime(ARTICLES[0]['pub'])}</lastBuildDate><ttl>15</ttl>
{items}</channel></rss>
''')
for p,s in files.items():
    d=re.search(r'name="description" content="([^"]*)"',s).group(1); t=re.search(r'<title>([^<]*)',s).group(1)
    print(f'{p:22} title {len(t):3} desc {len(d):3}')
