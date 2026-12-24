"""Papéis e modos de uso: que ações cada um pode escolher e quantas chamadas tem.

Modo de uso (escolhido pelo usuário): conversa ou oficina. Configuração da Oficina: A ou B.
"""

from __future__ import annotations

from dataclasses import dataclass

from jasmim.config import ConfigTarefa

CONFIGURACOES = ("A", "B")


@dataclass(frozen=True)
class Papel:
    nome: str  # também é o nome do arquivo de prompt
    acoes: tuple[str, ...]
    max_chamadas: int
    ultima: tuple[str, ...] = ()  # ações permitidas na última chamada do papel


AGENTE = Papel("agente", ("precisa", "usar_ferramentas", "perguntar", "concluir"), 8)
PLANEJADOR = Papel("planejador", ("precisa", "perguntar", "plano"), 4, ultima=("plano",))
EXPLORADOR = Papel("explorador", ("precisa", "achados"), 3, ultima=("achados",))
EDITOR = Papel("editor", ("precisa", "usar_ferramentas", "perguntar", "concluir"), 8)
REVISOR = Papel("revisor", ("precisa", "usar_ferramentas", "concluir"), 2, ultima=("concluir",))
CONVERSA = Papel("conversa", ("responder", "oficina"), 1)


@dataclass(frozen=True)
class Modo:
    nome: str
    papeis: tuple[Papel, ...]
    max_chamadas: int
    novas_tentativas: int = 1  # só para resposta fora do formato


def modo_conversa() -> Modo:
    return Modo("conversa", (CONVERSA,), max_chamadas=1)


def modo_oficina(cfg: ConfigTarefa) -> Modo:
    papeis = (AGENTE, PLANEJADOR, EXPLORADOR, EDITOR, REVISOR)
    return Modo("oficina", papeis, max_chamadas=cfg.max_chamadas)


def teto_tokens(acoes: tuple[str, ...], cfg: ConfigTarefa) -> int:
    """O teto é definido antes de o modelo escolher a ação."""
    if "responder" in acoes:
        return cfg.tokens_conversa
    return cfg.tokens_arquivo if "usar_ferramentas" in acoes else cfg.tokens_acao
