"""Rodada 6: gera base/boletins/inventario_boletins.csv (702 edições, situação do download e SHA-256)."""
import csv, os, glob, re, sys
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bs"
inv = list(csv.DictReader(open(f"{W}/inventario_boletins_sipac.csv", encoding="utf-8"), delimiter=";"))
sig = {}
for ln in open(f"{W}/mapa_boletins_sigarq.txt", encoding="utf-8").read().splitlines()[1:]:
    p = ln.split("|")
    if len(p) == 4: sig[p[0]] = "https://sig-arq.ufpb.br" + p[3]
porna = {r["numero_ano"]: r["idBoletim"] for r in inv}
have = {}
for f in glob.glob(f"{W}/txt/*.txt"):
    b = os.path.basename(f)[:-4]
    if b.startswith("bs_"): have[str(int(b[3:7]))] = b + ".pdf"
    m = re.match(r"legado_BS_(\d+?)(\d{4})$", b)
    if m and porna.get(f"{int(m.group(1))}/{m.group(2)}"): have.setdefault(porna[f"{int(m.group(1))}/{m.group(2)}"], b + ".pdf")
sha = {}
for ln in open(f"{W}/txt/_sha256_originais.txt", encoding="utf-8"):
    h, fn = ln.split(None, 1); sha[fn.strip().lstrip("*")] = h
os.makedirs(f"{REPO}/base/boletins", exist_ok=True)
with open(f"{REPO}/base/boletins/inventario_boletins.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["idBoletim", "numero_ano", "data_publicacao", "arquivo_sipac", "fonte_sipac", "arquivo_sigarq", "arquivo_local", "sha256", "situacao"])
    for r in sorted(inv, key=lambda r: int(r["idBoletim"])):
        i = r["idBoletim"]; a = have.get(i, "")
        w.writerow([i, r["numero_ano"], r["data_publicacao"], r["arquivo"], f"https://sipac.ufpb.br/public/baixarBoletim.do?publico=true&idBoletim={i}",
                    sig.get(i, ""), ("originais_boletins/" + a) if a else "", sha.get(a, ""), "texto extraído (Rodada 6)" if a else "não baixado"])
print(len(inv), "boletins;", len(have), "com texto")
