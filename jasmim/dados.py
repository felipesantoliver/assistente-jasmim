"""Pastas de dados do usuário (modelos, binários, logs) e arquivos de estado em JSON."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def diretorio_dados() -> Path:
    """Pasta de dados do app. A variável JASMIM_DADOS tem prioridade."""
    env = os.environ.get("JASMIM_DADOS")
    if env:
        return Path(env)
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Jasmim"
    base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "jasmim"


@dataclass(frozen=True)
class Dados:
    """Caminhos dentro da pasta de dados."""

    raiz: Path

    @property
    def binarios(self) -> Path:
        return self.raiz / "bin"

    @property
    def modelos(self) -> Path:
        return self.raiz / "modelos"

    @property
    def cache(self) -> Path:
        return self.raiz / "cache"

    @property
    def logs(self) -> Path:
        return self.raiz / "logs"

    @property
    def calibracao_json(self) -> Path:
        return self.raiz / "calibracao.json"

    @property
    def estado_json(self) -> Path:
        return self.raiz / "estado.json"

    @property
    def usuario_toml(self) -> Path:
        return self.raiz / "usuario.toml"

    def garantir(self) -> None:
        for pasta in (self.raiz, self.binarios, self.modelos, self.cache, self.logs):
            pasta.mkdir(parents=True, exist_ok=True)


def ler_json(caminho: Path, padrao: Any = None) -> Any:
    """Lê um JSON; devolve `padrao` se o arquivo não existir ou estiver corrompido."""
    try:
        return json.loads(Path(caminho).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return padrao


def gravar_json_atomico(caminho: Path, objeto: Any) -> None:
    """Grava num arquivo temporário e troca, para nunca deixar um JSON pela metade."""
    caminho = Path(caminho)
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_text(json.dumps(objeto, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, caminho)


def ler_estado(dados: Dados) -> dict[str, Any]:
    estado = ler_json(dados.estado_json, {})
    return estado if isinstance(estado, dict) else {}


def gravar_estado(dados: Dados, **campos: Any) -> dict[str, Any]:
    estado = ler_estado(dados)
    estado.update(campos)
    gravar_json_atomico(dados.estado_json, estado)
    return estado
