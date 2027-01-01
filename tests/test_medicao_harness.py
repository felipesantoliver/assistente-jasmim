"""Harness de medição: mesmas condições para A e B, métricas e relatórios.

Os executores abaixo são falsos e declaram origem 'simulado'; nada aqui é medição
do modelo real.
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from jasmim.medicao.harness import (
    Item,
    executar_item,
    medir,
    plano,
)
from jasmim.medicao.metricas import (
    Registro,
    ResultadoExecucao,
    agregar,
    agregar_ambiguos,
    resumir_tarefas,
)
from jasmim.medicao.relatorio import COLUNAS_CSV, gerar_markdown, gravar_relatorio
from jasmim.medicao.resumo import MAX_LINHAS_RESUMO, resumo_dificuldades
from jasmim.medicao.tarefas import (
    Tarefa,
    aplicar_gabarito,
    carregar_ambiguos,
    carregar_tarefas,
    materializar,
    rodar_pytest,
    snapshot,
)

TODAS = {t.id: t for t in carregar_tarefas()}
AMBIGUOS = carregar_ambiguos()
ESCOLHIDAS = [TODAS["A01"], TODAS["D01"], TODAS["C01"]]


class ExecutorGabarito:
    """Aplica o gabarito, como um agente perfeito."""

    origem = "simulado"

    def __init__(self, tarefas: list[Tarefa]) -> None:
        self.por_pedido = {t.pedido: t for t in tarefas}
        self.pastas: list[Path] = []

    def executar(self, pedido: str, pasta: Path, configuracao: str):
        self.pastas.append(pasta)
        aplicar_gabarito(self.por_pedido[pedido], pasta)
        chamadas = 3 if configuracao == "A" else 6
        return ResultadoExecucao(
            estado="concluida",
            chamadas=chamadas,
            tentativas=1,
            acoes=chamadas,
            acoes_corretas=chamadas,
        )


class ExecutorQueNaoFazNada:
    origem = "simulado"

    def __init__(self, perguntar: bool) -> None:
        self.perguntar = perguntar

    def executar(self, pedido: str, pasta: Path, configuracao: str):
        return ResultadoExecucao(
            estado="pergunta" if self.perguntar else "concluida",
            perguntou=self.perguntar,
            chamadas=1,
            acoes=1,
            acoes_corretas=1,
            json_invalidos=1,
        )


class ExecutorQuebrado:
    origem = "simulado"

    def executar(self, pedido: str, pasta: Path, configuracao: str):
        raise RuntimeError("llama-server caiu")


def test_plano_cobre_tudo_e_alterna_as_configuracoes():
    itens = plano(list(TODAS.values()), AMBIGUOS, repeticoes=3)
    assert len([i for i in itens if i.tarefa.conjunto == "referencia"]) == 25 * 3 * 2
    assert len([i for i in itens if i.tarefa.conjunto == "ambiguo"]) == 2 * 3 * 2
    assert [i.configuracao for i in itens[:4]] == ["A", "B", "A", "B"]
    assert itens[0].tarefa is itens[1].tarefa


def test_a_e_b_partem_do_mesmo_estado_inicial(tmp_path):
    tarefa = TODAS["B03"]
    materializar(tarefa, tmp_path / "A")
    materializar(tarefa, tmp_path / "B")
    assert snapshot(tmp_path / "A") == snapshot(tmp_path / "B")


def test_medicao_com_gabarito_tem_sucesso_e_nao_mistura_estados(tmp_path):
    executor = ExecutorGabarito(ESCOLHIDAS)
    itens = plano(ESCOLHIDAS, (), repeticoes=2)
    registros = medir(executor, itens, tmp_path)
    assert len(registros) == 3 * 2 * 2
    assert all(r.sucesso and r.origem == "simulado" for r in registros)
    assert len(set(executor.pastas)) == len(registros)
    ag = agregar(registros, "B")
    assert ag.taxa_sucesso == 1.0 and ag.chamadas_mediana == 6
    assert agregar(registros, "A", "A").tarefas == 1


def test_repeticao_restaura_o_estado_inicial(tmp_path):
    executor = ExecutorGabarito([TODAS["A01"]])
    item = Item(TODAS["A01"], "A", 1)
    executar_item(executor, item, tmp_path)
    segundo = executar_item(ExecutorQueNaoFazNada(False), item, tmp_path)
    assert not segundo.sucesso and segundo.arquivos_alterados == 0


def test_executor_que_quebra_vira_registro_de_erro(tmp_path):
    r = executar_item(ExecutorQuebrado(), Item(TODAS["A01"], "A", 1), tmp_path)
    assert r.estado == "erro_executor" and r.com_erro and not r.sucesso
    assert "llama-server caiu" in r.erro


def test_ambiguos_contam_pergunta_correta_a_parte(tmp_path):
    certo = executar_item(ExecutorQueNaoFazNada(True), Item(AMBIGUOS[0], "A", 1), tmp_path)
    errado = executar_item(ExecutorQueNaoFazNada(False), Item(AMBIGUOS[1], "A", 1), tmp_path)
    assert certo.conjunto == "ambiguo" and certo.sucesso
    assert not errado.sucesso
    amb = agregar_ambiguos([certo, errado], "A")
    assert amb.execucoes == 2 and amb.taxa_pergunta_correta == 0.5
    assert agregar([certo, errado], "A").execucoes == 0


def test_perguntar_e_alterar_nao_conta_como_pergunta_correta(tmp_path):
    class PerguntaMasAltera(ExecutorQueNaoFazNada):
        def executar(self, pedido, pasta, configuracao):
            (pasta / "lixo.txt").write_text("x", encoding="utf-8")
            return super().executar(pedido, pasta, configuracao)

    r = executar_item(PerguntaMasAltera(True), Item(AMBIGUOS[0], "A", 1), tmp_path)
    assert r.perguntou and not r.sucesso and r.arquivos_alterados == 1


def test_perguntar_numa_tarefa_de_referencia_e_decisao_errada(tmp_path):
    r = executar_item(ExecutorQueNaoFazNada(True), Item(TODAS["A01"], "B", 1), tmp_path)
    assert not r.decisao_correta and not r.sucesso and r.json_invalidos == 1


def _registro(**campos) -> Registro:
    base = {
        "conjunto": "referencia", "configuracao": "A", "grupo": "A",
        "tarefa": "A01", "repeticao": 1, "origem": "simulado",
        "estado": "concluida", "sucesso": True, "testes_ok": True,
        "criterios_ok": True, "lint_ok": None, "decisao_correta": True,
        "perguntou": False, "tempo_s": 10.0, "chamadas": 4,
        "tokens_entrada": 100, "tokens_saida": 10, "tentativas": 1,
        "json_invalidos": 0, "chamadas_repetidas": 0, "acoes": 4,
        "acoes_corretas": 4, "arquivos_alterados": 1, "arquivos_extras": 0,
        "erro": "", "detalhe": "",
    }  # fmt: skip
    return Registro(**{**base, **campos})


def test_mediana_e_taxas_por_tarefa_e_no_conjunto():
    regs = [
        _registro(repeticao=1, tempo_s=10, sucesso=True),
        _registro(repeticao=2, tempo_s=30, sucesso=False, chamadas=8,
                  json_invalidos=2, chamadas_repetidas=1),
        _registro(repeticao=3, tempo_s=20, sucesso=True),
    ]  # fmt: skip
    (tarefa,) = resumir_tarefas(regs)
    assert tarefa.tempo_s == 20 and tarefa.sucesso and tarefa.sucessos == 2
    ag = agregar(regs, "A")
    assert ag.taxa_json_invalido == pytest.approx(2 / 16)
    assert ag.taxa_chamadas_repetidas == pytest.approx(1 / 16)
    assert ag.falhas == 1 and ag.erros == 0


def test_metade_das_repeticoes_nao_e_sucesso_da_tarefa():
    regs = [_registro(repeticao=1), _registro(repeticao=2, sucesso=False)]
    assert not resumir_tarefas(regs)[0].sucesso


def test_relatorio_e_csv(tmp_path):
    regs = [
        _registro(configuracao=c, tarefa=t, grupo=t[0], sucesso=ok, repeticao=1)
        for c, t, ok in [("A", "A01", True), ("B", "A01", False),
                         ("A", "D01", False), ("B", "D01", False)]
    ]  # fmt: skip
    regs.append(_registro(conjunto="ambiguo", tarefa="X01", grupo="X", sucesso=True))
    destino = gravar_relatorio(regs, tmp_path / "docs", tmp_path / "r.csv", 150)
    texto = destino.read_text(encoding="utf-8")
    assert "DADOS NÃO REAIS" in texto
    for secao in ("## Resultado", "## Por tarefa", "## Pedidos ambíguos",
                  "## Diferenças relevantes", "## Resumo"):  # fmt: skip
        assert secao in texto
    assert "de 150 planejadas" in texto
    with (tmp_path / "r.csv").open(encoding="utf-8", newline="") as f:
        linhas = list(csv.DictReader(f))
    assert len(linhas) == 5 and list(linhas[0]) == COLUNAS_CSV
    assert {"conjunto", "configuracao", "tempo_s", "sucesso"} <= set(COLUNAS_CSV)


def test_dados_reais_nao_levam_o_aviso():
    texto = gerar_markdown([_registro(origem="real")])
    assert "DADOS NÃO REAIS" not in texto and "**real**" in texto


def test_resumo_tem_no_maximo_dez_linhas_e_sem_dados_nao_inventa():
    assert resumo_dificuldades([]) == ["Ainda não há execuções registradas."]
    regs = [
        _registro(configuracao=c, tarefa=f"{g}0{n}", grupo=g, sucesso=False,
                  testes_ok=False, json_invalidos=1)
        for c in "AB" for g in "ABCDE" for n in (1, 2)
    ] + [_registro(conjunto="ambiguo", tarefa="X01", grupo="X")]  # fmt: skip
    linhas = resumo_dificuldades(regs)
    assert 0 < len(linhas) <= MAX_LINHAS_RESUMO
    assert any("Falham em todas" in x for x in linhas)


def test_rodar_pytest_nao_depende_da_pasta_temporaria_padrao(tmp_path, monkeypatch):
    # Simula um %TEMP%\pytest-of-<usuário> inutilizável: a raiz padrão é um arquivo.
    bloqueio = tmp_path / "bloqueio"
    bloqueio.write_text("x", encoding="utf-8")
    monkeypatch.setenv("PYTEST_DEBUG_TEMPROOT", str(bloqueio))
    projeto = tmp_path / "p"
    projeto.mkdir()
    (projeto / "test_tmp.py").write_text(
        "def test_usa_tmp(tmp_path):\n    assert tmp_path.is_dir()\n", encoding="utf-8"
    )
    ok, saida = rodar_pytest(projeto, ("test_tmp.py",))
    assert ok, saida
