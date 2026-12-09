# Lager tilbud.json (ukens data) fra index.html – brukes av iPhone-appen
import re, json, sys
src = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/tilbud/index.html'
out = sys.argv[2] if len(sys.argv) > 2 else 'tilbud.json'
h = open(src, encoding='utf-8').read()
raw = re.search(r"const RAW=\(TB&&TB\.raw\)\|\|`(.*?)`;", h, re.S).group(1)
sek = float(re.search(r"const SEK_NOK=\(TB&&\+TB\.sekNok\)\|\|([\d.]+);", h).group(1))
until = re.search(r"const UNTIL=\(TB&&TB\.until\)\|\|(\{.*?\});", h).group(1)
until = json.loads(re.sub(r"(\w+):'([^']*)'", r'"\1":"\2"', until))
sub = re.search(r'<p class="sub" id="subTxt">(.*?)\n', h).group(1).replace('</p>', '')
valid = re.search(r'<p id="validTxt">(.*?)</p>', h).group(1)
wk = re.search(r'\(uke (\d+)\)', sub)
d = {"version": 1, "uke": int(wk.group(1)) if wk else None, "raw": raw, "sekNok": sek, "until": until,
     "subHtml": sub, "validHtml": valid, "imgBase": "https://teskeland.github.io/ukens-tilbud/img/"}
json.dump(d, open(out, 'w', encoding='utf-8'), ensure_ascii=False)
print(out, len(raw.splitlines()), 'rader', 'uke', d['uke'])
