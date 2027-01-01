"""Utvider «Alle varer»: flere varer (Oda sine offentlige kategorisider) og flere produktbilder
(Open Food Facts m.fl.) for varer som mangler bilde.

- Varer fra Oda lagres i extra.json (slik at de overlever neste Kassalapp-kjøring, som bygger alle.json på nytt)
  og flettes inn i alle.json med scripts/extra.py.
- Bilder lagres som img/<ean>.webp (220x220, WebP q78). Ingenting slettes.
Tempo: maks ~1 forespørsel per sekund per nettsted, robots.txt respekteres (bare kategorisider, ingen filter-URL-er).
"""
import json, os, re, io, sys, time, html, datetime, hashlib, urllib.request, urllib.parse, urllib.robotparser
sys.path.insert(0, os.path.dirname(__file__))
import extra as X
from plasshold import er_plassholder

UA = 'MinHandlelisteBot/1.0 (privat handleliste-app; +https://github.com/Teskeland/ukens-tilbud)'
MAX_ODA = int(os.environ.get('ODA_PAGES', '450'))
MAX_IMG = int(os.environ.get('IMG_MAX', '300'))
TIME_LIMIT = int(os.environ.get('TIME_LIMIT', str(70 * 60)))
T0 = time.time()
_last = {}


_fail, DEAD = {}, set()  # verter som ikke svarer (tidsavbrudd) hoppes over resten av kjøringen


def get(url, accept='text/html', tries=3):
    host = urllib.parse.urlparse(url).netloc
    if host in DEAD:
        return None
    for n in range(tries):
        wait = 1.1 - (time.time() - _last.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last[host] = time.time()
        try:
            r = urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': accept, 'Accept-Language': 'nb-NO,nb;q=0.9'}),
                                       timeout=12 if accept.startswith('image') else 30)
            _fail[host] = 0
            return r.read()
        except urllib.error.HTTPError as ex:
            if ex.code in (429, 500, 502, 503, 504):
                ra = ex.headers.get('Retry-After')
                time.sleep(min(int(ra) if ra and ra.isdigit() else 5 * 2 ** n, 60))
                continue
            return None
        except Exception:
            _fail[host] = _fail.get(host, 0) + 1
            if _fail[host] >= 4:
                DEAD.add(host)
                return None
            time.sleep(2 * 2 ** n)
    return None


# ---------------- bilder ----------------
from PIL import Image, ImageStat


