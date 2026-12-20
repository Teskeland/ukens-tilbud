"""Henter hele dagligvaresortimentet med butikkpriser fra Kassalapp (kassal.app)
og skriver alle.json + alle-meta.json for Min Handleliste.
Krever miljøvariabelen KASSALAPP_API_KEY (GitHub secret). Hobby-kvote: 60/min, 10 000/mnd."""
import json, os, re, sys, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error

KEY = os.environ.get('KASSALAPP_API_KEY', '').strip()
BASE = 'https://kassal.app/api/v1'
MAXCALLS = int(os.environ.get('MAXCALLS', '1200'))
MAXDAYS = 21
SAVE = ('git add alle.json alle-meta.json eans.json kiwi-ean.json && git fetch -q origin main && git reset -q --soft origin/main && '
        'git add alle.json alle-meta.json eans.json kiwi-ean.json && (git diff --cached --quiet || git commit -qm "Alle varer fra Kassalapp") && git push -q origin HEAD:main')
calls = 0
errors = []
seen = {}

STORE_KEYS = [  # (tekst i butikknavn/kode, nøkkel i appen) – første treff vinner
    ('extra', 'extra'), ('mega', 'mega'), ('prix', 'prix'), ('obs', 'obs'), ('marked', 'marked'),
    ('kiwi', 'kiwi'), ('rema', 'rema'), ('meny', 'meny'), ('spar', 'spar'), ('joker', 'joker'),
    ('bunnpris', 'bunnpris'), ('oda', 'oda'), ('europris', 'europris'), ('holdbart', 'holdbart'),
]

def store_key(name, code):
    t = f'{name} {code}'.lower()
    for needle, k in STORE_KEYS:
        if needle in t:
            return k
    return None

def call(path, body=None):
    global calls
    if calls >= MAXCALLS:
        raise RuntimeError('MAXCALLS')
    url = BASE + path
    data = json.dumps(body).encode() if body is not None else None
    for attempt in range(5):
        calls += 1
        r = urllib.request.Request(url, data=data, method='POST' if data else 'GET', headers={
            'Authorization': 'Bearer ' + KEY, 'Accept': 'application/json',
            'Content-Type': 'application/json', 'User-Agent': 'MinHandleliste/1.0 (+https://teskeland.github.io/ukens-tilbud/)'})
        try:
            with urllib.request.urlopen(r, timeout=60) as res:
                out = json.load(res)
            time.sleep(1.05)
            return out
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(int(e.headers.get('Retry-After') or 30) + 1)
                continue
            if e.code in (500, 502, 503, 504):
                time.sleep(10)
                continue
            errors.append(f'{e.code} {path[:80]}')
            if e.code in (401, 403):
                raise
            return None
        except Exception as e:  # nettverksfeil
            errors.append(f'{type(e).__name__} {path[:80]}')
            time.sleep(10)
    return None

def cat_name(p):
    c = p.get('category')
    if isinstance(c, list) and c:
        c = sorted(c, key=lambda x: x.get('depth', 0))
        return ' / '.join(x.get('name', '') for x in c if x.get('name'))[:80]
    if isinstance(c, dict):
        return c.get('name', '')[:80]
    return ''


