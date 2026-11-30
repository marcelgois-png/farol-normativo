"""Texto integral: leitura do Markdown do acervo e conversão em HTML navegável.

O arquivo de cada norma tem um cabeçalho YAML, um resumo (ementa, situação,
relações) e a seção "## Texto integral" (ou "## Texto", nas normas federais).
Só a seção de texto é renderizada aqui; o resumo vem da base.

A conversão:
- junta linhas quebradas pelo pdftotext/OCR em parágrafos;
- abre um parágrafo novo em artigo, parágrafo, inciso, alínea e cabeçalhos
  (TÍTULO, CAPÍTULO, SEÇÃO, ANEXO…);
- dá âncora a cada artigo (``id="art-12"``; repetições viram ``art-12-2``);
- transforma as citações registradas na base em links para a norma citada;
- mantém ``~~tachado~~`` (redação revogada, textos do planalto) como <s>.

Nada do texto é alterado além disso: o que não é reconhecido fica como está.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .rotulos import slug

_RE_FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)
_RE_SECAO_TEXTO = re.compile(r"^## Texto( integral)?\s*$", re.M)
_RE_ART = re.compile(
    r"^\s*(?:~~)?(?:\(\*+\)\s*)*Art(?:igo|\.)?\s*\.?\s*(\d+)"
    r"(?:\s*[ºo°\.]?[\s\-–.:]|[ºo°](?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ]))",  # "Art. 1º " ou "Art. 1ºA" (sem espaço)
    re.I,
)
_RE_INICIO_UNIDADE = re.compile(
    r"^\s*(?:~~)?(?:\(\*+\)\s*)*("
    r"Art(?:igo|\.)?\s*\.?\s*\d+"  # artigo
    r"|§\s*\d*|\$\s*\d+\s*[ºo°]|Parágrafo\s+[úu]nico|Par[áa]grafo\s+[úu]nico"  # parágrafo
    r"|[IVXLC]+\s*[-–—.)]"  # inciso
    r"|[a-z]\)"  # alínea
    r"|\d+\.\s"  # item numerado
    r")",
    re.I,
)
_RE_CABECALHO = re.compile(
    r"^\s*(?:~~)?(T[IÍ]TULO|CAP[IÍ]TULO|SE[CÇ]{1,2}[ÃA]O|SUBSE[CÇ]{1,2}[ÃA]O|ANEXO|LIVRO|PARTE)\b", re.I
)
_RE_SO_MARCADOR = re.compile(r"^\s*(?:[IVXLC]+|§(?:\s*\d+[ºo°]?)?|Art\.?)\s*$", re.I)
_RE_PAGINA = re.compile(r"^\s*\[p[áa]gina\s+\d+\]\s*$", re.I)
_RE_TACHADO = re.compile(r"~~(.+?)~~", re.S)


@dataclass
class Texto:
    id: str
    cabecalho: dict
    corpo: str  # texto da seção "Texto integral", sem conversão
    paragrafos: list[str] = field(default_factory=list)


def ler(path: Path) -> Texto:
    s = path.read_text(encoding="utf-8")
    cab: dict = {}
    m = _RE_FRONT.match(s)
    if m:
        try:
            cab = yaml.safe_load(m.group(1)) or {}
        except yaml.YAMLError:
            cab = {}
        s_resto = s[m.end():]
    else:
        s_resto = s
    ms = _RE_SECAO_TEXTO.search(s_resto)
    corpo = s_resto[ms.end():] if ms else ""
    t = Texto(id=str(cab.get("id") or path.stem), cabecalho=cab, corpo=corpo)
    t.paragrafos = reflow(corpo)
    return t


def reflow(corpo: str) -> list[str]:
    """Junta linhas quebradas e separa unidades do texto normativo."""
    paras: list[str] = []
    atual: list[str] = []
    pendente_marcador = ""  # "I" ou "§ 1º" numa linha só, a juntar com a próxima

    def fecha():
        nonlocal atual
        if atual:
            paras.append(" ".join(x.strip() for x in atual).strip())
            atual = []

    for linha in corpo.split("\n"):
        if _RE_PAGINA.match(linha):
            fecha()
            paras.append(linha.strip())
            continue
        if not linha.strip():
            if pendente_marcador:
                continue
            fecha()
            continue
        if _RE_SO_MARCADOR.match(linha):
            fecha()
            pendente_marcador = (pendente_marcador + " " + linha.strip()).strip()
            continue
        if pendente_marcador:
            linha = pendente_marcador + " " + linha.strip()
            pendente_marcador = ""
            fecha()
            atual = [linha]
            continue
        if _RE_INICIO_UNIDADE.match(linha) or _RE_CABECALHO.match(linha):
            fecha()
        atual.append(linha)
    if pendente_marcador:
        atual.append(pendente_marcador)
    fecha()
    return [p for p in paras if p]


def _classe(p: str) -> str:
    if _RE_PAGINA.match(p):
        return "pagina"
    if _RE_CABECALHO.match(p) and len(p) < 120:
        return "cab"
    if _RE_ART.match(p):
        return "art"
    if re.match(r"^\s*(?:~~)?(?:\(\*+\)\s*)*(§|\$\s*\d|Par[áa]grafo\s+[úu]nico)", p, re.I):
        return "par"
    if re.match(r"^\s*(?:~~)?[IVXLC]+\s*[-–—.)]", p):
        return "inc"
    if re.match(r"^\s*(?:~~)?[a-z]\)", p):
        return "ali"
    if p.isupper() and len(p) < 100:
        return "cab2"
    return "p"


_RE_NOTA = re.compile(r"\{\{nota:([A-Z])\|([^|}]+)\|([^}]+)\}\}")


def _nota_html(m: re.Match) -> str:
    """Nota de compilação do Farol ({{nota:R|ID|Revogado pela …}}) → marca em linha com link."""
    chave, id_, txt = m.group(1), m.group(2), m.group(3)
    alvo = html.unescape(txt)
    rot = re.search(r"\b(?:pela|pelo)\s+(.+?)(?:,\s+em\s+[\d/]+)?$", alvo)
    if rot:
        r = html.escape(rot.group(1), quote=False)
        txt = txt.replace(r, f'<a href="../../norma/{slug(id_)}/" target="_blank" rel="noopener">{r}</a>', 1)
    return f'<span class="marca {chave}">({txt})</span>'


# notas de alteração já escritas pela fonte (SODS, planalto): "(Redação dada pela Lei nº …)"
_RE_NOTA_FONTE = re.compile(
    r"\((?:\s*Nova\s+)?(?:Reda[çc][ãa]o\s+dada|Inclu[íi]d[oa]|Acrescid[oa]|Acrescentad[oa]|Revogad[oa]|Alterad[oa]|Modificad[oa]|Renumerad[oa]"
    r"|Vide|Vig[êe]ncia|Toda\s+Se[çc][ãa]o\s+Revogada|dispositivo\s+revogado)\b[^()]{0,200}\)", re.I)


def _nota_fonte(m: re.Match) -> str:
    k = "R" if re.search(r"revogad", m.group(0), re.I) else "A"
    return f'<span class="marca fonte {k}">{m.group(0)}</span>'


def _escapar(p: str) -> str:
    s = html.escape(p, quote=False)
    s = _RE_TACHADO.sub(r"<s>\1</s>", s)
    s = _RE_NOTA_FONTE.sub(_nota_fonte, s)
    s = _RE_NOTA.sub(_nota_html, s)
    return s


class Ligador:
    """Transforma citações registradas na base em links.

    ``citacoes`` é um dicionário texto-citado → (id_destino, dispositivo_destino).
    Só entram textos que apontam para uma única norma; os ambíguos ficam de fora.
    """

    def __init__(self, citacoes: dict[str, tuple[str, str]], prefixo: str = "../../norma/"):
        itens = sorted(citacoes.items(), key=lambda kv: -len(kv[0]))
        self.itens = [(html.escape(c, quote=False), dest, disp) for c, (dest, disp) in itens if len(c) >= 4]
        self.prefixo = prefixo
        self.contagem = 0

    def aplicar(self, s_html: str) -> str:
        if not self.itens:
            return s_html
        # protege trechos já linkados: marca posições ocupadas
        ocupado: list[tuple[int, int]] = []
        saida = s_html
        for cit, dest, disp in self.itens:
            pos = 0
            while True:
                i = saida.find(cit, pos)
                if i < 0:
                    break
                j = i + len(cit)
                if any(a <= i < b or a < j <= b for a, b in ocupado):
                    pos = j
                    continue
                anc = _ancora_dispositivo(disp)
                link = f'<a class="cit" href="{self.prefixo}{slug(dest)}/{anc}" title="{html.escape(dest)}" target="_blank" rel="noopener">{cit}</a>'
                saida = saida[:i] + link + saida[j:]
                desloc = len(link) - len(cit)
                ocupado = [(a + desloc, b + desloc) if a >= i else (a, b) for a, b in ocupado]
                ocupado.append((i, i + len(link)))
                pos = i + len(link)
                self.contagem += 1
        return saida


_RE_ART_SUFIXO = re.compile(
    r"^\s*(?:~~)?(?:\(\*+\)\s*)*Art(?:igo|\.)?\s*\.?\s*\d+[ºo°]?-([A-Z])\b"  # "Art. 7º-A" (sem espaço antes do hífen; "Art. 3º - A presente…" não é sufixo)
)
_RE_DISP_ART = re.compile(r"^\s*art(?:igos?|s)?\.?\s*(\d+)[ºo°]?(?:-([A-Za-z])\b)?", re.I)


def _chave_artigo(p: str) -> str:
    """Número do artigo com o sufixo de letra, quando houver: "7" ou "7-A"."""
    num = _RE_ART.match(p).group(1)
    ms = _RE_ART_SUFIXO.match(p)
    return f"{num}-{ms.group(1)}" if ms else num


def _ancora_dispositivo(disp: str) -> str:
    m = _RE_DISP_ART.match(disp or "")
    if not m:
        return ""
    return f"#art-{m.group(1)}" + (f"-{m.group(2).upper()}" if m.group(2) else "")


_RE_PAR_NUM = re.compile(r"^\s*(?:\(\*+\)\s*)*[§$]\s*(\d+)")  # "$ 1º": § lido pelo OCR
_RE_PAR_UN = re.compile(r"^\s*(?:\(\*+\)\s*)*Par[áa]grafo\s+[úu]nico", re.I)
_RE_INC_NUM = re.compile(r"^\s*(?:\(\*+\)\s*)*([IVXLC]+)\s*[-–—.)]")
_RE_ALI_LET = re.compile(r"^\s*(?:\(\*+\)\s*)*([a-z])\)")
_PROF = {"art": 0, "par": 1, "inc": 2, "ali": 3}
_ROMANO = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def nome_unidade(alvo: tuple[str, str, str, str]) -> str:
    """("5", "2", "III", "") → "inciso III do § 2º do art. 5º"."""
    a, p, i, al = alvo
    partes = []
    if p == "*":
        return f"parte do art. {a}"
    if al:
        partes.append(f"alínea {al}")
    if i:
        partes.append(f"inciso {i}")
    if p == "u":
        partes.append("parágrafo único")
    elif p and p != "caput":
        partes.append(f"§ {p}º" if len(p) == 1 else f"§ {p}")
    elif p == "caput" and not i:
        partes.append("caput")
    num, _, suf = a.partition("-")
    partes.append(f"art. {num}{'º' if int(num) < 10 else ''}{'-' + suf if suf else ''}")
    return " do ".join(partes)


def render_html(t: Texto, ligador: Ligador | None = None, notas: dict[str, str] | None = None,
                marcas: dict | None = None, marcador=None, prefixo: str = "") -> tuple[str, dict]:
    """HTML do texto e um índice de artigos (número → âncora).

    ``notas`` mapeia o artigo ("12", "7-A") a um bloco HTML já pronto, inserido
    logo após o caput da primeira ocorrência do artigo.

    ``marcas`` mapeia alvos (artigo, parágrafo, inciso, alínea) às relações de
    vigência que os alcançam; ``marcador(alvo, unidade)`` devolve o HTML da marca
    em linha, no estilo dos textos compilados ("(Revogado pela …)"), e se o
    dispositivo deve aparecer tachado. A marca vai no fim do próprio dispositivo;
    o que não se acha no texto vai para o caput do artigo (com o nome da unidade),
    para depois do artigo-base (artigo incluído, "Art. 7º-A") ou para o fim.
    O texto em si não é alterado: o tachado é só apresentação.
    """
    partes: list[str] = []
    vistos: dict[str, int] = {}
    indice: dict[str, str] = {}
    notas = notas or {}
    marcas = marcas or {}
    usados: set = set()
    presentes = {_chave_artigo(p) for p in t.paragrafos if _classe(p) == "art" and not p.lstrip().startswith("~~")}
    por_art: dict[str, list] = {}
    for alvo in marcas:
        por_art.setdefault(alvo[0], []).append(alvo)
    # artigos incluídos (7-A) ausentes do texto: depois do bloco do artigo-base
    incluidos: dict[str, list[str]] = {}
    for a in por_art:
        base_, _, suf = a.partition("-")
        if a not in presentes and suf and base_ in presentes:
            incluidos.setdefault(base_, []).append(a)
    cur_art = None  # artigo corrente (só a primeira ocorrência conta)
    caminho = ["", "", "", ""]
    tachar_ate: int | None = None  # profundidade do dispositivo revogado em curso
    pos_caput: dict[str, int] = {}  # artigo → índice em partes do caput

    def marca(alvo, unidade=None):
        usados.add(alvo)
        return marcador(alvo, unidade) if marcador else ("", False)

    def fecha_artigo():
        if cur_art and cur_art in incluidos:
            for a in sorted(incluidos[cur_art]):
                ms = [marca(al, None)[0] for al in sorted(por_art[a]) if al[1:] == ("", "", "")]
                outros = [marca(al, nome_unidade(al))[0] for al in sorted(por_art[a]) if al[1:] != ("", "", "")]
                num, _, suf = a.partition("-")
                rot = f"Art. {num}{'º' if int(num) < 10 else ''}-{suf}."
                partes.append(f'<p class="art incl" id="{prefixo}art-{a}"><span class="rotincl">{rot}</span> '
                              f'<span class="hint">dispositivo incluído depois da publicação; a redação está na norma que o incluiu.</span> '
                              + " ".join(ms + outros) + "</p>")
                indice.setdefault(a, f"{prefixo}art-{a}")

    for p in t.paragrafos:
        cl = _classe(p)
        rev = p.lstrip().startswith("~~")  # redação tachada no texto consolidado: não recebe âncora
        s = _escapar(p)
        if ligador:
            s = ligador.aplicar(s)
        if rev and cl in ("art", "cab"):
            partes.append(f'<p class="{"p" if cl == "art" else "cab2"} rev">{s}</p>')
            continue
        if rev:
            partes.append(f'<p class="{cl} rev">{s}</p>')
            continue
        # caminho do dispositivo (artigo, parágrafo, inciso, alínea)
        prof = _PROF.get(cl)
        if cl == "art":
            fecha_artigo()
            num = _chave_artigo(p)
            cur_art = num if vistos.get(num, 0) == 0 else None
            caminho = [num, "", "", ""]
        elif cl == "par":
            m = _RE_PAR_NUM.match(p)
            caminho[1:] = ["u" if _RE_PAR_UN.match(p) else (m.group(1) if m else "?"), "", ""]
        elif cl == "inc":
            m = _RE_INC_NUM.match(p)
            caminho[2:] = [m.group(1) if m else "?", ""]
            if not caminho[1]:
                caminho[1] = "caput"
        elif cl == "ali":
            m = _RE_ALI_LET.match(p)
            caminho[3] = m.group(1) if m else "?"
        elif cl in ("cab", "cab2"):
            fecha_artigo()
            cur_art = None
            tachar_ate = None
        # fim de um trecho revogado: chegou um dispositivo do mesmo nível ou acima
        if tachar_ate is not None and prof is not None and prof <= tachar_ate:
            tachar_ate = None
        extra, tachar = "", False
        if cur_art and prof is not None:
            alvo = (cur_art, caminho[1] if cl != "art" else "", caminho[2] if prof >= 2 else "", caminho[3] if prof >= 3 else "")
            if cl == "inc" and caminho[1] == "caput":
                alvo = (cur_art, "caput", caminho[2], "")
            if cl == "ali":
                alvo = (cur_art, caminho[1], caminho[2], caminho[3])
            if alvo in marcas:
                h, tachar = marca(alvo)
                extra = " " + h
                if tachar:
                    tachar_ate = prof
        classe_t = " revogado" if (tachar or (tachar_ate is not None and prof is not None and prof != tachar_ate) or (tachar_ate is not None and cl == "p" and not p.lstrip().startswith("("))) else ""
        if cl == "pagina":
            partes.append(f'<div class="pagina">{s}</div>')
        elif cl == "cab":
            partes.append(f'<h3 class="cab">{s}</h3>')
        elif cl == "cab2":
            partes.append(f'<p class="cab2">{s}</p>')
        elif cl == "art":
            num = _chave_artigo(p)
            vistos[num] = vistos.get(num, 0) + 1
            anc = f"{prefixo}art-{num}" if vistos[num] == 1 else f"{prefixo}art-{num}-{vistos[num]}"
            indice.setdefault(num, anc)
            partes.append(f'<p class="art{classe_t}" id="{anc}"><a class="anc" href="#{anc}" aria-label="Link para o artigo {num}">¶</a><span class="tx">{s}</span>{extra}</p>')
            if vistos[num] == 1:
                pos_caput[num] = len(partes) - 1
            if vistos[num] == 1 and num in notas:
                partes.append(notas[num])
        else:
            partes.append(f'<p class="{cl}{classe_t}"><span class="tx">{s}</span>{extra}</p>' if extra or classe_t else f'<p class="{cl}">{s}</p>')
    fecha_artigo()
    # alvos não achados: no caput do artigo, com o nome da unidade; ou no fim
    sobra = []
    for alvo in marcas:
        if alvo in usados:
            continue
        if alvo[0] in pos_caput:
            i = pos_caput[alvo[0]]
            h, _ = marca(alvo, nome_unidade(alvo))
            partes[i] = partes[i][: -len("</p>")] + " " + h + "</p>"
        else:
            sobra.append(alvo)
    if sobra:
        itens = "".join(f"<li><b>{nome_unidade(a)}</b> {marca(a, None)[0]}</li>" for a in sorted(sobra, key=lambda a: (_num(a[0]), a)))
        partes.append('<div class="nota-art sobra" role="note"><span class="t">Anotações de vigência sem dispositivo localizado neste texto</span>'
                      '<p class="hint">A base registra relações com estes dispositivos, que não foram achados no texto (numeração do OCR, anexo ou dispositivo incluído).</p>'
                      f"<ul>{itens}</ul></div>")
    return "\n".join(partes), indice


def _num(a: str) -> int:
    m = re.match(r"\d+", a)
    return int(m.group()) if m else 0
