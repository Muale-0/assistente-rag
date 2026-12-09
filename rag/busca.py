"""Busca de trechos com BM25, implementado do zero (sem bibliotecas de busca).

BM25 é o algoritmo clássico de ranqueamento usado por buscadores como o
Elasticsearch: valoriza termos raros (IDF) e penaliza trechos muito longos.
"""
from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass

from .documentos import Trecho
from .texto import tokens


@dataclass
class Resultado:
    trecho: Trecho
    pontuacao: float
    cobertura: float  # quanto da pergunta (pesado pelo IDF) aparece no trecho, de 0 a 1


class IndiceBM25:
    def __init__(self, trechos: list[Trecho], k1: float = 1.5, b: float = 0.75):
        if not trechos:
            raise ValueError("nenhum trecho para indexar")
        self.trechos = trechos
        self.k1, self.b = k1, b
        # o título da seção entra no texto indexado, porque costuma resumir o assunto
        self._termos = [tokens(f"{t.secao}\n{t.texto}" if t.titulo_indexavel else t.texto) for t in trechos]
        self._freq = [Counter(ts) for ts in self._termos]
        self._tam = [len(ts) for ts in self._termos]
        self._tam_medio = sum(self._tam) / len(self._tam)
        df = Counter(termo for ts in self._termos for termo in set(ts))
        n = len(trechos)
        self.idf = {termo: math.log(1 + (n - f + 0.5) / (f + 0.5)) for termo, f in df.items()}

    def _pontuar(self, consulta: list[str], i: int) -> float:
        freq, tam = self._freq[i], self._tam[i]
        total = 0.0
        for termo in consulta:
            f = freq.get(termo)
            if not f:
                continue
            norma = self.k1 * (1 - self.b + self.b * tam / self._tam_medio)
            total += self.idf[termo] * f * (self.k1 + 1) / (f + norma)
        return total

    def buscar(self, pergunta: str, k: int = 3) -> list[Resultado]:
        consulta = list(dict.fromkeys(tokens(pergunta)))  # termos únicos, na ordem
        if not consulta or not self.idf:
            return []
        # Termos que não existem em nenhum documento recebem o maior peso possível:
        # se a pergunta fala de "CEO" e nenhum documento fala, a cobertura cai.
        idf_max = max(self.idf.values(), default=1.0)
        pesos = {t: self.idf.get(t, idf_max) for t in consulta}
        peso_total = sum(pesos.values())
        resultados = []
        for i, trecho in enumerate(self.trechos):
            pontuacao = self._pontuar(consulta, i)
            if pontuacao > 0:
                presente = sum(p for t, p in pesos.items() if t in self._freq[i])
                resultados.append(Resultado(trecho, pontuacao, presente / peso_total))
        resultados.sort(key=lambda r: r.pontuacao, reverse=True)
        return resultados[:k]
