"""Interface `Isolador` e o que todos os isoladores compartilham (ambiente, pastas do Python).

Trocar ou acrescentar um isolador não mexe nas ferramentas.
"""

from __future__ import annotations

import os
import sys
from abc import ABC, abstractmethod
from pathlib import Path
from typing import IO, TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from jasmim.execucao.processo import Limites


class Processo(Protocol):
    pid: int

    def poll(self) -> int | None: ...

    def matar(self) -> None:
        """Encerra o processo e os filhos."""

    def fechar(self) -> None:
        """Libera o que foi alocado; chamado sempre, depois do fim."""


class Isolador(ABC):
    nome = ""
    total = False  # rede bloqueada e escrita confinada, comprovadas pelo auto-teste
    permitido = True  # False: sem isolamento total, a configuração manda recusar

    @abstractmethod
    def iniciar(
        self,
        argv: list[str],
        *,
        projeto: Path,
        python: str,
        ambiente: dict[str, str],
        saida: IO[bytes],
        erros: IO[bytes],
        limites: Limites,
    ) -> Processo: ...


def _cadeia_de_links(exe: Path) -> list[Path]:
    """O executável e cada link simbólico até o arquivo real (venv, uv, pyenv)."""
    caminhos = [exe]
    while caminhos[-1].is_symlink() and len(caminhos) < 10:
        destino = Path(os.readlink(caminhos[-1]))
        caminhos.append(destino if destino.is_absolute() else caminhos[-1].parent / destino)
    return [*caminhos, Path(os.path.realpath(exe))]


def pastas_do_python(python: str) -> list[Path]:
    """Pastas que o interpretador precisa ler (venv e instalação base)."""
    amplas = {Path.home(), Path(Path.home().anchor)}

    def prefixo(exe: Path) -> Path:
        pasta = exe.parent
        if pasta.name.lower() in ("bin", "scripts") and pasta.parent not in amplas:
            return pasta.parent
        return pasta

    exe = Path(python)
    pastas: list[Path] = []
    if os.path.normcase(python) == os.path.normcase(sys.executable):
        pastas += [Path(sys.prefix), Path(sys.base_prefix)]
    cfg = prefixo(exe) / "pyvenv.cfg"
    if cfg.is_file():
        for linha in cfg.read_text(encoding="utf-8", errors="replace").splitlines():
            chave, _, valor = linha.partition("=")
            if chave.strip() == "home":
                base = Path(valor.strip())
                pastas.append(prefixo(base / "python"))
    pastas += [prefixo(caminho) for caminho in _cadeia_de_links(exe)]
    return [p for p in dict.fromkeys(pastas) if p.is_dir() and p not in amplas]


def ambiente_limpo(python: str, temporario: Path) -> dict[str, str]:
    """Ambiente mínimo: variáveis do usuário (que podem ter segredos) não são repassadas."""
    pasta_python = str(Path(python).parent)
    ambiente = {
        "PYTHONUTF8": "1",
        "PYTHONIOENCODING": "utf-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        # no AppContainer a pasta de cache do pytest nasce sem acesso
        "PYTEST_ADDOPTS": "-p no:cacheprovider",
    }
    if sys.platform == "win32":
        repassar = (
            "SystemRoot",
            "windir",
            "SystemDrive",
            "ComSpec",
            "PATHEXT",
            "NUMBER_OF_PROCESSORS",
            "PROCESSOR_ARCHITECTURE",
            # sem LOCALAPPDATA o CreateProcess de um AppContainer pode falhar
            "LOCALAPPDATA",
            "APPDATA",
            "USERPROFILE",
        )
        ambiente |= {v: os.environ[v] for v in repassar if v in os.environ}
        sistema = os.environ.get("SYSTEMROOT", r"C:\Windows")
        ambiente["PATH"] = os.pathsep.join([pasta_python, sistema + r"\System32", sistema])
        ambiente["TEMP"] = ambiente["TMP"] = str(temporario)
    else:
        ambiente["PATH"] = os.pathsep.join([pasta_python, "/usr/local/bin", "/usr/bin", "/bin"])
        ambiente["HOME"] = ambiente["TMPDIR"] = str(temporario)
        ambiente["LANG"] = os.environ.get("LANG", "C.UTF-8")
    return ambiente
