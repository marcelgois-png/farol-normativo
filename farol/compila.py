"""Compilação do Farol: o texto original de uma norma com as alterações aplicadas.

Para cada norma da UFPB alterada que não tem consolidação oficial (SODS) nem texto
compilado da fonte (planalto), lê as normas alteradoras registradas na base
(relações ALTERA e REVOGA, sem sugestões), localiza no texto delas o artigo que
dá a ordem ("passa a vigorar com a seguinte redação", "acrescenta-se", "revoga-se")
e aplica a nova redação ao texto original, no estilo dos textos compilados do
planalto: a redação substituída fica tachada, a nova vem em seguida com
"(Redação dada pela …)", os dispositivos acrescidos trazem "(Incluído pela …)" e os
revogados ficam tachados com "(Revogado pela …)".

Nada é digitado: as palavras vêm do texto original e do texto das alteradoras. O que
não se consegue aplicar com segurança fica pendente e aparece, na página, como
anotação em linha. O resultado é marcado como "compilação do Farol (não oficial)".

    python -m farol compilar        # regenera textos/COMPILADOS/ e base/controles/compilacao.json
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from . import grafo, texto as T
from .base import Base, Relacao

_RE_ORDEM_REDACAO = re.compile(r"seguinte\s+reda[çc][ãa]o|passa(?:m)?\s+a\s+vigorar|nova\s+reda[çc][ãa]o|passa(?:m)?\s+a\s+ter", re.I)
_RE_ORDEM_ACRESCE = re.compile(r"acresc|acrec|inclu[ií]|inser", re.I)
_RE_ORDEM_REVOGA = re.compile(r"\brevoga|\brevogad", re.I)
_RE_FECHO = re.compile(r"^(Sala\s+d|Conselho\s.{0,120}\bem\s+Jo[ãa]o\s+Pessoa|Gabinete|Jo[ãa]o\s+Pessoa,|MINIST[ÉE]RIO\s+DA\s+EDUCA|Emitido\s+em|\(Assinado)", re.I)
_RE_SO_PONTOS = re.compile(r"^[\s“”\"'.…()\-–—]*$")
_RE_CONTEXTO_ART = re.compile(r"^[“\"]?\s*Art(?:igo|\.)?\s*\.?\s*\d+\s*[ºo°]?(?:-[A-Z])?\s*\.?\s*(?:\(\s*\.{0,3}\s*\)|\.{2,}|…+|[\s.…]*)\s*[”\"]?\s*$", re.I)
_RE_ASPAS_INI = re.compile(r"^\s*[“\"]\s*")
_RE_ASPAS_FIM = re.compile(r"\s*[”\"]\s*(?:\(\s*NR\s*\))?\s*[.;]?\s*$|\s*\(\s*NR\s*\)\s*$", re.I)
_ROM = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def _romano(s: str) -> float:
    base, _, suf = s.partition("-")
    v = 0
    for i, c in enumerate(base):
        x = _ROM.get(c, 0)
        v += -x if i + 1 < len(base) and _ROM.get(base[i + 1], 0) > x else x
    return v + (0.5 + (ord(suf[0]) - 65) / 100 if suf else 0)


def _chave(path: tuple) -> tuple:
    a, p, i, al = path
    off = 10000 if a.startswith("A") else 0
    num, _, suf = a.lstrip("A").partition("-")
    ka = off + int(num) + ((ord(suf[0]) - 64) / 100 if suf else 0)
    kp = -1 if p == "" else 0 if p == "caput" else 0.5 if p == "u" else int(p) if p.isdigit() else 99
    ki = _romano(i) if i else 0
    ka2 = ord(al) - 96 if al else 0
    return (ka, kp, ki, ka2)


@dataclass
class Item:
    texto: str
    cl: str
    path: tuple | None
    rev: bool = False
    nota: str = ""


@dataclass
class Resultado:
    id: str
    aplicadas: list[dict] = field(default_factory=list)
    pendentes: list[dict] = field(default_factory=list)
    itens: list[Item] = field(default_factory=list)
    cobertas: int = 0
    cobertas_lista: list[dict] = field(default_factory=list)


def _caminhos(paragrafos: list[str]) -> list[Item]:
    """Itens do texto com o caminho (artigo, parágrafo, inciso, alínea) de cada dispositivo."""
    itens: list[Item] = []
    vistos: set[str] = set()
    cur, cam = None, ["", "", "", ""]
    anexo = False  # depois do título "ANEXO", os artigos são do regulamento anexo (chave "A<n>")
    for p in paragrafos:
        cl = T._classe(p)
        rev = p.lstrip().startswith("~~")
        path = None
        if not rev and cl == "cab" and re.match(r"\s*ANEXO\b", p, re.I):
            anexo = True
        if not rev:
            if cl == "art":
                n = ("A" if anexo else "") + T._chave_artigo(p)
                cur = None if n in vistos else n
                vistos.add(n)
                cam = [n, "", "", ""]
            elif cl == "par":
                m = T._RE_PAR_NUM.match(p)
                cam[1:] = ["u" if T._RE_PAR_UN.match(p) else (m.group(1) if m else "?"), "", ""]
            elif cl == "inc":
                m = T._RE_INC_NUM.match(_sem_aspas(p))
                cam[2:] = [_inciso(p) or (m.group(1) if m else "?"), ""]
                if not cam[1]:
                    cam[1] = "caput"
            elif cl == "ali":
                m = T._RE_ALI_LET.match(p)
                cam[3] = m.group(1) if m else "?"
            elif cl in ("cab", "cab2"):
                cur = None
            if cur and cl in ("art", "par", "inc", "ali"):
                path = (cur, cam[1] if cl != "art" else "", cam[2] if cl in ("inc", "ali") else "", cam[3] if cl == "ali" else "")
        itens.append(Item(p, cl, path, rev))
    return itens


_RE_INC_SUF = re.compile(r"^\s*([IVXLC]+(?:\s*-\s*[A-Z](?=\s*[-–—.)]))?)\s*[-–—.)]")


def _inciso(p: str) -> str:
    m = _RE_INC_SUF.match(_sem_aspas(p))
    return re.sub(r"\s", "", m.group(1)) if m else ""


def _sem_aspas(p: str) -> str:
    return _RE_ASPAS_FIM.sub("", _RE_ASPAS_INI.sub("", p)).strip()


def _num_art(p: str) -> int | None:
    m = T._RE_ART.match(_sem_aspas(p))
    return int(m.group(1)) if m else None


def _bloco(orig: list[str], k: int) -> tuple[str, list[str]] | None:
    """Parágrafo de ordem do artigo k da alteradora e o bloco de nova redação que o segue."""
    ini = None
    for i, p in enumerate(orig):
        if T._classe(p) == "art" and not p.lstrip().startswith(("“", '"')) and _num_art(p) == k:
            ini = i
            break
    if ini is None:
        return None
    ordem = orig[ini]
    bloco: list[str] = []
    m = re.search(r"reda[çc][ãa]o\s*:\s*(.+)$", ordem, re.I | re.S)
    if m and not _RE_SO_PONTOS.match(m.group(1)):
        bloco.append(m.group(1).strip())
    for p in orig[ini + 1:]:
        cit = p.lstrip().startswith(("“", '"'))
        if not cit and T._classe(p) == "art" and (_num_art(p) or 0) == k + 1:
            break
        if not cit and _RE_FECHO.match(p.strip()):
            break
        bloco.append(p)
    # dispositivos colados atrás de aspas ("…compete: “X - Gerenciar…") viram parágrafos próprios
    sep = []
    for p in bloco:
        sep.extend(x for x in re.split(r"\s+(?=[“\"](?:Art(?:igo|\.)\s*\d|§\s*\d|Par[áa]grafo\s|[IVXLC]+(?:-[A-Z])?\s*[-–—]\s|[a-z]\)\s))", p) if x.strip())
    return ordem, [re.sub(r"\s*[“\"]\s*$", "", x) for x in sep]


def _rotulo(b: Base, id_: str) -> str:
    n = b.normas.get(id_)
    from .rotulos import rotulo
    return n.rotulo if n else rotulo(id_)


def _nota(b: Base, r: Relacao, verbo_masc: str, fem: bool = False) -> str:
    rot = _rotulo(b, r.origem)
    art = "pelo" if rot.startswith(("Dec", "Parecer", "Ato", "Regimento", "Estatuto", "Ofício", "Despacho", "Edital")) else "pela"
    verbo = verbo_masc[:-1] + "a" if fem else verbo_masc
    quando = f", em {_data_br(r.inicio_efeito)}" if r.inicio_efeito else ""
    chave = r.chave
    return "{{nota:%s|%s|%s %s %s%s}}" % (chave, r.origem, verbo, art, rot, quando)


def _data_br(d: str) -> str:
    d = grafo._data_norm(d) or d
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        a, m, dd = d.split("-")
        return d[:4] if (m, dd) == ("01", "01") else f"{dd}/{m}/{a}"
    return d


def _descendentes(itens: list[Item], i: int) -> int:
    """Índice após o último descendente do item i."""
    p = itens[i].path
    prof = 1 if p[1] == "" else (2 if p[2] == "" else (3 if p[3] == "" else 4))
    j = i + 1
    while j < len(itens):
        q = itens[j].path
        if itens[j].cl in ("cab", "cab2"):
            break
        if q is None:
            if itens[j].cl == "p" and not itens[j].rev:
                j += 1
                continue
            if itens[j].rev:
                j += 1
                continue
            break
        if q[0] != p[0]:
            break
        if prof == 1:
            j += 1
            continue
        if prof == 2 and q[1] == p[1] and q[2]:
            j += 1
            continue
        if prof == 3 and q[1] == p[1] and q[2] == p[2] and q[3]:
            j += 1
            continue
        break
    return j


def _acha(itens: list[Item], path: tuple) -> int | None:
    for i, it in enumerate(itens):
        if it.path == path and not it.rev:
            return i
    return None


def _onde_inserir(itens: list[Item], path: tuple) -> int | None:
    k = _chave(path)
    ult = None
    for i, it in enumerate(itens):
        if it.path and it.path[0] and _chave(it.path) <= k and (it.path[0] == path[0] or _chave(it.path)[0] < k[0]):
            ult = i
    if ult is None:
        return None
    # depois dos descendentes do anterior (e das redações antigas tachadas que o seguem)
    j = ult + 1
    while j < len(itens) and (itens[j].rev or (itens[j].path and _chave(itens[j].path) <= k and itens[j].path[0] == itens[ult].path[0])
                              or (itens[j].path is None and itens[j].cl == "p")):
        j += 1
    return j


def _fragmentado(bloco: list[str]) -> bool:
    curtos = [p for p in bloco if len(p.split()) <= 2 and not _RE_SO_PONTOS.match(p) and not _RE_CONTEXTO_ART.match(p)
              and T._classe(p) not in ("cab", "cab2")]
    return len(curtos) > 0


def compilar_norma(b: Base, id_: str) -> Resultado | None:
    n = b.normas[id_]
    if n.texto_path is None:
        return None
    t = T.ler(n.texto_path)
    res = Resultado(id_, itens=_caminhos(t.paragrafos))
    rels = [r for r in b.entrada.get(id_, []) if r.tipo in ("ALTERA", "REVOGA (parcial)", "REVOGA (total)") and not r.sugestao]
    rels.sort(key=lambda r: (grafo._data_norm(r.inicio_efeito) or "9999", r.origem, r.disp_origem))
    cache: dict[str, list[str]] = {}
    corpo = {it.path[0] for it in res.itens if it.path and not it.path[0].startswith("A")}
    anexo = {it.path[0][1:] for it in res.itens if it.path and it.path[0].startswith("A")}
    especificas = {r.origem for r in rels if grafo.alvos_do_dispositivo(r.disp_destino)}

    def resolve(n: str, cita_anexo: bool) -> str | None:
        """Artigo n do corpo da resolução ou do regulamento anexo; None se ambíguo."""
        if cita_anexo:
            return "A" + n if n in anexo else None
        if n in corpo and n in anexo:
            return None
        return "A" + n if n in anexo else n

    for r in rels:
        reg = {"origem": r.origem, "disp_origem": r.disp_origem, "disp_destino": r.disp_destino, "tipo": r.tipo}
        brutos = [a for a in grafo.alvos_do_dispositivo(r.disp_destino) if a[1] != "*"]
        cita_anexo = bool(re.search(r"anexo|regulamento", r.disp_destino or "", re.I))
        alvos = []
        for a in brutos:
            k = resolve(a[0], cita_anexo)
            if k is None:
                alvos = None
                break
            alvos.append((k,) + a[1:])
        if alvos is None:
            res.pendentes.append({**reg, "motivo": "artigo existe na resolução e no regulamento anexo; a base não diz qual"})
            continue
        if not brutos:
            if cita_anexo:
                res.pendentes.append({**reg, "motivo": "altera ou substitui anexo inteiro (não compilado automaticamente)"})
            elif r.origem in especificas:
                res.cobertas += 1  # relação geral; as específicas da mesma norma fazem a alteração
            else:
                res.pendentes.append({**reg, "motivo": "a base não identifica o dispositivo alterado"})
            continue
        ef = grafo._data_norm(r.inicio_efeito)
        if ef and ef > date.today().isoformat():
            res.pendentes.append({**reg, "motivo": "efeito futuro"})
            continue
        if r.tipo == "REVOGA (total)" and not alvos:
            res.pendentes.append({**reg, "motivo": "revogação da norma inteira (ver situação)"})
            continue
        if r.tipo.startswith("REVOGA"):
            feitos = 0
            for a in alvos:
                i = _acha(res.itens, a)
                if i is None:
                    continue
                fim = _descendentes(res.itens, i)
                fem = bool(a[3])
                for j in range(i, fim):
                    res.itens[j].rev = True
                res.itens[i].nota = _nota(b, r, "Revogado", fem)
                feitos += 1
            if feitos and feitos == len(alvos):
                res.aplicadas.append({**reg, "operacao": "revogação", "dispositivos": len(alvos)})
            else:
                res.pendentes.append({**reg, "motivo": "dispositivo revogado não localizado no texto" if alvos else "sem dispositivo identificável"})
            continue
        # ALTERA: precisa do texto da alteradora
        o = b.normas.get(r.origem)
        if not o or o.texto_path is None:
            res.pendentes.append({**reg, "motivo": "sem texto da alteradora"})
            continue
        if r.origem not in cache:
            cache[r.origem] = T.ler(o.texto_path).paragrafos
        m = re.match(r"\s*art(?:igo)?s?\.?\s*(\d+)", r.disp_origem or "", re.I)
        k_orig = int(m.group(1)) if m else _artigo_da_ordem(cache[r.origem], brutos[0][0])
        if k_orig is None:
            res.pendentes.append({**reg, "motivo": "artigo da alteradora que dá a ordem não identificado"})
            continue
        achado = _bloco(cache[r.origem], k_orig)
        if not achado:
            res.pendentes.append({**reg, "motivo": "artigo de origem não localizado no texto da alteradora"})
            continue
        ordem, bloco = achado
        if _RE_ORDEM_REVOGA.search(ordem) and not _RE_ORDEM_REDACAO.search(ordem):
            res.pendentes.append({**reg, "motivo": "ordem de revogação registrada como alteração"})
            continue
        if not _RE_ORDEM_REDACAO.search(ordem) and not _RE_ORDEM_ACRESCE.search(ordem):
            res.pendentes.append({**reg, "motivo": "a alteradora não traz nova redação"})
            continue
        unidades = [p for p in bloco if not _RE_SO_PONTOS.match(p) and not _RE_CONTEXTO_ART.match(p)]
        if not unidades or _fragmentado(bloco) or any(T._classe(p) in ("cab", "cab2") for p in unidades):
            res.pendentes.append({**reg, "motivo": "nova redação não reconhecida com segurança (texto fragmentado ou título)"})
            continue
        ok = _aplica_bloco(b, r, res, bloco, alvos, lambda n: resolve(n, cita_anexo), bool(_RE_ORDEM_ACRESCE.search(ordem)))
        if ok:
            res.aplicadas.append({**reg, "operacao": "nova redação" if not _RE_ORDEM_ACRESCE.search(ordem) else "acréscimo/nova redação", "dispositivos": ok})
        else:
            res.pendentes.append({**reg, "motivo": "dispositivo da nova redação não casa com o texto"})
    # artigo-resumo da alteradora ("Alterar os arts. 31, 102 e 114…") quando os artigos seguintes dela deram as novas redações
    feitas = {a["origem"] for a in res.aplicadas}
    resto = []
    for p in res.pendentes:
        if p["motivo"] == "a alteradora não traz nova redação" and p["origem"] in feitas:
            res.cobertas_lista.append({**p, "motivo": "artigo-resumo; as novas redações vêm nos artigos seguintes da mesma alteradora"})
        else:
            resto.append(p)
    res.pendentes = resto
    return res


def _igual(a: str, c: str) -> bool:
    f = lambda x: re.sub(r"[^\w]", "", re.sub(r"\{\{nota:[^}]*\}\}", "", x)).lower().replace("o", "º").replace("º", "")
    return f(a) == f(c)


def _artigo_da_ordem(orig: list[str], art: str) -> int | None:
    """Na alteradora, o artigo que manda dar nova redação ao art. <art> (quando a base não diz)."""
    rx = re.compile(r"\bart(?:igo)?\.?\s*%s\s*[ºo°]?\b" % re.escape(art.lstrip("A").split("-")[0]), re.I)
    achados = [_num_art(p) for p in orig if T._classe(p) == "art" and not p.lstrip().startswith(("“", '"'))
               and rx.search(p[6:]) and (_RE_ORDEM_REDACAO.search(p) or _RE_ORDEM_ACRESCE.search(p))]
    return achados[0] if len(achados) == 1 else None


def _aplica_bloco(b: Base, r: Relacao, res: Resultado, bloco: list[str], alvos: list[tuple], resolve, acrescimo: bool) -> int:
    art = alvos[0][0]
    cam = [art, "", "", ""]
    novos: list[tuple[tuple, str, str]] = []
    for p in bloco:
        if _RE_SO_PONTOS.match(p):
            continue
        s = _sem_aspas(p)
        cl = T._classe(s)
        resto = re.sub(r"^\s*(?:Art(?:igo|\.)?\s*\.?\s*\d+\s*[ºo°]?(?:-[A-Z])?\.?|§\s*\d+\s*[ºo°]?\.?|Par[áa]grafo\s+[úu]nico\.?|[IVXLC]+(?:-[A-Z])?\s*[-–—.)]|[a-z]\))", "", s, flags=re.I)
        contexto_sub = cl in ("par", "inc", "ali") and _RE_SO_PONTOS.match(resto or "")
        if _RE_CONTEXTO_ART.match(p):
            n = _num_art(p)
            if n is not None:
                k = resolve(T._chave_artigo(s) if T._RE_ART.match(s) else str(n))
                if k is None:
                    return 0
                cam = [k, "", "", ""]
            continue
        if cl == "art":
            k = resolve(T._chave_artigo(s))
            if k is None:
                return 0
            cam = [k, "", "", ""]
            path = (cam[0], "", "", "")
        elif cl == "par":
            m = T._RE_PAR_NUM.match(s)
            cam[1:] = ["u" if T._RE_PAR_UN.match(s) else (m.group(1) if m else "?"), "", ""]
            path = (cam[0], cam[1], "", "")
        elif cl == "inc":
            cam[2:] = [_inciso(s) or "?", ""]
            if not cam[1]:
                cam[1] = "caput"
            path = (cam[0], cam[1], cam[2], "")
        elif cl == "ali":
            m = T._RE_ALI_LET.match(s)
            cam[3] = m.group(1) if m else "?"
            path = (cam[0], cam[1], cam[2], cam[3])
        else:
            return 0  # parágrafo sem identificação: não se sabe onde fica
        if "?" in path:
            return 0
        if contexto_sub:  # "III - ......": o inciso fica como está; só situa o que vem abaixo
            continue
        if re.search(r"\.{5,}|…{2,}|\s(?:§\s*\d|Par[áa]grafo\s+(?:\d|[úu]nico))|[:;]\s*[“\"]?[IVXLC]+\s*[-–—]\s", s[8:]):
            return 0  # vários dispositivos colados num parágrafo (texto mal separado): não aplica
        # inciso sem § no bloco, mas a base diz qual § (ex.: "Art. 160, §1º, II")
        if path[1] == "caput" and path[2]:
            for a in alvos:
                if a[0] == path[0] and a[2] == path[2] and a[1] not in ("", "caput"):
                    path = (path[0], a[1], path[2], path[3])
        novos.append((path, s, cl))
    if not novos or any(p[0] != art and not any(a[0] == p[0] for a in alvos) for p, _, _ in novos):
        return 0
    # tudo ou nada: sem ordem de acréscimo, todo dispositivo da nova redação tem de existir no texto
    if not acrescimo and any(_acha(res.itens, p) is None for p, _, _ in novos):
        return 0
    feitos = 0
    for path, s, cl in novos:
        i = _acha(res.itens, path)
        fem = bool(path[3])
        if i is not None and _igual(res.itens[i].texto, s):
            feitos += 1  # a nova redação repete a anterior: nada muda
            continue
        if i is None and path[1].isdigit() and not path[2]:
            u = _acha(res.itens, (path[0], "u", "", ""))
            if u is not None and path[1] == "1":  # parágrafo único renumerado como § 1º
                res.itens[u].rev = True
                res.itens.insert(u + 1, Item(s + " " + _nota(b, r, "Redação dada"), cl, path))
                feitos += 1
                continue
        if i is not None:
            res.itens[i].rev = True
            res.itens.insert(i + 1, Item(s + " " + _nota(b, r, "Redação dada"), cl, path))
        else:
            j = _onde_inserir(res.itens, path)
            if j is None:
                return feitos
            res.itens.insert(j, Item(s + " " + _nota(b, r, "Incluído", fem), cl, path))
        feitos += 1
    return feitos


def _md(res: Resultado, n, t_orig_path: Path, raiz: Path) -> str:
    sha = hashlib.sha256(t_orig_path.read_bytes()).hexdigest()
    cab = {
        "id": res.id,
        "versao": "compilação do Farol (não oficial): texto original com as alterações lidas nas normas alteradoras",
        "texto_original": str(t_orig_path.relative_to(raiz)).replace("\\", "/"),
        "texto_original_sha256": sha,
        "alteracoes_aplicadas": len(res.aplicadas),
        "alteracoes_pendentes": len(res.pendentes),
        "gerado_por": "python -m farol compilar (farol/compila.py)",
        "data_compilacao": date.today().isoformat(),
    }
    linhas = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in cab.items()]
    linhas += ["aplicadas:"] + [f"  - {json.dumps(a, ensure_ascii=False)}" for a in res.aplicadas]
    linhas += ["pendentes:"] + [f"  - {json.dumps(a, ensure_ascii=False)}" for a in res.pendentes]
    linhas += ["cobertas:"] + [f"  - {json.dumps(a, ensure_ascii=False)}" for a in res.cobertas_lista]
    linhas += ["---", "", f"# {n.rotulo} (compilação do Farol, não oficial)", "",
               "> Texto gerado automaticamente: a redação original com as alterações das normas alteradoras aplicadas. "
               "Não é texto oficial; em caso de dúvida, prevalece a publicação oficial de cada norma.", "", "## Texto integral", ""]
    for it in res.itens:
        s = it.texto
        if it.rev and not s.lstrip().startswith("~~"):
            s = f"~~{s}~~"
        if it.nota:
            s += " " + it.nota
        linhas += [s, ""]
    return "\n".join(linhas)


def candidatas(b: Base) -> list[str]:
    ids = []
    for n in b.normas.values():
        if n.texto_path is None or not n.id.startswith("UFPB") or n.situacao_chave == "revogada":
            continue
        if getattr(n, "consolidado_path", None) is not None and "COMPILADOS" not in str(n.consolidado_path):
            continue  # já tem consolidação oficial
        v = str(T.ler(n.texto_path).cabecalho.get("versao") or "")
        if re.search(r"compilad|consolidad", v) and "não incorporadas" not in v:
            continue
        if any(r.tipo in ("ALTERA", "REVOGA (parcial)") and not r.sugestao for r in b.entrada.get(n.id, [])):
            ids.append(n.id)
    return sorted(ids)


def gerar(raiz: Path) -> dict:
    b = Base.carregar(raiz)
    saida = raiz / "textos" / "COMPILADOS"
    saida.mkdir(parents=True, exist_ok=True)
    for f in saida.glob("*.md"):
        f.unlink()
    relat = {"data": date.today().isoformat(), "normas": {}}
    tot_a = tot_p = escritas = 0
    for id_ in candidatas(b):
        res = compilar_norma(b, id_)
        if res is None:
            continue
        relat["normas"][id_] = {"aplicadas": res.aplicadas, "pendentes": res.pendentes, "cobertas": res.cobertas_lista}
        tot_a += len(res.aplicadas)
        tot_p += len(res.pendentes)
        if res.aplicadas:
            n = b.normas[id_]
            (saida / f"{id_}.md").write_text(_md(res, n, n.texto_path, raiz), encoding="utf-8", newline="\n")
            escritas += 1
    relat["resumo"] = {"normas_candidatas": len(relat["normas"]), "compilacoes_escritas": escritas,
                       "alteracoes_aplicadas": tot_a, "alteracoes_pendentes": tot_p}
    (raiz / "base" / "controles" / "compilacao.json").write_text(json.dumps(relat, ensure_ascii=False, indent=1), encoding="utf-8")
    return relat["resumo"]
