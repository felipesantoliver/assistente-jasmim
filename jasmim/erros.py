"""Erros compartilhados entre ferramentas e executor."""

from __future__ import annotations


class ErroFerramenta(Exception):
    """Falha esperada. `codigo` vira o texto `erro.fer_<codigo>` (pt e en)."""

    def __init__(self, codigo: str, **params: object) -> None:
        super().__init__(codigo)
        self.codigo = codigo
        self.params = params