WORDS = ['agurk', 'aluminiumsfolie', 'appelsiner', 'appelsinjuice', 'avokado', 'bacon', 'baguette', 'bakehuset', 'bakepapir', 'bakepulver', 'bakerens', 'balsam', 'bananer', 'barnemat', 'basmatiris', 'bearnaise', 'biff', 'bleier', 'blomkål', 'brokkoli', 'brun', 'brunost', 'brus', 'brød', 'buljong', 'bær', 'bønner', 'champignon', 'cherrytomater', 'chips', 'cola', 'cornflakes', 'crème', 'deodorant', 'druer', 'dusjsåpe', 'eddik', 'egg', 'energidrikk', 'entrecote', 'eplejuice', 'epler', 'erter', 'farris', 'feta', 'filterkaffe', 'fisk', 'fiskeboller', 'fiskekaker', 'fiskepinner', 'fløte', 'fraiche', 'frites', 'frokostblanding', 'frosne', 'frossen', 'frossenpizza', 'gjær', 'grandiosa', 'grillpølser', 'grovbrød', 'groveste', 'grønnsaker', 'grøt', 'gulrøtter', 'hamburgerbrød', 'havrebrød', 'havregryn', 'hel', 'helmelk', 'hermetiske', 'honning', 'hundemat', 'hvetemel', 'hvitløk', 'hvitost', 'isbergsalat', 'iskrem', 'iste', 'jarlsberg', 'jasminris', 'juice', 'kaffe', 'kaffebønner', 'kakao', 'kakaopulver', 'kalkunpålegg', 'karbonadedeig', 'kattemat', 'kattesand', 'kaviar', 'kebab', 'ketchup', 'kikerter', 'kjeks', 'kjøttdeig', 'kjøttkaker', 'klementiner', 'kneippbrød', 'knekkebrød', 'kokesjokolade', 'kokt', 'kornbrød', 'kremost', 'krydder', 'kvikk', 'kylling', 'kyllingfilet', 'kyllinglår', 'laks', 'laksefilet', 'laktosefri', 'lammekjøtt', 'lasagne', 'lettmelk', 'leverpostei', 'lime', 'loff', 'lomper', 'lunsj', 'løk', 'mais', 'majones', 'makaroni', 'makrell', 'margarin', 'medisterkaker', 'meierismør', 'mel', 'melis', 'melk', 'melkesjokolade', 'mineralvann', 'mors grovbrød', 'mozzarella', 'müsli', 'norvegia', 'nudler', 'nugatti', 'nutella', 'nøtter', 'olivenolje', 'olje', 'oppvaskmiddel', 'oppvasktabletter', 'ost', 'paprika', 'parmesan', 'pasta', 'peanøttsmør', 'pepper', 'pepsi', 'pesto', 'pinnekjøtt', 'pizza', 'plastfolie', 'pommes', 'popcorn', 'poteter', 'potetgull', 'potetmos', 'prim', 'purre', 'pærer', 'pølsebrød', 'pølser', 'rapsolje', 'reker', 'remulade', 'revet', 'ribbe', 'ris', 'rugbrød', 'rundstykker', 'rødløk', 'rømme', 'saft', 'salami', 'salat', 'salt', 'sardiner', 'saus', 'sei', 'sennep', 'servelat', 'sitron', 'sjampo', 'sjokolade', 'sjokoladeplate', 'skinke', 'skummet', 'skyr', 'smågodt', 'smør', 'smøreost', 'solo', 'sopp', 'soyasaus', 'spaghetti', 'speltbrød', 'spinat', 'squash', 'sukker', 'surdeigsbrød', 'svinekoteletter', 'svinenakke', 'syltetøy', 'søppelposer', 'søtpotet', 'taco', 'tacokrydder', 'tacosaus', 'tannbørste', 'tannkrem', 'toalettpapir', 'tomat', 'tomater', 'tomatsaus', 'torsk', 'tortilla', 'tortillachips', 'tunfisk', 'tørkerull', 'tøymykner', 'vaniljesukker', 'vaskemiddel', 'våtservietter', 'wienerpølser', 'yoghurt', 'zalo']

SIZE = re.compile(r'(\d+(?:[.,]\d+)?)\s*(kg|gram|gr|g|liter|ltr|l|dl|cl|ml|stk|pk)\b', re.I)

def size_key(t):
    m = SIZE.search(t or '')
    if not m:
        return ''
    v, u = float(m.group(1).replace(',', '.')), m.group(2).lower()
    if u in ('kg',):
        v, u = v * 1000, 'g'
    if u in ('gr', 'gram'):
        u = 'g'
    if u in ('l', 'ltr', 'liter'):
        v, u = v * 1000, 'ml'
    if u == 'dl':
        v, u = v * 100, 'ml'
    if u == 'cl':
        v, u = v * 10, 'ml'
    return f'{round(v)}{u}'

def words_of(t):
    t = SIZE.sub(' ', (t or '').lower())
    return {w for w in re.split(r'[^a-z0-9æøåé]+', t) if len(w) >= 3 and not w.isdigit()}

