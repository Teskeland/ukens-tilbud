"""Henter hele dagligvaresortimentet med butikkpriser fra Kassalapp (kassal.app)
og skriver alle.json + alle-meta.json for Min Handleliste.
Krever miljøvariabelen KASSALAPP_API_KEY (GitHub secret). Hobby-kvote: 60/min, 10 000/mnd."""
import json, os, sys, time, datetime, subprocess, urllib.request, urllib.parse, urllib.error

KEY = os.environ.get('KASSALAPP_API_KEY', '').strip()
BASE = 'https://kassal.app/api/v1'
MAXCALLS = int(os.environ.get('MAXCALLS', '2400'))
MAXDAYS = 180
SAVE = ('git add alle.json alle-meta.json && git fetch -q origin main && git reset -q --soft origin/main && '
        'git add alle.json alle-meta.json && (git diff --cached --quiet || git commit -qm "Alle varer fra Kassalapp") && git push -q origin HEAD:main')
calls = 0
errors = []
seen, stale = {}, {}
empty_bulk = [0]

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

def fetch_prices(eans, prices, unknown, now):
    r = call('/products/prices-bulk', {'eans': eans, 'days': 90})
    if not (r or {}).get('data'):
        empty_bulk[0] += 1
    for d in (r or {}).get('data', []):
        e = d.get('ean')
        for s in d.get('stores') or []:
            nm = s.get('name') or s.get('store')
            key = store_key(s.get('name') or '', s.get('store') or '')
            if not key:
                unknown[nm] = unknown.get(nm, 0) + 1
                continue
            seen[key] = seen.get(key, 0) + 1
            try:
                pr = float(s.get('current_price'))
            except (TypeError, ValueError):
                continue
            if pr <= 0:
                continue
            age = 999
            try:
                age = (now - datetime.datetime.fromisoformat(str(s.get('last_checked')).replace('Z', '+00:00'))).days
            except Exception:
                pass
            if age > MAXDAYS:
                stale[key] = stale.get(key, 0) + 1
                continue
            cur = prices.setdefault(e, {})
            if key not in cur or pr < cur[key][0]:
                cur[key] = [round(pr, 2), max(age, 0)]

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
               'products_found': len(prods), 'products_with_prices': len(rows), 'stores': stores,
               'unknown_stores': unknown, 'store_prices_seen': seen, 'store_prices_too_old': stale, 'empty_bulk_calls': empty_bulk[0], 'errors': errors[:50]}, open('alle-meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return len(rows)

def main():
    started = datetime.datetime.now(datetime.timezone.utc)
    prods, prices, unknown, page = {}, {}, {}, 0
    if not KEY:
        errors.append('mangler KASSALAPP_API_KEY')
        write(started, prods, prices, unknown, 0, False)
        sys.exit(1)
    now = started
    done = False
    last_n = 0
    try:
        while True:
            page += 1
            r = call('/products?' + urllib.parse.urlencode({'unique': 1, 'exclude_without_ean': 1, 'size': 100, 'page': page, 'sort': 'date_desc'}))
            if not r or not r.get('data'):
                done = True
                break
            new = []
            for p in r['data']:
                e = (p.get('ean') or '').strip()
                if not e or e in prods:
                    continue
                w, u = p.get('weight'), (p.get('weight_unit') or '').lower()
                pak = f'{w:g} {u}' if isinstance(w, (int, float)) and w and u else ''
                prods[e] = {'n': (p.get('name') or '').strip(), 'b': (p.get('brand') or '').strip(),
                            'k': pak, 'i': (p.get('image') or '').replace('https://', ''), 'c': cat_name(p)}
                new.append(e)
            if new:
                fetch_prices(new, prices, unknown, now)
            if page % 25 == 0:
                n = write(started, prods, prices, unknown, page, False)
                if page >= 75 and n - last_n < 40:  # nesten ingen nye varer med ferske priser: ferdig
                    print(f'stopper ved side {page}: bare {n - last_n} nye varer med pris siste 25 sider', flush=True)
                    done = True
                    break
                last_n = n
                print(f'side {page}: {len(prods)} varer, {n} med pris, {calls} kall | butikker {seen} | for gamle {stale} | ukjente {dict(list(unknown.items())[:8])}', flush=True)
            if page % 100 == 0 and os.environ.get('COMMIT_PROGRESS'):
                subprocess.run(SAVE, shell=True)
            if len(r['data']) < 100 or not (r.get('links') or {}).get('next'):
                done = True
                break
    except RuntimeError:
        errors.append('kvotegrense for denne kjøringen nådd')
    except urllib.error.HTTPError as e:
        errors.append(f'stoppet: HTTP {e.code}')
    n = write(started, prods, prices, unknown, page, done)
    print(f'{calls} kall, {len(prods)} varer, {n} med pris, ukjente: {unknown}, feil: {errors[:5]}')

if __name__ == '__main__':
    main()
