"""Modo parcial: processo separado com limites e guarda de rede só dentro do Python."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import psutil

from jasmim.execucao.isolador import Isolador, Processo
from jasmim.execucao.processo import Limites, ProcessoPopen

GUARDA = Path(__file__).with_name("guarda")
_SEM_PROXY = "http://127.0.0.1:9"  # porta sem serviço: curl, pip e git falham cedo


def com_limite_de_memoria(argv: list[str], limites: Limites) -> list[str]:
    """No Linux, `prlimit --data` limita a memória de cada processo."""
    prlimit = shutil.which("prlimit")
    if sys.platform == "win32" or not prlimit:
        return argv
    return [prlimit, f"--data={limites.memoria_mib << 20}", "--", *argv]


class _ProcessoComJob(ProcessoPopen):
    """Windows: o Job Object limita a memória e mata os filhos ao fechar."""

    def __init__(self, proc: subprocess.Popen, limites: Limites) -> None:
        super().__init__(proc)
        from jasmim.execucao import win_api

        try:
            self._job = win_api.Job(limites.memoria_mib)
            self._job.incluir(int(proc._handle))  # noqa: SLF001 - não há acesso público
            psutil.Process(proc.pid).resume()
        except OSError:
            proc.kill()
            raise

    def matar(self) -> None:
        self._job.matar()
        super().matar()

    def fechar(self) -> None:
        super().fechar()
        self._job.fechar()


class IsoladorParcial(Isolador):
    nome = "parcial"

    def iniciar(self, argv, *, projeto, python, ambiente, saida, erros, limites) -> Processo:
        ambiente = {
            **ambiente,
            "PYTHONPATH": str(GUARDA),
            "HTTP_PROXY": _SEM_PROXY,
            "HTTPS_PROXY": _SEM_PROXY,
            "ALL_PROXY": _SEM_PROXY,
            "NO_PROXY": "localhost,127.0.0.1,::1",
        }
        janela = sys.platform == "win32"
        proc = subprocess.Popen(  # noqa: S603 - só depois da confirmação do usuário
            com_limite_de_memoria(argv, limites),
            cwd=projeto,
            env=ambiente,
            stdin=subprocess.DEVNULL,
            stdout=saida,
            stderr=erros,
            start_new_session=not janela,
            # suspenso (0x4) até entrar no Job; sem janela (0x08000000)
            creationflags=0x4 | 0x08000000 if janela else 0,
        )
        return _ProcessoComJob(proc, limites) if janela else ProcessoPopen(proc)
