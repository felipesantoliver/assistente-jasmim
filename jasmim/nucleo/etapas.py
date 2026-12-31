"""As etapas da verificação. Cada uma devolve um ResultadoEtapa; quem ordena é o Verificador."""

from __future__ import annotations

import time
from collections import Counter
from dataclasses import dataclass, field

from jasmim.ferramentas.base import Contexto
from jasmim.i18n import t
from jasmim.nucleo import leitura, orfas, relacionados, retrato
from jasmim.nucleo.isolado import Indisponivel, Isolado
from jasmim.segredos import mascarar

OK, FALHOU, PULADA, INDISPONIVEL = "ok", "falhou", "pulada", "indisponivel"
RUFF = ["python", "-m", "ruff", "check", "--no-cache", "--output-format=concise"]
PYTEST = ["python", "-m", "pytest", "-q", "-rfE", "--tb=short", "--rootdir=."]


@dataclass(frozen=True)
class ResultadoEtapa:
    nome: str
    estado: str
    resumo: str = ""  # volta ao modelo quando falha; explica quando não roda
    ressalvas: tuple[str, ...] = ()  # já falhava antes da tarefa e continua


@dataclass
class LinhaDeBase:
    """Como o projeto estava antes da primeira ação. None: não foi possível medir."""

    ruff: Counter | None = None
    testes: set[str] | None = None
    fumaca_falhava: bool = False


@dataclass
class Alvo:
    ctx: Contexto
    isolado: Isolado
    antes: dict[str, retrato.Item]
    depois: dict[str, retrato.Item]
    mudados: list[str]
    base: LinhaDeBase = field(default_factory=LinhaDeBase)
    fumaca: tuple[str, ...] = ()
    erro_projeto: str = ""  # .agente/projeto.toml ilegível

    def python(self) -> list[str]:
        return [c for c in self.mudados if c.endswith((".py", ".pyw")) and c in self.depois]


def rodar_etapa(alvo: Alvo, nome: str, comando: list[str]):
    """Roda no isolador, mostrando o cartão da etapa."""
    ctx = alvo.ctx
    etapa = ctx.nova_etapa()
    ctx.emissor.emitir(
        "etapa_iniciada",
        etapa_id=etapa,
        titulo=f"verificacao.etapa.{nome}",
        comando=" ".join(comando),
    )
    inicio, ok = time.monotonic(), False
    try:
        r = alvo.isolado.rodar(comando, etapa)
        ok = r.codigo == 0 and not r.motivo
        if not ok and nome != "base":  # na medição inicial, falhar é informação
            texto = mascarar(r.saida + r.erros)[-4000:]
            ctx.emissor.emitir("saida", etapa_id=etapa, texto=texto, fluxo="info")
        return r
    finally:
        ctx.emissor.emitir(
            "etapa_concluida",
            etapa_id=etapa,
            estado="ok" if ok else "erro",
            duracao_s=time.monotonic() - inicio,
        )


def falta_modulo(saida: str, modulo: str) -> bool:
    return f"No module named {modulo}" in saida


def sintaxe(alvo: Alvo) -> ResultadoEtapa:
    conferidos, erros = 0, []
    for caminho in alvo.mudados:
        if caminho not in alvo.depois or not caminho.endswith(retrato.COM_SINTAXE):
            continue
        velho = alvo.antes.get(caminho)
        # json/toml que já não abria antes (ex.: JSON com comentários) não é erro da tarefa
        if velho and not velho.valido and not caminho.endswith((".py", ".pyw")):
            continue
        conferidos += 1
        erro = retrato.erro_de_sintaxe(caminho, (alvo.ctx.projeto / caminho).read_bytes())
        if erro:
            erros.append(erro)
    if erros:
        return ResultadoEtapa("sintaxe", FALHOU, "\n".join(erros[:8]))
    return ResultadoEtapa("sintaxe", OK if conferidos else PULADA)


def ruff(alvo: Alvo) -> ResultadoEtapa:
    arquivos = alvo.python()
    if not arquivos:
        return ResultadoEtapa("ruff", PULADA)
    r = rodar_etapa(alvo, "ruff", [*RUFF, "--force-exclude", *arquivos])
    saida = r.saida + r.erros
    if falta_modulo(saida, "ruff"):
        return ResultadoEtapa("ruff", INDISPONIVEL, t("verificacao.sem_ferramenta", nome="ruff"))
    if r.codigo == 0 and not r.motivo:
        return ResultadoEtapa("ruff", OK)
    achados = leitura.ruff(r.saida)
    if not achados:  # erro de configuração, tempo ou memória
        estado = INDISPONIVEL if alvo.base.ruff is None else FALHOU
        return ResultadoEtapa("ruff", estado, saida.strip()[-800:] or str(r.motivo))
    novos = leitura.chaves_ruff(achados) - (alvo.base.ruff or Counter())
    if not novos:
        return ResultadoEtapa("ruff", OK, ressalvas=(t("verificacao.ruff_antigo"),))
    linhas = [f"{a}:{n}: {m}" for a, n, m in achados if (a, m) in novos]
    return ResultadoEtapa("ruff", FALHOU, "\n".join(linhas[:10]))


