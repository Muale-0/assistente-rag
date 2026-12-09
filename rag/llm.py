"""Cliente mínimo do Google Gemini. Sem chave, o sistema roda no modo offline."""
from __future__ import annotations

import os
import time
from typing import Optional

MODELO_PADRAO = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
TIMEOUT_MS = 30_000


class LLMErro(Exception):
    pass


class Gemini:
    """Use `Gemini()` para ler a chave do ambiente (GEMINI_API_KEY),
    `Gemini(api_key="...")` para uma chave específica, ou `Gemini.offline()` para desligar o modelo."""

    def __init__(self, api_key: Optional[str] = None, modelo: Optional[str] = None, usar_ambiente: bool = True):
        self.modelo = modelo or MODELO_PADRAO
        self.disponivel = False
        self.motivo = ""
        chave = api_key
        if chave is None and usar_ambiente:
            chave = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
        if not chave:
            self.motivo = "nenhuma chave do Gemini configurada"
            return
        try:
            from google import genai
            from google.genai import types

            self._types = types
            self._cliente = genai.Client(api_key=chave, http_options=types.HttpOptions(timeout=TIMEOUT_MS))
            self.disponivel = True
        except Exception as e:
            self.motivo = f"falha ao iniciar o cliente Gemini: {e}"

    @classmethod
    def offline(cls) -> "Gemini":
        return cls(api_key="", usar_ambiente=False)

    def gerar(self, prompt: str, sistema: str, tentativas: int = 2) -> str:
        if not self.disponivel:
            raise LLMErro(self.motivo)
        config = self._types.GenerateContentConfig(system_instruction=sistema, temperature=0.1)
        ultimo: Exception | None = None
        for i in range(tentativas):
            try:
                resposta = self._cliente.models.generate_content(model=self.modelo, contents=prompt, config=config)
                return (resposta.text or "").strip()
            except Exception as e:
                ultimo = e
                codigo = getattr(e, "code", None)
                if isinstance(codigo, int) and 400 <= codigo < 500 and codigo != 429:
                    break  # chave inválida, modelo inexistente etc.: repetir não adianta
                if i < tentativas - 1:
                    time.sleep(1.5 * (i + 1))
        raise LLMErro(f"o Gemini falhou: {ultimo}")
