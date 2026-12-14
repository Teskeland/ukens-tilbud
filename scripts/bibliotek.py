# Varebibliotek: alle varer som noen gang har vært på tilbud, med bilde og vanlig pris.
# Kjøres etter at tilbud.json er oppdatert:  python3 scripts/bibliotek.py
# Leser tilbud.json (ukens tilbud) og fletter inn i bibliotek.json. Ingenting slettes.
import json, os, re, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, 'tilbud.json')
B = os.path.join(ROOT, 'bibliotek.json')
IMG = os.path.join(ROOT, 'img')
SE = {'willys', 'ica', 'eurocash', 'nordby'}


def num(v):
    try:
        return round(float(str(v).replace(',', '.')), 2)
    except Exception:
        return None


def main():
    tb = json.load(open(T, encoding='utf-8'))
    try:
        lib = json.load(open(B, encoding='utf-8'))
    except Exception:
        lib = {'v': 1, 'items': {}}
    items = lib.setdefault('items', {})
    today = datetime.date.today().isoformat()
    uke = tb.get('uke')
    imgs = set(os.listdir(IMG)) if os.path.isdir(IMG) else set()
    new = upd = 0
    for line in (tb.get('raw') or '').splitlines():
        f = line.split('|')
        if len(f) < 7 or not f[0].strip():
            continue
        f += [''] * (10 - len(f))
        s, c, n, p, b, note, ean, pak, txt, ill = [x.strip() for x in f[:10]]
        p, b = num(p), num(b)
        if not n or p is None:
            continue
        key = (ean or (s + '|' + n.lower())) + '@' + s
        it = items.get(key)
        if not it:
            it = items[key] = {'s': s, 'first': today}
            new += 1
        else:
            upd += 1
        it.update({'n': n, 'c': c, 'e': ean, 'pak': pak, 'txt': txt, 'ill': ill == '1',
                   'last': today, 'uke': uke, 'op': p, 'note': note, 'se': s in SE})
        if ean and (ean + '.webp') in imgs:
            it['img'] = 'img/' + ean + '.webp'
        # vanlig pris = førprisen fra kundeavisen; mangler den, beholdes forrige kjente vanlige pris
        if b and b > p:
            it['b'] = b
            it['bd'] = today
    lib['t'] = today
    json.dump(lib, open(B, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'bibliotek.json: {len(items)} varer ({new} nye, {upd} oppdatert)')


if __name__ == '__main__':
    main()
