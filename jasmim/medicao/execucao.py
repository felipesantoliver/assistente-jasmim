"""Uma execução medida: prepara a pasta, roda a tarefa, corrige e devolve o registro."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import psutil

from jasmim.config import Config
from jasmim.eventos import Emissor
from jasmim.execucao.isolador import Isolador
from jasmim.execucao.processo import Limites, executar
from jasmim.ferramentas import criar_contexto
from jasmim.medicao import correcao
from jasmim.medicao.tarefas import Caso, gravar
from jasmim.nucleo.cliente import ClienteLlama, Resposta, RespostaInvalida
from jasmim.nucleo.orquestrador import executar_tarefa
from jasmim.nucleo.verificacao import VerificadorReal
from jasmim.restauracao.ponto import pasta_dos_pontos

LIMITES = Limites(tempo_s=180, memoria_mib=1024, saida_max_chars=20_000)
# notas que significam "a verificação não conseguiu rodar"
NAO_RODOU = ("recusada", "executor", "iniciou", "quebrou", "não instalado")


class ModeloIndisponivel(RuntimeError):
    """O servidor caiu: a execução não vale e a medição para."""


class ClienteMedido:
    """Repassa as chamadas ao cliente e anota cache, velocidade e JSON inválido."""

    def __init__(self, cliente: ClienteLlama) -> None:
        self.cliente = cliente
        self.timeout_s = cliente.timeout_s
        self.chamadas = self.invalidas = self.cache = self.processado = 0
        self.velocidades: list[float] = []

    def completar(self, *args, **kwargs) -> Resposta:
        self.chamadas += 1
        try:
            r = self.cliente.completar(*args, **kwargs)
        except RespostaInvalida:
            self.invalidas += 1
            raise
        self.cache += r.timings.cache_n or 0
        self.processado += r.timings.prompt_n
        if r.timings.predicted_per_second:
            self.velocidades.append(r.timings.predicted_per_second)
        return r


class VerificadorContado(VerificadorReal):
    def __init__(self, tempo_s: float) -> None:
        super().__init__(tempo_s)
        self.vezes = 0
        self.notas: set[str] = set()

    def verificar(self, ctx, mudancas):
        self.vezes += 1
        v = super().verificar(ctx, mudancas)
        self.notas |= set(v.notas)
        return v


def rodar_isolado(isolador: Isolador, python: str = ""):
    def rodar(comando: list[str], pasta: Path):
        return executar(isolador, comando, pasta, LIMITES, python=python)

    return rodar


def medir_uma(
    caso: Caso,
    modo: str,
    repeticao: int,
    *,
    pasta: Path,
    cliente: ClienteLlama,
    cfg: Config,
    isolador: Isolador,
) -> dict:
    """`pasta` é a da execução; fica guardada para inspeção, com os eventos."""
    shutil.rmtree(pasta, ignore_errors=True)
    projeto = (pasta / "projeto").resolve()
    projeto.mkdir(parents=True)
    gravar(projeto, caso.arquivos)
    emissor = Emissor()
    eventos: list[dict] = []
    emissor.assinar(lambda e: eventos.append({"tipo": e.tipo, **e.dados}))
    ctx = criar_contexto(cfg, projeto, emissor=emissor, confirmar=lambda _: "nao")
    ctx.permissoes.nivel = "automatico"  # sem ninguém para responder; exige isolamento total
    ctx.criar_isolador = lambda: isolador
    medido = ClienteMedido(cliente)
    verificador = VerificadorContado(cfg.tarefa.tempo_verificacao_s)
    r = executar_tarefa(medido, cfg, ctx, caso.pedido, configuracao=modo, verificador=verificador)
    linhas = "".join(json.dumps(e, ensure_ascii=False, default=str) + "\n" for e in eventos)
    (pasta / "eventos.jsonl").write_text(linhas, encoding="utf-8")
    if r.estado == "erro_modelo":
        raise ModeloIndisponivel(r.texto)
    nota = correcao.corrigir(caso, projeto, pasta / "correcao", rodar_isolado(isolador, ctx.python))
    perguntou = r.estado in ("pergunta", "sem_resposta")
    sucesso, motivo = nota.sucesso, nota.motivo
    if caso.tipo == "pergunta" and not perguntou:
        sucesso, motivo = False, motivo or f"não perguntou ({r.estado})"
    elif not sucesso and r.estado != "concluida":
        motivo = f"{r.estado}; {motivo}"
    shutil.rmtree(pasta / "correcao", ignore_errors=True)
    shutil.rmtree(pasta_dos_pontos(cfg.dados.raiz, projeto), ignore_errors=True)
    nova = "tarefa.nova_abordagem"
    return {
        "tarefa": caso.id,
        "modo": modo,
        "repeticao": repeticao,
        "sucesso": sucesso,
        "motivo": motivo,
        "estado": r.estado,
        "perguntou": perguntou,
        "tempo_s": r.duracao_s,
        "chamadas": r.chamadas,
        "tokens_entrada": r.tokens_entrada,
        "tokens_saida": r.tokens_saida,
        "tokens_cache": medido.cache,
        "tokens_processados": medido.processado,
        "tok_s": round(sum(medido.velocidades) / len(medido.velocidades), 1)
        if medido.velocidades
        else 0,
        "json_invalidos": medido.invalidas,
        "repetidas": r.repetidas,
        "verificacoes": verificador.vezes,
        "abordagens": 1 + sum(e.get("mensagem") == nova for e in eventos),
        "verificacao_nao_rodou": any(m in n for n in verificador.notas for m in NAO_RODOU),
        "arquivos_extras": len(nota.extras),
        "ram_livre_mib": psutil.virtual_memory().available >> 20,
        "trilha": [f"{p}:{a}" for p, a in r.trilha],
    }