def merge_openprices(prods, prices, maxdays=150):
    """Open Prices (åpne data): ordinære priser fra folks kvitteringer og prislapper, brukt der vi mangler pris for butikken."""
    try:
        rows = json.load(open('openprices.json', encoding='utf-8')).get('rows', [])
    except Exception:
        return 'ingen openprices.json'
    today = datetime.date.today()
    best = {}
    for r in rows:
        if r.get('disc'):
            continue  # tilbudspris, ikke ordinær
        key = store_key(r.get('shop', ''), '')
        if not key:
            continue
        try:
            age = (today - datetime.date.fromisoformat(r['d'])).days
        except Exception:
            continue
        if age > maxdays:
            continue
        cur = best.get((r['e'], key))
        if not cur or age < cur[1]:
            best[(r['e'], key)] = (r, age)
    added = new = 0
    for (e, key), (r, age) in best.items():
        if e not in prods:
            if not r.get('n'):
                continue
            prods[e] = {'n': r['n'], 'b': r.get('b', ''), 'k': r.get('k', ''), 'i': r.get('i', ''), 'c': ''}
            new += 1
        cur = prices.setdefault(e, {})
        if key in cur and cur[key][1] <= age:
            continue
        if key in cur and key not in ('rema', 'kiwi', 'extra', 'mega', 'prix', 'obs'):
            continue  # Kassalapp har ferskere nettpris for denne butikken
        cur[key] = [round(r['p'], 2), age]
        added += 1
    return f'{added} priser lagt til, {new} nye varer'

PCT = re.compile(r'(\d+(?:[.,]\d+)?)\s*%')

def pcts(t):
    return {m.replace(',', '.').rstrip('0').rstrip('.') if '.' in m.replace(',', '.') else m for m in PCT.findall(t or '')}

