"""Henter hele dagligvaresortimentet med butikkpriser fra Kassalapp (kassal.app)
og skriver alle.json + alle-meta.json for Min Handleliste.
Krever miljøvariabelen KASSALAPP_API_KEY (GitHub secret). Hobby-kvote: 60/min, 10 000/mnd."""
import json, os, sys, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error

KEY = os.environ.get('KASSALAPP_API_KEY', '').strip()
BASE = 'https://kassal.app/api/v1'
MAXCALLS = int(os.environ.get('MAXCALLS', '1200'))
MAXDAYS = 21
SAVE = ('git add alle.json alle-meta.json eans.json && git fetch -q origin main && git reset -q --soft origin/main && '
        'git add alle.json alle-meta.json && (git diff --cached --quiet || git commit -qm "Alle varer fra Kassalapp") && git push -q origin HEAD:main')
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
    off_added = off_norway(pool)
    page = 0
    try:
        for page in range(1, int(os.environ.get('LIST_PAGES', '130')) + 1):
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
    print(f'pool: {len(pool)} strekkoder (+{off_added} fra Open Food Facts), {calls} kall', flush=True)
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
    n = write(started, prods, prices, unknown, page, done)
    print(f'{calls} kall, {len(pool)} strekkoder, {n} varer med pris, butikker {seen}, ukjente {unknown}, feil {errors[:5]}')

if __name__ == '__main__':
    main()
