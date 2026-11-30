"""D111 (30/11/2026): reorganiza N9–N13 pela estrutura da administração superior e setorial (Estatuto, arts. 11–65).
Aplica `farol.rotulos.nivel_ufpb` a base/nos.csv e à linha `nivel:` do cabeçalho de cada texto; grava o
controle em base/controles/niveis_d111.json. Idempotente: pode ser rodado de novo depois de cada rodada."""
import csv, json, os, re, sys, collections
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, REPO)
from farol.rotulos import nivel_ufpb
csv.field_size_limit(10**9)
p = f"{REPO}/base/nos.csv"
N = list(csv.DictReader(open(p, encoding="utf-8")))
cols = list(N[0].keys())
mud = collections.Counter(); lista = []
for r in N:
    nv = nivel_ufpb(r["id"], r["nivel"])
    if nv != r["nivel"]:
        mud[f"{r['nivel']} → {nv}"] += 1; lista.append([r["id"], r["nivel"], nv]); r["nivel"] = nv
        t = r.get("texto_acervo") or ""
        cand = [f"{REPO}/{t}"] if t and os.path.exists(f"{REPO}/{t}") else []
        if not cand:
            import glob
            cand = glob.glob(f"{REPO}/textos/**/{r['id']}.md", recursive=True)
        for f in cand:
            s = open(f, encoding="utf-8").read()
            s2 = re.sub(r"(?m)^nivel: .*$", f"nivel: {nv}", s, count=1)
            if s2 != s: open(f, "w", encoding="utf-8", newline="\n").write(s2)
with open(p, "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=cols, lineterminator="\r\n"); w.writeheader(); w.writerows(N)
os.makedirs(f"{REPO}/base/controles", exist_ok=True)
json.dump({"decisao": "D111", "mudancas": dict(mud), "normas": lista}, open(f"{REPO}/base/controles/niveis_d111.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(dict(mud))
print(dict(collections.Counter(r["nivel"] for r in N)))