def _pytest(alvo: Alvo, nome: str, arquivos: list[str]) -> ResultadoEtapa:
    r = rodar_etapa(alvo, nome, [*PYTEST, *arquivos])
    saida = r.saida + r.erros
    if falta_modulo(saida, "pytest"):
        return ResultadoEtapa(nome, INDISPONIVEL, t("verificacao.sem_ferramenta", nome="pytest"))
    if r.motivo:
        return ResultadoEtapa(nome, FALHOU, t(f"fer.parou_{r.motivo}"))
    if r.codigo == 5:  # nenhum teste coletado
        return ResultadoEtapa(nome, PULADA)
    if r.codigo == 0:
        return ResultadoEtapa(nome, OK)
    falhas = leitura.pytest_falhas(r.saida)
    antigas = falhas & (alvo.base.testes or set())
    novas = falhas - antigas
    if novas or not falhas:
        return ResultadoEtapa(nome, FALHOU, leitura.resumo_pytest(saida, novas))
    if r.codigo != 1:  # a coleta já quebrava antes: os testes não chegaram a rodar
        return ResultadoEtapa(nome, INDISPONIVEL, t("verificacao.coleta", nomes=_lista(antigas)))
    ressalva = t("verificacao.teste_antigo", nomes=_lista(antigas))
    return ResultadoEtapa(nome, OK, ressalvas=(ressalva,))


def _lista(nomes: set[str]) -> str:
    return ", ".join(sorted(nomes)[:5])


def testes_relacionados(alvo: Alvo) -> ResultadoEtapa:
    arquivos = relacionados.testes(alvo.ctx, alvo.mudados, alvo.antes, alvo.depois)
    if not arquivos:
        return ResultadoEtapa("relacionados", PULADA)
    return _pytest(alvo, "relacionados", arquivos)


def tem_testes(itens: dict[str, retrato.Item]) -> bool:
    return any(relacionados.eh_teste(c) for c in itens)


def suite(alvo: Alvo) -> ResultadoEtapa:
    if not tem_testes(alvo.depois):
        if tem_testes(alvo.antes):  # apagar os testes não pode contar como sucesso
            return ResultadoEtapa("suite", FALHOU, t("verificacao.testes_apagados"))
        return ResultadoEtapa("suite", PULADA)
    return _pytest(alvo, "suite", [])


def fumaca(alvo: Alvo) -> ResultadoEtapa:
    if alvo.erro_projeto:
        return ResultadoEtapa("fumaca", INDISPONIVEL, alvo.erro_projeto)
    if not alvo.fumaca:
        return ResultadoEtapa("fumaca", PULADA)
    r = rodar_etapa(alvo, "fumaca", list(alvo.fumaca))
    if r.codigo == 0 and not r.motivo:
        return ResultadoEtapa("fumaca", OK)
    if alvo.base.fumaca_falhava:
        return ResultadoEtapa("fumaca", OK, ressalvas=(t("verificacao.fumaca_antiga"),))
    saida = mascarar(r.saida + r.erros).strip()[-1000:]
    codigo = t("fer.codigo_saida", codigo=r.codigo, duracao=round(r.duracao_s, 1))
    return ResultadoEtapa("fumaca", FALHOU, f"{codigo}\n{saida}")


def pendencias(alvo: Alvo) -> str:
    """Aviso com os pontos que ainda carregam um nome removido ou renomeado; '' se não há."""
    removidos = retrato.nomes_removidos(alvo.antes, alvo.depois)
    usos = orfas.usos(alvo.ctx, removidos, retrato.nomes_novos(alvo.antes, alvo.depois))
    return t("ctx.orfas", usos="\n".join(usos)) if usos else ""


def impacto(alvo: Alvo) -> ResultadoEtapa:
    aviso = pendencias(alvo)
    return ResultadoEtapa("impacto", FALHOU if aviso else OK, aviso)


ORDEM = (sintaxe, ruff, testes_relacionados, suite, fumaca, impacto)


def executar_etapa(etapa, alvo: Alvo) -> ResultadoEtapa:
    """Um comando que não pôde rodar vira 'indisponivel', nunca 'ok'."""
    nomes = {testes_relacionados: "relacionados"}
    try:
        return etapa(alvo)
    except Indisponivel as erro:
        return ResultadoEtapa(nomes.get(etapa, etapa.__name__), INDISPONIVEL, str(erro))
    except OSError as erro:
        return ResultadoEtapa(nomes.get(etapa, etapa.__name__), INDISPONIVEL, str(erro))
