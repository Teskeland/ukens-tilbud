"""Ekstra varer fra åpne kilder (Oda sine kategorisider) lagret i extra.json.
Flettes inn i alle.json både av katalog.py og av kassal.py/merge_extra.py, så varene ikke forsvinner
når Kassalapp-jobben bygger alle.json på nytt."""
import json, re, datetime

PATH = 'extra.json'
MAXDAYS = 45
# merkelapper i Oda-flisene som ikke hører til varenavnet
MERKELAPP = re.compile(r'(?:maks \d+ (?:til nedsatt pris|per kunde)|vår laveste pris)', re.I)


def rydd(t):
    """Fjern merkelapper fra navnet og rett størrelser som ble delt ved desimalkommaet («ca. 1» + «2 kg» -> «1.2 kg»)."""
    n = re.sub(r'\s+', ' ', re.sub(MERKELAPP.pattern + r',?', '', t['n'], flags=re.I)).strip(' ,')
    k = t.get('k', '')
    m, q = re.search(r'\s*ca\. (\d+)$', n), re.fullmatch(r'(\d{1,2}) (kg|l)', k)
    if m and q:
        n, k = n[:m.start()], f'{m.group(1)}.{q.group(1)} {q.group(2)}'
    # samme feil uten «ca.» fra eldre kjøringer («Helmelk 1» + «75 l» -> «1.75 l»); nye kjøringer deler ikke ved desimalkomma
    m = re.search(r'(?<! x)(?<!º)(?<!r\.)\s(\d)$', n)
    if m and t.get('d', '') <= '2026-12-18' and re.fullmatch(r'\d{1,2} (?:kg|l)', k):
        n, k = n[:m.start()], f'{m.group(1)}.{k}'
    return dict(t, n=n or t['n'], k=k)


def load():
    try:
        return json.load(open(PATH, encoding='utf-8'))
    except Exception:
        return {'v': 1, 'oda': {}}


