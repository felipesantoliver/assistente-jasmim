import json
import sys

import pytest

from jasmim import __version__, cli
from jasmim.config import carregar_config
from jasmim.dados import ler_estado


def _usuario(dados_tmp, cmd_falso, extra=""):
    dados_tmp.raiz.mkdir(parents=True, exist_ok=True)
    comando = json.dumps(cmd_falso)
    dados_tmp.usuario_toml.write_text(
        f"[servidor]\ncomando = {comando}\nporta = 0\ninicio_timeout_s = 20\n"
        f"[calibracao]\nprefixo_chars = 2000\n{extra}",
        encoding="utf-8",
    )


def test_sobre_em_portugues_e_ingles(dados_tmp, capsys):
    assert cli.main(["sobre"]) == 0
    saida = capsys.readouterr().out
    assert f"Versão: {__version__}" in saida
    assert str(dados_tmp.raiz) in saida
    assert cli.main(["--idioma", "en", "sobre"]) == 0
    assert f"Version: {__version__}" in capsys.readouterr().out
    assert cli.main(["--idioma=en", "sobre"]) == 0
    assert "Installed model" in capsys.readouterr().out


def test_hash_e_usar_modelo(dados_tmp, tmp_path, capsys):
    arquivo = tmp_path / "m.gguf"
    arquivo.write_bytes(b"abc")
    sha = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert cli.main(["modelo", "hash", str(arquivo)]) == 0
    assert sha in capsys.readouterr().out
    assert cli.main(["modelo", "usar", str(arquivo)]) == 0
    assert ler_estado(dados_tmp)["modelo_arquivo"] == str(arquivo.resolve())
    # o SHA do padrao.toml não é o de "abc": --verificar deve recusar
    assert cli.main(["modelo", "usar", str(arquivo), "--verificar"]) == 1
    assert "SHA-256 inválido" in capsys.readouterr().err


def test_modelo_inexistente(dados_tmp, tmp_path, capsys):
    assert cli.main(["modelo", "usar", str(tmp_path / "nao.gguf")]) == 1
    assert "não encontrado" in capsys.readouterr().err


def test_calibrar_sem_modelo(dados_tmp, cmd_falso, capsys):
    _usuario(dados_tmp, cmd_falso)
    assert cli.main(["calibrar"]) == 1
    assert "Nenhum modelo registrado" in capsys.readouterr().err


def test_calibrar_de_ponta_a_ponta(dados_tmp, cmd_falso, modelo_falso, capsys):
    _usuario(dados_tmp, cmd_falso)
    assert cli.main(["modelo", "usar", str(modelo_falso)]) == 0
    capsys.readouterr()
    assert cli.main(["calibrar"]) == 0
    saida = capsys.readouterr().out
    assert "12.5 tokens/s" in saida
    assert "Reaproveitamento de prefixo: funcionando" in saida
    assert dados_tmp.calibracao_json.is_file()


def test_calibrar_em_ingles(dados_tmp, cmd_falso, modelo_falso, capsys):
    _usuario(dados_tmp, cmd_falso)
    cli.main(["modelo", "usar", str(modelo_falso)])
    capsys.readouterr()
    assert cli.main(["--idioma", "en", "calibrar"]) == 0
    assert "tokens/s generation" in capsys.readouterr().out


def test_calibrar_falhando(dados_tmp, cmd_falso, modelo_falso, capsys, monkeypatch):
    monkeypatch.setenv("FALSO_MAX_CTX", "100")
    _usuario(dados_tmp, cmd_falso)
    cli.main(["modelo", "usar", str(modelo_falso)])
    capsys.readouterr()
    assert cli.main(["calibrar"]) == 1
    assert "Nenhuma combinação" in capsys.readouterr().err


def test_servidor_status_fora(dados_tmp, capsys):
    assert cli.main(["servidor", "status"]) == 1
    assert "não responde" in capsys.readouterr().out


def test_servidor_iniciar_sem_binario(dados_tmp, modelo_falso, capsys):
    cli.main(["modelo", "usar", str(modelo_falso)])
    capsys.readouterr()
    assert cli.main(["servidor", "iniciar"]) == 1
    assert "não instalado" in capsys.readouterr().err


def test_instalar_servidor_sem_sha_para_a_plataforma(dados_tmp, capsys, monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    assert cli.main(["servidor", "instalar"]) == 1
    assert "Plataforma" in capsys.readouterr().err


def test_config_invalida_devolve_2(dados_tmp, capsys):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_text('[servidor]\nbackend = "cuda"\n', encoding="utf-8")
    assert cli.main(["sobre"]) == 2
    assert "Configuração inválida" in capsys.readouterr().err


def test_comando_obrigatorio(dados_tmp):
    with pytest.raises(SystemExit):
        cli.main([])
    assert carregar_config().idioma == "pt"
