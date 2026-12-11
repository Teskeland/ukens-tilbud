"""Henter norske priser fra Open Prices (Open Food Facts, åpne data under ODbL) og skriver openprices.json.
Prisene er registrert av folk fra kvitteringer og prislapper i butikk, også REMA 1000, KIWI og Extra."""
import json, time, datetime, urllib.request, urllib.parse

API = 'https://prices.openfoodfacts.org/api/v1/prices'
UA = 'MinHandleliste/1.0 (+https://github.com/Teskeland/ukens-tilbud)'
DAYS = 150

def get(params):
    r = urllib.request.Request(API + '?' + urllib.parse.urlencode(params), headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(r, timeout=90) as res:
        return json.load(res)

def main():
    since = (datetime.date.today() - datetime.timedelta(days=DAYS)).isoformat()
    rows, page, pages, errors = [], 1, 1, []
    while page <= min(pages, 120):
        try:
            d = get({'currency': 'NOK', 'type': 'PRODUCT', 'date__gte': since, 'size': 100, 'page': page, 'order_by': '-date'})
        except Exception as e:
            errors.append(f'side {page}: {type(e).__name__} {getattr(e, "code", "")}')
            if len(errors) > 5:
                break
            time.sleep(10)
            continue
        pages = d.get('pages') or 1
        for it in d.get('items') or []:
            code = str(it.get('product_code') or '').strip()
            loc = it.get('location') or {}
            prod = it.get('product') or {}
            if not code.isdigit() or not it.get('price'):
                continue
            if (loc.get('osm_address_country_code') or 'NO') != 'NO':
                continue
            name = (prod.get('product_name') or it.get('product_name') or '').strip()
            rows.append({
                'e': code, 'p': float(it['price']), 'd': it.get('date') or '',
                'disc': bool(it.get('price_is_discounted')),
                'shop': ' '.join(x for x in [loc.get('osm_name') or '', loc.get('osm_brand') or ''] if x),
                'city': loc.get('osm_address_city') or '',
                'n': name, 'b': (prod.get('brands') or '').split(',')[0].strip(),
                'k': (prod.get('quantity') or '').strip()[:20],
                'i': (prod.get('image_url') or '').replace('https://', ''),
            })
        page += 1
        time.sleep(1)
    json.dump({'t': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='minutes'), 'since': since,
               'pages': pages, 'errors': errors, 'rows': rows},
              open('openprices.json', 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print(f'Open Prices: {len(rows)} priser siden {since}, {page - 1} sider av {pages}, feil {errors}')

if __name__ == '__main__':
    main()
