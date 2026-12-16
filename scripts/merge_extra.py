"""Legger KIWI-lister og Open Prices inn i eksisterende alle.json uten å bruke Kassalapp-kall."""
import json, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import kassal as K

d = json.load(open('alle.json', encoding='utf-8'))
S = d['s']
prods, prices = {}, {}
for e, n, b, k, i, c, ps in d['p']:
    if e.startswith('oda-'):
        continue
    prods[e] = {'n': n, 'b': b, 'k': k, 'i': i, 'c': c}
    prices[e] = {S[x[0]]: [x[1], x[2]] for x in ps}
print('KIWI:', K.merge_kiwi(prods, prices))
print('Open Prices:', K.merge_openprices(prods, prices))
import extra
print('Oda (extra.json):', extra.merge(prods, prices))
stores = sorted({s for v in prices.values() for s in v})
si = {s: n for n, s in enumerate(stores)}
rows = [[e, p['n'], p['b'], p['k'], p['i'], p['c'], [[si[s], x[0], x[1]] for s, x in sorted(prices.get(e, {}).items(), key=lambda t: t[1][0])]]
        for e, p in prods.items() if prices.get(e)]
rows.sort(key=lambda r: r[1].lower())
d.update({'s': stores, 'p': rows})
json.dump(d, open('alle.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(rows), 'varer, butikker', stores)
