"""Henter hele dagligvaresortimentet med butikkpriser fra Kassalapp (kassal.app)
og skriver alle.json + alle-meta.json for Min Handleliste.
Krever miljøvariabelen KASSALAPP_API_KEY (GitHub secret). Hobby-kvote: 60/min, 10 000/mnd."""
import json, os, sys, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error

KEY = os.environ.get('KASSALAPP_API_KEY', '').strip()
BASE = 'https://kassal.app/api/v1'
MAXCALLS = int(os.environ.get('MAXCALLS', '1500'))
MAXDAYS = 21
SAVE = ('git add alle.json alle-meta.json && git fetch -q origin main && git reset -q --soft origin/main && '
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

def main():
    """Butikkpriser (én rad per vare per butikk), sist oppdaterte først. Stopper når prisene er eldre enn MAXDAYS."""
    started = datetime.datetime.now(datetime.timezone.utc)
    prods, prices, unknown, page, done = {}, {}, {}, 0, False
    if not KEY:
        errors.append('mangler KASSALAPP_API_KEY')
        write(started, prods, prices, unknown, 0, False)
        sys.exit(1)
    try:
        while True:
            page += 1
            r = call('/products?' + urllib.parse.urlencode({'exclude_without_ean': 1, 'size': 100, 'page': page, 'sort': 'date_desc'}))
            if not r or not r.get('data'):
                done = True
                break
            oldest = 0
            for p in r['data']:
                a = age_days(p.get('updated_at'), started)
                oldest = max(oldest, a)
                if a > MAXDAYS:
                    continue
                st = p.get('store') or {}
                key = store_key(st.get('name') or '', st.get('code') or '')
                if not key:
                    nm = st.get('name') or st.get('code') or '?'
                    unknown[nm] = unknown.get(nm, 0) + 1
                    continue
                e = (p.get('ean') or '').strip()
                try:
                    pr = float(p.get('current_price'))
                except (TypeError, ValueError):
                    continue
                if not e or pr <= 0:
                    continue
                seen[key] = seen.get(key, 0) + 1
                if e not in prods:
                    w, u = p.get('weight'), (p.get('weight_unit') or '').lower()
                    pak = f'{w:g} {u}' if isinstance(w, (int, float)) and w and u else ''
                    prods[e] = {'n': (p.get('name') or '').strip(), 'b': (p.get('brand') or '').strip(),
                                'k': pak, 'i': (p.get('image') or '').replace('https://', ''), 'c': cat_name(p)}
                elif not prods[e]['i'] and p.get('image'):
                    prods[e]['i'] = p['image'].replace('https://', '')
                cur = prices.setdefault(e, {})
                if key not in cur or pr < cur[key][0]:
                    cur[key] = [round(pr, 2), max(a, 0)]
            if page % 50 == 0:
                n = write(started, prods, prices, unknown, page, False)
                print(f'side {page}: {n} varer med pris, {calls} kall, eldste på siden {oldest} d | {seen} | ukjente {dict(list(unknown.items())[:6])}', flush=True)
                if os.environ.get('COMMIT_PROGRESS') and page % 200 == 0:
                    subprocess.run(SAVE, shell=True)
            if oldest > MAXDAYS:
                done = True  # resten av lista er eldre priser
                break
            if len(r['data']) < 100:
                done = True
                break
    except RuntimeError:
        errors.append('kvotegrense for denne kjøringen nådd')
    except urllib.error.HTTPError as e:
        errors.append(f'stoppet: HTTP {e.code}')
    n = write(started, prods, prices, unknown, page, done)
    print(f'{calls} kall, {page} sider, {n} varer med pris, butikker {seen}, ukjente {unknown}, feil {errors[:5]}')

if __name__ == '__main__':
    main()
