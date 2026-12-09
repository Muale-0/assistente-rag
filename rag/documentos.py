"""Leitura de documentos e divisão em trechos (chunks).

- Markdown: cada seção "##" vira um trecho (ou "#", se o arquivo não tiver "##").
  Seções longas são subdivididas.
- TXT: o texto é dividido em janelas de até ~900 caracteres, com sobreposição.
- PDF: cada página é dividida em janelas, e o trecho guarda o número da página.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass
from pathlib import Path

from .texto import frases


class DocumentoInvalido(Exception):
    pass


@dataclass(frozen=True)
class Trecho:
    id: str
    fonte: str
    secao: str
    texto: str
    titulo_indexavel: bool = True  # títulos reais de seção ajudam a busca; "parte 3" não

    @property
    def referencia(self) -> str:
        return f"{self.fonte} › {self.secao}" if self.secao else self.fonte


TAMANHO_JANELA = 900  # caracteres por trecho
AVISO_DEMONSTRACAO = "Documento fictício"  # linha de aviso dos documentos de demonstração


# ------------------------------------------------------------------ janelas
def _pedacos(paragrafo: str) -> list[str]:
    """Quebra um parágrafo maior que a janela em pedaços por frase (ou por caractere, em último caso)."""
    if len(paragrafo) <= TAMANHO_JANELA:
        return [paragrafo]
    pedacos, atual = [], ""
    for frase in frases(paragrafo) or [paragrafo]:
        while len(frase) > TAMANHO_JANELA:  # frase gigante, sem pontuação
            pedacos.append(frase[:TAMANHO_JANELA])
            frase = frase[TAMANHO_JANELA:]
        if atual and len(atual) + len(frase) + 1 > TAMANHO_JANELA:
            pedacos.append(atual)
            atual = ""
        atual = f"{atual} {frase}".strip()
    if atual:
        pedacos.append(atual)
    return pedacos


def janelas(texto: str) -> list[str]:
    """Divide um texto em janelas de até TAMANHO_JANELA caracteres, repetindo o último
    parágrafo de uma janela no começo da próxima para não perder o contexto."""
    paragrafos = [p for bloco in re.split(r"\n\s*\n", texto) if bloco.strip()
                  for p in _pedacos(re.sub(r"\s*\n\s*", " ", bloco.strip()))]
    resultado: list[list[str]] = []
    atual: list[str] = []
    for p in paragrafos:
        if atual and sum(len(x) for x in atual) + len(p) > TAMANHO_JANELA:
            resultado.append(atual)
            ultimo = atual[-1]
            atual = [ultimo] if len(ultimo) + len(p) <= TAMANHO_JANELA else []
        atual.append(p)
    if atual:
        resultado.append(atual)
    return ["\n\n".join(j) for j in resultado]


# ------------------------------------------------------------------ formatos
def _sem_aviso(texto: str) -> str:
    return "\n".join(l for l in texto.splitlines() if not (l.lstrip().startswith(">") and AVISO_DEMONSTRACAO in l))


def trechos_de_markdown(texto: str, fonte: str) -> list[Trecho]:
    texto = _sem_aviso(texto)
    nivel = "##" if re.search(r"^##\s+\S", texto, flags=re.M) else "#"
    titulo_doc = ""
    if nivel == "##":
        m = re.search(r"^#\s+(.+)$", texto, flags=re.M)
        titulo_doc = m.group(1).strip() if m else ""
    partes = re.split(rf"^{nivel}\s+(.+)$", texto, flags=re.M)
    secoes: list[tuple[str, str]] = []
    introducao = re.sub(r"^#\s+.+$", "", partes[0], flags=re.M).strip()
    if introducao:
        secoes.append((titulo_doc, introducao))
    for i in range(1, len(partes), 2):
        nome = partes[i].strip()
        secoes.append((f"{titulo_doc} › {nome}" if titulo_doc else nome, partes[i + 1].strip()))

    trechos: list[Trecho] = []
    for nome, corpo in secoes:
        if not corpo:
            continue
        pedacos = janelas(corpo)
        for n, pedaco in enumerate(pedacos, 1):
            secao = nome if len(pedacos) == 1 else f"{nome} (parte {n})"
            trechos.append(Trecho("", fonte, secao, pedaco, titulo_indexavel=bool(nome)))
    return _com_ids(trechos)


def trechos_de_texto(texto: str, fonte: str, prefixo: str = "") -> list[Trecho]:
    trechos = [Trecho("", fonte, f"{prefixo}parte {n}", j, titulo_indexavel=False)
               for n, j in enumerate(janelas(texto), 1)]
    return _com_ids(trechos)


def paginas_de_pdf(dados: bytes) -> list[str]:
    try:
        from pypdf import PdfReader

        paginas = [(pg.extract_text() or "") for pg in PdfReader(io.BytesIO(dados)).pages]
    except Exception as e:  # PDF corrompido, protegido etc.
        raise DocumentoInvalido(f"não foi possível ler o PDF: {e}") from e
    if not any(p.strip() for p in paginas):
        raise DocumentoInvalido("o PDF não tem texto extraível (pode ser uma imagem escaneada)")
    return paginas


def trechos_de_pdf(dados: bytes, fonte: str) -> list[Trecho]:
    trechos: list[Trecho] = []
    for n, pagina in enumerate(paginas_de_pdf(dados), 1):
        if pagina.strip():
            trechos.extend(trechos_de_texto(pagina, fonte, prefixo=f"página {n}, "))
    return _com_ids(trechos)


def _com_ids(trechos: list[Trecho]) -> list[Trecho]:
    """Gera ids únicos (fonte#seção), numerando seções repetidas."""
    vistos: dict[str, int] = {}
    resultado = []
    for t in trechos:
        base = f"{t.fonte}#{t.secao.split(' › ')[-1] if t.secao else 'intro'}"
        vistos[base] = vistos.get(base, 0) + 1
        ident = base if vistos[base] == 1 else f"{base} ({vistos[base]})"
        resultado.append(Trecho(ident, t.fonte, t.secao, t.texto, t.titulo_indexavel))
    return resultado


def carregar_bytes(nome: str, dados: bytes) -> list[Trecho]:
    """Converte um arquivo enviado (nome + conteúdo) em trechos."""
    ext = Path(nome).suffix.lower()
    if ext == ".pdf":
        return trechos_de_pdf(dados, nome)
    if ext in (".md", ".markdown", ".txt"):
        try:
            texto = dados.decode("utf-8-sig")
        except UnicodeDecodeError:
            texto = dados.decode("latin-1")
        if not texto.strip():
            raise DocumentoInvalido("o arquivo está vazio")
        trechos = trechos_de_texto(texto, nome) if ext == ".txt" else trechos_de_markdown(texto, nome)
        if not trechos:
            raise DocumentoInvalido("o arquivo não tem conteúdo além de títulos")
        return trechos
    raise DocumentoInvalido(f"formato não suportado: {ext or 'sem extensão'} (use PDF, TXT ou MD)")


def carregar_pasta(pasta: str | Path, erros: list[str] | None = None) -> list[Trecho]:
    """Carrega todos os PDF/TXT/MD de uma pasta. Arquivos inválidos são pulados
    (e listados em `erros`, se a lista for passada) em vez de interromper tudo."""
    pasta = Path(pasta)
    if not pasta.is_dir():
        raise DocumentoInvalido(f"a pasta não existe: {pasta}")
    trechos: list[Trecho] = []
    for arquivo in sorted(pasta.iterdir()):
        if arquivo.suffix.lower() in (".md", ".markdown", ".txt", ".pdf"):
            try:
                trechos.extend(carregar_bytes(arquivo.name, arquivo.read_bytes()))
            except DocumentoInvalido as e:
                if erros is not None:
                    erros.append(f"{arquivo.name}: {e}")
    return trechos
