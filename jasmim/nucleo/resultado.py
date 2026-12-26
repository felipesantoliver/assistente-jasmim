"""Resultado de uma tarefa ou conversa e o evento final para a interface."""

from __future__ import annotations

from dataclasses import dataclass, field

from jasmim.eventos import Emissor
from jasmim.i18n import t
from jasmim.nucleo.orcamento import Orcamento
from jasmim.nucleo.passo import Encerrar


@dataclass(frozen=True)
class ResultadoTarefa:
    estado: str  # concluida, precisa_oficina ou o motivo da parada
    texto: str
    modo: str  # conversa | oficina
    chamadas: int
    tokens_entrada: int
    tokens_saida: int
    duracao_s: float
    arquivos: list[str] = field(default_factory=list)
    trilha: list[tuple[str, str]] = field(default_factory=list)  # (papel, ação)
    ponto: str | None = None  # ponto de restauração, se algo mudou
    repetidas: int = 0


def texto_da_parada(fim: Encerrar) -> str:
    base = t(f"tarefa.estado.{fim.estado}")
    return f"{base}\n{fim.detalhe}" if fim.detalhe else base


def publicar(
    emissor: Emissor,
    orcamento: Orcamento,
    *,
    estado: str,
    texto: str,
    modo: str,
    arquivos: list[str],
    trilha: list[tuple[str, str]],
    ponto: str | None = None,
    repetidas: int = 0,
) -> ResultadoTarefa:
    r = ResultadoTarefa(
        estado=estado,
        texto=texto,
        modo=modo,
        chamadas=orcamento.chamadas,
        tokens_entrada=orcamento.tokens_entrada,
        tokens_saida=orcamento.tokens_saida,
        duracao_s=round(orcamento.duracao_s(), 2),
        arquivos=list(arquivos),
        trilha=list(trilha),
        ponto=ponto,
        repetidas=repetidas,
    )
    emissor.emitir(
        "tarefa_concluida",
        estado=r.estado,
        texto=r.texto,
        modo=r.modo,
        chamadas=r.chamadas,
        tokens_entrada=r.tokens_entrada,
        tokens_saida=r.tokens_saida,
        duracao_s=r.duracao_s,
        arquivos=r.arquivos,
        ponto=r.ponto,
    )
    return r
