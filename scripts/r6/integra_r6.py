"""Rodada 6 (Boletins de Serviço): incorpora à base os atos selecionados dos Boletins de Serviço da UFPB.

Entradas (pasta W): r6_candidatos.json (saída de divide.py + r6_ids.py + r6_seleciona.py), r6_ajustes.json,
inventario_boletins_sipac.csv, mapa_boletins_sigarq.txt, txt/_sha256_originais.txt.
Aplica diretamente em base/ e textos/ do repositório (git mostra a diferença).
"""
import csv, io, json, os, re, sys, collections, unicodedata
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from extrator import extrai
csv.field_size_limit(10**9)

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
W = sys.argv[1] if len(sys.argv) > 1 else "/home/claude/bs"
HOJE = "2026-11-30"
NFC = lambda s: unicodedata.normalize("NFC", s)

N = {r["id"]: r for r in csv.DictReader(open(f"{REPO}/base/nos.csv", encoding="utf-8"))}
COLS_N = list(next(iter(N.values())).keys())
A = list(csv.DictReader(io.StringIO(open(f"{REPO}/base/arestas.csv", encoding="utf-8").read().replace("\x00", ""))))
COLS_A = list(A[0].keys())
CTRL = collections.Counter()

R = json.load(open(f"{W}/r6_candidatos.json", encoding="utf-8"))
AJ = json.load(open(f"{W}/r6_ajustes.json", encoding="utf-8"))
INV = {r["idBoletim"]: r for r in csv.DictReader(open(f"{W}/inventario_boletins_sipac.csv", encoding="utf-8"), delimiter=";")}
SIGARQ = {}
for ln in open(f"{W}/mapa_boletins_sigarq.txt", encoding="utf-8").read().splitlines()[1:]:
    p = ln.split("|")
    if len(p) == 4:
        SIGARQ[p[0]] = "https://sig-arq.ufpb.br" + p[3]
SHA = {}
for ln in open(f"{W}/txt/_sha256_originais.txt", encoding="utf-8"):
    h, f = ln.split(None, 1)
    SHA[f.strip().lstrip("*")] = h


def url_bs(idb):
    return f"https://sipac.ufpb.br/public/baixarBoletim.do?publico=true&idBoletim={idb}"


def nivel_de(i):
    if i == "BR-CF-1988" or i.startswith("BR-EC-"): return "N1"
    if re.match(r"BR-(LEI|LC|DL|MP)-", i): return "N2"
    if i.startswith("BR-DEC-"): return "N3"
    if i.startswith("BR-") or i.startswith("PB-"): return "N4"
    if re.match(r"UFPB-(CONSEPE|CONSUNI|CURADOR)-RES-", i): return "N7"
    if i.startswith("UFPB-REGIMENTO-"): return "N8"
    if i.startswith("UFPB-"):
        from farol.rotulos import nivel_ufpb  # D111
        return nivel_ufpb(i, "N12")
    return "?"


def novo_no(i, **kw):
    x = {c: "" for c in COLS_N}; x["id"] = i
    x.update({k: v for k, v in kw.items() if k in COLS_N}); return x


def junta_obs(x, s):
    x["obs"] = (x.get("obs", "") + " | " + s).strip(" |")


# trechos de cabeçalho de seção do boletim que sobram no fim do recorte de um ato
CAUDA = re.compile(r"^\s*(?:P[ÁA]GINA\s+\d+|UNIVERSIDADE FEDERAL DA PARA[IÍ]BA|[A-Z]{2,10}(?:\s*/\s*[A-Z]{2,10})*\s*/\s*UFPB|"
                   r"PORTARIAS?\s+D[AOE]S?\b.*|RESOLU[ÇC][ÕO]ES\s+D[AOE]\b.*|PREFEITURA UNIVERSIT[ÁA]RIA|REITORIA|EDITAIS?|\d{2}/\d{2}/\d{4})\s*$")


def limpa(t):
    ls = t.rstrip().split("\n")
    while ls and (not ls[-1].strip() or CAUDA.match(ls[-1])):
        ls.pop()
    t = "\n".join(ls)
    t = re.sub(r"\n{3,}", "\n\n", t)
    return t.strip()