def save(ex):
    ex['t'] = datetime.date.today().isoformat()
    json.dump(ex, open(PATH, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'), sort_keys=True)


def words(t):
    t = (t or '').lower().replace('&', ' og ')
    return [w for w in re.findall(r'[a-zæøåäöéü0-9%]+', t) if len(w) > 1 and w not in ('og', 'med', 'til', 'av', 'pk', 'stk')]


def size_norm(k):
    m = re.match(r'([\d.]+)\s*(\w+)', (k or '').replace(',', '.'))
    if not m:
        return ''
    try:
        v = float(m.group(1))
    except ValueError:
        return ''
    u = m.group(2).lower()
    if u in ('g', 'ml'):
        v, u = v / 1000, {'g': 'kg', 'ml': 'l'}[u]
    elif u == 'cl':
        v, u = v / 100, 'l'
    elif u == 'dl':
        v, u = v / 10, 'l'
    elif u in ('piece', 'stk', 'pk'):
        u = 'stk'
    return f'{v:g}{u}'


def merge(prods, prices, today=None):
    """prods: ean -> {n,b,k,i,c}; prices: ean -> {butikk: [pris, alder_dager]}"""
    today = today or datetime.date.today()
    ex = load()
    # indeks over eksisterende varer: oda-bilde-id og (merke, størrelse) -> navn
    by_img, by_bs = {}, {}
    for e, p in prods.items():
        m = re.search(r'images\.oda\.com/local_products/([0-9a-f-]{36})', p.get('i') or '')
        if m:
            by_img[m.group(1)] = e
        by_bs.setdefault(((p.get('b') or '').lower(), size_norm(p.get('k'))), []).append(e)
    added = matched = 0
    ng_new = ng_px = 0
    for e, t in (ex.get('ng') or {}).items():  # NorgesGruppens produktsøk (scripts/ngdata.py)
        try:
            age = (today - datetime.date.fromisoformat(t['d'])).days
        except Exception:
            continue
        if age > MAXDAYS or not t.get('p'):
            continue
        if t.get('kg') and e in prods and not prods[e]['n'].endswith('(pris per kg)'):
            continue  # kilopris skal ikke blandes med stykkpris på en vare som finnes fra før
        if e not in prods:
            prods[e] = {'n': t['n'], 'b': t.get('b', ''), 'k': t.get('k', ''), 'i': t.get('i', ''), 'c': t.get('c', '')}
            by_bs.setdefault(((t.get('b') or '').lower(), size_norm(t.get('k'))), []).append(e)
            ng_new += 1
        else:
            q = prods[e]
            for f in ('i', 'c', 'b', 'k'):
                if not q.get(f) and t.get(f):
                    q[f] = t[f]
        cur = prices.setdefault(e, {})
        for s, p in t['p'].items():
            if s not in cur or cur[s][1] > age:
                cur[s] = [p, age]
                ng_px += 1
    for oid, t in (ex.get('oda') or {}).items():
        t = rydd(t)
        try:
            age = (today - datetime.date.fromisoformat(t['d'])).days
        except Exception:
            continue
        if age > MAXDAYS or not t.get('p'):
            continue
        tgt = None
        m = re.search(r'local_products/([0-9a-f-]{36})', t.get('i') or '')
        if m and m.group(1) in by_img:
            tgt = by_img[m.group(1)]
        elif t.get('k'):
            ws = set(words(t['n']))
            best = 0
            sz = size_norm(t['k'])
            cands = by_bs.get(((t.get('b') or '').lower(), sz), []) + (by_bs.get(('', sz), []) if t.get('b') else [])
            for e in cands:
                if e.startswith('oda-'):
                    continue
                pb = (prods[e].get('b') or '').lower()
                nw = set(words(prods[e]['n'] + ' ' + pb))
                if not pb and t.get('b') and not set(words(t['b'])) <= nw:
                    continue  # uten merke må merket stå i navnet
                sc = len(ws & nw) / len(ws) if ws else 0
                if sc >= 0.6 and sc > best:
                    best, tgt = sc, e
        if tgt and tgt != oid:
            cur = prices.setdefault(tgt, {})
            if 'oda' not in cur or cur['oda'][1] > age:
                cur['oda'] = [t['p'], age]
                matched += 1
            if not prods[tgt].get('i') and t.get('i'):
                prods[tgt]['i'] = t['i']
            continue
        prods[oid] = {'n': t['n'], 'b': t.get('b', ''), 'k': t.get('k', ''), 'i': t.get('i', ''), 'c': t.get('c', '')}
        prices.setdefault(oid, {})['oda'] = [t['p'], age]
        added += 1
    gml = 0
    for e, t in (ex.get('gamle') or {}).items():  # varer som falt ut av Kassalapp-kjøringen: behold siste kjente pris med ekte alder
        if e in prods:
            continue
        prods[e] = {f: t.get(f, '') for f in 'nbkic'}
        prices[e] = {s: [p, (today - datetime.date.fromisoformat(d)).days] for s, (p, d) in t['p'].items()}
        gml += 1
    return {'gamle_beholdt': gml, 'ng_nye_varer': ng_new, 'ng_priser': ng_px, 'oda_nye_varer': added, 'oda_pris_på_eksisterende': matched}


def finn_bortfalt(gammel, prods):
    """Varer som lå i forrige alle.json, men som mangler nå (ikke Oda-rader, de lages fra extra.json og slås sammen).
    Returnerer ean -> {n,b,k,i,c,p:{butikk:[pris, dato]}} med den ekte datoen for siste kjente pris."""
    base, S, ut = datetime.date.fromisoformat(gammel['t'][:10]), gammel['s'], {}
    for e, n, b, k, i, c, ps in gammel['p']:
        if e in prods or e.startswith('oda-') or not ps:
            continue
        ut[e] = {'n': n, 'b': b, 'k': k, 'i': i, 'c': c,
                 'p': {S[x[0]]: [x[1], (base - datetime.timedelta(days=x[2])).isoformat()] for x in ps}}
    return ut


def behold(gammel, prods, prices, today=None):
    """Ingen varer skal forsvinne: legg bortfalte varer tilbake med siste kjente pris og ekte alder."""
    today = today or datetime.date.today()
    bort = finn_bortfalt(gammel, prods)
    for e, t in bort.items():
        prods[e] = {f: t[f] for f in 'nbkic'}
        prices[e] = {s: [p, max(0, (today - datetime.date.fromisoformat(d)).days)] for s, (p, d) in t['p'].items()}
    return len(bort)


def merge_file(path='alle.json'):
    d = json.load(open(path, encoding='utf-8'))
    S = d['s']
    prods, prices = {}, {}
    for e, n, b, k, i, c, ps in d['p']:
        if e.startswith('oda-'):
            continue  # lages på nytt fra extra.json (slik blir dubletter slått sammen)
        prods[e] = {'n': n, 'b': b, 'k': k, 'i': i, 'c': c}
        prices[e] = {S[x[0]]: [x[1], x[2]] for x in ps}
    info = merge(prods, prices)
    write_rows(d, prods, prices)
    json.dump(d, open(path, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    info['varer_totalt'] = len(d['p'])
    return info


def write_rows(d, prods, prices):
    stores = sorted({s for v in prices.values() for s in v})
    si = {s: n for n, s in enumerate(stores)}
    rows = [[e, p['n'], p['b'], p['k'], p['i'], p['c'], [[si[s], x[0], x[1]] for s, x in sorted(prices.get(e, {}).items(), key=lambda t: t[1][0])]]
            for e, p in prods.items() if prices.get(e)]
    rows.sort(key=lambda r: r[1].lower())
    d.update({'s': stores, 'p': rows})
