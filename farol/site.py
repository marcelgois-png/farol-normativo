"""Geração do site estático em site/ a partir da base e dos textos."""

from __future__ import annotations

import csv
import html
import json
import re
import shutil
from collections import Counter
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from . import grafo, texto as mod_texto
from .base import Base, Norma
from .rotulos import CHAVE_RELACAO, NIVEIS, NOME_NIVEL, NOME_SITUACAO, rotulo as fn_rotulo, slug

AQUI = Path(__file__).parent
DESTAQUES = [
    "UFPB-CONSUNI-RES-07-2002", "UFPB-REGIMENTO-GERAL", "UFPB-CONSUNI-RES-279-1978",
    "UFPB-CONSUNI-RES-257-1979", "UFPB-CONSEPE-RES-29-2020", "BR-LEI-9394-1996",
    "BR-LEI-8112-1990", "UFPB-NT-MINUTA-ESTATUTO-2019",
]
_RE_ID = re.compile(r"\b((?:UFPB|BR|PB|OUTRO)-[A-Z0-9?\-]+-[0-9A-Z]+-(?:\d{4}|\?))\b")
_RE_DISP_RESTO = re.compile(r"\bart(?:igo)?s?\.?\s*|\d+\s*[ºo°]?(?:-[A-Za-z]\b)?|\b(?:e|a|ou|até)\b|[;,]", re.I)


def _tabelas_md(htm: str) -> str:
    """Tabelas vindas do Markdown ganham a caixa de rolagem com cabeçalho fixo (.tabela)."""
    return htm.replace("<table>", '<div class="tabela"><table>').replace("</table>", "</table></div>")


def _br(v) -> str:
    try:
        return f"{int(v):,}".replace(",", ".")
    except (TypeError, ValueError):
        return str(v)


def _data_br(d: str) -> str:
    d = (d or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d):
        a, m, dd = d.split("-")
        return f"{dd}/{m}/{a}"
    return d or "—"


