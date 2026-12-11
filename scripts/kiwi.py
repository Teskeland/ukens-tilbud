"""Henter KIWIs offentlige prislister (Prislås og Prissjekk) fra kiwi.no og skriver kiwi.json.
Prisene er hyllepriser KIWI selv publiserer. Ingen innlogging."""
import json, os, re, sys, html, datetime, urllib.request

PAGES = [('prislås', 'https://kiwi.no/dagligvarer/prislaas'), ('prissjekk', 'https://kiwi.no/dagligvarer/prissjekk')]
UA = 'Mozilla/5.0 (compatible; MinHandleliste/1.0; +https://github.com/Teskeland/ukens-tilbud)'
PRICE = re.compile(r'^\s*(?:kr\.?\s*)?(\d{1,4})[,.](\d{2})\s*(?:,-)?\s*$|^\s*(\d{1,4})\s*,-\s*$')

def get(url):
    r = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'text/html', 'Accept-Language': 'nb-NO,nb;q=0.9'})
    with urllib.request.urlopen(r, timeout=60) as res:
        return res.read().decode('utf-8', 'replace')

def text(cell):
    cell = re.sub(r'<br\s*/?>', ' ', cell, flags=re.I)
    cell = re.sub(r'<[^>]+>', ' ', cell)
    return re.sub(r'\s+', ' ', html.unescape(cell)).strip()

def price(s):
    m = PRICE.match(s.replace('\xa0', ' '))
    if not m:
        return None
    if m.group(3):
        return float(m.group(3))
    return float(m.group(1) + '.' + m.group(2))

def parse_tables(doc):
    """Rader fra <table>: første tekstcelle = varenavn, siste/«ny» pris = pris."""
    out = []
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', doc, flags=re.S | re.I):
        cells = [text(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', tr, flags=re.S | re.I)]
        if len(cells) < 2:
            continue
        name = cells[0]
        nums = [price(c) for c in cells[1:]]
        if not name or not re.search(r'[a-zA-ZæøåÆØÅ]{3}', name) or name.upper().startswith('VARETEKST'):
            continue
        vals = [n for n in nums if n]
        if not vals:
            continue
        # Prissjekk: GAMMEL UTPRIS | NY UTPRIS | LAVESTE 30 D  -> ny utpris er kolonne 2 når den finnes
        p = nums[1] if len(nums) >= 2 and nums[1] else vals[-1] if len(nums) == 1 else vals[0]
        out.append({'n': name, 'p': p})
    return out

ITEM_END = re.compile(r'Pr\.\s*[a-zæøå]+\.?\s+[\d,]+\s+(\d{1,4})\s+(\d{2})(?:\s*\+\s*pant)?', re.I)
FIRST_UP = re.compile(r'[A-ZÆØÅ0-9][A-ZÆØÅ0-9&/%.\-]*(?:\s+[A-ZÆØÅ0-9&/%.\-]+)*\s')

def parse_kiwi_list(doc):
    """KIWI-format: «LETTMELK 1 % 1,75 liter, Tine Pr. liter 18,23 31 90» -> 31,90."""
    body = text(re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', doc, flags=re.S | re.I))
    out, last = [], 0
    for m in ITEM_END.finditer(body):
        seg = body[last:m.start()].strip()
        last = m.end()
        f = FIRST_UP.search(seg + ' ')
        if f:
            # hopp over brødtekst før varenavnet (siste store-bokstav-start i segmentet)
            starts = [x.start() for x in FIRST_UP.finditer(seg + ' ') if len(x.group(0).strip()) >= 3 and x.group(0).strip().isupper()]
            seg = seg[starts[0]:] if starts else seg[f.start():]
        name = seg.strip(' ,')
        if len(name) > 80 and '. ' in name:
            name = name.rsplit('. ', 1)[1].strip()
        if len(name) >= 3 and re.search(r'[A-ZÆØÅ]{3}', name):
            out.append({'n': name, 'p': float(m.group(1) + '.' + m.group(2))})
    return out

def parse_text(doc):
    """Reserve når lista ikke er en tabell: «Navn … 31,90» på samme linje / nabolinjer."""
    body = text(re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', doc, flags=re.S | re.I).replace('</p>', '\n').replace('</li>', '\n').replace('</div>', '\n'))
    out = []
    for m in re.finditer(r'([A-ZÆØÅa-zæøå][^\n]{3,90}?)\s+(\d{1,4}),(\d{2})(?!\d)', body):
        name = m.group(1).strip(' -:·')
        if len(name) > 3 and not re.search(r'(pant|uke|gyldig|side|kr\b)', name, flags=re.I):
            out.append({'n': name, 'p': float(m.group(2) + '.' + m.group(3))})
    return out

def main():
    res, info = [], {}
    for src, url in PAGES:
        try:
            doc = get(url)
        except Exception as e:
            info[src] = f'feil: {type(e).__name__} {getattr(e, "code", "")}'
            continue
        if os.environ.get('KIWI_DEBUG'):
            body = text(re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', doc, flags=re.S | re.I))
            i = body.lower().find('lettmelk')
            open(f'kiwi-debug-{src}.txt', 'w', encoding='utf-8').write(body[max(0, i - 3000):i + 3000] if i >= 0 else body[:6000])
            raw_i = doc.lower().find('lettmelk')
            open(f'kiwi-debug-{src}.html', 'w', encoding='utf-8').write(doc[max(0, raw_i - 4000):raw_i + 4000] if raw_i >= 0 else doc[:8000])
        rows = parse_kiwi_list(doc)
        how = 'kiwi-liste'
        if len(rows) < 10:
            rows = parse_tables(doc)
            how = 'tabell'
        if len(rows) < 10:
            rows = parse_text(doc)
            how = 'tekst'
        seen = set()
        for r in rows:
            k = r['n'].lower()
            if k in seen or not (1 <= r['p'] <= 2000):
                continue
            seen.add(k)
            res.append({'n': r['n'], 'p': r['p'], 'src': src})
        info[src] = f'{len(seen)} varer ({how}, {len(doc)} tegn)'
    # husk varer fra tidligere uker (KIWIs prissjekk bytter liste hver uke); maks 60 dager
    today = datetime.date.today()
    for r in res:
        r['d'] = today.isoformat()
    try:
        old = json.load(open('kiwi.json', encoding='utf-8')).get('rows', [])
    except Exception:
        old = []
    have = {r['n'].lower() for r in res}
    kept = 0
    for r in old:
        d = r.get('d') or today.isoformat()
        if r['n'].lower() in have or (today - datetime.date.fromisoformat(d)).days > 60:
            continue
        r['d'] = d
        res.append(r)
        have.add(r['n'].lower())
        kept += 1
    info['fra tidligere uker'] = kept
    json.dump({'t': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes'), 'info': info, 'rows': res},
              open('kiwi.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('KIWI:', info)

if __name__ == '__main__':
    main()
