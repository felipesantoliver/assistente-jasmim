from pathlib import Path

from jasmim import cli, diagnostico
from jasmim.config import carregar_config
from jasmim.ferramentas import criar_contexto


def test_anonimizar():
    chave = "AIza" + "b" * 35
    texto = diagnostico.anonimizar(f"{Path.home()}{Path('/x/m.gguf')} {chave}")
    assert str(Path.home()) not in texto and chave not in texto and texto.startswith("~")


def test_comando_diagnostico_isolamento(dados_tmp, capsys):
    assert cli.main(["diagnostico-isolamento"]) == 0
    saida = capsys.readouterr().out
    assert "Isolador escolhido:" in saida and "Resultado:" in saida


def test_comando_diagnostico_inclui_log_e_memoria(dados_tmp, capsys):
    dados_tmp.garantir()
    linhas = [f"linha {i}" for i in range(100)]
    linhas.append("load_tensors:      Vulkan0 model buffer size =  5000.00 MiB")
    (dados_tmp.logs / "llama-server-12288-99.log").write_text("\n".join(linhas), encoding="utf-8")
    assert cli.main(["diagnostico"]) == 0
    saida = capsys.readouterr().out
    assert "llama-server-12288-99.log" in saida and "linha 59" in saida
    assert "linha 70" not in saida and "model buffer size" in saida
    assert "Diagnóstico do isolamento" in saida


def test_contexto_vem_da_configuracao(dados_tmp, projeto):
    ctx = criar_contexto(carregar_config(), projeto)
    assert ctx.permissoes.nivel == "perguntar" and ctx.limites.memoria_mib == 1024
