"""Eventos que o núcleo emite para a interface. Formato oficial: docs/CONTRATO.md."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

import jsonschema

_TEXTO: dict[str, Any] = {"type": "string", "minLength": 1}
_TEXTO_OU_NULO: dict[str, Any] = {"type": ["string", "null"]}
_PARAMS: dict[str, Any] = {"type": "object"}


def _objeto(obrigatorios: list[str], propriedades: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": "object",
        "required": obrigatorios,
        "properties": propriedades,
        "additionalProperties": False,
    }


# `titulo` e `mensagem` são chaves de texto (i18n); a interface traduz com `params`.
ESQUEMAS_DADOS: dict[str, dict[str, Any]] = {
    "etapa_iniciada": _objeto(
        ["titulo"],
        {
            "titulo": _TEXTO,
            "params": _PARAMS,
            "ferramenta": _TEXTO_OU_NULO,
            "comando": _TEXTO_OU_NULO,
        },
    ),
    "saida": _objeto(
        ["texto", "fluxo"],
        {"texto": {"type": "string"}, "fluxo": {"enum": ["stdout", "stderr", "info"]}},
    ),
    "etapa_concluida": _objeto(
        ["estado", "duracao_s"],
        {
            "estado": {"enum": ["ok", "erro"]},
            "duracao_s": {"type": "number", "minimum": 0},
            "diff": _TEXTO_OU_NULO,
        },
    ),
    "entrega": _objeto(
        ["arquivos", "resumo"],
        {
            "arquivos": {
                "type": "array",
                "items": _objeto(
                    ["caminho", "tamanho"],
                    {"caminho": _TEXTO, "tamanho": {"type": "integer", "minimum": 0}},
                ),
            },
            "resumo": {"type": "string"},
        },
    ),
    "erro": _objeto(
        ["codigo", "mensagem"],
        {
            "codigo": _TEXTO,
            "mensagem": _TEXTO,
            "params": _PARAMS,
            "detalhes": _TEXTO_OU_NULO,
            "acoes": {"type": "array", "items": _TEXTO},
        },
    ),
    "pedido_confirmacao": _objeto(
        ["id", "acao", "descricao", "opcoes"],
        {
            "id": _TEXTO,
            "acao": _TEXTO,
            "descricao": {"type": "string"},
            "opcoes": {"type": "array", "items": _TEXTO, "minItems": 1},
        },
    ),
    "pergunta": _objeto(
        ["id", "pergunta", "opcoes", "texto_livre"],
        {
            "id": _TEXTO,
            "pergunta": _TEXTO,
            "opcoes": {"type": "array", "items": _TEXTO, "minItems": 2, "maxItems": 4},
            "texto_livre": {"type": "boolean"},
        },
    ),
    "tarefa_concluida": _objeto(
        ["estado", "texto", "modo", "chamadas", "tokens_entrada", "tokens_saida", "duracao_s"],
        {
            "estado": _TEXTO,
            "texto": {"type": "string"},
            "modo": {"enum": ["conversa", "oficina"]},
            "chamadas": {"type": "integer", "minimum": 0},
            "tokens_entrada": {"type": "integer", "minimum": 0},
            "tokens_saida": {"type": "integer", "minimum": 0},
            "duracao_s": {"type": "number", "minimum": 0},
            "arquivos": {"type": "array", "items": _TEXTO},
            "ponto": {"type": "string"},
        },
    ),
    "progresso": _objeto(
        ["fase", "mensagem"],
        {
            "fase": _TEXTO,
            "mensagem": _TEXTO,
            "params": _PARAMS,
            "fracao": {"type": ["number", "null"], "minimum": 0, "maximum": 1},
        },
    ),
}
TIPOS = tuple(ESQUEMAS_DADOS)


def _agora() -> str:
    return datetime.now(UTC).isoformat(timespec="milliseconds")


@dataclass(frozen=True)
class Evento:
    tipo: str
    dados: dict[str, Any]
    ts: str = field(default_factory=_agora)
    tarefa_id: str | None = None
    etapa_id: str | None = None

    def para_dict(self) -> dict[str, Any]:
        return asdict(self)

    def para_json(self) -> str:
        return json.dumps(self.para_dict(), ensure_ascii=False)


def criar_evento(
    tipo: str,
    dados: dict[str, Any],
    *,
    tarefa_id: str | None = None,
    etapa_id: str | None = None,
) -> Evento:
    """Cria um evento, validando `dados` contra o esquema do tipo."""
    if tipo not in ESQUEMAS_DADOS:
        raise ValueError(f"tipo de evento desconhecido: {tipo}")
    try:
        jsonschema.validate(dados, ESQUEMAS_DADOS[tipo])
    except jsonschema.ValidationError as erro:
        raise ValueError(f"evento '{tipo}' inválido: {erro.message}") from erro
    return Evento(tipo=tipo, dados=dados, tarefa_id=tarefa_id, etapa_id=etapa_id)


class Emissor:
    """Distribui eventos para quem assinou (interface, log, testes)."""

    def __init__(self, tarefa_id: str | None = None) -> None:
        self.tarefa_id = tarefa_id
        self._ouvintes: list[Callable[[Evento], None]] = []

    def assinar(self, ouvinte: Callable[[Evento], None]) -> None:
        self._ouvintes.append(ouvinte)

    def emitir(self, tipo: str, *, etapa_id: str | None = None, **dados: Any) -> Evento:
        evento = criar_evento(tipo, dados, tarefa_id=self.tarefa_id, etapa_id=etapa_id)
        for ouvinte in list(self._ouvintes):
            ouvinte(evento)
        return evento
