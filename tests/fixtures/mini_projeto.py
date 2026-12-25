"""Mini-projeto para os 3 pedidos de aceitação: um bug de uma linha, uma função nova, um renome.

Uso:  python tests/fixtures/mini_projeto.py <pasta nova>
"""

from __future__ import annotations

import sys
from pathlib import Path

ARQUIVOS = {
    # na raiz, faz o pytest achar os módulos mesmo rodando de fora da pasta
    "conftest.py": "",
    "calc.py": '''def somar_primeiros(valores, n):
    """Soma os n primeiros itens da lista."""
    return sum(valores[: n - 1])
''',
    "precos.py": """def calc_desc(preco, pct):
    return preco - preco * pct / 100
""",
    "loja.py": """from precos import calc_desc


def total(precos, pct=0):
    return sum(calc_desc(p, pct) for p in precos)
""",
    "tests/test_calc.py": """from calc import somar_primeiros


def test_somar_primeiros():
    assert somar_primeiros([1, 2, 3, 4], 2) == 3
""",
    "tests/test_loja.py": """from loja import total


def test_total():
    assert total([100, 50], 10) == 135
""",
}


def criar(pasta: Path) -> None:
    pasta = Path(pasta)
    if pasta.exists() and any(pasta.iterdir()):
        raise SystemExit(f"a pasta não está vazia: {pasta}")
    for nome, conteudo in ARQUIVOS.items():
        destino = pasta / nome
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(conteudo, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    criar(Path(sys.argv[1]))
    print(f"criado em {sys.argv[1]}")
