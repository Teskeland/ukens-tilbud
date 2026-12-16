"""Midlertidig: undersøk struktur på offentlige sider (skrives bare til loggen)."""
import urllib.request, re, sys, time
UA = 'Mozilla/5.0 (compatible; MinHandleliste/1.0; +https://github.com/Teskeland/ukens-tilbud)'
def get(u):
    try:
        r = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept-Language': 'nb-NO'}), timeout=30)
        return r.status, r.read().decode('utf-8', 'replace')
    except Exception as ex:
        return str(ex), ''
for u in sys.argv[1:]:
    s, h = get(u)
    print('=====', u, s, len(h))
    if u.endswith('robots.txt'):
        print(h[:3000])
    else:
        for pat in [r'gtin\w*"?\s*[:=]\s*"?\d+', r'"ean"\s*:\s*"?\d+', r'/no/products/\d+-[\w-]+/', r'/no/categories/\d+-[\w-]+/', r'application/ld\+json', r'__NEXT_DATA__', r'gross_price"?\s*:\s*"?[\d.]+', r'"price"\s*:\s*"?[\d.,]+', r'bilder\.ngdata\.no/\d+', r'images\.oda\.com[^"\s]+']:
            m = re.findall(pat, h)
            print(pat, len(m), list(dict.fromkeys(m))[:6])
        i = h.find('ld+json')
        if i > 0: print('LD:', h[i:i+1500])
    time.sleep(1.5)