EMENTA_RE = re.compile(r"^\s*((?:Disp[õo]e|Estabelece|Regulamenta|Disciplina|Institui|Altera|Aprova|Cria|Instrui|Regula|Normatiza|Define|Autoriza|Fixa|Orienta|Concede|Suspende|Delega|Subdelega)\b[\s\S]{10,700}?)\n\s*(?:O|A)\s+(?:MAGN[ÍI]FIC[OA]\s+|SENHORA?\s+)?(?:REITOR|PR[ÓO]-REITOR|DIRETOR|CONSELHO|COLEGIADO|PRESIDENTE|SUPERINTENDENTE|PREFEITO|COORDENADOR|CHEFE)", re.I)

MESES = {m: k for k, m in enumerate("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split(), 1)}
MESES["marco"] = 3
DATA_RE = re.compile(r"\b(\d{1,2})[º°o]?\s*(?:de\s+)?(" + "|".join(MESES) + r"|agoso)\s+(?:de\s+)?(\d{4})", re.I)


def data_ato(cab, texto, ano):
    """Data do ato: a do cabeçalho; senão a do fecho ('João Pessoa, …') com o ano do número; senão o ano."""
    def conv(m):
        mes = m.group(2).lower().replace("agoso", "agosto")
        return f"{int(m.group(3)):04d}-{MESES[mes]:02d}-{int(m.group(1)):02d}"
    m = DATA_RE.search(cab)
    if m and m.group(3) == ano: return conv(m)
    fechos = [m for m in re.finditer(r"(?:Jo[ãa]o\s+Pessoa|Bananeiras|Areia|Rio\s+Tinto|Mamanguape|em)[^\n]{0,40}?" + DATA_RE.pattern, texto, re.I)]
    for m in reversed(fechos):
        if m.group(3) == ano: return f"{int(m.group(3)):04d}-{MESES[m.group(2).lower().replace('agoso','agosto')]:02d}-{int(m.group(1)):02d}"
    return ano


DESTINOS = AJ.get("destinos", {})
SIGLA_ORG = [("GR", r"\bGR\b|REITORIA|R/GR"), ("PRG", r"\bPRG\b"), ("PRPG", r"\bPRPG\b"), ("PROGEP", r"\bPROGEP\b"), ("PRAPE", r"\bPRAPE\b"),
             ("PROPLAN", r"\bPROPLAN\b"), ("PROPESQ", r"\bPROPESQ\b"), ("PROEX", r"\bPROEX\b|\bPRAC\b"), ("CCHSA", r"\bCCHSA\b|\bGD\b"), ("CI", r"\bCI\b")]
REL_RE = re.compile(r"(?:(Revog\w*|Retific\w*|Alter\w*)\s+(?:a|as|o)?\s*|(?:Fica|Ficam)\s+(revogad\w+)\s+(?:a|as)\s+|(Revoga(?:m)?-se)\s+(?:a|as)\s+)"
                    r"(Portaria|Instru[çc][ãa]o\s+Normativa)s?\s*(?:[A-Z]{2,6}(?:/[A-Z])?\s*)?(?:n\s*[º°o.]*\s*)?(?:Portaria\s+n\s*[º°o.]*\s*)?(\d{1,4})\s*((?:/\s*[A-Za-z]+\s*)*(?:/\s*\d{4})?[^,;\n]{0,40}?)"
                    r"(?:,?\s*(?:de|em)\s+\d{1,2}[º°]?\s+de\s+\w+\s+de\s+(\d{4}))?", re.I)


def num_ano(i):
    m = re.search(r"-0*(\d+)-(\d{4}|\?)$", i)
    return (int(m.group(1)), m.group(2)) if m else (None, None)


def remapeia(origem, destino):
    for k in (f"{destino}|{origem}", destino):
        if k in DESTINOS:
            return DESTINOS[k][0], DESTINOS[k][1]
    m = re.match(r"BR-IN-PRG-(\d+)-(\d{4})$", destino)
    if m:
        return f"UFPB-PRG-IN-{int(m.group(1)):02d}-{m.group(2)}", "instrução normativa da PRG"
    m = re.match(r"BR-IN-([A-Z]+)-(\d+)-(\d{4})$", destino)
    if m:
        return f"BR-{m.group(1)}-IN-{m.group(2)}-{m.group(3)}", "padrão de ID das instruções normativas (D91)"
    return destino, ""


def autorreferencia(origem, destino):
    if destino == origem or f"{destino}|{origem}" in AJ.get("autorreferencias", {}): return True
    no, ao = num_ano(origem); nd, ad = num_ano(destino)
    if no is None or nd is None or no != nd or ao != ad: return False
    fam = lambda i: "RES" if "-RES-" in i else "IN" if "-IN-" in i else "PORT" if "-PORT-" in i else ""
    return fam(origem) == fam(destino) and (destino.startswith(("BR-?", "BR-IN-", "OUTRO-", "UFPB-UNID-")) or destino.split("-")[1] == origem.split("-")[1])


def complementares(i, org, texto):
    """Revogação, retificação e alteração de portarias e instruções normativas da UFPB, que o extrator das resoluções não lê."""
    out = []
    ano_o = i[-4:]
    for m in REL_RE.finditer(texto):
        verbo = (m.group(1) or m.group(2) or m.group(3) or "").lower()
        if re.search(r"Onde\s+se\s+l[êe]|Leia-se|passa(?:m)?\s+a\s+vigorar|nova\s+reda[çc][ãa]o", texto[max(0, m.start() - 600):m.start()], re.I):
            continue  # texto transcrito de outro ato (retificação ou nova redação)
        tipo_n = "IN" if m.group(4).lower().startswith("instru") else "PORT"
        num, suf, ano_d = int(m.group(5)), m.group(6) or "", m.group(7)
        ma = re.search(r"/\s*(\d{4})", suf)
        ano = ma.group(1) if ma else ano_d
        if not ano: continue
        if re.search(r"MEC|\bME\b|SGP|SEDGG|MPDG|MCTIC|CAPES|SESU|AGU|Minist", suf + texto[m.end():m.end() + 40]): continue
        o = next((k for k, p in SIGLA_ORG if re.search(p, suf)), org if org not in ("CONSEPE", "CONSUNI", "CURADOR") else "GR")
        d = f"UFPB-{o}-{tipo_n}-{num:02d}-{ano}"
        if d == i or autorreferencia(i, d): continue
        if int(ano) > int(ano_o): continue
        tp = "REVOGA (total)" if verbo.startswith("revog") else "ALTERA"
        ls = texto.rfind("\nArt", 0, m.start())
        ma2 = re.match(r"\nArt(?:igo)?\.?\s*(\d+)", texto[ls:ls + 20]) if ls >= 0 else None
        disp = f"art. {ma2.group(1)}º" if ma2 else "norma inteira"
        frase = re.sub(r"\s+", " ", texto[max(0, m.start() - 20):m.end() + 160])
        extras = []
        if tp.startswith("REVOGA"):
            frase_toda = texto[m.end():m.end() + 400].split(".\n")[0]
            for m2 in re.finditer(r"(?:,|\be)\s+(?:a|as)\s+(Portaria|Instru[çc][ãa]o\s+Normativa)\s*(?:[A-Z]{2,6}(?:/[A-Z])?\s*)?(?:n\s*[º°o.]*\s*)?(\d{1,4})\s*((?:/\s*[A-Za-z]+\s*)*(?:/\s*\d{4})?)(?:,?\s*(?:de|em)\s+\d{1,2}[º°]?\s+de\s+\w+\s+de\s+(\d{4}))?", frase_toda, re.I):
                ma3 = re.search(r"/\s*(\d{4})", m2.group(3) or ""); ano3 = ma3.group(1) if ma3 else m2.group(4)
                if not ano3: continue
                t3 = "IN" if m2.group(1).lower().startswith("instru") else "PORT"
                o3 = next((k for k, p in SIGLA_ORG if re.search(p, m2.group(3) or "")), org if org not in ("CONSEPE", "CONSUNI", "CURADOR") else "GR")
                extras.append(f"UFPB-{o3}-{t3}-{int(m2.group(2)):02d}-{ano3}")
        for d_ in [d] + extras:
          if d_ != i and not autorreferencia(i, d_):
            out.append(dict(destino=d_, tipo=tp, disp_origem=disp, disp_destino="norma inteira", natureza="", confianca="média", parte="dispositivo",
                        citacao=re.sub(r"\s+", " ", m.group(0)[len(m.group(1) or "") if m.group(1) else 0:]).strip()[:120], trecho=frase[:600],
                        obs="extração complementar da Rodada 6 (revogação, retificação ou alteração entre atos de unidade)"))
    return out


# ------------------------------------------------------------------ 1. seleção final
pend = AJ.get("pendentes", {})
sel = {}
for a in R:
    dec, idn, mot = a["decisao"], a["id"], a["motivo"]
    if dec == "pendente":
        for k, (d2, i2, m2) in pend.items():
            b, cab = k.split("|", 1)
            if a["boletim"] == b and a["cabecalho"].startswith(cab):
                dec, idn, mot = d2, i2, m2 + " (revisão manual)"
                break
    if idn in AJ.get("incluir", {}):
        dec, mot = "incluir", AJ["incluir"][idn]
    if idn in AJ.get("renomear", {}):
        idn, nota = AJ["renomear"][idn]
        mot = mot + f" (ID corrigido na revisão manual: {nota})"
    if idn in AJ.get("excluir", {}):
        dec, mot = "excluir", AJ["excluir"][idn] or mot
    a["decisao"], a["id"], a["motivo"] = dec, idn, mot
    if dec in ("incluir", "texto do boletim") and idn:
        # mesmo ID publicado mais de uma vez: fica a publicação com texto mais longo
        if idn not in sel or len(a["texto"]) > len(sel[idn]["texto"]):
            sel[idn] = a

# ------------------------------------------------------------------ 2. nós, textos e relações
TIPO = {"RES": "Resolução", "PORT": "Portaria", "IN": "Instrução Normativa"}
inv_ids = set(N) | set(sel)
novas, TXT, NOVOS = [], {}, {}
for i, a in sel.items():
    m = re.match(r"UFPB-(.+)-(RES|PORT|IN)-0*(\d+)-(\d{4})$", i)
    org, tp, num, ano = m.groups()
    arq = a["arquivo"].replace(".txt", ".pdf")
    idb = a["idBoletim"]
    bs = INV.get(idb, {})
    texto = limpa(NFC(a["texto"]))
    cab = re.sub(r"\s+", " ", a["cabecalho"]).strip()
    corpo = f"{cab}\n\n{texto}"
    TXT[i] = corpo
    rr, info = extrai(corpo, i, org if org in ("CONSEPE", "CONSUNI", "CURADOR") else "UNID", inv_ids)
    texto_em = re.sub(r"^(?:.*(?:Protocolo|Documento|Assinado digitalmente|João Pessoa-PB).*\n)+", "", texto)
    me = EMENTA_RE.search(texto_em[:1500])
    ementa = re.sub(r"\s+", " ", me.group(1)).strip() if me else (info.get("ementa_texto") or "").strip()
    if not ementa:
        e = re.search(r"Art(?:igo)?\.?\s*1\s*[º°o]?\.?\s*[-–—.]?\s*(.{20,400}?(?:[.;](?=\s)|$))", texto, re.S)
        if e and re.match(r"\W*revog", e.group(1), re.I):
            e2 = re.search(r"Art(?:igo)?\.?\s*2\s*[º°o]?\.?\s*[-–—.]?\s*(.{20,400}?(?:[.;](?=\s)|$))", texto, re.S)
            if e2 and not re.match(r"\W*Esta\s+Portaria", e2.group(1), re.I):
                e = e2
        if not e:
            e = re.search(r"(?:RESOLVE|R\s*E\s*S\s*O\s*L\s*V\s*E|RESOLVEM)\s*:?\s*(?:\d\.\s*)?(.{20,400}?[.;])", texto, re.S)
        ementa = ("[descrição extraída do dispositivo] " + re.sub(r"\s+", " ", e.group(1)).strip()) if e else ""
    pub = f"Boletim de Serviço da UFPB nº {bs.get('numero_ano', a['boletim'])}, de {bs.get('data_publicacao', a['data_boletim'])}"
    data = data_ato(cab, texto, ano)
    campos = dict(tipo=TIPO[tp], orgao=org, numero=f"{int(num):02d}/{ano}", data=data, ementa=ementa[:600], nivel=a["nivel"] if a["nivel"] != "N10" or tp != "RES" else "N9",
                  status_coleta="texto integral (Boletim de Serviço — SIPAC)",
                  metodo_texto="camada de texto do PDF oficial do Boletim de Serviço (pdftotext); recorte do ato dentro da edição",
                  fonte=url_bs(idb), fonte_arquivo=SIGARQ.get(idb, url_bs(idb)), arquivo_local=f"originais_boletins/{arq}",
                  texto_acervo=(f"textos/{org}/{ano}/{i}.md" if a["nivel"] == "N7" else f"textos/UNIDADES/{i}.md"), data_coleta=HOJE)
    if i in N:
        x = N[i]
        antes = x["status_coleta"]
        if antes.startswith("texto") and a["decisao"] != "texto do boletim":
            CTRL["já tinha texto (não alterado)"] += 1; continue
        for k in ("status_coleta", "metodo_texto", "arquivo_local", "texto_acervo", "data_coleta"):
            x[k] = campos[k]
        if a["decisao"] == "texto do boletim":
            x["fonte_arquivo"] = campos["fonte_arquivo"]
            junta_obs(x, f"Rodada 6: o arquivo do SIGRH não serve ({antes}); texto lido na publicação oficial do {pub}")
            CTRL["N7 com texto do boletim (SIGRH defeituoso ou trocado)"] += 1
        else:
            for k in ("tipo", "orgao", "numero", "data", "ementa", "fonte", "fonte_arquivo", "nivel"):
                if not x.get(k) or k in ("fonte", "fonte_arquivo"):
                    x[k] = campos[k]
            junta_obs(x, f"Rodada 6: texto localizado no {pub}")
            CTRL["da fila — texto localizado no boletim"] += 1
    else:
        N[i] = novo_no(i, **campos, obs=f"Rodada 6: ato publicado no {pub}; incluído por {a['motivo']}")
        CTRL[f"novas normas {a['nivel']}"] += 1
    NOVOS[i] = dict(pub=pub, sha=SHA.get(arq, ""), arq=arq, idb=idb, epigrafe=cab)
    comp = complementares(i, org, corpo)
    rr2 = []
    for r in rr:
        if r.get("parte") in ("citação indireta", "anotação de consolidação"):
            continue
        nd_, nota = remapeia(i, r["destino"])
        if nd_ != r["destino"]:
            r["obs"] = (r.get("obs", "") + f" destino reidentificado {r['destino']} → {nd_} ({nota})").strip(); r["destino"] = nd_; CTRL["citações reidentificadas"] += 1
        if autorreferencia(i, r["destino"]):
            CTRL["autorreferências descartadas (cabeçalho do próprio ato)"] += 1; continue
        rr2.append(r)
    for c in comp:
        par = [r for r in rr2 if r["destino"] == c["destino"] and r["tipo"] in ("REMETE A", "FUNDAMENTA-SE EM")]
        if par:
            par[0]["tipo"] = c["tipo"]; par[0]["obs"] = (par[0].get("obs", "") + " tipo corrigido pela " + c["obs"]).strip(); CTRL["relações com tipo corrigido (complementar)"] += 1
        elif not any(r["destino"] == c["destino"] and r["tipo"] == c["tipo"] for r in rr2):
            rr2.append(c); CTRL["relações complementares novas"] += 1
    for r in rr2:
        if r["tipo"] == "REVOGA (total)" and re.search(r"revogad[oa]s?\s+(?:o|a|os|as)\s+(?:Anexo|art|§|inciso|par[áa]grafo|al[íi]nea|cap[íi]tulo)", r.get("trecho") or "", re.I):
            r["tipo"] = "REVOGA (parcial)"; r["obs"] = (r.get("obs", "") + " revogação de anexo ou dispositivo, não da norma inteira").strip(); CTRL["revogações totais corrigidas para parciais"] += 1
        if r["tipo"] in ("ALTERA", "REVOGA (total)", "REVOGA (parcial)") and not r["destino"].startswith("UFPB-"):
            r["tipo"] = "REMETE A"; r["obs"] = (r.get("obs", "") + " bloqueio hierárquico: ato da UFPB não altera norma externa").strip()
        nd, no = nivel_de(r["destino"]), N[i]["nivel"]
        if r["tipo"] in ("ALTERA", "REVOGA (total)", "REVOGA (parcial)") and nd[1:].isdigit() and int(nd[1:]) < int(no[1:]):
            r["tipo"] = "REMETE A"; r["obs"] = (r.get("obs", "") + " bloqueio hierárquico: norma inferior não altera superior").strip()
        novas.append(dict(origem=i, disp_origem=r.get("disp_origem") or "norma inteira", destino=r["destino"], disp_destino=r.get("disp_destino") or "norma inteira",
                          tipo=r["tipo"], natureza=r.get("natureza", ""), inicio_efeito=N[i]["data"][:10], fim_efeito="", ressalva="",
                          base="texto (Boletim de Serviço)", confianca=r.get("confianca", ""), evidencias="1", parte=r.get("parte", ""),
                          fonte_texto=N[i]["metodo_texto"], citacao=r.get("citacao", ""), trecho=(r.get("trecho") or "")[:600],
                          obs=("Rodada 6 " + (r.get("obs") or r.get("nota") or "")).strip()))

# arestas antigas que tinham como origem um N7 cujo texto do SIGRH era de outra norma não existem (não foram atribuídas); só acrescenta
chave = lambda a: (a["origem"], a["disp_origem"], a["destino"], a["disp_destino"], a["tipo"])
exist = {chave(a) for a in A}
for a in novas:
    if chave(a) in exist:
        CTRL["arestas repetidas descartadas"] += 1; continue
    exist.add(chave(a)); A.append({c: a.get(c, "") for c in COLS_A}); CTRL["arestas novas"] += 1
    d = a["destino"]
    if d not in N:
        mun = AJ.get("municipais", {}).get(d)
        N[d] = novo_no(d, nivel=nivel_de(d), status_coleta=("citada — norma estadual ou municipal, fora da fonte federal (Rodada 6)" if mun else "citada — a coletar"),
                       obs="citada em ato publicado no Boletim de Serviço (Rodada 6); texto ainda não coletado" + (f" | {mun}" if mun else ""))
        CTRL["normas citadas novas (fila)"] += 1

# vigência: revogações expressas entre atos da rodada e normas sem texto anterior
for a in novas:
    if a["tipo"] == "REVOGA (total)" and a["destino"] in N and not a.get("natureza"):
        x = N[a["destino"]]
        if not x.get("situacao"):
            x["situacao"] = "revogada"; x["situacao_base"] = f"revogada por {a['origem']} ({a['disp_origem']}); texto lido na Rodada 6"
            CTRL["normas marcadas revogadas"] += 1

# ------------------------------------------------------------------ 3. conferência das N7 já existentes
conf = collections.defaultdict(list)
for a in R:
    if a["nivel"] == "N7" and a["decisao"] == "conferência" and a["id"] in N:
        conf[a["id"]].append(a)
for i, L in conf.items():
    ok = [a for a in L if a.get("confere") == "sim"]
    if ok:
        b = ok[0]
        junta_obs(N[i], f"Rodada 6: publicada também no Boletim de Serviço nº {b['boletim']} ({url_bs(b['idBoletim'])}); texto conferido")
        CTRL["N7 conferidas com o boletim"] += 1

for i, av in AJ.get("avisos", {}).items():
    if i in N: N[i]["aviso_texto"] = av

# ------------------------------------------------------------------ 4. grava base
with open(f"{REPO}/base/nos.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS_N, lineterminator="\r\n"); w.writeheader()
    for i in sorted(N): w.writerow({c: N[i].get(c, "") for c in COLS_N})
with open(f"{REPO}/base/arestas.csv", "w", encoding="utf-8", newline="") as f:
    w = csv.DictWriter(f, fieldnames=COLS_A, lineterminator="\r\n"); w.writeheader()
    for a in A: w.writerow(a)
with open(f"{REPO}/base/manifesto_originais.tsv", "a", encoding="utf-8", newline="") as f:
    for i, v in sorted(NOVOS.items()):
        f.write("\t".join([i, "", N[i]["orgao"], N[i]["numero"], N[i]["fonte_arquivo"], f"originais_boletins/{v['arq']}", "", v["sha"], "application/pdf"]) + "\n")

# ------------------------------------------------------------------ 5. Markdown de cada norma
entra, sai = collections.defaultdict(list), collections.defaultdict(list)
for a in A: entra[a["destino"]].append(a); sai[a["origem"]].append(a)
y = lambda v: '"' + (v or "").replace('"', "'").replace("\n", " ") + '"'
EST = ("ALTERA", "REVOGA (total)", "REVOGA (parcial)", "REGULAMENTA")
for i, v in NOVOS.items():
    x = N[i]; p = f"{REPO}/{x['texto_acervo']}"; os.makedirs(os.path.dirname(p), exist_ok=True)
    h = ["---", f"id: {i}", f"tipo: {y(x['tipo'])}", f"orgao: {y(x['orgao'])}", f"numero: {y(x['numero'])}", f"data: {y(x['data'])}", f"nivel: {x['nivel']}",
         f"situacao: {y(x['situacao'])}", f"situacao_base: {y(x['situacao_base'])}", f"ementa: {y(x['ementa'])}", f"fonte_oficial: {x['fonte']}",
         f"arquivo_local: {y(x['arquivo_local'])}", f"sha256: {v['sha']}", f"metodo_texto: {y(x['metodo_texto'])}",
         f"versao: {y('publicação no ' + v['pub'] + ' (recorte do ato dentro da edição)')}", f"data_coleta: {x['data_coleta']}", "---", ""]
    c = [f"# {v['epigrafe']}", ""]
    if x["ementa"]: c += [f"**Ementa:** {x['ementa']}", ""]
    c += [f"**Situação no acervo:** {x['situacao'] or 'sem alteração ou revogação registrada'}" + (f" — {x['situacao_base']}" if x["situacao_base"] else ""), ""]
    if x.get("aviso_texto"): c += [f"**Aviso sobre o texto:** {x['aviso_texto']}", ""]
    c += [f"**Publicação:** {v['pub']}", "", f"**Fonte oficial:** {x['fonte']} (arquivo: {x['fonte_arquivo']})", ""]
    ufpb = sorted({a["origem"] for a in entra[i] if a["origem"].startswith("UFPB-")})
    if ufpb: c += [f"**Normas da UFPB que a citam ({len(ufpb)}):** " + ", ".join(ufpb[:80]), ""]
    est = [a for a in sai[i] if a["tipo"] in EST and not a["natureza"]]
    if est: c += ["**Esta norma sobre outras:**", ""] + [f"- **{a['tipo']}** {a['destino']} ({a['disp_destino'][:120]}) — nesta norma: {a['disp_origem'][:60]}" for a in est[:60]] + [""]
    mud = [a for a in entra[i] if a["tipo"] in EST and not a["natureza"]]
    if mud: c += ["**Outras normas sobre esta:**", ""] + [f"- **{a['tipo']}** por {a['origem']}" + (f" ({a['base']})" if a.get("base") else "") for a in mud[:60]] + [""]
    fund = sorted({a["destino"] for a in sai[i] if a["tipo"] == "FUNDAMENTA-SE EM"})
    if fund: c += ["**Fundamenta-se em:** " + ", ".join(fund), ""]
    c += ["> Transcrição para consulta, recortada da edição do Boletim de Serviço. Não substitui a publicação oficial (link acima).", "", "---", "", "## Texto integral", "", TXT[i].strip(), ""]
    open(p, "w", encoding="utf-8", newline="\n").write("\n".join(h + c))

# ------------------------------------------------------------------ 6. registro das decisões
with open(f"{REPO}/scripts/r6/decisoes_r6.tsv", "w", encoding="utf-8", newline="") as f:
    w = csv.writer(f, delimiter="\t", lineterminator="\n")
    w.writerow(["id", "nivel", "orgao", "boletim", "data_boletim", "idBoletim", "cabecalho", "status_base", "decisao", "motivo"])
    for a in R:
        w.writerow([a["id"], a["nivel"], a["orgao"], a["boletim"], a["data_boletim"], a["idBoletim"], re.sub(r"\s+", " ", a["cabecalho"]), a["status_base"], a["decisao"], a["motivo"]])
json.dump(dict(CTRL), open(f"{REPO}/base/controles/controles_r6.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
for k, v in sorted(CTRL.items()): print(f"{k}: {v}")
print("nós:", len(N), "arestas:", len(A))
