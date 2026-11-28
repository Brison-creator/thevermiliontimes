#!/usr/bin/env python3
"""Rebuild the signer list and count on space-academy/index.html.

Signers live in data/petition_signers.json as a list of
{"name": "...", "town": "...", "date": "YYYY-MM-DD"} in the order they signed.
Add each new signer from the FormSubmit emails (subject "Petition signature:
Space Academy Acadiana"), then run:  python3 tools/petition.py
Never put email addresses or comments in the JSON; only name, town and date are public.
"""
import datetime, html, io, json, os, re
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
PAGE = R + 'space-academy/index.html'
signers = json.load(io.open(R + 'data/petition_signers.json', encoding='utf-8'))

def nice(d):
    t = datetime.date.fromisoformat(d)
    return t.strftime('%b. ') .replace('May.', 'May') + str(t.day) + t.strftime(', %Y')

rows = ''.join(
    f'<tr><td class="num">{i}</td><td>{html.escape(s["name"])}</td>'
    f'<td>{html.escape(s["town"])}</td><td class="num">{nice(s["date"])}</td></tr>'
    for i, s in enumerate(signers, 1))
table = (f'<div class="tablewrap"><table class="signers"><thead><tr><th scope="col">No.</th><th scope="col">Name</th>'
         f'<th scope="col">Town or parish</th><th scope="col">Date signed</th></tr></thead><tbody>{rows}</tbody></table></div>'
         if signers else '<p class="src">No signatures have been recorded yet.</p>')
n = len(signers)
count = ('Be one of the first to sign.' if n == 0 else
         '1 person has signed.' if n == 1 else f'{n:,} people have signed.')
block = f'''<!--SIGNERS-START-->
<section id="signers">
  <div class="wrap">
    <h2>The petition and its signers</h2>
    <div class="petition-text">
      <p class="petition-to">To the Governor of Louisiana, the Secretary of Louisiana Economic Development, and the Presidential Commission on the United States Space Academy</p>
      <p>We, the undersigned, respectfully petition the State of Louisiana to evaluate Acadiana Regional Airport in New Iberia, and to offer it to the Presidential Commission as a Louisiana site for the United States Space Academy.</p>
    </div>
    {table}
    <p class="src">Signers are listed in the order they signed. The list is updated by hand, usually within a day. This is a petition of support. It is not a legal filing.</p>
  </div>
</section>
<!--SIGNERS-END-->'''
s = io.open(PAGE, encoding='utf-8').read()
assert '<!--SIGNERS-START-->' in s and '<!--SIGNERS-END-->' in s, 'markers missing'
s = re.sub(r'<!--SIGNERS-START-->.*?<!--SIGNERS-END-->', lambda m: block, s, flags=re.S)
s, k = re.subn(r'(<p class="count" id="count">).*?(</p>)', lambda m: m.group(1) + count + m.group(2), s, flags=re.S)
assert k == 1, 'count line missing'
io.open(PAGE, 'w', encoding='utf-8').write(s)
print(n, 'signers written')
