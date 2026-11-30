"""Rodada 6: confere as resoluções N7 do boletim com o texto já existente no acervo (art. 1º)."""
import json, csv, re, unicodedata, os, glob, sys
csv.field_size_limit(10**9)
REPO = sys.argv[1] if len(sys.argv) > 1 else '/home/claude/farol-normativo'
W = os.path.dirname(os.path.abspath(__file__)) if len(sys.argv) < 3 else sys.argv[2]
idx = {os.path.basename(p)[:-3]: p for p in glob.glob(f'{REPO}/textos/**/*.md', recursive=True)}
NOS = {r['id']: r for r in csv.DictReader(open(f'{REPO}/base/nos.csv', encoding='utf-8'))}
R = json.load(open(f'{W}/r6_candidatos.json', encoding='utf-8'))
n = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
out = []
for a in R:
    if a['nivel'] != 'N7' or not a['status_base'].startswith('texto'): continue
    p = idx.get(a['id'])
    if not p: continue
    t = n(open(p, encoding='utf-8').read())
    m = re.search(r'Art\.?\s*1\S*\s*(.{40,300})', a['texto'], re.S)
    frag = n(m.group(1) if m else a['texto'][200:400])
    a['confere'] = 'sim' if any(frag[i:i + 25] in t for i in range(0, max(1, len(frag) - 25), 15)) else 'não'
    if a['confere'] == 'não':
        out.append(dict(id=a['id'], boletim=a['boletim'], ementa_bs=a['ementa'][:110], ementa_base=NOS[a['id']]['ementa'][:110]))
json.dump(R, open(f'{W}/r6_candidatos.json', 'w', encoding='utf-8'), ensure_ascii=False)
json.dump(out, open(f'{W}/r6_conferencia_n7.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('confere', sum(1 for a in R if a.get('confere') == 'sim'), 'diverge', len(out))
for o in out: print(o)