def kiwi_eans(pool, limit=int(os.environ.get('KIWI_LOOKUPS', '90'))):
    """Finn strekkoden til varene i KIWIs prislister med Kassalapp-søk, så de får bilde og priser fra andre butikker.
    Svarene huskes i kiwi-ean.json (tom streng = ikke funnet), så hver vare slås opp bare én gang."""
    try:
        cache = json.load(open('kiwi-ean.json', encoding='utf-8'))
    except Exception:
        cache = {}
    try:
        rows = json.load(open('kiwi.json', encoding='utf-8')).get('rows', [])
    except Exception:
        return cache
    looked = found = 0
    for r in rows:
        n = r['n']
        if n in cache or looked >= limit:
            continue
        ws, sk, pc = words_of(n), size_key(n), pcts(n)
        head = n.split(',')[0]
        brand = n.split(',')[-1].strip() if ',' in n else ''
        hw = [w for w in re.findall(r'[a-zæøåé]{3,}', SIZE.sub(' ', head.lower()))][:3]
        if not ws or not hw:
            cache[n] = ''
            continue
        qs = [' '.join(hw)]
        btok = re.findall(r'[a-zæøåé0-9]+', brand.lower()) if brand and not SIZE.search(brand) else []
        if btok:
            qs.insert(0, ' '.join(hw[:2] + btok[:1]))
        best, bs = None, 0
        try:
            for q in qs:
                looked += 1
                res = call('/products?' + urllib.parse.urlencode({'search': q, 'size': 40, 'exclude_without_ean': 1}))
                for p in (res or {}).get('data', []):
                    e = (p.get('ean') or '').strip()
                    nm = (p.get('name') or '').strip()
                    if not e or not nm:
                        continue
                    w2, u = p.get('weight'), (p.get('weight_unit') or '').lower()
                    csk = size_key(nm) or (size_key(f'{w2:g} {u}') if isinstance(w2, (int, float)) and w2 and u else '')
                    if sk and csk and sk != csk:
                        continue
                    if pc != pcts(nm):
                        continue
                    cw = words_of(nm + ' ' + (p.get('brand') or '') + ' ' + (p.get('vendor') or ''))
                    ctok = set(re.findall(r'[a-zæøåé0-9]+', (nm + ' ' + (p.get('brand') or '') + ' ' + (p.get('vendor') or '')).lower()))
                    if btok and not (btok[0] in ctok or any(t in ctok for t in btok if len(t) >= 3)):
                        continue  # feil merke
                    sc = len(ws & cw) / len(ws)
                    if len(ws & cw) >= 1 and sc > bs:
                        best, bs = p, sc
                if best and bs >= 0.6:
                    break
        except RuntimeError:
            errors.append('kvotegrense nådd under KIWI-oppslag')
            break
        if best and bs >= 0.6:
            e = best['ean'].strip()
            cache[n] = e
            info = pool.setdefault(e, {})
            info.setdefault('n', best.get('name', '').strip())
            if best.get('brand'):
                info.setdefault('b', best['brand'].strip())
            w2, u = best.get('weight'), (best.get('weight_unit') or '').lower()
            if isinstance(w2, (int, float)) and w2 and u:
                info.setdefault('k', f'{w2:g} {u}')
            if best.get('image'):
                info.setdefault('i', best['image'].replace('https://', ''))
            c = cat_name(best)
            if c:
                info.setdefault('c', c)
            found += 1
        else:
            cache[n] = ''
    json.dump(cache, open('kiwi-ean.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f'KIWI-oppslag: {looked} søk, {found} nye strekkoder', flush=True)
    return cache

def merge_kiwi(prods, prices):
    """KIWIs egne prislister (kiwi.json) inn i lista: koble til samme vare når navn og størrelse stemmer, ellers egen rad."""
    try:
        k = json.load(open('kiwi.json', encoding='utf-8'))
    except Exception:
        return 'ingen kiwi.json'
    try:
        cache = json.load(open('kiwi-ean.json', encoding='utf-8'))
        pool = json.load(open('eans.json', encoding='utf-8'))
    except Exception:
        cache, pool = {}, {}
    idx = {}
    for e, p in prods.items():
        sk = size_key(p['k'] + ' ' + p['n'])
        idx.setdefault(sk, []).append((e, words_of(p['n'] + ' ' + p['b'])))
    matched = added = 0
    for r in k.get('rows', []):
        sk, ws = size_key(r['n']), words_of(r['n'])
        if not ws:
            continue
        ce = cache.get(r['n'])
        if ce and (ce in prods or pool.get(ce, {}).get('n')):
            if ce not in prods:
                i = pool[ce]
                prods[ce] = {'n': i.get('n', ''), 'b': i.get('b', ''), 'k': i.get('k', ''), 'i': i.get('i') or i.get('io') or '', 'c': i.get('c', '')}
            cur = prices.setdefault(ce, {})
            if 'kiwi' not in cur or r['p'] < cur['kiwi'][0]:
                cur['kiwi'] = [round(r['p'], 2), 0]
            matched += 1
            continue
        best, bs = None, 0
        for e, pw in idx.get(sk, []) if sk else []:
            hit = len(ws & pw)
            sc = hit / len(ws)
            if hit >= 2 and sc > bs:
                best, bs = e, sc
        if best and bs >= 0.67:
            cur = prices.setdefault(best, {})
            if 'kiwi' not in cur or r['p'] < cur['kiwi'][0]:
                cur['kiwi'] = [round(r['p'], 2), 0]
            matched += 1
        else:
            e = 'kiwi-' + re.sub(r'[^a-z0-9]+', '-', r['n'].lower()).strip('-')[:60]
            m = SIZE.search(r['n'])
            prods[e] = {'n': r['n'].title() if r['n'].isupper() else r['n'], 'b': '', 'k': m.group(0) if m else '', 'i': '', 'c': ''}
            prices.setdefault(e, {})['kiwi'] = [round(r['p'], 2), 0]
            added += 1
    return f'{matched} koblet til varer, {added} egne rader ({k.get("info")})'

def age_days(ts, now):
    try:
        return (now - datetime.datetime.fromisoformat(str(ts).replace('Z', '+00:00'))).days
    except Exception:
        return 9999

def write(started, prods, prices, unknown, page, done):
    stores = sorted({s for v in prices.values() for s in v})
    si = {s: n for n, s in enumerate(stores)}
    rows = []
    for e, v in prices.items():
        p = prods[e]
        rows.append([e, p['n'], p['b'], p['k'], p['i'], p['c'], [[si[s], x[0], x[1]] for s, x in sorted(v.items(), key=lambda t: t[1][0])]])
    rows.sort(key=lambda r: r[1].lower())
    if rows:
        tmp = 'alle.json.tmp'
        json.dump({'t': started.isoformat(timespec='minutes'), 'src': 'kassal.app', 's': stores, 'p': rows},
                  open(tmp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        os.replace(tmp, 'alle.json')
    json.dump({'t': started.isoformat(timespec='minutes'), 'done': done, 'calls': calls, 'pages': page,
               'products_with_prices': len(rows), 'stores': stores, 'store_prices_seen': seen,
               'unknown_stores': unknown, 'errors': errors[:50]}, open('alle-meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(rows)

OFF_URL = 'https://world.openfoodfacts.org/api/v2/search'
OFF_UA = 'MinHandleliste/1.0 (+https://github.com/Teskeland/ukens-tilbud)'

def off_get(url):
    r = urllib.request.Request(url, headers={'User-Agent': OFF_UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(r, timeout=90) as res:
        return json.load(res)

def off_norway(pool):
    """Strekkoder for varer som selges i Norge, fra Open Food Facts (åpen database)."""
    fields = 'code,product_name,brands,quantity,image_front_small_url'
    urls = [
        lambda pg: OFF_URL + '?' + urllib.parse.urlencode({'countries_tags': 'en:norway', 'fields': fields, 'page_size': 250, 'page': pg}),
        lambda pg: 'https://world.openfoodfacts.org/cgi/search.pl?' + urllib.parse.urlencode({'action': 'process', 'tagtype_0': 'countries', 'tag_contains_0': 'contains', 'tag_0': 'norway', 'json': 1, 'fields': fields, 'page_size': 250, 'page': pg}),
        lambda pg: f'https://no.openfoodfacts.org/{pg}.json?fields={fields}',
    ]
    added, fails = 0, 0
    for mk in urls:
        page, ok = 1, False
        while page <= 400:
            try:
                d = off_get(mk(page))
                fails = 0
            except urllib.error.HTTPError as e:
                errors.append(f'OFF {mk(page)[:60]} side {page}: HTTP {e.code}')
                fails += 1
                if fails >= 3:
                    break
                time.sleep(20)
                continue
            except Exception as e:
                errors.append(f'OFF side {page}: {type(e).__name__}')
                fails += 1
                if fails >= 3:
                    break
                time.sleep(20)
                continue
            ps = d.get('products') or []
            ok = ok or bool(ps)
            for p in ps:
                e = str(p.get('code') or '').strip()
                if not e.isdigit() or len(e) < 8:
                    continue
                if e not in pool:
                    pool[e] = {}
                    added += 1
                info = pool[e]
                if p.get('product_name') and not info.get('n'):
                    info['n'] = p['product_name'].strip()
                if p.get('brands') and not info.get('b'):
                    info['b'] = p['brands'].split(',')[0].strip()
                if p.get('quantity') and not info.get('k'):
                    info['k'] = p['quantity'].strip()[:20]
                if p.get('image_front_small_url') and not info.get('io'):
                    info['io'] = p['image_front_small_url'].replace('https://', '')
            if page % 10 == 1:
                print(f'OFF side {page}: {len(ps)} varer, pool {len(pool)}', flush=True)
            if len(ps) < 20:
                break
            page += 1
            time.sleep(7)  # OFF tillater ca. 10 søk i minuttet
        if ok:
            break
        fails = 0
    return added

def main():
    started = datetime.datetime.now(datetime.timezone.utc)
    prods, prices, unknown = {}, {}, {}
    try:
        gammel = json.load(open('alle.json', encoding='utf-8'))  # før vi skriver over den
    except Exception:
        gammel = None
    if not KEY:
        errors.append('mangler KASSALAPP_API_KEY')
        write(started, prods, prices, unknown, 0, False)
        sys.exit(1)
    try:
        pool = json.load(open('eans.json', encoding='utf-8'))
    except Exception:
        pool = {}
    # 1) strekkoder: lagret liste + ukens tilbud + Open Food Facts + Kassalapps sist endrede varer
    try:
        for e in json.load(open('tilbud.json', encoding='utf-8')).get('raw', '').split('\n'):
            f = e.split('|')
            if len(f) > 6 and f[6].isdigit() and len(f[6]) >= 8:
                pool.setdefault(f[6], {})
    except Exception as ex:
        errors.append(f'tilbud.json: {type(ex).__name__}')
    off_added = 0
    try:
        for w in WORDS:
            r = call('/products?' + urllib.parse.urlencode({'search': w, 'size': 100, 'exclude_without_ean': 1}))
            for p in (r or {}).get('data', []):
                e = (p.get('ean') or '').strip()
                if not e:
                    continue
                if e not in pool:
                    off_added += 1
                info = pool.setdefault(e, {})
                if p.get('name') and not info.get('n'):
                    info['n'] = p['name'].strip()
                if p.get('brand') and not info.get('b'):
                    info['b'] = p['brand'].strip()
                w2, u = p.get('weight'), (p.get('weight_unit') or '').lower()
                if isinstance(w2, (int, float)) and w2 and u and not info.get('k'):
                    info['k'] = f'{w2:g} {u}'
                if p.get('image') and not info.get('i'):
                    info['i'] = p['image'].replace('https://', '')
                c = cat_name(p)
                if c and not info.get('c'):
                    info['c'] = c
    except RuntimeError:
        errors.append('kvotegrense nådd under søk')
    page = 0
    try:
        for page in range(1, int(os.environ.get('LIST_PAGES', '40')) + 1):
            r = call('/products?' + urllib.parse.urlencode({'unique': 1, 'exclude_without_ean': 1, 'size': 100, 'page': page, 'sort': 'date_desc'}))
            for p in (r or {}).get('data', []):
                e = (p.get('ean') or '').strip()
                if not e:
                    continue
                info = pool.setdefault(e, {})
                info['n'] = (p.get('name') or info.get('n') or '').strip()
                if p.get('brand'):
                    info['b'] = p['brand'].strip()
                w, u = p.get('weight'), (p.get('weight_unit') or '').lower()
                if isinstance(w, (int, float)) and w and u:
                    info['k'] = f'{w:g} {u}'
                if p.get('image'):
                    info['i'] = p['image'].replace('https://', '')
                c = cat_name(p)
                if c:
                    info['c'] = c
            if not r or len(r.get('data') or []) < 100:
                break
    except RuntimeError:
        errors.append('kvotegrense nådd under varelista')
    print(f'pool: {len(pool)} strekkoder (+{off_added} nye fra søk), {calls} kall', flush=True)
    kiwi_eans(pool)
    # 2) butikkpriser, 100 strekkoder per kall; varer som hadde pris sist kommer først
    order = sorted(pool, key=lambda e: (0 if pool[e].get('hit') else 1, e))
    now = started
    done = True
    for k in range(0, len(order), 100):
        chunk = order[k:k + 100]
        try:
            r = call('/products/prices-bulk', {'eans': chunk, 'days': 90})
        except RuntimeError:
            errors.append('kvotegrense nådd under prishenting')
            done = False
            break
        for d in (r or {}).get('data', []):
            e = d.get('ean')
            info = pool.setdefault(e, {})
            if d.get('name') and not info.get('n'):
                info['n'] = d['name'].strip()
            w, u = d.get('weight'), (d.get('weight_unit') or '').lower()
            if isinstance(w, (int, float)) and w and u and not info.get('k'):
                info['k'] = f'{w:g} {u}'
            for st in d.get('stores') or []:
                nm = st.get('name') or st.get('store') or '?'
                key = store_key(st.get('name') or '', st.get('store') or '')
                if not key:
                    unknown[nm] = unknown.get(nm, 0) + 1
                    continue
                try:
                    pr = float(st.get('current_price'))
                except (TypeError, ValueError):
                    continue
                a = age_days(st.get('last_checked'), now)
                if pr <= 0 or a > MAXDAYS:
                    continue
                seen[key] = seen.get(key, 0) + 1
                cur = prices.setdefault(e, {})
                if key not in cur or pr < cur[key][0]:
                    cur[key] = [round(pr, 2), max(a, 0)]
            if e in prices:
                info['hit'] = 1
                prods[e] = {'n': info.get('n', ''), 'b': info.get('b', ''), 'k': info.get('k', ''),
                            'i': info.get('i') or info.get('io') or '', 'c': info.get('c', '')}
        if (k // 100) % 50 == 49:
            n = write(started, prods, prices, unknown, k // 100 + 1, False)
            print(f'pris-kall {k // 100 + 1}: {n} varer med pris | {seen}', flush=True)
    prods = {e: v for e, v in prods.items() if v['n']}
    prices = {e: v for e, v in prices.items() if e in prods}
    json.dump(pool, open('eans.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    kiwi_info = merge_kiwi(prods, prices)
    print('KIWI:', kiwi_info, flush=True)
    print('Open Prices:', merge_openprices(prods, prices), flush=True)
    try:
        import extra
        print('Oda (extra.json):', extra.merge(prods, prices), flush=True)
        if gammel:
            print('beholdt fra forrige liste:', extra.behold(gammel, prods, prices), flush=True)
    except Exception as ex:
        errors.append(f'extra.json: {type(ex).__name__}')
    n = write(started, prods, prices, unknown, page, done)
    print(f'{calls} kall, {len(pool)} strekkoder, {n} varer med pris, butikker {seen}, ukjente {unknown}, feil {errors[:5]}')

if __name__ == '__main__':
    main()
