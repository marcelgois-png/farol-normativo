"""Divide o texto dos Boletins de Serviço da UFPB em atos e classifica cada ato.

Uso: python3 divide.py <pasta_txt> <inventario.csv> <saida.jsonl>
"""
import csv, json, re, sys, os, unicodedata

TXT, INV, OUT = sys.argv[1:4]

MESES = {m: i for i, m in enumerate(
    'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split(), 1)}

# cabeçalho de ato: tipo no início da linha + número
CAB = re.compile(
    r'^[ \t]*(PORTARIA(?:\s+CONJUNTA)?|RESOLU[ÇC][ÃA]O|INSTRU[ÇC][ÃA]O\s+NORMATIVA|ORDEM\s+DE\s+SERVI[ÇC]O|EDITAL|ATO(?:\s+DA\s+REITORA|\s+DO\s+REITOR)?|DECIS[ÃA]O)'
    r'\b(?=[^\n]{0,80}?\d)(?![^\n]*(?:[;,:]\s*$|\be (?:da|na|do|no)\b|\bque\b|\bnos termos\b|\bconforme\b))[^\n]{0,130}$', re.M)

# ruído de página
RUIDO = re.compile(
    r'^(\d{2}/\d{2}/\d{4}|UNIVERSIDADE FEDERAL DA PARA[IÍ]BA|BOLETIM DE SERVI[ÇC]O\s*-?\s*N[ºo°]?\s*\d+.*|P[ÁA]GINA\s+\d+|boletim\.servico\.ufpb@reitoria\.ufpb\.br|\f)\s*$',
    re.M | re.I)

PESSOAL = re.compile(
    r'\b(SIAPE|matr[íi]cula|designar|dispensar|nomear|exonerar|conceder|progress[ãa]o|f[ée]rias|aposentadori|'
    r'afastamento|redistribui|remo[çc][ãa]o|lota[çc][ãa]o|lotar|incentivo [àa] qualifica|retribui[çc][ãa]o por titula|'
    r'promo[çc][ãa]o|substitu(?:to|ir|i[çc][ãa]o)|licen[çc]a|processo administrativo disciplinar|sindic[âa]ncia|'
    r'pens[ãa]o|abono de perman|insalubridade|periculosidade|adicional|vac[âa]ncia|posse|horário especial|'
    r'compor a comiss|constituir comiss|comiss[ãa]o (?:examinadora|organizadora|eleitoral)|banca|reconduzir|'
    r'prorrogar,? por|prorrogar o prazo|instaurar|declarar vago|tornar sem efeito|apostil|averba)', re.I)

NORMATIVO = re.compile(
    r'(\bregulament|\bestabelec\w* (?:as )?(?:normas|crit[ée]rios|procedimentos|diretrizes|regras|fluxo)|'
    r'\binstitu(?:i|ir|ído|ída|em)\b(?! (?:a )?comiss)|\bdisp(?:õe|or) sobre\b|\baprova(?:r)? o regimento|\baprova(?:r)? (?:as )?normas|'
    r'\bdelega(?:r)? (?:a )?compet|\bsubdelega|\bfica(?:m)? (?:institu|estabelec|aprovad|criad)|\bnormatiz|\bnormas? (?:gerais|complementares|para)|'
    r'\bpol[íi]tica (?:de|institucional)|\bprograma institucional|\bcalend[áa]rio acad[êe]mico|\brevoga(?:m-se|-se|r)\b)', re.I)

ORGAO_RES = re.compile(r'\b(CONSUNI|CONSEPE|CONSELHO UNIVERSIT[ÁA]RIO|CONSELHO SUPERIOR DE ENSINO|CONSELHO CURADOR|CONSELHO DE CENTRO|COLEGIADO|CONSELHO DEPARTAMENTAL|CONSELHO GESTOR|C[ÂA]MARA)', re.I)

NUM = re.compile(r'N[º°o\.]*\s*\.?\s*(\d{1,5}(?:\.\d{3})?)\s*(?:/|,?\s*DE\s+\d{1,2}\s+DE\s+\w+\s+DE\s+)(\d{2,4})', re.I)
NUM2 = re.compile(r'(\d{1,5})\s*/\s*(\d{4})')
DATA = re.compile(r'\b(\d{1,2})[º°]?\s+de\s+(' + '|'.join(MESES) + r')\s+de\s+(\d{4})', re.I)


def norm(s):
    s = unicodedata.normalize('NFC', s)
    s = s.replace('\uf0b0', 'º').replace('\uf0ba', 'º').replace('\uf02d', '-').replace('\u00ad', '')
    return re.sub('[\uf000-\uf0ff]', '', s)


def emissor(cab):
    c = cab.upper()
    for sig in ['CONSUNI', 'CONSEPE', 'CURADOR', 'PROGEP', 'PRG', 'PRPG', 'PROPESQ', 'PRAC', 'PROPLAN', 'PRA', 'PRAPE',
                'PROGEP', 'SODS', 'STI', 'SINFRA', 'CPPD', 'SCRF', 'REITORIA', 'GR', 'R/GR', 'GD', 'CT', 'CCS', 'CCEN',
                'CCHLA', 'CCSA', 'CCJ', 'CE', 'CBIOTEC', 'CEAR', 'CI', 'CTDR', 'CCM', 'CCAE', 'CCA', 'CCHSA',
                'CCTA', 'BC', 'HU', 'HULW', 'PRG', 'AGIR', 'INOVA', 'NTI', 'SRI', 'ACI']:
        if re.search(r'(?<![A-Z])' + re.escape(sig) + r'(?![A-Z])', c):
            return sig
    return ''


def classifica(tipo, cab, corpo):
    t = tipo.upper()
    head = corpo[:1500]
    if t.startswith('EDITAL'):
        return 'edital'
    if t.startswith('RESOLU'):
        if re.search(r'CONSUNI|CONSELHO UNIVERSIT', cab + head[:400], re.I):
            return 'resolucao-consuni'
        if re.search(r'CONSEPE|CONSELHO SUPERIOR DE ENSINO', cab + head[:400], re.I):
            return 'resolucao-consepe'
        if re.search(r'CURADOR', cab + head[:400], re.I):
            return 'resolucao-curador'
        return 'resolucao-outros'
    if t.startswith('INSTRU'):
        return 'normativo'
    # portarias, atos, ordens de serviço
    art1 = re.search(r'Art(?:igo)?\.?\s*1[º°o]?\.?\s*[-–—]?\s*(.{0,400})', head, re.S)
    alvo = (art1.group(1) if art1 else head[:600])
    v = re.match(r'\W*(\w+)', alvo)
    verbo = v.group(1).lower() if v else ''
    if re.match(r'(designa|dispens|nomea|exonera|conced|remov|lota|prorrog|instaur|reconduz|declar|torn|redistribu|autoriz|homolog|constitu|compor|delegar?$)', verbo) and not verbo.startswith('delega'):
        return 'pessoal'
    n = bool(NORMATIVO.search(alvo)) or bool(re.search(r'\bdisp(?:õe|or) sobre\b|\bregulamenta\b|\bestabelece\b', head[:400], re.I))
    p = bool(PESSOAL.search(alvo))
    if n and not re.search(r'\bSIAPE\b|matr[íi]cula', alvo, re.I):
        return 'normativo'
    if p:
        return 'pessoal'
    if n:
        return 'normativo?'
    return 'administrativo'


def ementa(corpo):
    m = re.search(r'(?:R\s*E\s*S\s*O\s*L\s*V\s*E\s*:?|resolve:?)\s*(.{0,500})', corpo, re.S | re.I)
    s = (m.group(1) if m else corpo[:500])
    s = re.sub(r'\s+', ' ', s).strip()
    return s[:300]


def main():
    inv = {}
    with open(INV, encoding='utf-8') as f:
        for r in csv.DictReader(f, delimiter=';'):
            inv[r['idBoletim']] = r
    legado = {'legado_BS_12014': '1', 'legado_BS_22017': None, 'legado_BS_32017': None,
              'legado_BS_42017': None, 'legado_BS_442016': None, 'legado_BS_62017': None}
    # mapa legado -> id pelo número/ano
    porna = {r['numero_ano']: r['idBoletim'] for r in inv.values()}
    out = open(OUT, 'w', encoding='utf-8')
    n = 0
    for fn in sorted(os.listdir(TXT)):
        if not fn.endswith('.txt') or fn.startswith('_'):
            continue
        base = fn[:-4]
        if base.startswith('legado_'):
            m = re.match(r'legado_BS_(\d+?)(\d{4})$', base)
            idb = porna.get(f'{int(m.group(1))}/{m.group(2)}')
        else:
            idb = str(int(base[3:7]))
        b = inv.get(idb, {})
        txt = norm(open(os.path.join(TXT, fn), encoding='utf-8', errors='replace').read())
        limpo = RUIDO.sub('', txt)
        cabs = list(CAB.finditer(limpo))
        for i, m in enumerate(cabs):
            fim = cabs[i + 1].start() if i + 1 < len(cabs) else len(limpo)
            corpo = limpo[m.end():fim]
            cab = re.sub(r'\s+', ' ', m.group(0)).strip()
            # descarta menções no meio de frase (cabeçalho curto seguido de minúscula) — heurística
            if len(corpo.strip()) < 60:
                continue
            tipo = re.sub(r'\s+', ' ', m.group(1)).upper()
            nm = NUM.search(cab) or NUM2.search(cab)
            numero, ano = (nm.group(1).replace('.', ''), nm.group(2)) if nm else ('', '')
            if ano and len(ano) == 2:
                ano = ('19' if int(ano) > 50 else '20') + ano
            dm = DATA.search(cab) or DATA.search(corpo[-800:]) or DATA.search(corpo[:400])
            data = f'{int(dm.group(3)):04d}-{MESES[dm.group(2).lower()]:02d}-{int(dm.group(1)):02d}' if dm else ''
            n += 1
            out.write(json.dumps({
                'idBoletim': idb, 'boletim': b.get('numero_ano', ''), 'data_boletim': b.get('data_publicacao', ''),
                'arquivo': fn, 'seq': i + 1, 'tipo': tipo, 'cabecalho': cab, 'emissor': emissor(cab),
                'numero': numero, 'ano': ano, 'data_ato': data,
                'classe': classifica(tipo, cab, corpo), 'ementa': ementa(corpo),
                'texto': corpo.strip()}, ensure_ascii=False) + '\n')
    print('atos', n)


main()
