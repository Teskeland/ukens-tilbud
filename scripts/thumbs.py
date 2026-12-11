"""Laster ned produktbilder for alle varer i alle.json, lager små WebP-bilder (thumbs/{ean}.webp)
og pakker dem i thumbs/pack/NN.json (base64) for Claude-versjonen, som ikke kan hente bilder fra andre nettsider."""
import json, os, io, base64, concurrent.futures as cf, urllib.request
from PIL import Image

UA = 'Mozilla/5.0 (compatible; MinHandleliste/1.0; +https://github.com/Teskeland/ukens-tilbud)'
SIZE, Q, SHARDS = 140, 62, 64
os.makedirs('thumbs/pack', exist_ok=True)

def urls(r):
    e, img = r[0], r[4]
    out = []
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
            req = urllib.request.Request(u, headers={'User-Agent': UA, 'Accept': 'image/*'})
            data = urllib.request.urlopen(req, timeout=20).read()
            im = Image.open(io.BytesIO(data))
            im = im.convert('RGBA')
            bg = Image.new('RGBA', im.size, (255, 255, 255, 255))
            im = Image.alpha_composite(bg, im).convert('RGB')
            im.thumbnail((SIZE, SIZE))
            im.save(path, 'WEBP', quality=Q, method=4)
            return 'ny'
        except Exception:
            continue
    return 'mangler'

def main():
    d = json.load(open('alle.json', encoding='utf-8'))
    rows = [r for r in d['p'] if r[0].isdigit()]
    stats = {}
    with cf.ThreadPoolExecutor(16) as ex:
        for res in ex.map(make, rows):
            stats[res] = stats.get(res, 0) + 1
    have = sorted(f[:-5] for f in os.listdir('thumbs') if f.endswith('.webp'))
    want = {r[0] for r in rows}
    have = [e for e in have if e in want]
    packs = {}
    for e in have:
        packs.setdefault(int(e) % SHARDS, {})[e] = base64.b64encode(open(f'thumbs/{e}.webp', 'rb').read()).decode()
    for n in range(SHARDS):
        json.dump(packs.get(n, {}), open(f'thumbs/pack/{n:02d}.json', 'w'), separators=(',', ':'))
    json.dump({'n': SHARDS, 'e': have}, open('thumbs/index.json', 'w'), separators=(',', ':'))
    print('bilder:', stats, 'i bruk:', len(have))

if __name__ == '__main__':
    main()
