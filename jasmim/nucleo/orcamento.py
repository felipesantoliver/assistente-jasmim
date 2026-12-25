"""Orçamento da tarefa, detecção de chamada repetida e estimativa de tempo."""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from typing import Any

MINIMO_TOKENS = 32  # sobra menor que isso não gera uma ação válida


class Orcamento:
    def __init__(
        self,
        max_chamadas: int,
        tempo_s: float,
        tokens_saida_total: int,
        *,
        relogio: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_chamadas = max_chamadas
        self.tempo_s = tempo_s
        self.tokens_saida_total = tokens_saida_total
        self.chamadas = 0
        self._chamadas_antes = 0  # das abordagens anteriores
        self.tokens_entrada = 0
        self.tokens_saida = 0
        self._relogio = relogio
        self._inicio = relogio()
        self._pausado = 0.0

    def duracao_s(self) -> float:
        """Tempo decorrido, contando a espera pelo usuário."""
        return self._relogio() - self._inicio

    def restante_s(self) -> float:
        return self.tempo_s - (self.duracao_s() - self._pausado)

    def restante_tokens(self) -> int:
        return self.tokens_saida_total - self.tokens_saida

    def nova_abordagem(self) -> None:
        """Zera o limite de chamadas; tempo e tokens continuam contando."""
        self._chamadas_antes = self.chamadas

    def motivo_de_parada(self) -> str | None:
        if self.chamadas - self._chamadas_antes >= self.max_chamadas:
            return "orcamento_chamadas"
        if self.restante_s() <= 0:
            return "orcamento_tempo"
        if self.restante_tokens() < MINIMO_TOKENS:
            return "orcamento_tokens"
        return None

    def registrar_uso(self, prompt: int, saida: int) -> None:
        self.tokens_entrada += prompt
        self.tokens_saida += saida

    def pausando(self, func: Callable[[Any], str] | None) -> Callable[[Any], str] | None:
        """Envolve uma pergunta ao usuário para que a espera não gaste o tempo da tarefa."""
        if func is None:
            return None

        def envolvida(dados: Any) -> str:
            inicio = self._relogio()
            try:
                return func(dados)
            finally:
                self._pausado += self._relogio() - inicio

        return envolvida


class Repeticao:
    """Uma chamada é repetida se já rodou e nada foi gravado desde então."""

    def __init__(self) -> None:
        self.versao = 0
        self._vistas: set[tuple[int, str]] = set()

    @staticmethod
    def assinatura(nome: str, args: dict[str, Any]) -> str:
        return f"{nome} {json.dumps(args, sort_keys=True, ensure_ascii=False)}"

    def repetida(self, assinatura: str) -> bool:
        return (self.versao, assinatura) in self._vistas

    def registrar(self, assinatura: str) -> None:
        self._vistas.add((self.versao, assinatura))

    def mudou(self) -> None:
        self.versao += 1


def estimativa_passo_s(
    calibracao: dict[str, Any] | None, *, tokens_novos: int = 900, tokens_saida: int = 150
) -> float | None:
    """Segundos por chamada pelas velocidades medidas na calibração (None se não houver)."""
    try:
        assert calibracao is not None
        prefixo = calibracao["prefixo"]
        prefill = prefixo["prompt_tokens"] / prefixo["primeira_ms"] * 1000
        geracao = calibracao["tok_s_geracao"]
        return tokens_novos / prefill + tokens_saida / geracao
    except (AssertionError, KeyError, TypeError, ZeroDivisionError):
        return None
