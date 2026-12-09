"""Roda a avaliação no terminal.

    python avaliar.py              # modo offline (sem chave de API)
    python avaliar.py --gemini     # usa o Gemini, se GEMINI_API_KEY estiver configurada
"""
import argparse
import sys
from pathlib import Path

from rag import Assistente, carregar_pasta
from rag.avaliacao import avaliar, carregar_gabarito
from rag.llm import Gemini

RAIZ = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser(description="Avalia o Assistente RAG com o gabarito de perguntas.")
    parser.add_argument("--gemini", action="store_true", help="usa o Gemini em vez do modo offline")
    parser.add_argument("--minimo", type=float, default=0.0, help="falha (código 1) se o acerto geral ficar abaixo deste valor")
    args = parser.parse_args()

    llm = Gemini() if args.gemini else Gemini.offline()
    if args.gemini and not llm.disponivel:
        print(f"Gemini indisponível: {llm.motivo}")
        return 1
    assistente = Assistente(carregar_pasta(RAIZ / "dados" / "nimbus"), llm)
    relatorio = avaliar(assistente, carregar_gabarito(RAIZ / "avaliacao" / "perguntas.json"))

    print(f"Modo: {assistente.modo}")
    if len(relatorio.modos) > 1:
        print("Atenção: o Gemini falhou em parte das perguntas, que foram respondidas no modo offline.")
    print()
    print(relatorio.como_markdown())
    if relatorio.erros:
        print("\nErros:")
        for e in relatorio.erros:
            print(f"- {e['Pergunta']} -> {e['Problema']}. Esperado: {e['Trecho esperado']}. Encontrado: {e['1º trecho encontrado']}")
    return 1 if relatorio.acerto_geral < args.minimo else 0


if __name__ == "__main__":
    sys.exit(main())
