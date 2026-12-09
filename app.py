"""Interface web do Assistente RAG (Streamlit)."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

import streamlit as st

from rag import Assistente, DocumentoInvalido, carregar_bytes, carregar_pasta
from rag.assistente import COBERTURA_MINIMA
from rag.avaliacao import avaliar, carregar_gabarito
from rag.llm import MODELO_PADRAO, Gemini

RAIZ = Path(__file__).resolve().parent
PASTA_DEMO = RAIZ / "dados" / "nimbus"
EXEMPLOS = [
    "Quantos dias de férias eu tenho?",
    "Qual o prazo para pedir reembolso de uma despesa?",
    "O que fazer se meu notebook for roubado?",
    "Posso levar meu cachorro para o escritório?",
]

st.set_page_config(page_title="Assistente RAG", page_icon="📚", layout="wide")


@st.cache_resource(show_spinner=False)
def trechos_demo():
    return carregar_pasta(PASTA_DEMO)


@st.cache_resource(show_spinner="Lendo os documentos...", max_entries=5)
def trechos_enviados(_arquivos: tuple, chave: str) -> tuple[list, list[str]]:
    """Lê os arquivos enviados. A `chave` (hash dos arquivos) evita reler tudo a cada clique."""
    trechos, erros = [], []
    for nome, dados in _arquivos:
        try:
            trechos.extend(carregar_bytes(nome, dados))
        except DocumentoInvalido as e:
            erros.append(f"{nome}: {e}")
    return trechos, erros


def sem_imagens(texto: str) -> str:
    """Não renderiza imagens em markdown vindas do modelo ou dos documentos."""
    return re.sub(r"!\[[^\]]*\]\([^)]*\)", "", texto)


def mostrar_resposta(pergunta: str, resposta) -> None:
    with st.chat_message("user"):
        st.write(pergunta)
    with st.chat_message("assistant"):
        (st.warning if resposta.recusou else st.markdown)(sem_imagens(resposta.texto))
        if resposta.aviso:
            st.caption(f"⚠️ {resposta.aviso}")
        if resposta.fontes:
            st.markdown("**Fontes**")
            for i, fonte in enumerate(resposta.fontes, 1):
                with st.expander(f"[{i}] {fonte.referencia}"):
                    st.text(fonte.texto)
        with st.expander("Como a busca chegou a isso"):
            if resposta.recuperados:
                st.table([{"Trecho": r.trecho.referencia, "Pontuação BM25": f"{r.pontuacao:.2f}".replace(".", ","),
                           "Cobertura da pergunta": f"{r.cobertura:.0%}"} for r in resposta.recuperados])
            else:
                st.write("Nenhum trecho tem termos em comum com a pergunta.")
            st.caption(f"Modo: {resposta.modo}. O assistente só responde quando o melhor trecho cobre "
                       f"pelo menos {COBERTURA_MINIMA:.0%} da pergunta.")


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.header("Configuração")
    chave_api = st.text_input("Chave da API Gemini (opcional)", type="password",
                              help="Sem chave, o assistente funciona no modo offline, com respostas extrativas. "
                                   "A chave fica só nesta sessão do navegador.")
    modelo = st.text_input("Modelo", MODELO_PADRAO)
    st.divider()
    st.header("Documentos")
    base = st.radio("Base de conhecimento", ["Manual da Nimbus Tech (demonstração)", "Meus arquivos"])
    enviados = []
    if base == "Meus arquivos":
        enviados = st.file_uploader("PDF, TXT ou MD", type=["pdf", "txt", "md"], accept_multiple_files=True) or []

if base == "Meus arquivos":
    arquivos = tuple((a.name, a.getvalue()) for a in enviados)
    chave_arquivos = hashlib.sha256(b"".join(n.encode() + d for n, d in arquivos)).hexdigest()
    trechos, erros = trechos_enviados(arquivos, chave_arquivos)
    for erro in erros:
        st.sidebar.error(erro)
else:
    trechos, erros = trechos_demo(), []

# a chave do ambiente/secrets nunca é usada: visitantes sem chave ficam no modo offline
llm = Gemini(api_key=chave_api, modelo=modelo, usar_ambiente=False) if chave_api else Gemini.offline()
st.sidebar.caption(f"Modo: **{'Gemini' if llm.disponivel else 'offline'}** · {len(trechos)} trechos indexados")
if chave_api and not llm.disponivel:
    st.sidebar.warning(llm.motivo)

# o histórico é zerado quando a base de documentos muda
assinatura = (base, len(trechos), tuple(t.id for t in trechos[:3]))
if st.session_state.get("assinatura") != assinatura:
    st.session_state.assinatura = assinatura
    st.session_state.historico = []

# ---------------------------------------------------------------------- página
st.title("📚 Assistente RAG")
st.caption("Pergunte sobre os documentos. A resposta cita as fontes, e o assistente avisa quando a informação não está nos documentos.")
if base != "Meus arquivos":
    st.info("A Nimbus Tech é uma empresa **fictícia**. O manual foi criado só para demonstrar o projeto.", icon="ℹ️")

if not trechos:
    st.warning("Nenhum arquivo válido foi enviado. Veja os erros na barra lateral." if erros
               else "Envie pelo menos um arquivo na barra lateral para começar.")
    st.stop()

assistente = Assistente(trechos, llm)
aba_chat, aba_avaliacao = st.tabs(["Perguntar", "Avaliação automática"])

with aba_chat:
    exemplo = None
    if base != "Meus arquivos":
        for coluna, texto in zip(st.columns(len(EXEMPLOS)), EXEMPLOS):
            if coluna.button(texto, width="stretch"):
                exemplo = texto
    pergunta = st.chat_input("Escreva sua pergunta") or exemplo
    if pergunta:
        with st.spinner("Buscando nos documentos..."):
            st.session_state.historico.append((pergunta, assistente.responder(pergunta)))
    if len(st.session_state.historico) > 1 and st.button("Limpar conversa"):
        st.session_state.historico = []
    for pergunta_antiga, resposta in reversed(st.session_state.historico):
        mostrar_resposta(pergunta_antiga, resposta)

with aba_avaliacao:
    st.write("Roda o gabarito de perguntas (com e sem resposta nos documentos) e mede a busca e a recusa.")
    if base == "Meus arquivos":
        st.info("A avaliação usa o manual de demonstração, porque o gabarito foi escrito para ele.")
    if llm.disponivel:
        st.caption("Com a chave do Gemini, a avaliação faz uma chamada à API por pergunta (cerca de 40).")
    if st.button("Rodar avaliação", type="primary"):
        with st.spinner("Avaliando..."):
            st.session_state.relatorio = avaliar(Assistente(trechos_demo(), llm),
                                                 carregar_gabarito(RAIZ / "avaliacao" / "perguntas.json"))
    relatorio = st.session_state.get("relatorio")
    if relatorio:
        if len(relatorio.modos) > 1:
            st.warning("O Gemini falhou em parte das perguntas, que foram respondidas no modo offline.")
        st.markdown(relatorio.como_markdown())
        if relatorio.erros:
            st.markdown("**Onde ele errou**")
            st.table(relatorio.erros)
