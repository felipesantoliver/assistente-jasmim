"""Três níveis de permissão para o que escreve ou executa: leitura, perguntar, automatico."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from jasmim.erros import ErroFerramenta
from jasmim.eventos import Emissor

NIVEIS = ("leitura", "perguntar", "automatico")


@dataclass
class Permissoes:
    nivel: str = "perguntar"
    # recebe os dados do pedido_confirmacao e devolve "sim" ou "nao"
    confirmar: Callable[[dict[str, Any]], str] | None = None

    def __post_init__(self) -> None:
        if self.nivel not in NIVEIS:
            raise ValueError(f"nível de permissão desconhecido: {self.nivel}")

    def conferir_nivel(self, acao: str) -> None:
        if self.nivel == "leitura" and acao != "leitura":
            raise ErroFerramenta("so_leitura")

    def autorizar(self, emissor: Emissor, etapa: str, acao: str, plano: Any) -> None:
        """Levanta ErroFerramenta se a ação não puder seguir. Sem quem confirme, recusa."""
        self.conferir_nivel(acao)
        if acao == "leitura" or (self.nivel == "automatico" and not plano.forcar_confirmacao):
            return
        pedido = {
            "id": etapa,
            "acao": plano.confirmacao,
            "descricao": plano.descricao,
            "opcoes": ["sim", "nao"],
        }
        emissor.emitir("pedido_confirmacao", etapa_id=etapa, **pedido)
        if self.confirmar is None or self.confirmar(pedido) != "sim":
            raise ErroFerramenta("recusado")
