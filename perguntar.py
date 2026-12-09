"""Faz uma pergunta pelo terminal.

    python perguntar.py "Quantos dias de férias eu tenho?"
    python perguntar.py "Qual o prazo do reembolso?" --pasta minha_pasta_de_documentos
"""
import argparse
from pathlib import Path

from rag import Assistente, DocumentoInvalido, carregar_pasta
from rag.llm import Gemini

RAIZ = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description="Pergunte sobre uma pasta de documentos.")
    parser.add_argument("pergunta")
    parser.add_argument("--pasta", default=RAIZ / "dados" / "nimbus", help="pasta com arquivos PDF, TXT ou MD")
    parser.add_argument("--offline", action="store_true", help="não usa o Gemini, mesmo com chave configurada")
    args = parser.parse_args()

    erros: list[str] = []
    try:
        trechos = carregar_pasta(args.pasta, erros)
    except DocumentoInvalido as e:
        raise SystemExit(f"Erro: {e}")
    for erro in erros:
        print(f"Aviso: arquivo ignorado ({erro})")
    if not trechos:
        raise SystemExit("Erro: nenhum documento PDF, TXT ou MD válido na pasta.")
    assistente = Assistente(trechos, Gemini.offline() if args.offline else Gemini())
    resposta = assistente.responder(args.pergunta)
    print(f"[modo: {resposta.modo}]\n\n{resposta.texto}")
    if resposta.aviso:
        print(f"\nAviso: {resposta.aviso}")
    for i, fonte in enumerate(resposta.fontes, 1):
        print(f"  [{i}] {fonte.referencia}")


if __name__ == "__main__":
    main()
