"""Avaliação automática do assistente.

Para cada pergunta do gabarito, mede:
- Busca: se o trecho certo aparece em 1º lugar (acerto@1), entre os 3 primeiros (acerto@3) e o MRR.
- Recusa: se o assistente recusa as perguntas sem resposta nos documentos
  e se responde as que têm resposta (sem recusar à toa).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from .assistente import Assistente


@dataclass
class Relatorio:
    total: int
    respondiveis: int
    sem_resposta: int
    acerto_1: float
    acerto_3: float
    mrr: float
    recusas_corretas: float  # entre as perguntas sem resposta
    respostas_dadas: float  # entre as perguntas com resposta
    acerto_geral: float
    erros: list[dict] = field(default_factory=list)
    modos: list[str] = field(default_factory=list)  # "gemini" e/ou "offline" (quedas da API)

    def como_markdown(self) -> str:
        p = lambda x: f"{x:.0%}"  # noqa: E731
        linhas = [
            "| Métrica | Resultado |",
            "| --- | --- |",
            f"| Perguntas avaliadas | {self.total} ({self.respondiveis} com resposta, {self.sem_resposta} sem resposta) |",
            f"| Trecho certo em 1º lugar (acerto@1) | {p(self.acerto_1)} |",
            f"| Trecho certo entre os 3 primeiros (acerto@3) | {p(self.acerto_3)} |",
            f"| MRR | {self.mrr:.2f} |".replace(".", ","),
            f"| Recusou quando não havia resposta | {p(self.recusas_corretas)} |",
            f"| Respondeu quando havia resposta | {p(self.respostas_dadas)} |",
            f"| Acerto geral | {p(self.acerto_geral)} |",
        ]
        return "\n".join(linhas)


def carregar_gabarito(caminho: str | Path) -> list[dict]:
    return json.loads(Path(caminho).read_text(encoding="utf-8"))


def avaliar(assistente: Assistente, gabarito: list[dict]) -> Relatorio:
    acertos_1 = acertos_3 = soma_rr = 0.0
    recusas_ok = respostas_ok = geral = 0
    respondiveis = [g for g in gabarito if g["esperado"]]
    erros: list[dict] = []
    modos: set[str] = set()

    for item in gabarito:
        resposta = assistente.responder(item["pergunta"])
        modos.add(resposta.modo)
        ids = [r.trecho.id for r in resposta.recuperados]
        esperado = item["esperado"]
        if esperado:
            posicao = ids.index(esperado) + 1 if esperado in ids else 0
            acertos_1 += posicao == 1
            acertos_3 += 1 <= posicao <= 3
            soma_rr += 1 / posicao if posicao else 0
            respondeu = not resposta.recusou
            respostas_ok += respondeu
            ok = respondeu and posicao >= 1 and esperado in [f.id for f in resposta.fontes]
            if not ok:
                motivo = "recusou" if not respondeu else "fonte errada"
                erros.append({"Pergunta": item["pergunta"], "Problema": motivo, "Trecho esperado": esperado,
                              "1º trecho encontrado": ids[0] if ids else "nenhum"})
        else:
            ok = resposta.recusou
            recusas_ok += ok
            if not ok:
                erros.append({"Pergunta": item["pergunta"], "Problema": "respondeu sem evidência", "Trecho esperado": "nenhum (deveria recusar)",
                              "1º trecho encontrado": ids[0] if ids else "nenhum"})
        geral += ok

    n_resp, n_sem = len(respondiveis), len(gabarito) - len(respondiveis)
    div = lambda a, b: a / b if b else 1.0  # noqa: E731
    return Relatorio(
        total=len(gabarito),
        respondiveis=n_resp,
        sem_resposta=n_sem,
        acerto_1=div(acertos_1, n_resp),
        acerto_3=div(acertos_3, n_resp),
        mrr=div(soma_rr, n_resp),
        recusas_corretas=div(recusas_ok, n_sem),
        respostas_dadas=div(respostas_ok, n_resp),
        acerto_geral=div(geral, len(gabarito)),
        erros=erros,
        modos=sorted(modos),
    )