def to_webp(data):
    im = Image.open(io.BytesIO(data))
    im = im.convert('RGBA')
    bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
    im = Image.alpha_composite(bg, im).convert('RGB')
    if ImageStat.Stat(im.convert('L')).stddev[0] < 6:
        return None
    if er_plassholder(im):
        return None
    im.thumbnail((220, 220), Image.LANCZOS)
    sq = Image.new('RGB', (220, 220), (255, 255, 255))
    sq.paste(im, ((220 - im.width) // 2, (220 - im.height) // 2))
    if er_plassholder(sq):  # sjekk også det ferdige bildet – store originaler kan avvike litt fra referansen
        return None
    buf = io.BytesIO()
    sq.save(buf, 'WEBP', quality=78, method=6)
    return buf.getvalue()


def off_image(e):
    raw = get(f'https://world.openfoodfacts.org/api/v2/product/{e}.json?fields=image_front_url,image_url,product_name', 'application/json')
    if not raw:
        return []
    try:
        p = json.loads(raw).get('product') or {}
    except Exception:
        return []
    return [u for u in (p.get('image_front_url'), p.get('image_url')) if u]


def fetch_image(e, url):
    cands = []
    if url:
        cands.append(url if url.startswith('http') else 'https://' + url)
    if e.isdigit():
        cands += [f'https://bilder.ngdata.no/{e}/{c}/large.jpg' for c in ('meny', 'kmh', 'kiwi', 'spar', 'joker')]
    tried_off = False
    while True:
        for u in cands:
            data = get(u, 'image/*', tries=1)
            if not data:
                continue
            try:
                w = to_webp(data)
            except Exception:
                w = None
            if w:
                return w, urllib.parse.urlparse(u).netloc
        if tried_off or not e.isdigit():
            return None, None
        tried_off = True
        cands = off_image(e)


def images(stats):
    d = json.load(open('alle.json', encoding='utf-8'))
    have = {f[:-5] for f in os.listdir('img') if f.endswith('.webp')}
    try:
        have |= set(json.load(open('thumbs/index.json'))['e'])
    except Exception:
        pass
    try:
        bad = json.load(open('img/.mangler.json'))  # strekkoder vi har prøvd uten hell, med dato
    except Exception:
        bad = {}
    today = datetime.date.today().isoformat()
    url_of = {r[0]: r[4] for r in d['p']}
    # 1) ukens tilbud med strekkode men uten bilde (alltid), 2) alle varer uten bilde (opptil MAX_IMG)
    tb = []
    try:
        for line in json.load(open('tilbud.json', encoding='utf-8')).get('raw', '').split('\n'):
            f = line.split('|')
            if len(f) > 6 and f[6].isdigit() and len(f[6]) >= 8 and f[6] not in have and f[6] not in tb:
                tb.append(f[6])
    except Exception:
        pass
    rest = [r[0] for r in d['p'] if (r[0].isdigit() and len(r[0]) >= 8 or r[0].startswith('oda-') and r[4])
            and r[0] not in have and r[0] not in tb]
    # ikke prøv de samme igjen før det har gått 14 dager
    def fresh(e):
        t = bad.get(e)
        return not t or (datetime.date.fromisoformat(t) + datetime.timedelta(days=14)).isoformat() <= today
    rest = [e for e in rest if fresh(e)]
    # varer folk kjøper ofte først; blant dem de som finnes i flest butikker
    ofte = re.compile(r'meieri|melk|ost|egg|brød|baker|pålegg|frukt|grønt|grønn|kjøtt|kylling|fisk|skalldyr|middag|tørr|drikke|frokost|hushold|hus & hjem', re.I)
    rang = {r[0]: (0 if r[4] else 1, 0 if ofte.search(r[5] or '') else 1, -len(r[6]), hashlib.md5(r[0].encode()).hexdigest()) for r in d['p']}
    rest.sort(key=lambda e: rang[e])
    hashes = {}
    # bilder som er valgt for bestemte tilbudsrader: {"id": "bilde-url"} i bildeliste.json
    try:
        bl = json.load(open('bildeliste.json', encoding='utf-8'))
    except Exception:
        bl = {}
    for e, u in bl.items():
        if os.path.exists(f'img/{e}.webp'):
            continue
        data = get(u if u.startswith('http') else 'https://' + u, 'image/*')
        try:
            w = to_webp(data) if data else None
        except Exception:
            w = None
        if w:
            open(f'img/{e}.webp', 'wb').write(w)
            stats['bilder_tilbud_valgt'] = stats.get('bilder_tilbud_valgt', 0) + 1
    for e in tb + rest[:MAX_IMG]:
        if time.time() - T0 > TIME_LIMIT * 0.45:
            stats['bilder_avbrutt_tid'] = True
            break
        dead0 = len(DEAD)
        w, src = fetch_image(e, url_of.get(e, ''))
        if not w:
            if len(DEAD) > dead0 or (url_of.get(e) and urllib.parse.urlparse('https://' + url_of[e].split('://')[-1]).netloc in DEAD):
                stats['bilder_vert_nede'] = sorted(DEAD)
                continue  # kilden var nede – prøv igjen neste natt
            bad[e] = today
            stats['bilder_mangler'] = stats.get('bilder_mangler', 0) + 1
            continue
        h = hashlib.md5(w).hexdigest()
        hashes.setdefault(h, []).append(e)
        if len(hashes[h]) > 2:  # samme bilde på flere varer = generisk plassholder
            bad[e] = today
            continue
        open(f'img/{e}.webp', 'wb').write(w)
        bad.pop(e, None)
        stats['bilder_nye'] = stats.get('bilder_nye', 0) + 1
        ks = stats.setdefault('bilder_kilder', {})
        ks[src] = ks.get(src, 0) + 1
    json.dump(bad, open('img/.mangler.json', 'w'), separators=(',', ':'), sort_keys=True)


# ---------------- Oda ----------------
ODA = 'https://oda.com'
TOP = ['/no/categories/42-palegg/']
UNITS = r'(?:g|kg|l|dl|cl|ml|stk|pk|pakning|par|m|ruller|rl)'


def clean(s):
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', '', s))).strip()


def parse_tiles(h, crumb):
    out = []
    for m in re.finditer(r'<article[^>]*aria-label="([^"]*)"[^>]*data-testid="product-tile"(.*?)</article>', h, re.S):
        body = m.group(2)
        a = re.search(r'href="/no/products/(\d+)-[^"]*/"[^>]*>\s*<p[^>]*>(.*?)</p>', body, re.S)
        if not a:
            continue
        pid, name = a.group(1), clean(a.group(2))
        sub = re.search(r'</a>\s*<div[^>]*>\s*<p[^>]*>(.*?)</p>', body, re.S)
        sub = clean(sub.group(1)) if sub else ''
        img = re.search(r'<img[^>]*src="(https://images\.oda\.com/[^"]+)"[^>]*alt="([^"]*)"', body)
        prices = [float(x.replace('\xa0', '').replace(' ', '').replace(',', '.'))
                  for x in re.findall(r'<span[^>]*>\s*([\d\xa0 ]+,\d\d)\s*kr\s*</span>', body)]
        if not name or not prices:
            continue
        if re.search(r'Utsolgt|Ikke tilgjengelig', body) and not prices:
            continue
        parts = [p.strip() for p in re.split(r',\s+', sub) if p.strip() and not X.MERKELAPP.fullmatch(p.strip())]
        size, brand, desc = '', '', []
        for p in parts:
            sm = re.fullmatch(r'(?:ca\.?\s*)?(\d+(?:[.,]\d+)?(?:\s*x\s*\d+(?:[.,]\d+)?)?)\s*(' + UNITS + r')\.?', p, re.I)
            if sm and not size:
                size = sm.group(1).replace(',', '.').replace(' ', '') + ' ' + sm.group(2).lower()
            else:
                desc.append(p)
        alt = html.unescape(img.group(2)) if img else ''
        if desc and alt.lower().startswith(desc[-1].lower() + ' '):
            brand = desc.pop()
        full = name + (' ' + ' '.join(desc) if desc else '')
        out.append({'id': 'oda-' + pid, 'n': full, 'b': brand, 'k': size,
                    'i': html.unescape(img.group(1)).replace('https://', '') if img else '',
                    'c': crumb, 'p': round(min(prices), 2)})
    return out


def oda(stats):
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse((get(ODA + '/robots.txt', 'text/plain') or b'').decode('utf-8', 'replace').splitlines())
    except Exception:
        pass
    ex = X.load()
    found = ex.setdefault('oda', {})
    today = datetime.date.today().isoformat()
    queue, seen, pages = set(TOP), set(), 0
    pri = ('meieri', 'frukt', 'gront', 'palegg', 'brod', 'bake', 'kjott', 'kylling', 'fisk', 'middag', 'torr', 'drikke',
           'hushold', 'frokost', 'frys', 'snacks', 'hygiene', 'baby', 'dyr', 'krydder', 'hermetikk', 'pasta', 'ris')
    skip = ('jul', 'nyheter', 'kupp', 'tilbud', 'kampanje', 'black', 'pafyll', 'inspirasjon', 'oppskrift')

    visited = ex.setdefault('cats', {})

    def score(u):
        top = u.split('/')[3]
        return (visited.get(u, ''), 0 if any(k in top for k in pri) else 1, -u.count('/'), u)

    def add_links(h):
        for u in re.findall(r'/no/categories/((?:\d+-[a-z0-9-]+/){1,3})', h):
            u = '/no/categories/' + u
            if u not in seen and not any(k in u.split('/')[3] for k in skip):
                queue.add(u)
        # neste side i en kategori (?page=N&cursor=M) – kategorisider viser bare 24 varer om gangen
        for u in re.findall(r'href="(/no/categories/(?:\d+-[a-z0-9-]+/){1,3}\?page=\d+&(?:amp;)?cursor=[\w-]+)"', h):
            u = html.unescape(u)
            if 'filter' not in u and u not in seen and not any(k in u.split('/')[3] for k in skip):
                queue.add(u)
    root = get(ODA + '/no/categories/')
    if root:
        add_links(root.decode('utf-8', 'replace'))
    new = upd = 0
    while queue and pages < MAX_ODA and time.time() - T0 < TIME_LIMIT * 0.8:
        path = min(queue, key=score)
        queue.discard(path)
        seen.add(path)
        if not rp.can_fetch(UA, ODA + path):
            continue
        raw = get(ODA + path)
        pages += 1
        visited[path] = today
        if not raw:
            continue
        h = raw.decode('utf-8', 'replace')
        add_links(h)
        crumbs = [clean(x) for x in re.findall(r'"@type":"ListItem","position":\d+,"name":"([^"]+)","item":"https://oda\.com/no/categories/', h)]
        crumb = ' / '.join(crumbs[-3:])
        for t in parse_tiles(h, crumb):
            if t['id'] in found and found[t['id']].get('d') == today:
                continue
            if t['id'] in found:
                upd += 1
            else:
                new += 1
            t['d'] = today
            found[t['id']] = t
    stats.update({'oda_sider': pages, 'oda_nye': new, 'oda_oppdatert': upd, 'oda_totalt': len(found)})
    X.save(ex)


def main():
    stats = {}
    os.makedirs('img', exist_ok=True)
    try:
        images(stats)
    except Exception as e:
        stats['bilder_feil'] = repr(e)[:200]
    if MAX_ODA <= 0:  # oda_pages=0: bare bilder, ingen varesøk
        print(json.dumps(stats, ensure_ascii=False))
        return
    # Oda først (kategorisider med flere sider gir flest nye varer), så NorgesGruppen-søket med tiden som er igjen
    try:
        oda(stats)
    except Exception as e:
        stats['oda_feil'] = repr(e)[:200]
    try:
        os.environ.setdefault('NG_TIME', str(max(60, int(TIME_LIMIT * 0.97 - (time.time() - T0)))))
        import ngdata
        ngdata.run(stats)
    except Exception as e:
        stats['ng_feil'] = repr(e)[:200]
    stats['flettet'] = X.merge_file('alle.json')
    print(json.dumps(stats, ensure_ascii=False))


if __name__ == '__main__':
    main()
