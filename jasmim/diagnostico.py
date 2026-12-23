"""Textos de diagnóstico para colar numa conversa: sem nome de usuário e sem segredos."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from jasmim.config import Config
from jasmim.execucao.autoteste import Relatorio
from jasmim.execucao.detectar import Deteccao
from jasmim.i18n import t
from jasmim.segredos import mascarar
from jasmim.servidor.calibracao import ler_calibracao

LINHAS_DO_LOG = 60
MEDIDAS = (
    "roda",
    "escreve_no_projeto",
    "rede_local_bloqueada",
    "rede_externa_bloqueada",
    "escrita_fora_bloqueada",
    "leitura_fora_bloqueada",
)


def anonimizar(texto: str) -> str:
    """Troca a pasta do usuário por ~ e mascara padrões de chave."""
    casa = str(Path.home())
    if len(casa) > 3:
        variantes = {casa, casa.replace("\\", "/"), casa.replace("\\", "\\\\")}
        for variante in sorted(variantes, key=len, reverse=True):
            texto = re.sub(re.escape(variante), "~", texto, flags=re.IGNORECASE)
    return mascarar(texto)


def _medidas(relatorio: Relatorio) -> list[str]:
    linhas = []
    for nome in MEDIDAS:
        marca = t("diag.sim") if getattr(relatorio, nome) else t("diag.nao")
        detalhe = ""
        if nome == "rede_externa_bloqueada" and relatorio.externa != "bloqueado":
            detalhe = f" ({relatorio.externa})"
        linhas.append(f"  {marca} {t(f'diag.{nome}')}{detalhe}")
    return linhas


def isolamento(deteccao: Deteccao) -> str:
    isolador, final = deteccao.isolador, deteccao.relatorios[-1]
    linhas = [t("diag.titulo"), t("diag.isolador", nome=isolador.nome)]
    for tentativa in deteccao.relatorios[:-1]:
        motivo = tentativa.erro or t("diag.reprovado")
        linhas.append(t("diag.tentativa", nome=tentativa.isolador, motivo=motivo))
        if not tentativa.erro:
            linhas += _medidas(tentativa)
    linhas.append(t("diag.garantias"))
    linhas += _medidas(final)
    if final.erro:
        linhas.append(t("diag.tentativa", nome=final.isolador, motivo=final.erro))
    if not final.roda:
        linhas.append(t("diag.nao_roda"))
    elif isolador.total:
        linhas.append(t("diag.total"))
    else:
        linhas.append(t("diag.parcial" if isolador.permitido else "diag.recusa"))
    if isolador.nome == "parcial":
        linhas.append(t("diag.so_python"))
    pastas = getattr(isolador, "pastas_liberadas", None)
    if pastas:
        sid = isolador.sid_texto
        linhas.append(t("diag.permissoes", sid=sid))
        linhas += [f"  {p}" for p in sorted(pastas)]
        linhas.append(t("diag.remover", sid=sid))
    return anonimizar("\n".join(linhas))


def _log_mais_recente(logs: Path) -> Path | None:
    arquivos = list(logs.glob("llama-server*.log"))
    return max(arquivos, key=os.path.getmtime) if arquivos else None


def _inicio_do_log(caminho: Path) -> list[str]:
    """Primeiras linhas e, depois delas, só as que falam de memória e de GPU."""
    texto = caminho.read_bytes()[: 2 << 20].decode("utf-8", errors="replace")
    linhas = texto.splitlines()
    interesse = re.compile(r"buffer size|Vulkan|offload|memory breakdown", re.IGNORECASE)
    resto = [x for x in linhas[LINHAS_DO_LOG:] if interesse.search(x)][:30]
    return linhas[:LINHAS_DO_LOG] + (["[…]", *resto] if resto else [])


def relatorio_geral(cfg: Config, sobre: str, deteccao: Deteccao) -> str:
    partes = [f"== {t('diag.secao_sobre')} ==", sobre.strip(), f"Python: {sys.executable}"]
    partes.append(f"\n== {t('diag.secao_calibracao')} ==")
    calibracao = ler_calibracao(cfg.dados)
    if calibracao:
        resumo = {k: v for k, v in calibracao.items() if k != "tentativas"}
        resumo["tentativas"] = [
            {k: v for k, v in x.items() if k != "detalhe"} for x in calibracao.get("tentativas", [])
        ]
        partes.append(json.dumps(resumo, ensure_ascii=False, indent=1))
    else:
        partes.append(t("diag.sem_calibracao"))
    partes.append("\n" + isolamento(deteccao))
    log = _log_mais_recente(cfg.dados.logs)
    if log:
        partes.append(f"\n== {t('diag.secao_log', arquivo=log.name)} ==")
        partes += _inicio_do_log(log)
    else:
        partes.append("\n" + t("diag.sem_log"))
    return anonimizar("\n".join(partes))
