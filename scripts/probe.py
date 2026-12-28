"""Midlertidig: undersøk struktur på offentlige sider (skrives bare til loggen)."""
import urllib.request, re, sys, time
UA = 'MinHandlelisteBot/1.0 (privat handleliste-app; +https://github.com/Teskeland/ukens-tilbud)'
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept-Language': 'nb-NO'}), timeout=30)
        return r.status, r.read().decode('utf-8', 'replace')
    except Exception as ex:
        return str(ex), ''
for u in sys.argv[1:]:
    s, h = get(u)
    print('=====', u, s, len(h))
    print('CATS', sorted(set(re.findall(r'href="(/no/categories/\d+-[\w-]+/(?:\d+-[\w-]+/)?)"', h)))[:200])
    t = [m.start() for m in re.finditer('data-testid="product-tile"', h)]
    print('TILES', len(t))
    for i in t[:2]:
        print('TILE>>', re.sub(r'class="[^"]*"', '', h[i-600:i+5000]))
    for i in t:
        b = h[i:i+5000].split('</article>')[0]
        if 'aveste' in b:
            print('MERKE', re.findall(r'<img[^>]*>', b)); break
    print('PAGE', re.findall(r'href="[^"]*page=\d+[^"]*"', h)[:5], re.findall(r'"(?:count|total\w*|numResults)"\s*:\s*\d+', h)[:5])
    time.sleep(1.5)
    for mk in ('__NEXT_DATA__', '"ean"', '"gtin"', 'pricePerUnit', '"price"', 'Disallow', 'application/ld+json'):
        i = h.find(mk)
        if i >= 0:
            print('MARK', mk, '>>', h[max(0, i-200):i+1500].replace('\n', ' '))
    if len(h) < 4000:
        print('BODY', h)
    locs = re.findall(r'<loc>([^<]+)</loc>', h)
    if locs:
        print('LOCS', len(locs), locs[:40], locs[-10:])
    links = sorted(set(re.findall(r'href="(/[^"#?]{3,120})"', h)))
    print('LINKS', len(links), links[:150])
