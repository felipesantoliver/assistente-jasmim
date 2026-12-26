"""Roda o comando pelo isolador, vigiando tempo, memória e tamanho da saída."""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from dataclasses import dataclass, replace
from pathlib import Path

import psutil

from jasmim.execucao.isolador import Isolador, Processo, ambiente_limpo
from jasmim.indice.indice import pasta_agente

APELIDOS_PYTHON = frozenset({"python", "python3", "py", "python.exe", "python3.exe", "py.exe"})
MAXIMO_EM_DISCO = 5 << 20  # saída maior que isso encerra o processo


@dataclass(frozen=True)
class Limites:
    tempo_s: float = 60.0
    memoria_mib: int = 1024
    saida_max_chars: int = 4000

    def com_tempo(self, tempo_s: float) -> Limites:
        return replace(self, tempo_s=tempo_s)


@dataclass(frozen=True)
class Execucao:
    codigo: int
    saida: str
    erros: str
    duracao_s: float
    motivo: str | None = None  # "tempo", "memoria" ou "saida"


class ProcessoPopen:
    """Processo comum do subprocess, com encerramento da árvore inteira."""

    def __init__(self, proc: subprocess.Popen) -> None:
        self._proc = proc
        self.pid = proc.pid

    def poll(self) -> int | None:
        return self._proc.poll()

    def matar(self) -> None:
        try:
            filhos = psutil.Process(self.pid).children(recursive=True)
        except psutil.Error:
            filhos = []
        if sys.platform != "win32":
            with contextlib.suppress(ProcessLookupError, PermissionError):
                os.killpg(self.pid, signal.SIGKILL)
        for filho in filhos:
            with contextlib.suppress(psutil.Error):
                filho.kill()
        if self._proc.poll() is None:
            self._proc.kill()

    def fechar(self) -> None:
        self.matar()
        self._proc.wait(timeout=10)


def _memoria_mib(pid: int) -> float:
    try:
        principal = psutil.Process(pid)
        processos = [principal, *principal.children(recursive=True)]
    except psutil.Error:
        return 0.0
    total = 0
    for processo in processos:
        with contextlib.suppress(psutil.Error):
            total += processo.memory_info().rss
    return total / (1 << 20)


def _resumir(arquivo, maximo: int) -> str:
    """Início e fim da saída; o meio é omitido."""
    tamanho = arquivo.seek(0, os.SEEK_END)
    arquivo.seek(0)
    if tamanho <= maximo * 4:  # até 4 bytes por caractere em UTF-8
        texto = arquivo.read().decode("utf-8", errors="replace").replace("\r\n", "\n")
        if len(texto) <= maximo:
            return texto
        inicio, fim = texto, texto
        omitidos = len(texto) - maximo
    else:
        inicio = arquivo.read(maximo * 2).decode("utf-8", errors="replace").replace("\r\n", "\n")
        arquivo.seek(tamanho - maximo * 2)
        fim = arquivo.read().decode("utf-8", errors="replace").replace("\r\n", "\n")
        omitidos = tamanho - maximo
    metade = maximo // 2
    return f"{inicio[:metade]}\n[… {omitidos} …]\n{fim[-(maximo - metade) :]}"


def montar_argv(comando: list[str], python: str, projeto: Path, caminho: str) -> list[str]:
    primeiro = comando[0]
    if primeiro.lower() in APELIDOS_PYTHON:
        return [python, *comando[1:]]
    if os.sep in primeiro or "/" in primeiro:
        return [str((projeto / primeiro).resolve()), *comando[1:]]
    achado = shutil.which(primeiro, path=caminho)
    if achado is None:
        raise FileNotFoundError(primeiro)
    return [achado, *comando[1:]]


def executar(
    isolador: Isolador,
    comando: list[str],
    projeto: Path,
    limites: Limites,
    *,
    python: str = "",
) -> Execucao:
    projeto = Path(projeto).resolve()
    python = python or sys.executable
    agente = pasta_agente(projeto)
    # nome curto: o temporário fica dentro do projeto e o Windows limita o caminho a 260
    temporario = agente / "tmp" / uuid.uuid4().hex[:12]
    temporario.mkdir(parents=True)
    ambiente = ambiente_limpo(python, temporario)
    try:
        argv = montar_argv(comando, python, projeto, ambiente["PATH"])
        with (
            tempfile.TemporaryFile(dir=temporario.parent) as saida,
            tempfile.TemporaryFile(dir=temporario.parent) as erros,
        ):
            inicio = time.monotonic()
            processo = isolador.iniciar(
                argv,
                projeto=projeto,
                python=python,
                ambiente=ambiente,
                saida=saida,
                erros=erros,
                limites=limites,
            )
            try:
                codigo, motivo = _vigiar(processo, limites, inicio, saida, erros)
            finally:
                processo.fechar()
            duracao = time.monotonic() - inicio
            return Execucao(
                codigo,
                _resumir(saida, limites.saida_max_chars),
                _resumir(erros, limites.saida_max_chars),
                duracao,
                motivo,
            )
    finally:
        shutil.rmtree(temporario, ignore_errors=True)


def _vigiar(
    processo: Processo, limites: Limites, inicio: float, saida, erros
) -> tuple[int, str | None]:
    motivo = None
    while (codigo := processo.poll()) is None:
        if time.monotonic() - inicio > limites.tempo_s:
            motivo = "tempo"
        elif _memoria_mib(processo.pid) > limites.memoria_mib:
            motivo = "memoria"
        elif max(os.fstat(saida.fileno()).st_size, os.fstat(erros.fileno()).st_size) > (
            MAXIMO_EM_DISCO
        ):
            motivo = "saida"
        if motivo:
            processo.matar()
            limite = time.monotonic() + 10
            while (codigo := processo.poll()) is None and time.monotonic() < limite:
                time.sleep(0.02)
            return (-9 if codigo is None else codigo), motivo
        time.sleep(0.02)
    return codigo, None
