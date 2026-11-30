"""Rodada 6: decide quais atos dos Boletins entram na base como norma (N7, N9, N10).
Saída: decisoes_r6.tsv (uma linha por candidato, com decisão e motivo)."""
import json, re, csv, collections
R = json.load(open('/home/claude/bs/r6_candidatos.json', encoding='utf-8'))

INCLUI = re.compile(r'^\W*(?:\d+\W*)?(estabelec\w*\s+(?:as\s+|os\s+)?(?:normas|diretrizes|crit[ée]rios|procedimentos|orienta[çc]|regras|padr[õo]es|par[âa]metros|regulamenta|instru)|'
                    r'disciplin|regulament|regula\b|institu\w*\s+(?:o|a|as|os)\s+(?:pol[íi]tica|programa|aux[íi]lio|plano|agenda|processo|regime|sistema|modelo|fluxo|c[óo]digo|regulamento|calend)|'
                    r'fica(?:m)?\s+(?:institu|estabelec|criad|aprovad|vedad|proibid|suspens)|subdeleg|deleg\w*\s+(?:a\s+)?compet|'
                    r'est[ãa]o\s+suspens|suspend|as\s+atividades|aprovar\s+(?:o\s+)?regimento|o\s+arquivo|as\s+comiss[õo]es\s+especiais|'
                    r'proibir|obrigar|criar\s+o\s+(?:setor|programa|n[úu]cleo|comit)|dos?\s+regimes?|para\s+efeitos)', re.I)
EXCLUI = re.compile(r'^\W*(?:\d+\W*)?(designa|dispens|nomea|exonera|conced|remov|lota|prorroga|instaur|reconduz|declar|tornar|redistribu|autoriz|homolog|'
                    r'constitu|compor|retific|credenc|convoc|alterar\s+a\s+composi|instituir\s+(?:uma\s+|a\s+)?comiss|instituir\s+o\s+grupo|estabelecer\s+a\s+equival|'
                    r'criar\s+a\s+comiss)', re.I)


def art_apos_revoga(t):
    """Se o art. 1º só revoga, o que importa é o art. 2º."""
    m = re.search(r'Art(?:igo)?\.?\s*2[º°o]?\.?\s*[-–—]?\s*(.{0,300})', t, re.S)
    return m.group(1) if m else ''


FORTE_EXCLUI = re.compile(r'(instituir\s+(?:a|as)\s+equipes?|fica(?:m)?\s+(?:institu[íi]d[ao]s?|criad[ao]s?|constitu[íi]d[ao]s?)[^.]{0,80}?(?:comiss[ãa]o|grupo\s+de\s+trabalho|equipe)|'
                          r'institu\w*\s+(?:o\s+)?grupo\s+de\s+trabalho|criar\s+o\s+grupo|^\W*(?:\d+\W*)?constituir|^\W*(?:\d+\W*)?nomear|'
                          r'estabelec\w*\s+a\s+equival|as\s+atribui[çc][õo]es\s+do\(?a?\)?\s+gestor|esta\s+portaria\s+cria\s+a\s+comiss[ãa]o\s+(?!institucional\s+de\s+heteroid))', re.I)
EMENTA_EXCLUI = re.compile(r'Disp[õo]e\s+sobre\s+(?:a\s+)?(?:nomea|designa|revoga[çc][ãa]o\s+da\s+portaria|altera[çc][ãa]o\s+da\s+portaria[^.]{0,120}?grupo\s+de\s+trabalho|composi)', re.I)

rows = []
for a in R:
    t = a['texto']
    m = re.search(r'(?:Art(?:igo)?\.?\s*1[º°o]?\.?\s*[-–—]?|^\s*1\.)\s*(.{0,400})', t, re.S | re.M)
    art1 = (m.group(1) if m else a['ementa']).strip()
    alvo = art1
    if re.match(r'\W*revog', art1, re.I):
        alvo = art_apos_revoga(t) or art1
    ementa_pre = t[:600]
    dec, mot = '', ''
    if a['nivel'] == 'N7':
        if a['status_base'] == 'NOVA':
            dec, mot = 'incluir', 'resolução de conselho superior ausente da base'
        elif a['status_base'].startswith(('arquivo', 'não localizada', 'citada')):
            dec, mot = 'texto do boletim', f"base: {a['status_base']}"
        else:
            dec, mot = 'conferência', 'já tem texto; boletim é segunda publicação oficial' + ('' if a.get('confere') != 'não' else ' — DIVERGE')
    elif not a['id']:
        dec, mot = 'pendente', 'ato sem órgão ou número identificável'
    elif a['status_base'].startswith('citada') or a['status_base'].startswith('na fila'):
        dec, mot = 'incluir', 'citada no acervo e sem texto (fila)'
    elif a['status_base'].startswith('texto'):
        dec, mot = 'conferência', 'já tem texto'
    elif re.search(r'PF-UFPB|PGF|AGU|SGP/SEDGG|/ME\b', a['cabecalho']):
        dec, mot = 'excluir', 'ato de órgão federal (Procuradoria/ME), não da UFPB'
    elif a['nivel'] == 'N9':
        dec, mot = 'incluir', 'resolução de conselho de centro, departamento, colegiado ou PPG'
    elif FORTE_EXCLUI.search(alvo) or EMENTA_EXCLUI.search(t[:400]):
        dec, mot = 'excluir', 'comissão, grupo de trabalho, equipe, designação ou equivalência (' + re.sub(r'\s+', ' ', alvo[:60]) + ')'
    elif EXCLUI.search(alvo) and not INCLUI.search(alvo):
        dec, mot = 'excluir', 'ato de pessoal ou administrativo (' + re.sub(r'\s+', ' ', alvo[:60]) + ')'
    elif INCLUI.search(alvo) or re.search(r'\bDisp[õo]e sobre|\bEstabelece\b|\bRegulamenta\b|\bDisciplina\b|\bInstrui sobre', ementa_pre):
        dec, mot = 'incluir', 'ato normativo (' + re.sub(r'\s+', ' ', alvo[:60]) + ')'
    else:
        dec, mot = 'excluir', 'sem conteúdo normativo identificado (' + re.sub(r'\s+', ' ', alvo[:60]) + ')'
    a['decisao'], a['motivo'] = dec, mot
    rows.append(a)

with open('/home/claude/bs/decisoes_r6.tsv', 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, delimiter='\t')
    w.writerow(['id', 'nivel', 'orgao', 'boletim', 'data_boletim', 'idBoletim', 'cabecalho', 'status_base', 'decisao', 'motivo', 'ementa'])
    for a in rows:
        w.writerow([a['id'], a['nivel'], a['orgao'], a['boletim'], a['data_boletim'], a['idBoletim'], a['cabecalho'], a['status_base'], a['decisao'], a['motivo'], a['ementa'][:200]])
json.dump(rows, open('/home/claude/bs/r6_candidatos.json', 'w', encoding='utf-8'), ensure_ascii=False)
print(collections.Counter((a['nivel'], a['decisao']) for a in rows))
