"""Rodada 6: atribui órgão, ID e nível aos atos dos Boletins de Serviço (saída de divide.py)."""
import json, re, csv, collections, sys
csv.field_size_limit(10**9)
import os; REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
A = [json.loads(l) for l in open('/home/claude/bs/atos.jsonl', encoding='utf-8')]
NOS = {r['id']: r for r in csv.DictReader(open(f'{REPO}/base/nos.csv', encoding='utf-8'))}

CONS = [('CONSUNI', r'CONSELHO\s+UNIVERSIT[ÁA]RIO|\bCONSUNI\b'),
        ('CONSEPE', r'CONSELHO\s+(?:SUPERIOR\s+)?DE\s+ENSINO,?\s+PESQUISA|\bCONSEPE\b'),
        ('CURADOR', r'CONSELHO\s+CURADOR')]

# siglas de unidades conhecidas (centros, pró-reitorias, órgãos)
UNID = ['PROGEP', 'PRPG', 'PRG', 'PRAC', 'PROPESQ', 'PROPLAN', 'PRAPE', 'PRA', 'SODS', 'STI', 'SINFRA', 'SOF', 'PU',
        'CCEN', 'CCHLA', 'CCSA', 'CCJ', 'CCS', 'CCM', 'CCTA', 'CEAR', 'CBIOTEC', 'CTDR', 'CCAE', 'CCHSA', 'CCA', 'CE', 'CT', 'CI',
        'ETS', 'CAVN', 'HULW', 'HU', 'BC', 'NTI', 'SRI', 'ACI', 'AGIR', 'INOVA', 'CPPD', 'SCRF', 'EDITORA', 'CPA', 'CGE', 'CEU']
UNID_RE = re.compile(r'(?<![A-Z])(' + '|'.join(sorted(UNID, key=len, reverse=True)) + r')(?![A-Z])')

NUMS = [re.compile(r'N[º°o\.]*\s*\.?\s*(\d{1,5}(?:\.\d{3})?)(?:-?[A-Z])?\s*/\s*(\d{4})', re.I),
        re.compile(r'N[º°o\.]*\s*\.?\s*(\d{1,5}(?:\.\d{3})?)(?:-?[A-Z])?\s*,?\s*(?:DE\s+)?\d{1,2}\s*(?:DE\s+)?[A-ZÇ]+\s+(?:DE\s+)?(\d{4})', re.I),
        re.compile(r'(?:GD|GR|R)\s*/\s*(\d{1,5})\s*/\s*(\d{4})', re.I),
        re.compile(r'(\d{1,5})\s*/\s*(\d{4})')]


def numero_ano(cab, data):
    for rx in NUMS:
        m = rx.search(cab)
        if m:
            return m.group(1).replace('.', ''), m.group(2)
    m = re.search(r'N[º°o\.]*\s*(\d{1,5})', cab, re.I)
    if m and data:
        return m.group(1), data[:4]
    return '', ''


def conselho(a):
    t = a['cabecalho'] + '\n' + a['texto'][:1800]
    # cláusula de promulgação "O CONSELHO ..., no uso"
    m = re.search(r'\b(?:O|A)\s+((?:CONSELHO|COLEGIADO|C[ÂA]MARA|PLEN[ÁA]RIO|ASSEMBLEIA)[\s\S]{0,220}?)(?:,?\s*(?:no uso|usando|em reuni|tendo em vista|nos termos|de acordo|considerando))', t, re.I)
    clausula = m.group(1) if m else ''
    for k, p in CONS:
        if re.search(p, clausula, re.I):
            if re.search(r'C[ÂA]MARA', clausula, re.I):
                return k, clausula  # câmara de conselho superior: atos do conselho (N7)
            return k, clausula
    for k, p in CONS:
        if re.search(p, a['cabecalho'], re.I):
            return k, clausula
    if not clausula and not re.search(r'COLEGIADO|DEPARTAMENTO|CONSELHO\s+D[EO]\s+CENTRO', t[:1500], re.I):
        best = None
        for k, p in CONS:
            m = re.search(p, a['texto'][:2500], re.I)
            if m and (best is None or m.start() < best[1]):
                best = (k, m.start())
        if best:
            return best[0], 'primeira menção no texto'
    return None, clausula


def orgao_portaria(a):
    cab = a['cabecalho'].upper().replace(' ', '')
    c = a['cabecalho'].upper()
    if re.search(r'R/GR|\bGR\b|/GR/|REITORIA', c):
        return 'GR'
    m = UNID_RE.findall(c)
    for s in m:
        if s in ('CPPD', 'SCRF'):
            continue
        return s
    if 'CPPD' in m or 'SCRF' in m:
        return 'PROGEP'
    if re.search(r'\bGD\b|GD/', c):
        # gabinete de direção de centro: sigla no corpo
        mm = UNID_RE.findall(a['texto'][-1500:].upper())
        return (mm[-1] if mm else 'CENTRO?')
    ini = a['texto'][:700].upper()
    if re.search(r'\b(?:O|A)\s+REITOR[A]?\s+(?:DA\s+UNIVERSIDADE|EM EXERC)', ini):
        return 'GR'
    fim = a['texto'][-700:].upper()
    if re.search(r'\bREITOR[A]?\b', fim) and not re.search(r'PR[ÓO]-REITOR', fim):
        return 'GR'
    mm = re.search(r'PR[ÓO]-REITOR[A]? D[EAO] ([A-ZÇÃÉÊÓ ]+)', fim)
    if mm:
        nome = mm.group(1)
        for k, v in [('GRADUA', 'PRG'), ('PÓS-GRAD', 'PRPG'), ('POS-GRAD', 'PRPG'), ('GEST', 'PROGEP'), ('EXTENS', 'PRAC'), ('PESQUISA', 'PROPESQ'), ('PLANEJ', 'PROPLAN'), ('ADMINIS', 'PRA'), ('ASSIST', 'PRAPE')]:
            if k in nome:
                return v
    return '?'


