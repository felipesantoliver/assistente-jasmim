"""Tipos comuns das ferramentas.

Cada ferramenta é um módulo com NOME, ACAO, ESQUEMA e `preparar(ctx, args) -> Plano`.
`preparar` valida tudo sem alterar nada; a alteração só acontece em `Plano.aplicar`, depois
que o nível de permissão deixou.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any

from jasmim.erros import ErroFerramenta
from jasmim.eventos import Emissor
from jasmim.execucao.isolador import Isolador
from jasmim.execucao.permissoes import Permissoes
from jasmim.execucao.processo import Limites
from jasmim.indice import Indice

LEITURA = "leitura"
ESCRITA = "escrita"
EXECUCAO = "execucao"

MAX_LINHAS = 80  # limite do PLANO-nucleo.md, seção 3
MAX_COLUNAS = 300
MAX_CARACTERES = 8000

__all__ = [
    "ESCRITA",
    "EXECUCAO",
    "LEITURA",
    "Contexto",
    "ErroFerramenta",
    "Plano",
    "Resultado",
    "cortar",
    "numerar",
]


@dataclass(frozen=True)
class Resultado:
    ok: bool
    texto: str  # o que volta para o modelo
    diff: str | None = None
    codigo_erro: str | None = None


@dataclass(frozen=True)
class Plano:
    aplicar: Callable[[str], Resultado]  # recebe o etapa_id
    descricao: str = ""  # mostrada no pedido de confirmação (diff, comando, caminho)
    comando: str | None = None  # aparece no cartão da etapa
    confirmacao: str = ""  # id da ação no pedido_confirmacao
    forcar_confirmacao: bool = False  # pede mesmo no nível automático
    alvos: tuple[str, ...] = ()  # arquivos que a ação vai gravar, se sabidos


@dataclass
class Contexto:
    projeto: Path
    emissor: Emissor = field(default_factory=Emissor)
    permissoes: Permissoes = field(default_factory=Permissoes)
    limites: Limites = field(default_factory=Limites)
    responder: Callable[[dict[str, Any]], str] | None = None
    criar_isolador: Callable[[], Isolador] | None = None
    python: str = ""  # interpretador usado pelo executar ("" = o do app)
    # ponto de restauração: chamado com os alvos antes de qualquer escrita ou execução
    antes_de_alterar: Callable[[tuple[str, ...]], None] | None = None
    # arquivos que a própria tarefa criou: esses o criar_arquivo pode reescrever
    criados: set[str] = field(default_factory=set)

    def __post_init__(self) -> None:
        self.projeto = Path(self.projeto).resolve(strict=True)
        self._etapas = 0
        self._isolador: Isolador | None = None

    def nova_etapa(self) -> str:
        self._etapas += 1
        return f"etapa-{self._etapas}"

    @cached_property
    def indice(self) -> Indice:
        return Indice(self.projeto)

    def isolador(self) -> Isolador:
        if self._isolador is None:
            if self.criar_isolador is None:
                raise ErroFerramenta("sem_executor")
            self._isolador = self.criar_isolador()
        return self._isolador


def numerar(linhas: list[str], primeira: int) -> str:
    """'12| texto'. O prefixo não faz parte do arquivo."""
    saida = []
    for n, linha in enumerate(linhas, primeira):
        if len(linha) > MAX_COLUNAS:
            linha = linha[:MAX_COLUNAS] + " …"
        saida.append(f"{n}| {linha}")
    return "\n".join(saida)


def cortar(texto: str, maximo: int = MAX_CARACTERES) -> str:
    return texto if len(texto) <= maximo else texto[:maximo] + "\n…"
