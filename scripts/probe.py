import json, os, urllib.request, urllib.parse
KEY=os.environ['KASSALAPP_API_KEY'].strip();out={}
for q in ['groveste','våre groveste','groveste grovbrød']:
    r=urllib.request.Request('https://kassal.app/api/v1/products?'+urllib.parse.urlencode({'search':q,'size':50}),headers={'Authorization':'Bearer '+KEY,'Accept':'application/json'})
    try:
        d=json.load(urllib.request.urlopen(r,timeout=60))
        out[q]=[(p.get('name'),p.get('ean'),(p.get('store') or {}).get('code'),p.get('current_price'),(p.get('updated_at') or '')[:10],p.get('image')) for p in d.get('data',[])]
    except Exception as e: out[q]=str(e)
json.dump(out,open('probe.json','w'),ensure_ascii=False,indent=1)
