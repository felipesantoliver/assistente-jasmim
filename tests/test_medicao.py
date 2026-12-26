"""`jasmim medir`: métricas de uma execução, retomada, relatório e o comando inteiro."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from conftest import FALSO
from test_orquestrador import Roteiro, concluir, usar

from jasmim import cli, cli_medir
from jasmim.config import carregar_config
from jasmim.dados import gravar_estado
from jasmim.execucao.detectar import detectar
from jasmim.medicao import correcao, relatorio, tarefas
from jasmim.medicao.execucao import ModeloIndisponivel, medir_uma
from jasmim.medicao.registro import Sessao
from jasmim.nucleo.cliente import ErroCliente

CASOS = tarefas.carregar()


@pytest.fixture(scope="module")
def isolador():
    achado = detectar().isolador
    if not achado.total:
        pytest.skip("a medição exige isolamento total")
    return achado


def registro(tarefa="A01", modo="A", sucesso=True, tempo=10.0, **extra):
    base = dict.fromkeys(relatorio.COLUNAS, 0)
    return base | {
        "tarefa": tarefa, "modo": modo, "repeticao": 1, "sucesso": sucesso, "motivo": "",
        "estado": "concluida", "perguntou": False, "tempo_s": tempo, "chamadas": 3,
        "verificacao_nao_rodou": False, "trilha": [],
    } | extra  # fmt: skip


def test_execucao_certa_traz_as_metricas(dados_tmp, tmp_path, isolador):
    troca = ("substituir_trecho", {"caminho": "somas.py", "antigo": "n - 1]", "novo": "n]"})
    r = medir_uma(
        CASOS["A01"], "A", 1, pasta=tmp_path / "e", cliente=Roteiro(usar(troca), concluir()),
        cfg=carregar_config(), isolador=isolador,
    )  # fmt: skip
    assert (r["sucesso"], r["estado"], r["chamadas"]) == (True, "concluida", 2), r
    assert r["verificacoes"] == 1 and r["abordagens"] == 1 and not r["verificacao_nao_rodou"]
    assert (tmp_path / "e" / "eventos.jsonl").is_file()


def test_ambigua_exige_pergunta(dados_tmp, tmp_path, isolador):
    pergunta = {"acao": "perguntar", "pergunta": "O quê?", "opcoes": ["a", "b"]}
    comum = {"cfg": carregar_config(), "isolador": isolador}
    r = medir_uma(CASOS["F01"], "A", 1, pasta=tmp_path / "a", cliente=Roteiro(pergunta), **comum)
    assert r["sucesso"] and r["perguntou"], r
    r = medir_uma(CASOS["F01"], "A", 1, pasta=tmp_path / "b", cliente=Roteiro(concluir()), **comum)
    assert not r["sucesso"] and "não perguntou" in r["motivo"], r


def test_servidor_caido_nao_vira_falha_do_modelo(dados_tmp, tmp_path, isolador):
    class Caido:
        timeout_s = 5.0

        def completar(self, *a, **k):
            raise ErroCliente("conexao", "recusada")

    with pytest.raises(ModeloIndisponivel):
        medir_uma(
            CASOS["A01"], "A", 1, pasta=tmp_path / "e", cliente=Caido(),
            cfg=carregar_config(), isolador=isolador,
        )  # fmt: skip


def test_sessao_retoma_e_ignora_linha_cortada(tmp_path):
    s = Sessao.nova(tmp_path, {"modelo": "m"})
    s.anotar(registro())
    with (s.pasta / "execucoes.jsonl").open("a", encoding="utf-8") as f:
        f.write('\n{"tarefa": "A0')
    s.anotar(registro("A02"))
    retomada = Sessao.ultima(tmp_path)
    assert retomada.pasta == s.pasta
    assert retomada.feitas() == {("A01", "A", 1), ("A02", "A", 1)}


def test_relatorio_decide_pelo_criterio_e_nao_vaza_caminho():
    ids = ["A01", "A02", "A03", "A04"]
    regs = [registro(i, "A", tempo=50) for i in ids]
    regs += [registro(i, "B", tempo=20) for i in ids]
    assert "Padrão indicado: **B**" in relatorio.decidir(regs, ids)  # empate: mais rápido
    motivo = "testes: C:\\Users\\fulano\\x.py falhou em /home/fulano/y"
    ruins = [registro(i, "B", sucesso=False, motivo=motivo) for i in ids[:3]]
    regs = regs[:4] + ruins + regs[7:]
    assert "Padrão indicado: **A**" in relatorio.decidir(regs, ids)
    assert "incompleta" in relatorio.decidir(regs[:-1], ids)
    texto = relatorio.markdown({}, regs, None, ids) + relatorio.tabela_csv(regs)
    assert "fulano" not in texto and "<caminho>" in texto
    assert 1 <= len(relatorio.falhas(regs)) <= 10


def test_escolha_de_tarefas():
    assert [c.id for c in cli_medir.escolher(CASOS, ["a"], ["f01"])] == [
        "A01", "A02", "A03", "A04", "A05", "F01",
    ]  # fmt: skip
    with pytest.raises(ValueError):
        cli_medir.escolher(CASOS, [], ["Z99"])


def test_comando_mede_retoma_e_escreve_o_relatorio(
    dados_tmp, modelo_falso, tmp_path, monkeypatch, capsys, isolador
):
    dados_tmp.garantir()
    comando = json.dumps([sys.executable, str(FALSO)])
    dados_tmp.usuario_toml.write_text(f"[servidor]\ncomando = {comando}\n", encoding="utf-8")
    gravar_estado(dados_tmp, modelo_arquivo=str(modelo_falso))
    docs = tmp_path / "docs"
    docs.mkdir()
    monkeypatch.setattr(cli_medir, "DOCS", docs)
    roteiro = tmp_path / "roteiro.json"
    roteiro.write_text(json.dumps([{"acao": "concluir", "resumo": "ok"}] * 4), encoding="utf-8")
    monkeypatch.setenv("FALSO_ROTEIRO", str(roteiro))
    args = ["medir", "--tarefa", "A01", "--modo", "A"]
    assert cli.main(args) == 0
    assert "A01" in (docs / "medicao-fase0.md").read_text(encoding="utf-8")
    assert cli.main([*args, "--retomar"]) == 0
    sessao = Sessao.ultima(dados_tmp.raiz / "medicao")
    assert len(sessao.execucoes()) == 1
    assert len((docs / "medicao-fase0.csv").read_text(encoding="utf-8").splitlines()) == 2
    assert cli.main(["medir", "--tarefa", "A01", "--so-gabaritos"]) == 0
    assert "A01: ok" in capsys.readouterr().out
    assert not Path(dados_tmp.raiz / "medicao" / "gabaritos").exists()


def test_teste_do_gabarito_nao_colide_com_o_do_modelo(tmp_path):
    caso = CASOS["E05"]
    pasta = tmp_path / "p"
    meus = {f"tests/{n}" if n.startswith("test_") else n: c for n, c in caso.gabarito.items()}
    tarefas.gravar(pasta, {**caso.arquivos, **meus})
    copiados = []

    def rodar(comando, copia):
        copiados.extend(p.relative_to(copia).as_posix() for p in copia.rglob("test_conversor.py"))
        return SimpleNamespace(codigo=0, saida="", erros="", motivo=None)

    correcao.corrigir(caso, pasta, tmp_path / "c", rodar)
    assert "test_conversor.py" not in copiados and "tests/test_conversor.py" in copiados