CENTROS = [('CENTRO DE EDUCA', 'CE'), ('CENTRO DE TECNOLOGIA E DESENV', 'CTDR'), ('CENTRO DE TECNOLOGIA', 'CT'), ('CENTRO DE INFORM', 'CI'),
           ('CENTRO DE CI[ÊE]NCIAS JUR', 'CCJ'), ('CENTRO DE CI[ÊE]NCIAS DA SA', 'CCS'), ('CENTRO DE CI[ÊE]NCIAS M[ÉE]DICAS', 'CCM'),
           ('CENTRO DE CI[ÊE]NCIAS EXATAS', 'CCEN'), ('CENTRO DE CI[ÊE]NCIAS HUMANAS, LETRAS', 'CCHLA'), ('CENTRO DE CI[ÊE]NCIAS SOCIAIS APLIC', 'CCSA'),
           ('CENTRO DE CI[ÊE]NCIAS APLICADAS E EDUC', 'CCAE'), ('CENTRO DE CI[ÊE]NCIAS HUMANAS, SOCIAIS E AGR', 'CCHSA'), ('CENTRO DE CI[ÊE]NCIAS AGR', 'CCA'),
           ('CENTRO DE COMUNICA', 'CCTA'), ('CENTRO DE ENERGIAS', 'CEAR'), ('CENTRO DE BIOTECNOLOGIA', 'CBIOTEC')]


def centro_de(t):
    for p, s in CENTROS:
        if re.search(p, t, re.I):
            return s
    return ''


def unidade_resolucao(a, clausula):
    t = re.sub(r'\s+', ' ', clausula + ' ' + a['cabecalho']).upper()
    m = re.search(r'-\s*([A-Z]{2,8})(?:-([A-Z]{2,8}))?\s*\(', a['cabecalho'])  # formato SIPAC "- CCJ-DC (11.01...)"
    if m:
        return '-'.join(x for x in m.groups() if x)
    if re.search(r'CONSELHO\s+(?:DE\s+CENTRO|DO\s+CENTRO)', t):
        c = centro_de(t) or (UNID_RE.findall(t) or [''])[0]
        return (c + '-COC') if c else 'COC?'
    s = UNID_RE.findall(t)
    if re.search(r'PROGRAMA\s+DE\s+P[ÓO]S', t):
        m2 = re.search(r'\(?(PPG[A-Z]{1,8})\)?', t + ' ' + a['texto'][:1500])
        return m2.group(1) if m2 else 'PPG?'
    m2 = re.search(r'RESOLU[ÇC][ÃA]O\s+([A-Z]{2,8}(?:/[A-Z]{2,8})?)\s+N', a['cabecalho'])
    if m2:
        return m2.group(1).replace('/', '-')
    m2 = re.search(r'[–-]\s*([A-Z]{2,8})(?:/([A-Z]{2,8}))?/UFPB', a['cabecalho'])
    if m2:
        return '-'.join(x for x in m2.groups() if x)
    return '?'
    return s[0] if s else '?'


def pad(n):
    n = str(int(n))
    return n.zfill(2)


res = []
cnt = collections.Counter()
for a in A:
    c = a['classe']
    if c in ('pessoal', 'edital'):
        continue
    num, ano = numero_ano(a['cabecalho'], a['data_ato'])
    if a['tipo'].startswith('RESOLU'):
        k, clausula = conselho(a)
        if k:
            org, nivel, tipo = k, 'N7', 'RES'
        else:
            org, nivel, tipo = unidade_resolucao(a, clausula), 'N9', 'RES'
    elif a['tipo'].startswith('INSTRU'):
        org, nivel, tipo = orgao_portaria(a), 'N10', 'IN'
    else:
        org, nivel, tipo = orgao_portaria(a), 'N10', 'PORT'
        if c == 'administrativo':
            continue
    idn = f'UFPB-{org}-{tipo}-{pad(num)}-{ano}' if num and ano and '?' not in org else ''
    st = NOS[idn]['status_coleta'] if idn in NOS else ('NOVA' if idn else 'sem ID')
    a.update(id=idn, orgao=org, nivel=nivel, status_base=st, n_ato=num, ano_ato=ano)
    cnt[(nivel, 'texto' if st.startswith('texto') else st)] += 1
    res.append(a)
json.dump(res, open('/home/claude/bs/r6_candidatos.json', 'w', encoding='utf-8'), ensure_ascii=False)
for k, v in sorted(cnt.items()):
    print(k, v)
