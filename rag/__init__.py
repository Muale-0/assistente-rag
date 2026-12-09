"""Assistente RAG: perguntas e respostas sobre documentos, com citação das fontes."""
from .assistente import Assistente, Resposta
from .documentos import DocumentoInvalido, Trecho, carregar_bytes, carregar_pasta

__all__ = ["Assistente", "Resposta", "Trecho", "DocumentoInvalido", "carregar_bytes", "carregar_pasta"]
