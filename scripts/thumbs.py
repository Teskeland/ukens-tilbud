"""Laster ned produktbilder for alle varer i alle.json, lager små WebP-bilder (thumbs/{ean}.webp)
og pakker dem i thumbs/pack/NN.json (base64) for Claude-versjonen, som ikke kan hente bilder fra andre nettsider."""
import json, os, io, time, threading, base64, hashlib, collections, concurrent.futures as cf, urllib.request, urllib.parse, urllib.error
from PIL import Image, ImageStat
from plasshold import er_plassholder

UA = 'Mozilla/5.0 (compatible; MinHandleliste/1.0; +https://github.com/Teskeland/ukens-tilbud)'
SIZE, Q, SHARDS = 140, 62, 64
os.makedirs('thumbs/pack', exist_ok=True)
try:
    BAD = set(json.load(open('thumbs/bad.json')))  # md5 av generiske «bilde mangler»-bilder
except Exception:
    BAD = set()

# Tempo: maks ~1 forespørsel per sekund per nettsted, og stopp i god tid før jobben går ut på tid.
# Det som ikke rekkes, tas neste kjøring. Verter som ikke svarer, hoppes over resten av kjøringen.
DEADLINE = time.time() + int(os.environ.get('THUMBS_TIME', str(35 * 60)))
_lock, _next, _fail, DEAD = threading.Lock(), {}, {}, set()


def hent(u):
    host = urllib.parse.urlparse(u).netloc
    with _lock:
        t = max(time.time(), _next.get(host, 0))
        if host in DEAD or t > DEADLINE:
            return None
        _next[host] = t + 1.05
    time.sleep(max(0, t - time.time()))
    if host in DEAD:
        return None
    try:
        data = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'image/*'}), timeout=15).read()
        _fail[host] = 0
        return data
    except urllib.error.HTTPError as ex:
        if ex.code in (429, 503):
            _fail[host] = _fail.get(host, 0) + 1
            with _lock:
                _next[host] = time.time() + 20
    except Exception:
        _fail[host] = _fail.get(host, 0) + 1
    if _fail.get(host, 0) >= 5:
        DEAD.add(host)
    return None


def urls(r):
    e, img = r[0], r[4]
    out = []
    if os.path.exists(f'img/{e}.webp'):
        out.append(f'img/{e}.webp')  # allerede hentet av katalog.py
    if img:
        out.append('https://' + img)
    if e.isdigit() and len(e) >= 8:
        out += [f'https://bilder.ngdata.no/{e}/kmh/large.jpg', f'https://bilder.ngdata.no/{e}/meny/large.jpg',
                f'https://bilder.ngdata.no/{e}/kiwi/large.jpg']
    return out

def make(r):
    e = r[0]
    path = f'thumbs/{e}.webp'
    if os.path.exists(path):
        return 'har'
    for u in urls(r):
        try:
            data = hent(u) if u.startswith('https://') else open(u, 'rb').read()
            if not data:
                continue
            im = Image.open(io.BytesIO(data))
            im = im.convert('RGBA')
            bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im).convert('RGB')
            if max(ImageStat.Stat(im.convert('L')).stddev[0], 0) < 6:
                continue  # nesten ensfarget: tomt/plassholder
            if er_plassholder(im):
                continue
            im.thumbnail((SIZE, SIZE))
            buf = io.BytesIO()
            im.save(buf, 'WEBP', quality=Q, method=4)
            data = buf.getvalue()
            if hashlib.md5(data).hexdigest() in BAD:
                continue  # kjent generisk bilde
            open(path, 'wb').write(data)
            return 'ny'
        except Exception:
            continue
    return 'mangler'

def main():
    d = json.load(open('alle.json', encoding='utf-8'))
    rows = [r for r in d['p'] if r[0].isdigit()]
    rows.sort(key=lambda r: (not os.path.exists(f'img/{r[0]}.webp'), not r[4], -len(r[6])))
    stats = {}
    with cf.ThreadPoolExecutor(16) as ex:
        for res in ex.map(make, rows):
            stats[res] = stats.get(res, 0) + 1
    # generiske bilder: samme bilde på mer enn 3 ulike varer -> slett, husk og prøv neste kilde
    for rnd in range(3):
        by = collections.defaultdict(list)
        for f in os.listdir('thumbs'):
            if f.endswith('.webp'):
                by[hashlib.md5(open('thumbs/' + f, 'rb').read()).hexdigest()].append(f[:-5])
        bad_now = {h: v for h, v in by.items() if len(v) > 3}
        # også nesten tomme bilder fra tidligere kjøringer
        for f in os.listdir('thumbs'):
            if f.endswith('.webp'):
                try:
                    if ImageStat.Stat(Image.open('thumbs/' + f).convert('L')).stddev[0] < 6:
                        bad_now.setdefault('tom:' + f, []).append(f[:-5])
                except Exception:
                    bad_now.setdefault('feil:' + f, []).append(f[:-5])
        if not bad_now:
            break
        redo = set()
        for h, v in bad_now.items():
            if not h.startswith(('tom:', 'feil:')):
                BAD.add(h)
            for e in v:
                if os.path.exists(f'thumbs/{e}.webp'):
                    os.remove(f'thumbs/{e}.webp')
                redo.add(e)
        stats[f'fjernet runde {rnd + 1}'] = len(redo)
        with cf.ThreadPoolExecutor(16) as ex:
            for res in ex.map(make, [r for r in rows if r[0] in redo]):
                stats[f'{res} runde {rnd + 1}'] = stats.get(f'{res} runde {rnd + 1}', 0) + 1
    json.dump(sorted(BAD), open('thumbs/bad.json', 'w'))
    have = sorted(f[:-5] for f in os.listdir('thumbs') if f.endswith('.webp'))
    want = {r[0] for r in rows}
    have = [e for e in have if e in want]
    packs = {}
    for e in have:
        packs.setdefault(int(e) % SHARDS, {})[e] = base64.b64encode(open(f'thumbs/{e}.webp', 'rb').read()).decode()
    for n in range(SHARDS):
        json.dump(packs.get(n, {}), open(f'thumbs/pack/{n:02d}.json', 'w'), separators=(',', ':'))
    json.dump({'n': SHARDS, 'e': have}, open('thumbs/index.json', 'w'), separators=(',', ':'))
    print('verter nede:', sorted(DEAD), 'bilder:', stats, 'i bruk:', len(have))

if __name__ == '__main__':
    main()
