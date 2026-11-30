from farol import compila as C


def test_bloco_e_contexto():
    orig = ["Art. 1º Alterar os arts. 31 e 102.", "Art. 2º O Art. 31, §1º, da Resolução passa a vigorar com a seguinte redação:",
            "Art. 31 (...)", "§1º O código é inalterável.", "Art. 3º Esta resolução entra em vigor."]
    ordem, bloco = C._bloco(orig, 2)
    assert "seguinte redação" in ordem and bloco == ["Art. 31 (...)", "§1º O código é inalterável."]
    assert C._RE_CONTEXTO_ART.match("Art. 31 (...)") and C._RE_CONTEXTO_ART.match("“Art. 65 ..........")


def test_caminhos_corpo_e_anexo():
    itens = C._caminhos(["Art. 1º Aprovar o regulamento anexo.", "ANEXO", "Art. 1º Este regulamento…", "I - isto;", "§ 1º aquilo."])
    assert [i.path for i in itens] == [("1", "", "", ""), None, ("A1", "", "", ""), ("A1", "caput", "I", ""), ("A1", "1", "", "")]


def test_chave_ordena_inciso_incluido():
    assert C._chave(("173", "caput", "II", "")) < C._chave(("173", "caput", "II-A", "")) < C._chave(("173", "caput", "III", ""))
