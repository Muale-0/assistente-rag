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

st.set_page_config(page_title="Assistente RAG", page_icon=":material/menu_book:", layout="wide")
st.markdown(f"<style>{(RAIZ / 'estilo.css').read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

ICONE_INFO = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#8b95ad" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/>'
    '<line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>'
)
ICONE_FONTES = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="#a7b0c6" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12'
    'a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="8" y1="13" x2="16" y2="13"/>'
    '<line x1="8" y1="17" x2="13" y2="17"/></svg>'
)
ILUSTRACAO = """
<svg width="190" height="190" viewBox="0 0 190 190" fill="none" aria-hidden="true">
  <rect x="35" y="22" width="110" height="140" rx="14" fill="#0e121c" stroke="#36405a" stroke-width="2"/>
  <rect x="52" y="44" width="62" height="8" rx="4" fill="#86a8ff"/>
  <rect x="52" y="64" width="76" height="6" rx="3" fill="#36405a"/>
  <rect x="52" y="78" width="70" height="6" rx="3" fill="#36405a"/>
  <rect x="48" y="94" width="84" height="22" rx="6" fill="rgba(255,201,51,0.14)" stroke="#ffc933" stroke-width="1.5"/>
  <rect x="56" y="102" width="56" height="6" rx="3" fill="#ffc933"/>
  <rect x="52" y="126" width="64" height="6" rx="3" fill="#36405a"/>
  <circle cx="142" cy="142" r="26" fill="#ffc933"/>
  <path d="M130 142l8 8 16-17" stroke="#05070d" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""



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
    with st.chat_message("user", avatar=":material/person:"):
        st.write(pergunta)
    with st.chat_message("assistant", avatar=":material/description:"):
        if resposta.recusou:
            st.warning(sem_imagens(resposta.texto), icon=":material/search_off:")
        else:
            st.markdown(sem_imagens(resposta.texto))
        if resposta.aviso:
            st.caption(f":material/warning: {resposta.aviso}")
        if resposta.fontes:
            st.markdown(f'<div class="titulo-fontes">{ICONE_FONTES} Fontes</div>', unsafe_allow_html=True)
            for i, fonte in enumerate(resposta.fontes, 1):
                with st.expander(f"[{i}] {fonte.referencia}", icon=":material/article:"):
                    st.text(fonte.texto)
        with st.expander("Como a busca chegou a isso", icon=":material/manage_search:"):
            if resposta.recuperados:
                st.table([{"Trecho": r.trecho.referencia, "Pontuação BM25": f"{r.pontuacao:.2f}".replace(".", ","),
                           "Cobertura da pergunta": f"{r.cobertura:.0%}"} for r in resposta.recuperados])
            else:
                st.write("Nenhum trecho tem termos em comum com a pergunta.")
            st.caption(f"Modo: {resposta.modo}. O assistente só responde quando o melhor trecho cobre "
                       f"pelo menos {COBERTURA_MINIMA:.0%} da pergunta.")


# ------------------------------------------------------------------ barra lateral
with st.sidebar:
    st.subheader(":material/tune: Configuração")
    chave_api = st.text_input("Chave da API Gemini (opcional)", type="password",
                              help="Sem chave, o assistente funciona no modo offline, com respostas extrativas. "
                                   "A chave fica só nesta sessão do navegador.")
    modelo = st.text_input("Modelo", MODELO_PADRAO)
    st.divider()
    st.subheader(":material/folder_open: Documentos")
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
st.markdown(f"""
<section class="hero">
  <div class="hero-texto">
    <p class="rotulo">Assistente de documentos</p>
    <div class="titulo-hero" role="heading" aria-level="1">Pergunte aos seus documentos. <span class="realce">Receba a resposta com a fonte.</span></div>
    <p class="subtitulo">O assistente busca os trechos certos, responde só com o que está escrito
    e avisa quando a informação não está nos documentos, em vez de inventar.</p>
  </div>
  <div class="hero-ilustracao">{ILUSTRACAO}</div>
</section>
<div class="passos">
  <div class="passo"><span class="numero">1</span><h3>Busca os trechos</h3>
    <p>Encontra as partes dos documentos que mais combinam com a sua pergunta.</p></div>
  <div class="passo"><span class="numero">2</span><h3>Responde com a fonte</h3>
    <p>Monta a resposta só com esses trechos e mostra de onde tirou cada informação.</p></div>
  <div class="passo"><span class="numero">3</span><h3>Recusa quando não sabe</h3>
    <p>Se a resposta não está nos documentos, diz isso em vez de inventar.</p></div>
</div>
""", unsafe_allow_html=True)
if base != "Meus arquivos":
    st.markdown(f'<p class="nota">{ICONE_INFO} A Nimbus Tech é uma empresa fictícia. O manual foi criado só para '
                'demonstrar o projeto.</p>', unsafe_allow_html=True)

if not trechos:
    st.warning("Nenhum arquivo válido foi enviado. Veja os erros na barra lateral." if erros
               else "Envie pelo menos um arquivo na barra lateral para começar.")
    st.stop()

assistente = Assistente(trechos, llm)
aba_chat, aba_avaliacao = st.tabs([":material/forum: Perguntar", ":material/analytics: Avaliação automática"])

with aba_chat:
    exemplo = None
    if base != "Meus arquivos":
        st.caption("Experimente uma destas perguntas:")
        colunas = st.columns(2)
        for i, texto in enumerate(EXEMPLOS):
            if colunas[i % 2].button(texto, width="stretch", icon=":material/arrow_outward:"):
                exemplo = texto
    pergunta = st.chat_input("Escreva sua pergunta") or exemplo
    if pergunta:
        with st.spinner("Buscando nos documentos..."):
            st.session_state.historico.append((pergunta, assistente.responder(pergunta)))
    if len(st.session_state.historico) > 1 and st.button("Limpar conversa", icon=":material/delete_sweep:"):
        st.session_state.historico = []
    for pergunta_antiga, resposta in reversed(st.session_state.historico):
        mostrar_resposta(pergunta_antiga, resposta)

with aba_avaliacao:
    st.write("Roda o gabarito de perguntas (com e sem resposta nos documentos) e mede a busca e a recusa.")
    if base == "Meus arquivos":
        st.info("A avaliação usa o manual de demonstração, porque o gabarito foi escrito para ele.", icon=":material/info:")
    if llm.disponivel:
        st.caption("Com a chave do Gemini, a avaliação faz uma chamada à API por pergunta (cerca de 40).")
    if st.button("Rodar avaliação", type="primary", icon=":material/play_arrow:"):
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
