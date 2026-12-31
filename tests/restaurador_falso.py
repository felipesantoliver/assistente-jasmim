"""Restaurador de mentira para os testes: guarda os bytes de tudo e põe de volta.

Deixa forçar a falha do desfazer; o real é testado em test_restauracao.py.
"""

from pathlib import Path


def _arquivos(projeto: Path) -> list[Path]:
    fora = {".agente", "__pycache__", ".ruff_cache"}
    return [
        p
        for p in projeto.rglob("*")
        if p.is_file() and not fora & set(p.relative_to(projeto).parts)
    ]


class RestauradorFalso:
    disponivel = True
    nome = "falso"

    def __init__(self, projeto: Path, *, falha: bool = False) -> None:
        self.projeto = Path(projeto)
        self.falha = falha
        self.vezes = 0
        self.copia = {p: p.read_bytes() for p in _arquivos(self.projeto)}

    def marcar(self) -> None:
        pass

    def guardar(self, caminho: str) -> None:
        pass

    def selar(self) -> str:
        return ""

    def desfazer(self, ctx) -> bool:
        self.vezes += 1
        if self.falha:
            return False
        for p in _arquivos(self.projeto):
            if p not in self.copia:
                p.unlink()
        for p, conteudo in self.copia.items():
            p.write_bytes(conteudo)
        return True
