import json

import pytest

from jasmim.config import ConfigInvalida, carregar_config


def test_padrao_carrega(dados_tmp):
    cfg = carregar_config()
    assert cfg.idioma == "pt"
    assert cfg.modelo.arquivo.endswith(".gguf")
    assert len(cfg.modelo.sha256) == 64
    assert cfg.servidor.backend == "vulkan"
    assert cfg.calibracao.candidatos[0] == (12288, 99)


def test_sha_do_binario_cobre_as_quatro_builds(dados_tmp):
    cfg = carregar_config()
    tag = cfg.servidor.llama_cpp_tag
    esperados = {
        f"llama-{tag}-bin-win-vulkan-x64.zip",
        f"llama-{tag}-bin-win-cpu-x64.zip",
        f"llama-{tag}-bin-ubuntu-vulkan-x64.tar.gz",
        f"llama-{tag}-bin-ubuntu-x64.tar.gz",
    }
    assert esperados <= set(cfg.servidor.sha256_binario)
    assert all(len(v) == 64 for v in cfg.servidor.sha256_binario.values())


def test_usuario_sobrescreve(dados_tmp):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_text(
        f'[geral]\nidioma = "en"\n[servidor]\ncomando = [{json.dumps("x")}]\nporta = 9000\n',
        encoding="utf-8",
    )
    cfg = carregar_config()
    assert cfg.idioma == "en"
    assert cfg.servidor.comando == ("x",)
    assert cfg.servidor.porta == 9000
    assert cfg.servidor.backend == "vulkan"  # o resto continua do padrão


@pytest.mark.parametrize(
    "trecho",
    [
        '[servidor]\nbackend = "cuda"\n',
        '[geral]\nidioma = "fr"\n',
        "[calibracao]\ncandidatos = []\n",
        "[calibracao]\ncandidatos = [[100, 1]]\n",
        '[cliente]\nformato_esquema = "x"\n',
        '[servidor]\nporta = "80"\n',
    ],
)
def test_valores_invalidos(dados_tmp, trecho):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_text(trecho, encoding="utf-8")
    with pytest.raises(ConfigInvalida):
        carregar_config()


def test_toml_quebrado(dados_tmp):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_text("isto não é toml [", encoding="utf-8")
    with pytest.raises(ConfigInvalida):
        carregar_config()


def test_usuario_toml_com_bom_do_windows(dados_tmp):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_bytes(b'\xef\xbb\xbf[geral]\nidioma = "en"\n')
    assert carregar_config().idioma == "en"


def test_usuario_toml_em_codificacao_invalida(dados_tmp):
    dados_tmp.raiz.mkdir(parents=True)
    dados_tmp.usuario_toml.write_bytes('[geral]\n# ação\nidioma = "en"\n'.encode("latin-1"))
    with pytest.raises(ConfigInvalida):
        carregar_config()
