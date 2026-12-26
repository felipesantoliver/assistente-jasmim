"""Esquemas JSON das ações. O mesmo esquema vira a gramática no llama-server e é conferido aqui.

A b13563 trata maxLength acima de 2000 como "sem limite" na gramática; o `jsonschema` cobra o
limite real na segunda camada.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from jasmim.ferramentas import ESQUEMAS

CONSULTAS = ("ver", "buscar")  # só leem; usadas em `precisa`
DE_ACAO = (
    "criar_arquivo",
    "substituir_trecho",
    "acrescentar_ao_arquivo",
    "renomear",
    "executar",
    "entregar_arquivos",
)
MAX_CHAMADAS_POR_ACAO = 3


def _objeto(propriedades: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(propriedades),
        "properties": propriedades,
    }


def _texto(maximo: int) -> dict[str, Any]:
    return {"type": "string", "minLength": 1, "maxLength": maximo}


def _lista(itens: dict[str, Any], minimo: int, maximo: int) -> dict[str, Any]:
    return {"type": "array", "items": itens, "minItems": minimo, "maxItems": maximo}


def _chamadas(nomes: Sequence[str]) -> dict[str, Any]:
    opcoes = [_objeto({"ferramenta": {"const": n}, "args": ESQUEMAS[n]}) for n in nomes]
    return _lista({"anyOf": opcoes}, 1, MAX_CHAMADAS_POR_ACAO)


# Campos de cada ação, além de "acao" (que vem primeiro na gramática).
CAMPOS: dict[str, dict[str, Any]] = {
    "precisa": {"consultas": _chamadas(CONSULTAS)},
    "usar_ferramentas": {"chamadas": _chamadas(DE_ACAO)},
    "perguntar": {
        "pergunta": _texto(300),
        "opcoes": {**_lista(_texto(100), 2, 4), "uniqueItems": True},
    },
    "concluir": {"resumo": _texto(1200)},
    "plano": {"passos": _lista(_texto(200), 1, 8)},
    "achados": {"resumo": _texto(2000)},
    "responder": {"texto": _texto(8000)},
    "oficina": {"motivo": _texto(300)},
}


def esquema_acoes(acoes: Sequence[str]) -> dict[str, Any]:
    """Esquema de uma resposta que escolhe exatamente uma das `acoes`."""
    return {"oneOf": [_objeto({"acao": {"const": a}, **CAMPOS[a]}) for a in acoes]}
