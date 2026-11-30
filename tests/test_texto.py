from pathlib import Path

from farol.texto import Ligador, ler, reflow, render_html

FIXTURE = Path(__file__).parent / "fixtures" / "norma_exemplo.md"


def test_reflow_junta_linhas_e_separa_unidades():
    corpo = "Art. 1º Esta norma dispõe sobre\nalgo que continua na linha seguinte.\n§ 1º Primeiro parágrafo.\nI\n- primeiro inciso;\nII - segundo inciso.\nArt. 2º Outro artigo."
    paras = reflow(corpo)
    assert paras[0] == "Art. 1º Esta norma dispõe sobre algo que continua na linha seguinte."
    assert paras[1] == "§ 1º Primeiro parágrafo."
    assert paras[2] == "I - primeiro inciso;"
    assert paras[3] == "II - segundo inciso."
    assert paras[4] == "Art. 2º Outro artigo."


def test_render_ancoras_e_links():
    t = ler(FIXTURE)
    assert t.id == "TESTE-RES-1-2000"
    lig = Ligador({"Resolução nº 16/2015": ("UFPB-CONSEPE-RES-16-2015", "art. 294")}, prefixo="../../norma/")
    html, indice = render_html(t, lig)
    assert indice["1"] == "art-1" and indice["2"] == "art-2"
    assert 'id="art-1"' in html and 'id="art-2"' in html
    # artigo repetido (anexo) recebe sufixo
    assert 'id="art-1-2"' in html
    assert lig.contagem == 1
    assert 'href="../../norma/UFPB-CONSEPE-RES-16-2015/#art-294"' in html
    # tachado vira <s>
    assert "<s>redação antiga</s>" in html
    # HTML é escapado
    assert "&lt;script&gt;" in html


def test_ligador_ignora_citacoes_curtas_e_sobreposicao():
    lig = Ligador({"Lei": ("BR-LEI-1-2000", ""), "Lei nº 9.394/1996": ("BR-LEI-9394-1996", "")})
    out = lig.aplicar("conforme a Lei nº 9.394/1996 e a Lei.")
    assert out.count("<a ") == 1
    assert "BR-LEI-9394-1996" in out


def test_artigo_com_sufixo_de_letra_e_notas():
    from farol.texto import Texto, _ancora_dispositivo

    t = Texto(id="X", cabecalho={}, corpo="")
    t.paragrafos = [
        "Art. 7º Texto do sete.",
        "Art. 7º-A Texto do sete-A.",
        "Art. 3º - A presente resolução não tem sufixo.",
        "~~Art. 8º Redação revogada.~~",
    ]
    html, indice = render_html(t, None, {"7-A": '<div class="nota-art A">nota</div>', "8": "<div>não entra</div>"})
    assert indice == {"7": "art-7", "7-A": "art-7-A", "3": "art-3"}
    assert 'id="art-7-A"' in html and html.index('id="art-7-A"') < html.index('<div class="nota-art A">nota</div>')
    assert "não entra" not in html  # artigo tachado não recebe âncora nem nota
    assert _ancora_dispositivo("art. 7º-A") == "#art-7-A"
    assert _ancora_dispositivo("arts. 139 e 172") == "#art-139"
    assert _ancora_dispositivo("ementa") == ""


def test_alvos_do_dispositivo():
    from farol.grafo import alvos_do_dispositivo as f
    assert f("parágrafo único do art. 82") == [("82", "u", "", "")]
    assert f("inciso VI do Art. 25 e o inciso XI do Art. 28") == [("25", "caput", "VI", ""), ("28", "caput", "XI", "")]
    assert f("caput do Art.4º") == [("4", "", "", "")]
    assert f("incisos II dos arts. 4 e 5") == [("4", "*", "", ""), ("5", "*", "", "")]


def test_marca_em_linha_e_tachado():
    from farol.texto import Texto
    t = Texto("X", {}, "", ["Art. 1º Compete:", "I - isto;", "II - aquilo;", "a) detalhe;", "Art. 2º Outro."])
    def marcador(alvo, unidade):
        return f'<span class="marca R">({unidade or ""}Revogado)</span>', unidade is None
    h, _ = render_html(t, None, marcas={("1", "caput", "II", ""): [1]}, marcador=marcador)
    linhas = h.split("\n")
    assert "revogado" in linhas[2] and "(Revogado)" in linhas[2]
    assert "revogado" in linhas[3]          # alínea do inciso revogado
    assert "revogado" not in linhas[1] and "revogado" not in linhas[4]
