from pathlib import Path

import pytest

from rag import Assistente, carregar_bytes, carregar_pasta
from rag.assistente import MENSAGEM_RECUSA, eh_recusa, normalizar_citacoes
from rag.avaliacao import avaliar, carregar_gabarito
from rag.llm import Gemini, LLMErro

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def trechos():
    return carregar_pasta(RAIZ / "dados" / "nimbus")


@pytest.fixture(scope="module")
def offline(trechos):
    return Assistente(trechos, Gemini.offline())


class GeminiFalso:
    """Substitui o Gemini nos testes, sem chamar a API."""

    disponivel = True

    def __init__(self, resposta=None, erro=None):
        self.resposta, self.erro, self.prompts = resposta, erro, []

    def gerar(self, prompt, sistema):
        self.prompts.append(prompt)
        if self.erro:
            raise self.erro
        return self.resposta


def test_responde_com_citacao_da_fonte_certa(offline):
    r = offline.responder("Qual o valor do auxílio para trabalhar de casa?")
    assert not r.recusou
    assert "R$ 150,00" in r.texto and "[1]" in r.texto
    assert r.fontes[0].id == "02_trabalho_remoto.md#Auxílio home office"


def test_recusa_pergunta_sem_resposta_nos_documentos(offline):
    r = offline.responder("Quem ganhou a Copa do Mundo de 2002?")
    assert r.recusou and r.texto == MENSAGEM_RECUSA and r.fontes == []


def test_pergunta_vazia(offline):
    assert offline.responder("   ").recusou


def test_com_llm_renumera_citacoes_e_lista_so_as_fontes_usadas(trechos):
    falso = GeminiFalso("Você tem 30 dias de férias [2].")
    r = Assistente(trechos, falso).responder("Quantos dias de férias eu tenho?")
    assert r.modo == "gemini" and not r.recusou
    assert r.texto == "Você tem 30 dias de férias [1]."
    assert len(r.fontes) == 1
    assert "Pergunta: Quantos dias de férias eu tenho?" in falso.prompts[0]


def test_llm_pode_recusar(trechos):
    r = Assistente(trechos, GeminiFalso("NAO_ENCONTRADO")).responder("Quantos dias de férias eu tenho?")
    assert r.recusou and r.texto == MENSAGEM_RECUSA


def test_citacoes_agrupadas_sao_separadas_e_renumeradas():
    texto, citados = normalizar_citacoes("A [3]. B [1, 2]. Em [2024] era assim [2-3].", 3)
    assert texto == "A [1]. B [2][3]. Em [2024] era assim [3][1]."
    assert citados == [3, 1, 2]


@pytest.mark.parametrize("saida", ["NAO_ENCONTRADO", "NÃO_ENCONTRADO", "nao_encontrado", "Não encontrado nos trechos.", ""])
def test_reconhece_variacoes_da_recusa(saida):
    assert eh_recusa(saida)


def test_resposta_normal_nao_e_recusa():
    assert not eh_recusa("São 30 dias de férias [1].")
    assert not eh_recusa("O item não encontrado deve ser devolvido em 5 dias [1].")


def test_markdown_so_com_stopwords_nao_derruba_a_busca():
    trechos = carregar_bytes("v.md", "## O que\n\nÉ isso.".encode())
    assert Assistente(trechos, Gemini.offline()).responder("Qual o prazo?").recusou


def test_modo_offline_ignora_a_chave_do_ambiente(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "chave-falsa")
    assert not Gemini.offline().disponivel


def test_citacao_inexistente_e_removida(trechos):
    r = Assistente(trechos, GeminiFalso("São 30 dias [9].")).responder("Quantos dias de férias eu tenho?")
    assert r.texto == "São 30 dias."
    assert r.aviso  # avisa que o modelo não indicou fontes válidas


def test_sem_evidencia_nem_chama_o_llm(trechos):
    falso = GeminiFalso("qualquer coisa")
    r = Assistente(trechos, falso).responder("Posso levar meu cachorro para o escritório?")
    assert r.recusou and falso.prompts == []


def test_se_o_llm_falhar_usa_o_modo_offline(trechos):
    r = Assistente(trechos, GeminiFalso(erro=LLMErro("sem internet"))).responder("Quanto dura o período de experiência?")
    assert not r.recusou and r.modo == "offline"
    assert "90 dias" in r.texto and "sem internet" in r.aviso


def test_qualidade_minima_no_gabarito(offline):
    """Trava de regressão: se uma mudança piorar a busca ou a recusa, o teste falha."""
    relatorio = avaliar(offline, carregar_gabarito(RAIZ / "avaliacao" / "perguntas.json"))
    assert relatorio.acerto_3 >= 0.90
    assert relatorio.recusas_corretas >= 0.80
    assert relatorio.acerto_geral >= 0.75
