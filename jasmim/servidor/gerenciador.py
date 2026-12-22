"""Ciclo de vida do llama-server: iniciar, esperar ficar pronto e parar."""

from __future__ import annotations

import http.client
import os
import re
import socket
import subprocess
import time
import urllib.error
import urllib.request
from collections.abc import Sequence
from pathlib import Path
from types import TracebackType

import psutil

PADRAO_FALTA_MEMORIA = re.compile(
    r"out of memory|OutOfDeviceMemory|OutOfHostMemory|failed to allocate|unable to allocate|"
    r"memory allocation.{0,60}failed|insufficient memory|cudaMalloc failed|"
    r"alloc_buffer.{0,60}failed",
    re.IGNORECASE,
)


class ServidorFalhou(RuntimeError):
    """O llama-server não ficou pronto. `causa`: oom, saiu, timeout ou nao_iniciou."""

    def __init__(self, causa: str, detalhes: str = "") -> None:
        super().__init__(f"{causa}: {detalhes[-200:]}")
        self.causa = causa
        self.detalhes = detalhes


def classificar_falha(log: str) -> str:
    """'oom' se o log aponta falta de memória; senão 'saiu'."""
    return "oom" if PADRAO_FALTA_MEMORIA.search(log) else "saiu"


def escolher_porta(host: str, preferida: int) -> int:
    """A porta preferida, se livre; senão uma porta livre qualquer."""
    for porta in (preferida, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as teste:
            try:
                teste.bind((host, porta))
            except OSError:
                continue
            return int(teste.getsockname()[1])
    raise OSError("nenhuma porta livre")


class ServidorLlama:
    """Um processo llama-server com um modelo, contexto e camadas na GPU definidos."""

    def __init__(
        self,
        *,
        comando_base: Sequence[str],
        modelo: Path,
        ctx: int,
        ngl: int,
        log_path: Path,
        host: str = "127.0.0.1",
        porta: int = 8080,
        extras: Sequence[str] = (),
        timeout_inicio_s: float = 300.0,
        cwd: Path | None = None,
        env: dict[str, str] | None = None,
        intervalo_s: float = 0.25,
    ) -> None:
        self.comando_base = list(comando_base)
        self.modelo = Path(modelo)
        self.ctx = ctx
        self.ngl = ngl
        self.log_path = Path(log_path)
        self.host = host
        self.porta = porta
        self.extras = list(extras)
        self.timeout_inicio_s = timeout_inicio_s
        self.cwd = cwd
        self.env = env
        self.intervalo_s = intervalo_s
        self._proc: subprocess.Popen[bytes] | None = None

    @property
    def url_base(self) -> str:
        return f"http://{self.host}:{self.porta}"

    def argv(self) -> list[str]:
        """Linha de comando. -np 1: um só slot, para o contexto inteiro ser da conversa."""
        return [
            *self.comando_base,
            "-m", str(self.modelo),
            "-c", str(self.ctx),
            "-ngl", str(self.ngl),
            "--host", self.host,
            "--port", str(self.porta),
            "-np", "1",
            "--no-webui",
            *self.extras,
        ]  # fmt: skip

    def vivo(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def ler_log(self) -> str:
        try:
            return self.log_path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    def memoria_rss_mb(self) -> float:
        """Memória residente do servidor (e filhos), em MiB; 0 se indisponível."""
        if self._proc is None:
            return 0.0
        try:
            principal = psutil.Process(self._proc.pid)
            total = principal.memory_info().rss
            total += sum(f.memory_info().rss for f in principal.children(recursive=True))
        except (psutil.Error, OSError):
            return 0.0
        return total / (1 << 20)

    def iniciar(self) -> None:
        """Sobe o processo e espera o /health responder 200 (modelo carregado)."""
        if self.vivo():
            return
        self.porta = escolher_porta(self.host, self.porta)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        ambiente = {**os.environ, **(self.env or {})}
        try:
            with self.log_path.open("wb") as log:
                self._proc = subprocess.Popen(  # noqa: S603 - comando montado pelo app
                    self.argv(),
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    stdin=subprocess.DEVNULL,
                    cwd=self.cwd,
                    env=ambiente,
                )
        except OSError as erro:
            raise ServidorFalhou("nao_iniciou", str(erro)) from erro
        self._esperar_pronto()

    def _saude(self) -> bool:
        try:
            with urllib.request.urlopen(f"{self.url_base}/health", timeout=2) as resposta:
                return resposta.status == 200
        except (urllib.error.URLError, http.client.HTTPException, OSError):
            return False

    def _esperar_pronto(self) -> None:
        assert self._proc is not None
        limite = time.monotonic() + self.timeout_inicio_s
        while time.monotonic() < limite:
            if self._proc.poll() is not None:
                log = self.ler_log()
                raise ServidorFalhou(classificar_falha(log), log)
            if self._saude():
                return
            time.sleep(self.intervalo_s)
        self.parar()
        raise ServidorFalhou("timeout", self.ler_log())

    def parar(self, espera_s: float = 10.0) -> None:
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=espera_s)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=espera_s)
        self._proc = None

    def __enter__(self) -> ServidorLlama:
        self.iniciar()
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        pilha: TracebackType | None,
    ) -> None:
        self.parar()
