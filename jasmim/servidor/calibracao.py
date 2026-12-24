"""Calibração: escolhe contexto e camadas na GPU medindo o llama-server de verdade."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import psutil

from jasmim.config import Config
from jasmim.dados import Dados, gravar_json_atomico, ler_json
from jasmim.eventos import Emissor
from jasmim.nucleo.cliente import ClienteLlama, ErroCliente
from jasmim.servidor.gerenciador import ServidorFalhou, ServidorLlama, classificar_falha

VERSAO_ESQUEMA = 1
PADRAO_BUFFER = re.compile(
    r"(?P<dev>[A-Za-z][A-Za-z0-9_]*)\s+(?P<tipo>model|KV|compute|RS|output)\s+buffer size"
    r"\s*=\s*(?P<mib>[\d.]+)\s*MiB"
)
FRASE_TESTE = "O assistente trabalha só na pasta do projeto e confere cada alteração. "


@dataclass(frozen=True)
class Tentativa:
    ctx: int
    ngl: int
    resultado: str  # ok, oom, saiu, timeout, nao_iniciou, erro_cliente
    detalhe: str = ""


class CalibracaoFalhou(RuntimeError):
    def __init__(self, tentativas: list[dict[str, Any]]) -> None:
        super().__init__("nenhuma combinação de contexto e camadas funcionou")
        self.tentativas = tentativas


def _com_log_de_memoria(extras: list[str]) -> list[str]:
    """As linhas 'buffer size' saem no nível 4 do llama.cpp; o padrão do servidor é 3.

    Só a calibração pede esse nível (os prompts dela são sintéticos).
    """
    flags = ("-lv", "--verbosity", "--log-verbosity")
    ja_tem = any(e.split("=")[0] in flags for e in extras)
    return extras if ja_tem else [*extras, "-lv", "4"]


def candidatos(cfg: Config) -> list[tuple[int, int]]:
    """Pares (contexto, camadas) a tentar. No backend CPU as camadas são sempre 0."""
    if cfg.servidor.backend == "cpu":
        return list(dict.fromkeys((ctx, 0) for ctx, _ in cfg.calibracao.candidatos))
    return list(cfg.calibracao.candidatos)


def parse_buffers(log: str) -> dict[str, float]:
    """Soma, por dispositivo, os 'buffer size = N MiB' do log (estimativa)."""
    soma: dict[str, float] = {}
    for achado in PADRAO_BUFFER.finditer(log):
        soma[achado["dev"]] = soma.get(achado["dev"], 0.0) + float(achado["mib"])
    return soma


def separar_vram_ram(buffers: dict[str, float]) -> tuple[float, float]:
    vram = ram = 0.0
    for dispositivo, mib in buffers.items():
        if dispositivo.upper().startswith("CPU") or dispositivo.endswith(("_Host", "_Mapped")):
            ram += mib
        else:
            vram += mib
    return vram, ram


def _usuario(texto: str, sistema: str | None = None) -> list[dict[str, str]]:
    mensagens = [{"role": "user", "content": texto}]
    return [{"role": "system", "content": sistema}, *mensagens] if sistema else mensagens


def _medir_prefixo(cliente: ClienteLlama, chars: int) -> dict[str, Any]:
    """Duas chamadas com o mesmo prefixo: a segunda deve reaproveitar o cache."""
    sistema = (FRASE_TESTE * (chars // len(FRASE_TESTE) + 1))[:chars]
    a = cliente.completar(_usuario("Responda só: A", sistema), max_tokens=4)
    b = cliente.completar(_usuario("Responda só: B", sistema), max_tokens=4)
    if b.timings.cache_n is not None:
        reaproveitado = b.timings.cache_n >= 0.5 * max(a.uso_prompt, 1)
    else:
        reaproveitado = b.timings.prompt_ms < 0.5 * a.timings.prompt_ms
    return {
        "reaproveitado": bool(reaproveitado),
        "prompt_tokens": a.uso_prompt,
        "cache_n": b.timings.cache_n,
        "primeira_ms": a.timings.prompt_ms,
        "segunda_ms": b.timings.prompt_ms,
    }


def _medir(cliente: ClienteLlama, cfg: Config) -> dict[str, Any]:
    cliente.completar(_usuario("Diga oi."), max_tokens=4)  # aquecimento (shaders, caches)
    geracao = cliente.completar(_usuario("Conte de 1 a 60 separando por vírgulas."), max_tokens=96)
    return {
        "tok_s_geracao": round(geracao.timings.predicted_per_second, 2),
        "tok_s_prompt": round(geracao.timings.prompt_per_second, 2),
        "raciocinio_desligavel": not geracao.raciocinio.strip(),
        "prefixo": _medir_prefixo(cliente, cfg.calibracao.prefixo_chars),
    }


def _memoria(servidor: ServidorLlama) -> dict[str, Any]:
    buffers = parse_buffers(servidor.ler_log())
    vram, ram_buffers = separar_vram_ram(buffers)
    sistema = psutil.virtual_memory()
    return {
        "ram_total_mib": round(sistema.total / (1 << 20)),
        "ram_livre_mib": round(sistema.available / (1 << 20)),
        "rss_servidor_mib": round(servidor.memoria_rss_mb()),
        "vram_estimada_mib": round(vram),
        "ram_buffers_mib": round(ram_buffers),
        "buffers": {dispositivo: round(mib, 1) for dispositivo, mib in buffers.items()},
    }


def _progresso(emissor: Emissor | None, mensagem: str, **params: Any) -> None:
    if emissor:
        emissor.emitir("progresso", fase="calibracao", mensagem=mensagem, params=params)


def ler_calibracao(dados: Dados) -> dict[str, Any] | None:
    resultado = ler_json(dados.calibracao_json, None)
    return resultado if isinstance(resultado, dict) else None


def calibrar(
    cfg: Config,
    *,
    modelo: Path,
    comando_base: Sequence[str],
    extras: Sequence[str] = (),
    emissor: Emissor | None = None,
    cwd: Path | None = None,
    fabrica_cliente: Callable[..., ClienteLlama] = ClienteLlama,
) -> dict[str, Any]:
    """Testa as combinações em ordem; a primeira que sobe e responde vence. Grava o JSON."""
    cfg.dados.garantir()
    extras_totais = [*cfg.servidor.flags, *cfg.servidor.extras, *extras]
    tentativas: list[dict[str, Any]] = []
    for ctx, ngl in candidatos(cfg):
        _progresso(emissor, "calibracao.tentando", ctx=ctx, ngl=ngl)
        servidor = ServidorLlama(
            comando_base=comando_base,
            modelo=modelo,
            ctx=ctx,
            ngl=ngl,
            log_path=cfg.dados.logs / f"llama-server-{ctx}-{ngl}.log",
            host=cfg.servidor.host,
            porta=cfg.servidor.porta,
            extras=_com_log_de_memoria(extras_totais),
            timeout_inicio_s=cfg.servidor.inicio_timeout_s,
            cwd=cwd,
        )
        try:
            servidor.iniciar()
            cliente = fabrica_cliente(
                servidor.url_base,
                timeout_s=cfg.cliente.timeout_s,
                formato_esquema=cfg.cliente.formato_esquema,
            )
            medidas = _medir(cliente, cfg)
            memoria = _memoria(servidor)
        except ServidorFalhou as erro:
            tentativas.append(asdict(Tentativa(ctx, ngl, erro.causa, erro.detalhes[-400:])))
            _progresso(emissor, "calibracao.tentativa_falhou", causa=erro.causa)
            continue
        except ErroCliente as erro:
            causa = "erro_cliente" if servidor.vivo() else classificar_falha(servidor.ler_log())
            tentativas.append(asdict(Tentativa(ctx, ngl, causa, str(erro))))
            _progresso(emissor, "calibracao.tentativa_falhou", causa=causa)
            continue
        finally:
            servidor.parar()
        tentativas.append(asdict(Tentativa(ctx, ngl, "ok")))
        avisos: list[dict[str, Any]] = []
        minimo = cfg.calibracao.tok_s_minimo_aviso
        if medidas["tok_s_geracao"] < minimo:
            avisos.append({"chave": "calibracao.aviso_lento", "params": {"minimo": minimo}})
        resultado = {
            "versao_esquema": VERSAO_ESQUEMA,
            "data": datetime.now(UTC).isoformat(timespec="seconds"),
            "backend": cfg.servidor.backend,
            "llama_cpp_tag": cfg.servidor.llama_cpp_tag,
            "modelo": cfg.modelo.nome,
            "ctx": ctx,
            "ngl": ngl,
            "extras": extras_totais,
            **medidas,
            "memoria": memoria,
            "tentativas": tentativas,
            "avisos": avisos,
        }
        gravar_json_atomico(cfg.dados.calibracao_json, resultado)
        _progresso(emissor, "calibracao.ok")
        return resultado
    raise CalibracaoFalhou(tentativas)
