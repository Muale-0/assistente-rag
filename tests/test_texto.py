from rag.texto import frases, radical, sem_acentos, tokens


def test_remove_acentos():
    assert sem_acentos("Férias e licença-paternidade") == "Ferias e licenca-paternidade"


def test_remove_stopwords_e_normaliza():
    assert tokens("Quantos dias de Férias eu tenho?") == ["dia", "feria"]


def test_mantem_numeros_de_um_digito():
    assert "7" in tokens("Qual o prazo do item 7?")


def test_singular_e_plural_viram_o_mesmo_termo():
    assert radical("despesas") == radical("despesa")
    assert radical("promocoes") == radical("promocao")


def test_formas_verbais_viram_o_mesmo_termo():
    assert radical("roubado") == radical("roubo")


def test_ferias_e_feriado_continuam_diferentes():
    assert radical("ferias") != radical("feriado")


def test_divide_em_frases():
    texto = "Primeira frase do texto. Segunda frase do texto! Ok."
    assert frases(texto) == ["Primeira frase do texto.", "Segunda frase do texto!"]
