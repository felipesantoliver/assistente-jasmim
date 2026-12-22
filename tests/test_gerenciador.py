import socket

import pytest

from jasmim.servidor.gerenciador import (
    ServidorFalhou,
    ServidorLlama,
    classificar_falha,
    escolher_porta,
)


def _servidor(cmd, modelo, tmp_path, **kw):
    opcoes = {"ctx": 4096, "ngl": 0, "porta": 0, "timeout_inicio_s": 20, "intervalo_s": 0.05}
    opcoes.update(kw)
    return ServidorLlama(comando_base=cmd, modelo=modelo, log_path=tmp_path / "log.txt", **opcoes)


def test_argv_tem_as_flags_esperadas(cmd_falso, modelo_falso, tmp_path):
    s = _servidor(cmd_falso, modelo_falso, tmp_path, ctx=8192, ngl=99, extras=["-cms", "0"])
    argv = s.argv()
    assert argv[: len(cmd_falso)] == cmd_falso
    for flag, valor in (("-c", "8192"), ("-ngl", "99"), ("-np", "1"), ("-cms", "0")):
        assert argv[argv.index(flag) + 1] == valor
    assert "--no-webui" in argv


def test_inicia_responde_e_para(cmd_falso, modelo_falso, tmp_path):
    with _servidor(cmd_falso, modelo_falso, tmp_path) as s:
        assert s.vivo()
        assert s._saude()
        assert s.memoria_rss_mb() > 0
        assert "model buffer size" in s.ler_log()
    assert not s.vivo()


def test_falta_de_memoria_e_classificada(cmd_falso, modelo_falso, tmp_path, monkeypatch):
    monkeypatch.setenv("FALSO_MAX_CTX", "1000")
    s = _servidor(cmd_falso, modelo_falso, tmp_path)
    with pytest.raises(ServidorFalhou) as info:
        s.iniciar()
    assert info.value.causa == "oom"


def test_modelo_inexistente_sai(cmd_falso, tmp_path):
    s = _servidor(cmd_falso, tmp_path / "nao-existe.gguf", tmp_path)
    with pytest.raises(ServidorFalhou) as info:
        s.iniciar()
    assert info.value.causa == "saiu"


def test_timeout_mata_o_processo(cmd_falso, modelo_falso, tmp_path, monkeypatch):
    monkeypatch.setenv("FALSO_CARGA_S", "30")
    s = _servidor(cmd_falso, modelo_falso, tmp_path, timeout_inicio_s=1)
    with pytest.raises(ServidorFalhou) as info:
        s.iniciar()
    assert info.value.causa == "timeout"
    assert not s.vivo()


def test_comando_inexistente(modelo_falso, tmp_path):
    s = _servidor(["/caminho/que/nao/existe"], modelo_falso, tmp_path)
    with pytest.raises(ServidorFalhou) as info:
        s.iniciar()
    assert info.value.causa == "nao_iniciou"


def test_porta_ocupada_escolhe_outra():
    with socket.socket() as ocupada:
        ocupada.bind(("127.0.0.1", 0))
        porta = ocupada.getsockname()[1]
        assert escolher_porta("127.0.0.1", porta) != porta


def test_classificar_falha():
    assert classificar_falha("vk::Queue::submit: ErrorOutOfDeviceMemory") == "oom"
    assert classificar_falha("ggml_vulkan: Device memory allocation of size 5 failed") == "oom"
    assert classificar_falha("erro qualquer") == "saiu"
