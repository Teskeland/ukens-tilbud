import json, os, urllib.request, urllib.parse
KEY=os.environ['KASSALAPP_API_KEY'].strip();B='https://kassal.app/api/v1';out={}
def g(path,body=None):
    r=urllib.request.Request(B+path,data=json.dumps(body).encode() if body else None,method='POST' if body else 'GET',headers={'Authorization':'Bearer '+KEY,'Accept':'application/json','Content-Type':'application/json'})
    try:
        with urllib.request.urlopen(r,timeout=60) as x: return json.load(x)
    except urllib.error.HTTPError as e: return {'error':e.code,'body':e.read()[:300].decode('utf8','replace')}
def slim(r):
    if 'data' not in r: return r
    d=r['data'];d=d if isinstance(d,list) else [d]
    return {'n':len(d),'meta':r.get('meta'),'items':[{k:(v if k!='store' else (v or {}).get('code')) for k,v in p.items() if k in('name','ean','current_price','store','updated_at','category','products')} | ({'stores':[(s.get('store'),s.get('current_price'),s.get('last_checked')) for s in p.get('stores',[])]} if p.get('stores') else {}) for p in d][:20]}
out['search_grandiosa']=slim(g('/products?'+urllib.parse.urlencode({'search':'grandiosa','size':20})))
out['search_lettmelk']=slim(g('/products?'+urllib.parse.urlencode({'search':'tine lettmelk','size':20})))
out['ean_grandiosa']=g('/products/ean/7039010019743')
if isinstance(out['ean_grandiosa'].get('data'),dict):
    dd=out['ean_grandiosa']['data'];out['ean_grandiosa']={'name':dd.get('name'),'products':[((p.get('store') or {}).get('code'),p.get('current_price'),p.get('updated_at')) for p in dd.get('products',[])]}
out['bulk_grandiosa']=g('/products/prices-bulk',{'eans':['7039010019743','7038010009457'],'days':90})
for x in out['bulk_grandiosa'].get('data',[]): x.pop('price_history',None)
out['cat_pizza']=slim(g('/products?'+urllib.parse.urlencode({'category':'Pizza','size':5,'unique':1})))
out['sort_price']=slim(g('/products?'+urllib.parse.urlencode({'size':5,'unique':1,'sort':'name_asc','page':300})))
json.dump(out,open('probe.json','w'),ensure_ascii=False,indent=1)