class Gerador:
    def __init__(self, raiz: str | Path, saida: str | Path | None = None):
        self.raiz = Path(raiz)
        self.saida = Path(saida) if saida else self.raiz / "site"
        self.base = Base.carregar(self.raiz)
        self.env = Environment(
            loader=FileSystemLoader(str(AQUI / "templates")),
            autoescape=select_autoescape(["html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        b = self.base
        self.env.filters["br"] = _br
        self.env.filters["slug"] = slug
        self.env.filters["data_br"] = _data_br
        from .formas import FORMA_SITUACAO, NOME_FORMA, caminho
        self.env.globals["forma"] = lambda k, r=13, c=22: caminho(FORMA_SITUACAO.get(k, "circulo"), r, c, c)
        self.env.globals["nome_forma"] = lambda k: NOME_FORMA[FORMA_SITUACAO.get(k, "circulo")]
        self.env.filters["nome_situacao"] = lambda k: NOME_SITUACAO.get(k, k)
        self.env.filters["nome_nivel"] = lambda k: NOME_NIVEL.get(k, k)
        self.env.filters["rotulo"] = lambda i: b.normas[i].rotulo if i in b.normas else fn_rotulo(i)
        self.env.filters["ids_para_links"] = self._ids_para_links
        self.env.filters["abbr_ocr"] = self._abbr_ocr
        self.env.globals["OCR_EXPLICACAO"] = self._OCR
        self.meta = {"rodada": "Rodada 6", "data_base": "2026-11-30", "data_base_br": "30/11/2026"}
        self.contadores: Counter = Counter()

    # ---- utilidades ----------------------------------------------------
    def _ids_para_links(self, s: str):
        from markupsafe import Markup

        def sub(m):
            i = m.group(1)
            if i in self.base.normas:
                return f'<a href="{self._raiz_rel}norma/{slug(i)}/" target="_blank" rel="noopener">{html.escape(self.base.normas[i].rotulo)}</a>'
            return html.escape(i)

        return Markup(_RE_ID.sub(sub, html.escape(s or "")))

    _OCR = ("OCR (reconhecimento óptico de caracteres): o texto foi lido automaticamente da imagem do PDF digitalizado, "
            "sem camada de texto; números e letras podem ter sido trocados. Confira no PDF oficial antes de citar.")

    def _abbr_ocr(self, s: str):
        """Marca a sigla OCR com a explicação (aparece ao passar o mouse)."""
        from markupsafe import Markup

        return Markup(html.escape(s or "").replace("OCR", f'<abbr class="tip" tabindex="0" data-tip="{html.escape(self._OCR)}">OCR</abbr>'))

    _raiz_rel = "../../"

    def _escrever(self, rel: str, conteudo: str) -> None:
        p = self.saida / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(conteudo, encoding="utf-8")

    def _render(self, tpl: str, rel: str, raiz: str, **ctx) -> None:
        self._raiz_rel = raiz
        t = self.env.get_template(tpl)
        ctx.setdefault("meta", self.meta)
        self._escrever(rel, t.render(raiz=raiz, **ctx))

    # ---- etapas --------------------------------------------------------
    def gerar(self, limite_textos: int | None = None) -> dict:
        b = self.base
        if self.saida.exists():
            shutil.rmtree(self.saida)
        (self.saida / "assets").mkdir(parents=True)
        for f in (AQUI / "static").iterdir():
            shutil.copy(f, self.saida / "assets" / f.name)
        self._dados()
        self._index()
        self._normas(limite_textos)
        self._teia()
        self._busca()
        self._estrutura()
        self._vigencia()
        self._divergencias()
        self._fila()
        self._sobre()
        (self.saida / ".nojekyll").write_text("")
        return dict(self.contadores)

    def _dados(self):
        d = grafo.dados_teia(self.base)
        self.meta_teia = d["meta"]
        self._escrever("dados/teia.json", json.dumps(d, ensure_ascii=False, separators=(",", ":")))
        self._escrever("dados/fichas.json", json.dumps(grafo.dados_fichas(self.base), ensure_ascii=False, separators=(",", ":")))

    def _index(self):
        b = self.base
        dest = [b.normas[i] for i in DESTAQUES if i in b.normas]
        m = dict(self.meta_teia)
        self._render("index.html", "index.html", "./", secao="inicio", meta={**self.meta, **m}, destaques=dest)

    _MASC = ("Dec", "Parecer", "Ato", "Regimento", "Estatuto", "Ofício", "Despacho", "Edital", "Ac")

    def _marcador(self, n: Norma, marcas: dict):
        """Marca em linha, no estilo dos textos compilados: "(Revogado pela Res. X, em 12/05/2011)".
        Devolve (html, tachar): o dispositivo fica tachado só com revogação já em efeito,
        fora de conflito de vigência e sem alteração posterior registrada no mesmo dispositivo."""
        b = self.base
        hoje = date.today().isoformat()
        conflito = n.situacao_chave in ("conflito", "verificar")

        def um(alvo, r, unidade):
            o = b.normas.get(r.origem)
            rot = o.rotulo if o else fn_rotulo(r.origem)
            art = "pelo" if rot.startswith(self._MASC) else "pela"
            fem = bool(alvo[3]) and not unidade
            ef = grafo._data_norm(r.inicio_efeito)
            futuro = bool(ef) and ef > hoje
            if r.tipo.startswith("REVOGA"):
                verbo = f"Revogação programada {art}" if futuro else ("Revogada " if fem else "Revogado ") + art
            elif r.tipo == "SUPERA":
                verbo = ("Superada " if fem else "Superado ") + art
            else:
                verbo = ("Alterada " if fem else "Alterado ") + art
            anc = (mod_texto._ancora_dispositivo(r.disp_origem) or "#texto") if (o and o.texto_path) else ""
            link = (f'<a href="../../norma/{slug(r.origem)}/{anc}" target="_blank" rel="noopener">{html.escape(rot)}</a>'
                    if o else html.escape(rot))
            quando = (" a partir de " if futuro else ", em ") + _data_br(r.inicio_efeito) if r.inicio_efeito else ""
            det = [r.tipo]
            if r.disp_origem and r.disp_origem != "norma inteira":
                det.append(f"dispositivo de origem: {r.disp_origem}")
            det.append(f"dispositivo alcançado (base): {r.disp_destino}")
            if r.ressalva:
                det.append(r.ressalva)
            det.append(f"fonte: {r.base or '—'}" + (f", confiança {r.confianca}" if r.confianca else ""))
            if r.trecho:
                det.append(f"“{r.trecho[:300]}{'…' if len(r.trecho) > 300 else ''}”")
            if r.tipo == "ALTERA" and not unidade:
                det.append("A nova redação está no texto da norma alteradora.")
            tip = html.escape(" · ".join(det), quote=True)
            pre = f"{html.escape(unidade)}: " if unidade else ""
            return (f'<span class="marca {r.chave}">({pre}{verbo} {link}{quando}'
                    f'<abbr class="tip" tabindex="0" data-tip="{tip}" aria-label="detalhes">ⓘ</abbr>)</span>'), futuro

        def marcador(alvo, unidade):
            rels = marcas.get(alvo, [])
            partes, tachar = [], False
            ult_rev = None
            for r in rels:
                h, futuro = um(alvo, r, unidade)
                partes.append(h)
                if r.tipo.startswith("REVOGA") and not futuro:
                    tachar, ult_rev = True, grafo._data_norm(r.inicio_efeito) or ""
            if tachar and any(r.tipo == "ALTERA" and (grafo._data_norm(r.inicio_efeito) or "") > (ult_rev or "") for r in rels):
                tachar = False  # alteração posterior à revogação: leitura em conflito, não se tacha
            return " ".join(partes), (tachar and not conflito and unidade is None)

        return marcador

    def _nota_artigo(self, art: str, rels: list) -> str:
        """Bloco HTML inserido sob o caput do artigo: quem o altera, revoga ou supera."""
        b = self.base
        itens = []
        for r in rels:
            n = b.normas.get(r.origem)
            rot = html.escape(n.rotulo if n else fn_rotulo(r.origem))
            anc = (mod_texto._ancora_dispositivo(r.disp_origem) or "#texto") if (n and n.texto_path) else ""
            link = f'<a class="n" href="../../norma/{slug(r.origem)}/{anc}" target="_blank" rel="noopener">{rot}</a>' if n else rot
            det = []
            if r.disp_origem and r.disp_origem != "norma inteira":
                det.append(f"na outra: {html.escape(r.disp_origem)}")
            if _RE_DISP_RESTO.sub("", r.disp_destino or "").strip(" ;,.-–()"):  # há mais que a lista de artigos
                det.append(f"alcança: {html.escape(r.disp_destino[:140])}")
            if r.inicio_efeito:
                det.append(f"efeito desde {_data_br(r.inicio_efeito)}")
            if r.ressalva:
                det.append(html.escape(r.ressalva))
            det.append(f"fonte: {html.escape(r.base or '—')}" + (f" · confiança {html.escape(r.confianca)}" if r.confianca else ""))
            q = f'<span class="q">“{html.escape(r.trecho[:240])}{"…" if len(r.trecho) > 240 else ""}”</span>' if r.trecho else ""
            itens.append(f'<div class="it"><span class="k {r.chave}">{html.escape(r.tipo)}</span>{link}<span class="d">{" · ".join(det)}</span>{q}</div>')
        chaves = {r.chave for r in rels}
        classe = "R" if "R" in chaves else "P" if "P" in chaves else "S" if "S" in chaves and "A" not in chaves else "A"
        return (f'<div class="nota-art {classe}" role="note"><span class="t">Vigência deste artigo · registrado na base</span>'
                + "".join(itens) + "</div>")

    def _normas(self, limite_textos):
        b = self.base
        decisoes = {d["norma"]: d for d in b.decisoes.get("situacao", [])}
        feitos_texto = 0
        for n in b.normas.values():
            texto_html = ""
            n_links = n_arts = n_notas = 0
            versao = ""
            cons = None  # texto consolidado (oficial da SODS ou compilação do Farol), mostrado como principal
            if n.texto_path is not None and (limite_textos is None or feitos_texto < limite_textos):
                try:
                    t = mod_texto.ler(n.texto_path)
                    lig = mod_texto.Ligador(grafo.citacoes_para_links(b, n), prefixo="../../norma/")
                    marcas = grafo.notas_por_dispositivo(b, n.id)
                    mc = self._marcador(n, marcas)
                    if n.consolidado_path is not None:
                        tc = mod_texto.ler(n.consolidado_path)
                        oficial = n.consolidado_path.parent.name == "CONSOLIDADOS"
                        if oficial:  # só o que a SODS não poderia ter incluído: superação por lei e atos posteriores à página
                            corte = str(tc.cabecalho.get("atualizacao_pagina") or "")
                            ok = lambda r: r.tipo == "SUPERA" or (grafo._data_norm(r.inicio_efeito) or "") > corte
                        else:
                            feitas = {(a.get("origem"), a.get("disp_origem")) for a in (tc.cabecalho.get("aplicadas") or []) + (tc.cabecalho.get("cobertas") or [])}
                            ok = lambda r: (r.origem, r.disp_origem) not in feitas
                        mcons = {a: [r for r in rs if ok(r)] for a, rs in marcas.items()}
                        mcons = {a: rs for a, rs in mcons.items() if rs}
                        mcc = self._marcador(n, mcons)
                        lig_c = mod_texto.Ligador(grafo.citacoes_para_links(b, n), prefixo="../../norma/")
                        html_c, ind_c = mod_texto.render_html(tc, lig_c, marcas=mcons, marcador=lambda a, u: (mcc(a, u)[0], False))
                        cab = tc.cabecalho
                        cons = {"html": html_c, "oficial": oficial, "versao": str(cab.get("versao") or ""),
                                "fonte": cab.get("fonte_oficial") or "", "atualizacao": cab.get("atualizacao_pagina") or "",
                                "aplicadas": len(cab.get("aplicadas") or []), "pendentes": len(cab.get("pendentes") or []),
                                "n_arts": len(ind_c), "n_marcas": sum(1 for a in mcons if a[0] in ind_c), "links": lig_c.contagem}
                        self.contadores["textos_consolidados_oficiais" if oficial else "textos_compilados_farol"] += 1
                    texto_html, indice = mod_texto.render_html(t, lig, marcas=marcas, marcador=mc, prefixo="orig-" if cons else "")
                    n_links, n_arts = lig.contagem, len(indice)
                    n_notas = sum(1 for a in marcas if a[0] in indice)
                    versao = str(t.cabecalho.get("versao") or "")
                    feitos_texto += 1
                    self.contadores["textos"] += 1
                    self.contadores["links_em_textos"] += n_links
                    self.contadores["artigos_ancorados"] += n_arts
                    self.contadores["artigos_anotados"] += n_notas
                except Exception as e:  # noqa: BLE001 — um texto ruim não derruba o site
                    self.contadores["textos_com_erro"] += 1
                    texto_html = f'<p class="hint">Não foi possível renderizar o texto: {html.escape(str(e))}</p>'
            entrada = [(r, r.origem) for r in b.entrada.get(n.id, [])]
            saida = [(r, r.destino) for r in b.saida.get(n.id, [])]
            entrada.sort(key=lambda x: (x[0].citacao_simples, x[0].tipo, x[1]))
            saida.sort(key=lambda x: (x[0].citacao_simples, x[0].tipo, x[1]))
            irmas, paralelas = grafo.sugestoes(b, n.id)
            self._render(
                "norma.html", f"norma/{slug(n.id)}/index.html", "../../",
                secao="norma", n=n, entrada=entrada, saida=saida,
                dispositivos=grafo.por_dispositivo(b, n.id), irmas=irmas, paralelas=paralelas,
                decisao=decisoes.get(n.id), texto_html=texto_html, cons=cons, n_links=n_links, n_arts=n_arts, n_notas=n_notas, versao=versao,
                descricao=(n.ementa or n.ementa_sigrh)[:160],
            )
            self.contadores["paginas_norma"] += 1

    def _teia(self):
        self._render("teia.html", "teia/index.html", "../", secao="teia")

    def _busca(self):
        self._render("busca.html", "busca/index.html", "../", secao="busca")

    def _link(self, i: str) -> str:
        n = self.base.normas.get(i)
        return f'<a href="../norma/{slug(i)}/">{html.escape(n.rotulo if n else i)}</a>'

    def _vigencia(self):
        b = self.base
        por = Counter(n.situacao_chave for n in b.normas.values())
        resumo = [(NOME_SITUACAO[k], v) for k, v in sorted(por.items(), key=lambda kv: -kv[1])]
        blocos = []
        # normas da UFPB com alteração ou revogação, por situação
        for chave, titulo, texto in [
            ("conflito", "Conflitos de vigência",
             "Casos em que os próprios textos oficiais se contradizem sobre a norma estar ou não em vigor. Os quatro registrados são de três tipos: "
             "(1) uma resolução posterior declara a norma revogada, mas outra resolução do mesmo processo, ou do mesmo Conselho em data posterior, "
             "continua a alterá-la ou a tratá-la como vigente; (2) a revogação, lida ao pé da letra, atinge a norma inteira, mas o contexto do ato revogador "
             "mostra que o alvo eram só alguns dispositivos; (3) a revogação cita um número que, pelo assunto, parece ser de outra norma (erro material provável). "
             "Em cada caso há duas leituras possíveis: a literal (revogada) e a do contexto (em vigor, ou revogada só em parte). O Farol registra as duas, "
             "com a fonte de cada uma, e não decide qual prevalece: essa escolha cabe à Procuradoria Federal junto à UFPB ou ao Conselho que editou os atos. "
             "A coluna Base mostra os atos envolvidos; o registro completo está em Divergências."),
            ("verificar", "A verificar",
             "O arquivo publicado no SIGRH para estas normas contém o texto de outra norma; sem o texto correto não é possível conferir a vigência. "
             "A situação permanece em aberto até que a SODS forneça o arquivo certo."),
            ("revogada", "Normas revogadas",
             "Revogação expressa e integral, declarada no texto de uma norma posterior (\"fica revogada a Resolução nº…\") e conferida nesse texto, "
             "não apenas no registro do SIGRH. A norma deixou de valer inteira; o texto fica no acervo para consulta histórica."),
            ("alterada", "Normas alteradas ou revogadas em parte",
             "Parte dos dispositivos foi alterada ou revogada por norma posterior, ou perdeu efeito porque uma norma superior passou a dispor de outro modo "
             "(SUPERA, sem revogação expressa). O restante continua em vigor. No texto integral de cada uma, os artigos alcançados trazem a anotação com a norma que os alcança."),
        ]:
            linhas = []
            for n in sorted((x for x in b.normas.values() if x.situacao_chave == chave and not x.federal), key=lambda x: (x.orgao, x.ano, x.numero)):
                linhas.append([self._link(n.id), html.escape(n.orgao), html.escape(n.ano), html.escape(n.situacao), self._ids_para_links_html(n.situacao_base)])
            blocos.append({"id": chave, "titulo": titulo + " (UFPB)", "texto": texto, "colunas": ["Norma", "Órgão", "Ano", "Situação", "Base"], "linhas": linhas})
        self._render("painel.html", "vigencia/index.html", "../", secao="vigencia", titulo="Quadro de vigência",
                     lead="Situação de cada norma conforme o texto das normas posteriores: vigente (sem alteração ou revogação registrada), alterada ou revogada em parte, revogada, "
                          "em tramitação, a verificar ou em conflito de vigência. O texto prevalece sobre o registro do SIGRH; norma inferior não altera nem revoga superior; "
                          "revogação expressa prevalece sobre alteração posterior (LINDB, art. 2º, § 3º). As normas federais seguem a anotação do texto compilado do planalto e das notas oficiais do CNE. "
                          "Os quadros abaixo listam só as normas da UFPB.",
                     resumo=resumo, blocos=blocos)

    def _estrutura(self):
        """Estatuto, regimentos comuns e minuta em tramitação: a espinha dorsal do acervo."""
        b = self.base
        descr = {
            "UFPB-CONSUNI-RES-07-2002": "Norma máxima da universidade (N5), homologada pela Portaria MEC 3.198/2002. Define fins, estrutura, órgãos e competências; é a base de todos os regimentos.",
            "UFPB-REGIMENTO-GERAL": "Disciplina a organização e o funcionamento comuns aos órgãos e serviços da UFPB (art. 107 do Estatuto). Texto consolidado pela SODS, com as redações revogadas tachadas.",
            "UFPB-CONSUNI-RES-279-1978": "Regimento dos Órgãos Deliberativos da Administração Superior: funcionamento do CONSUNI, do CONSEPE e do Conselho Curador, sessões, pedidos de reconsideração e recursos.",
            "UFPB-CONSUNI-RES-257-1979": "Regimento da Reitoria: estrutura e atribuições dos órgãos executivos da administração superior.",
            "UFPB-ESTATUTO-ANTERIOR-2002": "Estatuto substituído pela Res. CONSUNI 07/2002; citado por normas antigas e ainda sem texto no acervo.",
            "UFPB-NT-MINUTA-ESTATUTO-2019": "Minuta do novo Estatuto aprovada no CONSEPE (16/03/2020) e em análise no CONSUNI. Sem força normativa: serve só para sinalizar a mudança em discussão.",
        }
        def bloco(titulo, texto, niveis):
            linhas = []
            for n in sorted((x for x in b.normas.values() if x.nivel in niveis), key=lambda x: (NIVEIS.index(x.nivel), x.ano, x.orgao)):
                alt = [r for r in b.entrada.get(n.id, []) if r.tipo in grafo.TIPOS_VIGENCIA and not r.sugestao]
                arts = {a for r in alt for a in grafo.artigos_do_dispositivo(r.disp_destino)}
                situ = f'<span class="pill {n.situacao_chave}">{html.escape(NOME_SITUACAO.get(n.situacao_chave, n.situacao_chave))}</span>'
                texto_col = (f'<a href="../norma/{slug(n.id)}/#texto">texto integral</a><br><span class="hint">{html.escape(n.metodo_texto or "")}</span>'
                             if n.texto_path else '<span class="hint">sem texto no acervo</span>')
                vig = (f"{len(alt)} relação(ões) de alteração, revogação ou superação; {len(arts)} artigo(s) alcançado(s)" if alt else "nenhuma registrada")
                linhas.append([self._link(n.id) + f'<br><span class="hint">{html.escape(descr.get(n.id, n.ementa or n.ementa_sigrh)[:300])}</span>',
                               f'<span class="pill lvl">{n.nivel}</span>', situ, html.escape(vig), texto_col])
            return {"id": niveis[0].lower(), "titulo": titulo, "texto": texto, "colunas": ["Norma", "Nível", "Situação", "Vigência registrada", "Texto"],
                    "larguras": ["34%", "8%", "15%", "23%", "20%"], "linhas": linhas}
        blocos = [
            bloco("Estatuto (N5)", "Res. CONSUNI 07/2002. Cada alteração anotada no texto consolidado foi conferida com a resolução alteradora.", ["N5"]),
            bloco("Regimentos comuns (N6)", "Previstos no art. 107 do Estatuto: Regimento Geral, Regimento dos Órgãos Deliberativos (Res. 279/78) e Regimento da Reitoria (Res. 257/79).", ["N6"]),
            bloco("Em tramitação (NT)", "Sem força normativa. O Farol mostra o que a minuta prevê e deixa claro que ainda não vigora.", ["NT"]),
            bloco("Regimentos de unidades (N8)", "Regimentos internos das pró-reitorias, superintendências e centros de ensino listados no site oficial da UFPB. Os que já têm texto vieram do anexo da resolução do conselho superior que os aprovou, com a situação herdada dela; os demais seguem na fila de coleta, sem número nem data até que o texto seja localizado.", ["N8"]),
        ]
        self._render("painel.html", "estrutura/index.html", "../", secao="estrutura", titulo="Estatuto e regimentos",
                     lead="As normas estruturais da UFPB, de onde partem as demais: o Estatuto, os três regimentos comuns e a minuta do novo Estatuto. No texto integral de cada uma, os artigos alterados, revogados ou superados trazem a anotação e o link para a norma que os alcança.",
                     resumo=None, blocos=blocos)

    def _ids_para_links_html(self, s: str) -> str:
        def sub(m):
            i = m.group(1)
            return self._link(i) if i in self.base.normas else html.escape(i)
        h = _RE_ID.sub(sub, html.escape(s or ""))
        # negrito e código herdados do registro em Markdown
        h = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", h)
        return re.sub(r"`([^`]+)`", r"<code>\1</code>", h)

    def _divergencias(self):
        """Tabela única das divergências, a partir de base/divergencias/catalogo.csv (scripts/catalogo_divergencias.py)."""
        b = self.base
        cat, rows = self._catalogo_divergencias()
        linhas = []
        for r in rows:
            g = int(r["gravidade"])
            obs = (f"<b>{html.escape(r['onde'])}</b> — " if r["onde"] and r["onde"] != r["norma"] else "") + self._ids_para_links_html(r["observacao"])
            linhas.append([
                f'<span class="mono">{html.escape(r["numero"])}</span>',
                f'<span class="k">{r["subtipo"]}</span> <span class="hint">{html.escape(cat.SUBTIPOS[r["subtipo"]])}</span>',
                f'<span class="pill g{g}">{g} · {cat.NOME_GRAVIDADE[g]}</span>',
                self._link(r["norma"]) if r["norma"] in b.normas else html.escape(r["norma"] or "—"),
                self._link(r["outra"]) if r["outra"] in b.normas else html.escape(r["outra"] or "—"),
                obs,
                self._ids_para_links_html(r["encaminhamento"]) or "—",
                html.escape(r["fonte"]) + (f' · <b>{html.escape(r["registro"])}</b>' if r["registro"] else ""),
            ])
        por_cat = Counter(r["categoria"] for r in rows)
        por_g = Counter(int(r["gravidade"]) for r in rows)
        resumo = [(f"divergências", len(rows))] + [(f"{c} · {cat.CATEGORIAS[c].split(' — ')[0]}", por_cat[c]) for c in sorted(por_cat)] + [(f"gravidade {g} · {cat.NOME_GRAVIDADE[g]}", por_g[g]) for g in sorted(por_g, reverse=True)]
        blocos = [{"id": "catalogo", "titulo": "Catálogo de divergências", "texto": "Uma linha por divergência, de todas as rodadas e conferências. Clique no título de uma coluna para ordenar; use o campo acima da tabela para filtrar por número, categoria, norma ou palavra. O significado das categorias, dos subtipos e dos graus de gravidade está em Sobre › Divergências.",
                   "colunas": ["Nº", "Categoria e subtipo", "Gravidade", "Norma", "Outra norma", "O que se observa", "Encaminhamento ou decisão", "Fonte · registro"],
                   "larguras": ["6%", "15%", "10%", "11%", "10%", "22%", "16%", "10%"], "linhas": linhas}]
        self._render("painel.html", "divergencias/index.html", "../", secao="divergencias", titulo="Divergências e decisões",
                     lead="Tudo o que o acervo encontrou de contraditório, errado ou incerto nas normas e nas fontes oficiais, numa tabela única: conflitos de vigência, fundamentos em norma revogada, "
                          "citações com número errado, documentos trocados no SIGRH, erros materiais e as decisões de leitura tomadas pelo Farol. Cada divergência tem número, categoria, gravidade e encaminhamento. "
                          "Nada aqui resolve o conflito: registra e explica.",
                     resumo=resumo, blocos=blocos)

    def _ids_para_links_html_md(self, md: str) -> str:
        def sub(m):
            i = m.group(1)
            if i in self.base.normas:
                return f"[{self.base.normas[i].rotulo}](../norma/{slug(i)}/)"
            return i
        return _RE_ID.sub(sub, md)

    def _fila(self):
        b = self.base
        grupos: dict[str, list[Norma]] = {}
        alteradoras: list[Norma] = []
        fora_vig: list[Norma] = []
        fora_ext: list[Norma] = []
        for n in b.normas.values():
            if not n.fantasma:
                continue
            if n.status_coleta.startswith("alteradora anotada"):
                alteradoras.append(n)   # D90: só aparecem como alteradoras anotadas em texto compilado; fora da fila
                continue
            if n.status_coleta.startswith("fora do escopo"):
                (fora_vig if "vigência" in n.status_coleta else fora_ext).append(n)   # D104
                continue
            if n.id.startswith("UFPB-CONS") or n.id.startswith("UFPB-CURADOR"):
                g = "Resoluções dos conselhos superiores (pedido à SODS)"
            elif n.id.startswith("UFPB-REGIMENTO-"):
                g = "Regimentos de unidades: pró-reitorias, superintendências e centros (pedido da coordenação)"
            elif n.id.startswith("UFPB-"):
                g = "Normas de unidades, pró-reitorias e reitoria da UFPB"
            elif n.id.startswith("BR-CNE") or n.id.startswith("BR-CFE") or n.id.startswith("BR-MEC") or n.id.startswith("BR-CAPES") or n.id.startswith("BR-SERES") or n.id.startswith("BR-INEP"):
                g = "MEC, CNE, CAPES e autarquias"
            elif n.id.startswith("BR-LEI") or n.id.startswith("BR-DEC") or n.id.startswith("BR-DL") or n.id.startswith("BR-LC") or n.id.startswith("BR-EC") or n.id.startswith("BR-MP"):
                g = "Leis, decretos e emendas"
            elif n.id.startswith("?") or n.id.startswith("OUTRO") or n.id.startswith("BR-?"):
                g = "Órgão não identificado ou outra instituição"
            else:
                g = "Outros órgãos federais, conselhos profissionais e estaduais"
            grupos.setdefault(g, []).append(n)
        blocos = []
        ordem = sorted(grupos.items(), key=lambda kv: (0 if "coordenação" in kv[0] else 1, -len(kv[1])))
        for g, lst in ordem:
            if "coordenação" in g:
                lst.sort(key=lambda n: (0 if "Pró-Reitoria" in n.ementa else 1 if "Superintendência" in n.ementa else 2, n.orgao))
                texto = "Regimentos internos das unidades listadas no site oficial da UFPB, postos na fila em 02/11/2026 a pedido da coordenação do Farol (não entraram por citação). Número, data e ato de aprovação só depois de localizar o texto no site da unidade, na SODS ou no SIGRH."
            else:
                lst.sort(key=lambda n: -b.grau_entrada(n.id))
                texto = ""
            linhas = [[self._link(n.id), html.escape(n.status_coleta), self._vigencia_registrada(n), _br(b.grau_entrada(n.id)),
                       self._ids_para_links_html(n.ementa or n.obs) + (f' · <a href="{html.escape(n.fonte)}" target="_blank" rel="noopener">site da unidade ↗</a>' if n.id.startswith("UFPB-REGIMENTO-") and n.fonte else "")] for n in lst]
            blocos.append({"id": re.sub(r"[^a-z]+", "-", g.lower()), "titulo": g, "texto": texto, "colunas": ["Norma", "Situação da coleta", "Vigência registrada no acervo", "Citada por", "Descrição / observação"], "linhas": linhas})
        colunas = ["Norma", "Situação da coleta", "Vigência registrada no acervo", "Citada por", "Descrição / observação"]
        for nome, lst, txt in (("Fora da fila: alteram ou revogam norma citada pela UFPB", fora_vig,
                                "Atos externos que não são citados por norma da UFPB, mas alteram ou revogam uma norma que ela cita. Importam para saber se a norma citada continua em vigor; são coletados por demanda (D104)."),
                               ("Fora da fila: citadas só por normas externas", fora_ext,
                                "Normas citadas apenas por leis, decretos e atos externos já coletados (expansão em cadeia), sem ligação direta com norma da UFPB. Continuam no mapa como nós sem texto; voltam à fila se uma norma da UFPB passar a citá-las (D104).")):
            if lst:
                lst.sort(key=lambda n: -b.grau_entrada(n.id))
                blocos.append({"id": re.sub(r"[^a-z]+", "-", nome.lower()), "titulo": nome, "texto": txt, "colunas": colunas,
                               "linhas": [[self._link(n.id), html.escape(n.status_coleta), self._vigencia_registrada(n), _br(b.grau_entrada(n.id)), self._ids_para_links_html(n.ementa or n.obs)] for n in lst]})
        if alteradoras:
            alteradoras.sort(key=lambda n: n.id)
            blocos.append({"id": "alteradoras-anotadas", "titulo": "Fora da fila: alteradoras anotadas em textos compilados",
                           "texto": "Leis e decretos que só aparecem nas notas de redação dos textos compilados do planalto (\"Redação dada pela Lei…\", \"Revogado pelo Decreto…\"). Nenhuma norma do acervo os cita; o efeito deles já está no texto compilado da norma alterada. Ficam fora da fila por citação e são coletados só por demanda (divergência D90).",
                           "colunas": ["Norma", "Situação da coleta", "Vigência registrada no acervo", "Citada por", "Descrição / observação"],
                           "linhas": [[self._link(n.id), html.escape(n.status_coleta), self._vigencia_registrada(n), _br(b.grau_entrada(n.id)), self._ids_para_links_html(n.ementa or n.obs)] for n in alteradoras]})
        resumo = [("na fila, sem texto", sum(len(v) for v in grupos.values()))] + [(g, len(v)) for g, v in ordem] + [(r, len(l)) for r, l in (("fora da fila: alteram ou revogam norma citada pela UFPB", fora_vig), ("fora da fila: citadas só por normas externas", fora_ext), ("fora da fila: alteradoras anotadas (D90)", alteradoras)) if l]
        self._render("painel.html", "fila/index.html", "../", secao="fila", titulo="Fila de coleta",
                     lead="Normas ainda sem texto no acervo que estão no escopo da coleta: as normas da UFPB, as normas externas citadas diretamente por elas e os regimentos de unidades pedidos pela coordenação. As demais normas sem texto aparecem no fim, fora da fila. A coluna de vigência mostra o que as normas já lidas dizem sobre cada uma; nada aqui afirma que uma norma não lida está em vigor. A lista das resoluções dos conselhos superiores é o pedido feito à SODS.",
                     resumo=resumo, blocos=blocos)

    def _vigencia_registrada(self, n: Norma) -> str:
        """O que as normas já lidas dizem sobre uma norma sem texto: revogação, alteração ou superação registradas na base."""
        b = self.base
        rels = [r for r in b.entrada.get(n.id, []) if r.tipo in grafo.TIPOS_VIGENCIA and not r.sugestao]
        partes = []
        if n.situacao_chave not in ("nao_localizada", "desconhecida"):
            partes.append(f'<span class="pill {n.situacao_chave}">{html.escape(NOME_SITUACAO.get(n.situacao_chave, n.situacao_chave))}</span>')
        if not rels:
            partes.append('<span class="hint">nenhuma alteração ou revogação registrada</span>')
            return " ".join(partes)
        rotulo_tipo = {"REVOGA (total)": "revogada por", "REVOGA (parcial)": "revogada em parte por", "ALTERA": "alterada por", "SUPERA": "superada por"}
        por_tipo: dict[str, list[str]] = {}
        for r in sorted(rels, key=lambda r: (grafo._data_norm(r.inicio_efeito) or "9999", r.origem)):
            lk = self._link(r.origem) + (f' <span class="hint">({html.escape(r.disp_destino)})</span>' if r.disp_destino and r.disp_destino != "norma inteira" else "")
            if lk not in por_tipo.setdefault(r.tipo, []):
                por_tipo[r.tipo].append(lk)
        for t in ("REVOGA (total)", "REVOGA (parcial)", "SUPERA", "ALTERA"):
            if t in por_tipo:
                partes.append(f'<span class="k {CHAVE_RELACAO[t]}">{html.escape(t)}</span> {rotulo_tipo[t]} ' + ", ".join(por_tipo[t]))
        return "<br>".join(partes)

    def _catalogo_divergencias(self):
        """Módulo do catálogo de divergências e suas linhas (gera o catálogo se não existir)."""
        import importlib.util

        spec = importlib.util.spec_from_file_location("catalogo_divergencias", self.raiz / "scripts" / "catalogo_divergencias.py")
        cat = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cat)
        p = self.raiz / "base" / "divergencias" / "catalogo.csv"
        if not p.exists():
            cat.gerar()
        with open(p, encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        return cat, rows

    def _sobre(self):
        b = self.base
        por = Counter(n.nivel for n in b.normas.values())
        niveis = [(nv, NOME_NIVEL[nv], por.get(nv, 0)) for nv in NIVEIS if por.get(nv)]
        # situações, como nos filtros da Teia: chave, nome, definição e quantidade
        por_sit = Counter(n.situacao_chave for n in b.normas.values())
        DEF_SIT = {
            "vigente": "Sem alteração ou revogação registrada no acervo. Não é garantia de vigência: significa que nenhuma norma já lida a alterou ou revogou.",
            "alterada": "Teve dispositivos alterados, revogados em parte ou superados por norma superior. O restante continua em vigor; os artigos alcançados trazem anotação no texto.",
            "revogada": "Revogação expressa e integral, declarada no texto de uma norma posterior. O texto fica no acervo para consulta histórica.",
            "nao_localizada": "Citada por outras normas, mas sem texto no acervo: é a fila de coleta. Nada se afirma sobre sua vigência.",
            "tramitacao": "Aprovada em uma instância e pendente em outra (minuta do novo Estatuto). Não vigora; serve só para sinalizar a mudança em discussão.",
            "conflito": "Os próprios textos oficiais se contradizem sobre a norma estar em vigor (ver Divergências). O Farol registra as duas leituras e não escolhe.",
            "verificar": "O arquivo publicado no SIGRH contém o texto de outra norma; sem o texto certo não se confere a vigência.",
            "desconhecida": "Norma ainda sem conferência de vigência.",
        }
        situacoes = [(k, NOME_SITUACAO[k], DEF_SIT[k], por_sit.get(k, 0)) for k in ("vigente", "alterada", "revogada", "nao_localizada", "tramitacao", "conflito", "verificar", "desconhecida") if por_sit.get(k)]
        # tipos de relação, com a mesma simbologia das setas da Teia
        por_tipo = Counter(r.tipo for r in b.relacoes if not r.sugestao and r.origem in b.normas and r.destino in b.normas)
        n_sug = sum(1 for r in b.relacoes if r.sugestao)
        DEF_REL = {
            "FUNDAMENTA-SE EM": ("F", "A norma de origem invoca a de destino como base legal (considerandos, preâmbulo, \"tendo em vista\")."),
            "REGULAMENTA": ("G", "A origem detalha ou operacionaliza a norma de destino."),
            "ALTERA": ("A", "A origem modifica dispositivos da norma de destino (nova redação, inclusão, supressão)."),
            "REVOGA (total)": ("R", "A origem retira a vigência da norma de destino por inteiro."),
            "REVOGA (parcial)": ("P", "A origem retira a vigência de dispositivos da norma de destino."),
            "SUPERA": ("S", "Norma superior posterior torna sem efeito dispositivo de norma inferior, sem revogação expressa (ex.: Lei 8.112/1990 sobre o Regimento Geral)."),
            "REMETE A": ("M", "Citação simples, para procedimento ou definição. São muitas; na Teia ficam desligadas por padrão."),
            "DELEGA COMPETÊNCIA": ("D", "A origem atribui a outro órgão a edição de norma ou a decisão sobre a matéria."),
            "PROPÕE SUBSTITUIR": ("X", "Relação entre norma em tramitação e a vigente que ela substituiria; não muda a vigência."),
        }
        relacoes = [(t, DEF_REL[t][0], DEF_REL[t][1], por_tipo.get(t, 0)) for t in DEF_REL]
        cat, rows = self._catalogo_divergencias()
        por_cat = Counter(r["categoria"] for r in rows)
        por_sub = Counter(r["subtipo"] for r in rows)
        por_g = Counter(int(r["gravidade"]) for r in rows)
        categorias = [(c, cat.CATEGORIAS[c], por_cat.get(c, 0), [(st, nome, cat.GRAVIDADE[st], por_sub.get(st, 0)) for st, nome in cat.SUBTIPOS.items() if st[0] == c]) for c in sorted(cat.CATEGORIAS)]
        DEF_G = {1: "não afeta a aplicação da norma (rótulo, convenção de data, organização do acervo)",
                 2: "erro ou lacuna que não muda o sentido nem a vigência (cadastro do SIGRH diferente do texto, erro material, norma citada ainda sem texto)",
                 3: "afeta a identificação da norma citada, o fundamento ou o efeito no tempo",
                 4: "incerteza sobre a vigência de dispositivos, fundamento já revogado quando a norma foi editada ou página oficial desatualizada",
                 5: "incerteza sobre a vigência da norma inteira ou texto errado na própria fonte oficial"}
        gravidades = [(g, cat.NOME_GRAVIDADE[g], DEF_G[g], por_g.get(g, 0)) for g in (1, 2, 3, 4, 5)]
        total_div = len(rows)
        rodadas = []
        pasta = self.raiz / "docs" / "rodadas"
        if pasta.exists():
            import markdown

            for p in sorted(pasta.glob("*.md")):
                htm = _tabelas_md(markdown.markdown(self._ids_para_links_html_md(p.read_text(encoding="utf-8")), extensions=["tables"]))
                titulo = re.sub(r"^#\s*(Oraculovski\s*·\s*)?", "", p.read_text(encoding="utf-8").split("\n", 1)[0])
                rel = f"sobre/{p.stem}.html"
                self._raiz_rel = "../"
                self._escrever(rel, self.env.get_template("painel.html").render(raiz="../", meta=self.meta, secao="sobre", titulo=titulo, lead="", resumo=None, blocos=[{"id": "doc", "titulo": "", "html": '<div class="card md">' + htm + "</div>"}]))
                rodadas.append({"arquivo": f"{p.stem}.html", "titulo": titulo})
        try:
            _r = json.loads((self.base.raiz / "base" / "controles" / "compilacao.json").read_text(encoding="utf-8"))["resumo"]
        except (OSError, ValueError, KeyError):
            _r = {}
        comp = {"oficiais": len(list((self.base.raiz / "textos" / "CONSOLIDADOS").glob("*.md"))) + 1,  # + Regimento Geral (textos/SODS)
                "escritas": _r.get("compilacoes_escritas", 0), "aplicadas": _r.get("alteracoes_aplicadas", 0), "pendentes": _r.get("alteracoes_pendentes", 0)}
        self._render("sobre.html", "sobre/index.html", "../", secao="sobre", comp=comp, niveis=niveis, rodadas=rodadas, situacoes=situacoes, relacoes=relacoes, n_sug=n_sug,
                     categorias=categorias, gravidades=gravidades, total_div=total_div, resumo=b.resumo())
