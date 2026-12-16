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
    h2 = re.sub(r'<(script|style)[^>]*>.*?</\1>', lambda m: m.group(0)[:300] if 'json' in m.group(0)[:80] else '', h, flags=re.S)
    for pat in [r'gtin\w*', r'ean\b', r'\d{13}', r'kr', r'/no/categories/\d+-[\w-]+/']:
        m = [x.start() for x in re.finditer(pat, h)]
        print('PAT', pat, len(m))
        for i in m[:3]:
            print('   ...', re.sub(r'\s+', ' ', h[max(0, i-500):i+300]))
    print('LD', re.findall(r'ld\+json">(.{0,1500})', h)[:3])
    time.sleep(1.5)
