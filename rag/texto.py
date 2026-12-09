"""Normalização de texto em português para a busca.

Sem dependências externas: minúsculas, remoção de acentos, palavras vazias
(stopwords) e um "stemmer" leve que junta singular e plural
(ex.: "despesas" e "despesa", "promoções" e "promoção").
"""
from __future__ import annotations

import re
import unicodedata

STOPWORDS = set(
    """
    a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela pelos pelas
    para pra com sem sob sobre entre ate apos ante e ou mas que se ja nao sim mais menos muito
    muita muitos muitas pouco ao aos ate como quando onde qual quais quanto quanta quantos quantas
    quem porque porque pq eu tu ele ela nos vos eles elas voce voces meu minha meus minhas seu sua
    seus suas nosso nossa isso isto aquilo esse essa esses essas este esta estes estas aquele aquela
    ser e sao foi era sera estar esta estao estou tem tenho ter tera ha havia fazer faz feito
    posso pode podem preciso precisa devo deve devem existe existem tambem so ainda
    lhe lhes me te mim ti sim algum alguma alguns algumas todo toda todos todas cada outro outra
    """.split()
)

_TOKEN = re.compile(r"[a-z0-9]+")


def sem_acentos(texto: str) -> str:
    decomposto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomposto if not unicodedata.combining(c))


_PLURAIS = (("coes", "cao"), ("oes", "ao"), ("aes", "ao"), ("ais", "al"), ("eis", "el"), ("res", "r"))
_SUFIXOS = ("amento", "imento", "mente", "ados", "adas", "idos", "idas", "ando", "endo", "indo",
            "ado", "ada", "ido", "ida", "ar", "er", "ir", "ou", "am", "em")


def radical(palavra: str) -> str:
    """Stemmer leve: junta plural/singular e formas verbais comuns
    (ex.: "roubado" e "roubo" -> "roub"; "promoções" e "promoção" -> "promoca")."""
    if len(palavra) <= 3 or palavra.isdigit():
        return palavra
    for sufixo, troca in _PLURAIS:
        if palavra.endswith(sufixo):
            palavra = palavra[: -len(sufixo)] + troca
            break
    else:
        if palavra.endswith("s"):
            palavra = palavra[:-1]
    for sufixo in _SUFIXOS:
        if palavra.endswith(sufixo) and len(palavra) - len(sufixo) >= 3:
            palavra = palavra[: -len(sufixo)]
            break
    if len(palavra) > 4 and palavra[-1] in "eo":  # "a" fica, para não juntar "férias" e "feriado"
        palavra = palavra[:-1]
    return palavra


def tokens(texto: str) -> list[str]:
    """Texto -> lista de termos normalizados, sem stopwords."""
    bruto = _TOKEN.findall(sem_acentos(texto.lower()))
    return [radical(t) for t in bruto if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


def frases(texto: str) -> list[str]:
    """Divide um texto em frases (para montar respostas extrativas)."""
    limpo = re.sub(r"\s+", " ", texto).strip()
    partes = re.split(r"(?<=[.!?])\s+(?=[A-ZÁÉÍÓÚÂÊÔÃÕÇ0-9])", limpo)
    return [p.strip() for p in partes if len(p.strip()) > 15]
