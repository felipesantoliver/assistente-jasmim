"""O que o resto do Jasmim sabe sobre restauração, qualquer que seja o backend."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from jasmim.ferramentas.base import Contexto


class ErroRestauracao(Exception):
    """Não foi possível criar, ler ou aplicar um ponto de restauração."""


@dataclass(frozen=True)
class Ponto:
    id: str
    criado: str  # ISO 8601, UTC
    pedido: str
    arquivos: tuple[str, ...]  # o que a tarefa mudou (vazio se ela foi interrompida à força)
    selado: bool  # o estado final da tarefa foi registrado
    desfeito: bool


@dataclass(frozen=True)
class Resultado:
    ok: bool
    motivo: str = ""  # conflito, sem_copia, sem_fim, ja_desfeito, falha
    restaurados: tuple[str, ...] = ()
    removidos: tuple[str, ...] = ()
    conflitos: tuple[str, ...] = ()  # mudados por fora depois da tarefa
    sem_copia: tuple[str, ...] = ()  # mudados e sem cópia guardada
    erros: tuple[str, ...] = ()


class Restaurador(Protocol):
    disponivel: bool
    nome: str  # qual backend

    def marcar(self) -> None: ...  # estado a que o Desfazer volta; só a primeira chamada vale

    def guardar(self, caminho: str) -> None: ...  # antes de uma ferramenta gravar em `caminho`

    def desfazer(self, ctx: Contexto) -> bool: ...  # durante a tarefa

    def selar(self) -> str: ...  # fim da tarefa: id do ponto, ou "" se nada mudou


class SemRestaurador:
    disponivel = False
    nome = "nenhum"

    def marcar(self) -> None:
        pass

    def guardar(self, caminho: str) -> None:
        pass

    def desfazer(self, ctx: Contexto) -> bool:
        return False

    def selar(self) -> str:
        return ""
