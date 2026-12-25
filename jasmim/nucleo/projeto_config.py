"""Ajustes por projeto, em `projetos.toml` na pasta de dados.

Fica fora do projeto de propósito: o código gerado pelo modelo escreve no projeto, e não pode
escolher o comando que a verificação vai rodar.

    [[projeto]]
    pasta = 'C:\\caminho\\do\\projeto'
    fumaca = ["python", "app.py", "--help"]
"""

from __future__ import annotations

import os
import tomllib
from pathlib import Path

from jasmim.config import ConfigInvalida


def comando_fumaca(raiz_dados: Path, projeto: Path) -> list[str] | None:
    arquivo = Path(raiz_dados) / "projetos.toml"
    if not arquivo.is_file():
        return None
    try:
        itens = tomllib.loads(arquivo.read_text(encoding="utf-8-sig")).get("projeto", [])
    except (tomllib.TOMLDecodeError, UnicodeError) as erro:
        raise ConfigInvalida(str(arquivo), str(erro)) from erro
    alvo = os.path.normcase(os.path.realpath(projeto))
    for item in itens if isinstance(itens, list) else []:
        pasta = item.get("pasta") if isinstance(item, dict) else None
        if not isinstance(pasta, str) or os.path.normcase(os.path.realpath(pasta)) != alvo:
            continue
        comando = item.get("fumaca")
        if comando is None:
            return None
        if not comando or not isinstance(comando, list) or not all(
            isinstance(a, str) and a for a in comando
        ):  # fmt: skip
            raise ConfigInvalida(f"{arquivo}: fumaca", "use uma lista de textos")
        return comando
    return None
