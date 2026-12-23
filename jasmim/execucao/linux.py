"""Linux: bubblewrap (rede e arquivos) ou, sem ele, `unshare -rn` (só rede)."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from jasmim.execucao.isolador import Isolador, Processo, pastas_do_python
from jasmim.execucao.parcial import com_limite_de_memoria
from jasmim.execucao.processo import ProcessoPopen
from jasmim.indice.ignorar import PASTAS_IGNORADAS, eh_ambiente_virtual
from jasmim.segredos import PASTAS as PASTAS_SECRETAS
from jasmim.segredos import eh_segredo


def _segredos_no_projeto(projeto: Path) -> tuple[list[Path], list[Path]]:
    """(arquivos, pastas) a esconder do processo, inclusive os ignorados pelo git."""
    arquivos: list[Path] = []
    pastas: list[Path] = []
    for raiz, nomes, soltos in os.walk(projeto):
        base = Path(raiz)
        pastas += [base / n for n in nomes if n.lower() in PASTAS_SECRETAS]
        nomes[:] = [
            n
            for n in nomes
            if n.lower() not in PASTAS_SECRETAS
            and n not in PASTAS_IGNORADAS
            and not eh_ambiente_virtual(base / n)
        ]
        for nome in soltos:
            caminho = base / nome
            if eh_segredo(caminho.relative_to(projeto).as_posix()) and not caminho.is_symlink():
                arquivos.append(caminho)
    configuracao = projeto / ".git" / "config"
    if configuracao.is_file():
        arquivos.append(configuracao)
    return arquivos, pastas


def _popen(argv, projeto, ambiente, saida, erros) -> Processo:
    proc = subprocess.Popen(  # noqa: S603 - comando confirmado conforme o nível
        argv,
        cwd=projeto,
        env=ambiente,
        stdin=subprocess.DEVNULL,
        stdout=saida,
        stderr=erros,
        start_new_session=True,
    )
    return ProcessoPopen(proc)


class IsoladorBwrap(Isolador):
    """Sistema somente leitura, projeto com escrita, sem rede e sem a pasta do usuário."""

    nome = "bwrap"

    def __init__(self, executavel: str | None = None) -> None:
        self.executavel = executavel or shutil.which("bwrap") or "bwrap"

    def montar(self, projeto: Path, python: str) -> list[str]:
        argv = [self.executavel, "--unshare-all", "--die-with-parent", "--new-session"]
        argv += ["--ro-bind", "/usr", "/usr"]
        for nome in ("/bin", "/sbin", "/lib", "/lib32", "/lib64"):
            if os.path.islink(nome):
                argv += ["--symlink", os.readlink(nome), nome]
            elif os.path.isdir(nome):
                argv += ["--ro-bind", nome, nome]
        for nome in ("/etc/alternatives", "/etc/ld.so.cache", "/etc/localtime"):
            argv += ["--ro-bind-try", nome, nome]
        argv += ["--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp"]
        for pasta in pastas_do_python(python):
            if not pasta.is_relative_to("/usr"):
                argv += ["--ro-bind", str(pasta), str(pasta)]
        argv += ["--bind", str(projeto), str(projeto)]
        for nome in (".git", ".agente"):
            if (projeto / nome).is_dir():
                argv += ["--ro-bind", str(projeto / nome), str(projeto / nome)]
        # a pasta temporária do processo fica dentro de .agente e precisa de escrita
        temporarios = projeto / ".agente" / "tmp"
        if temporarios.is_dir():
            argv += ["--bind", str(temporarios), str(temporarios)]
        arquivos, pastas = _segredos_no_projeto(projeto)
        for arquivo in arquivos:
            argv += ["--ro-bind", "/dev/null", str(arquivo)]
        for pasta in pastas:
            argv += ["--tmpfs", str(pasta)]
        return [*argv, "--chdir", str(projeto), "--"]

    def iniciar(self, argv, *, projeto, python, ambiente, saida, erros, limites) -> Processo:
        completo = self.montar(projeto, python) + com_limite_de_memoria(argv, limites)
        return _popen(completo, projeto, ambiente, saida, erros)


class IsoladorUnshare(Isolador):
    """Espaços de nomes de usuário, rede e PID. Não confina a escrita em arquivos."""

    nome = "unshare"

    def __init__(self, executavel: str | None = None) -> None:
        self.executavel = executavel or shutil.which("unshare") or "unshare"

    def iniciar(self, argv, *, projeto, python, ambiente, saida, erros, limites) -> Processo:
        prefixo = [self.executavel, "-rn", "--pid", "--fork", "--kill-child", "--"]
        completo = prefixo + com_limite_de_memoria(argv, limites)
        return _popen(completo, projeto, ambiente, saida, erros)


def candidatos() -> list[Isolador]:
    lista: list[Isolador] = []
    if shutil.which("bwrap"):
        lista.append(IsoladorBwrap())
    if shutil.which("unshare"):
        lista.append(IsoladorUnshare())
    return lista
