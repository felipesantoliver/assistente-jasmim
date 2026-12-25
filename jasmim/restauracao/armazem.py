"""Onde os conteúdos ficam guardados: repositório git sombra ou cópia simples.

Os dois seguem o mesmo contrato, endereçado por conteúdo: a chave de um arquivo depende só
dos bytes dele. O git do usuário nunca é tocado.
"""

from __future__ import annotations

import contextlib
import hashlib
import os
import shutil
import subprocess
import uuid
from abc import ABC, abstractmethod
from pathlib import Path


class Armazem(ABC):
    nome = ""

    def __init__(self, raiz: Path) -> None:
        self.raiz = Path(raiz)

    @abstractmethod
    def chave(self, dados: bytes) -> str:
        """Chave que `guardar` daria a estes bytes, sem gravar nada."""

    @abstractmethod
    def guardar(self, projeto: Path, relativos: list[str]) -> dict[str, str]:
        """Grava o conteúdo atual dos arquivos e devolve {caminho relativo: chave}."""

    @abstractmethod
    def ler(self, chave: str) -> bytes: ...

    def selar(self, nome: str, estado: dict[str, str]) -> None:
        """Marca um conjunto de chaves como um ponto (o git faz um commit)."""
        del nome, estado  # na cópia, o JSON do ponto já basta


class ArmazemCopia(Armazem):
    nome = "copia"

    def chave(self, dados: bytes) -> str:
        return hashlib.sha256(dados).hexdigest()

    def _objeto(self, chave: str) -> Path:
        return self.raiz / "objetos" / chave[:2] / chave

    def guardar(self, projeto: Path, relativos: list[str]) -> dict[str, str]:
        chaves = {}
        for relativo in relativos:
            dados = (projeto / relativo).read_bytes()
            chave = chaves[relativo] = self.chave(dados)
            destino = self._objeto(chave)
            if destino.is_file() and destino.stat().st_size == len(dados):
                continue
            destino.parent.mkdir(parents=True, exist_ok=True)
            temporario = destino.with_name(uuid.uuid4().hex)
            temporario.write_bytes(dados)
            os.replace(temporario, destino)
        return chaves

    def ler(self, chave: str) -> bytes:
        dados = self._objeto(chave).read_bytes()
        if self.chave(dados) != chave:
            raise OSError(f"cópia de segurança corrompida: {chave[:12]}")
        return dados


class ArmazemGit(Armazem):
    nome = "git"

    def __init__(self, raiz: Path) -> None:
        super().__init__(raiz)
        self.pasta = self.raiz / "git"
        if not (self.pasta / "HEAD").is_file():
            self.raiz.mkdir(parents=True, exist_ok=True)
            self._git("init", "-q", "--bare", str(self.pasta), sombra=False)

    def chave(self, dados: bytes) -> str:
        return hashlib.sha1(b"blob %d\0" % len(dados) + dados, usedforsecurity=False).hexdigest()

    def _git(
        self,
        *args: str,
        cwd: Path | None = None,
        entrada: str = "",
        indice: Path | None = None,
        sombra: bool = True,
    ) -> bytes:
        # sem a configuração do usuário: nada de hooks, filtros ou conversão de fim de linha
        ambiente = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        ambiente |= {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
        for papel in ("AUTHOR", "COMMITTER"):
            ambiente |= {f"GIT_{papel}_NAME": "Jasmim", f"GIT_{papel}_EMAIL": "jasmim@localhost"}
        if indice:
            ambiente["GIT_INDEX_FILE"] = str(indice)
        base = ["git", "-c", "core.autocrlf=false"]
        if sombra:
            base.append(f"--git-dir={self.pasta}")
        try:
            r = subprocess.run(  # noqa: S603 - git do sistema, argumentos fixos
                [*base, *args],
                cwd=cwd or self.raiz,
                env=ambiente,
                input=entrada.encode("utf-8"),
                capture_output=True,
                timeout=120,
                check=False,
            )
        except subprocess.TimeoutExpired as erro:
            raise OSError("git demorou demais") from erro
        if r.returncode:
            raise OSError(f"git {args[0]}: {r.stderr.decode('utf-8', 'replace')[:300]}")
        return r.stdout

    def guardar(self, projeto: Path, relativos: list[str]) -> dict[str, str]:
        if not relativos:
            return {}
        saida = self._git(
            "hash-object",
            "-w",
            "--no-filters",
            "--stdin-paths",
            cwd=projeto,
            entrada="".join(f"{r}\n" for r in relativos),
        )
        return dict(zip(relativos, saida.decode("ascii").split(), strict=True))

    def ler(self, chave: str) -> bytes:
        return self._git("cat-file", "blob", chave)

    def selar(self, nome: str, estado: dict[str, str]) -> None:
        """Commit com o estado, só para os objetos ficarem referenciados (e inspecionáveis)."""
        indice = self.raiz / f"indice-{uuid.uuid4().hex}"
        linhas = "".join(f"100644 {chave}\t{caminho}\n" for caminho, chave in estado.items())
        try:
            with contextlib.suppress(OSError):  # os conteúdos já estão gravados
                self._git("update-index", "--add", "--index-info", entrada=linhas, indice=indice)
                arvore = self._git("write-tree", indice=indice).decode().strip()
                commit = self._git("commit-tree", arvore, "-m", nome).decode().strip()
                self._git("update-ref", f"refs/jasmim/{nome}", commit)
        finally:
            indice.unlink(missing_ok=True)


def escolher(raiz: Path, preferido: str | None = None) -> Armazem:
    """Git quando existe e funciona; senão cópia. `preferido` reabre um ponto já gravado."""
    if preferido == "copia":
        return ArmazemCopia(raiz)
    if shutil.which("git"):
        try:
            return ArmazemGit(raiz)
        except OSError:
            if preferido == "git":
                raise
    elif preferido == "git":
        raise OSError("este ponto foi feito com git, que não foi encontrado")
    return ArmazemCopia(raiz)
