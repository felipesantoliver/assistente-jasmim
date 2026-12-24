import json
from dataclasses import replace

import pytest

from jasmim.config import carregar_config
from jasmim.eventos import Emissor
from jasmim.servidor.calibracao import (
    CalibracaoFalhou,
    calibrar,
    candidatos,
    ler_calibracao,
    parse_buffers,
    separar_vram_ram,
)

LOG = """
load_tensors:      Vulkan0 model buffer size =  5433.57 MiB
load_tensors:  Vulkan_Host model buffer size =   300.00 MiB
load_tensors:   CPU_Mapped model buffer size =   100.00 MiB
llama_kv_cache:    Vulkan0 KV buffer size =   256.00 MiB
llama_memory_recurrent:    Vulkan0 RS buffer size =    62.81 MiB
llama_context:    Vulkan0 compute buffer size =   400.25 MiB
"""


@pytest.fixture
def cfg(dados_tmp):
    base = carregar_config()
    # configuração curta e rápida para os testes
    calibracao = replace(base.calibracao, prefixo_chars=2000)
    return replace(
        base, calibracao=calibracao, servidor=replace(base.servidor, porta=0, inicio_timeout_s=20)
    )


def test_parse_buffers_e_separacao():
    buffers = parse_buffers(LOG)
    assert buffers["Vulkan0"] == pytest.approx(5433.57 + 256 + 62.81 + 400.25)
    vram, ram = separar_vram_ram(buffers)
    assert vram == pytest.approx(5433.57 + 256 + 62.81 + 400.25)
    assert ram == pytest.approx(400.0)


def test_candidatos_no_backend_cpu(cfg):
    cpu = replace(cfg, servidor=replace(cfg.servidor, backend="cpu"))
    assert candidatos(cpu) == [(12288, 0), (8192, 0)]
    assert candidatos(cfg)[0] == (12288, 99)


def test_primeiro_candidato_funciona(cfg, cmd_falso, modelo_falso):
    r = calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso)
    assert (r["ctx"], r["ngl"]) == (12288, 99)
    assert r["tok_s_geracao"] == pytest.approx(12.5)
    assert r["raciocinio_desligavel"] is True
    assert r["prefixo"]["reaproveitado"] is True
    assert r["memoria"]["vram_estimada_mib"] > 5000
    assert r["memoria"]["rss_servidor_mib"] > 0
    assert [t["resultado"] for t in r["tentativas"]] == ["ok"]
    assert r["avisos"] == []
    assert json.loads(cfg.dados.calibracao_json.read_text(encoding="utf-8")) == r
    assert ler_calibracao(cfg.dados) == r


def test_cai_para_o_proximo_quando_falta_memoria(cfg, cmd_falso, modelo_falso, monkeypatch):
    monkeypatch.setenv("FALSO_MAX_CTX", "9000")
    eventos = []
    emissor = Emissor()
    emissor.assinar(eventos.append)
    r = calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso, emissor=emissor)
    assert (r["ctx"], r["ngl"]) == (8192, 99)
    assert [t["resultado"] for t in r["tentativas"]] == ["oom", "ok"]
    mensagens = [e.dados["mensagem"] for e in eventos]
    assert "calibracao.tentativa_falhou" in mensagens
    assert mensagens[-1] == "calibracao.ok"


def test_sem_reaproveitamento_de_cache(cfg, cmd_falso, modelo_falso, monkeypatch):
    monkeypatch.setenv("FALSO_CACHE", "0")
    r = calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso)
    assert r["prefixo"]["reaproveitado"] is False
    assert r["prefixo"]["cache_n"] == 0


def test_raciocinio_que_nao_desliga_e_velocidade_baixa(cfg, cmd_falso, modelo_falso, monkeypatch):
    monkeypatch.setenv("FALSO_RACIOCINIO_TEIMOSO", "1")
    monkeypatch.setenv("FALSO_TOK_S", "2")
    r = calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso)
    assert r["raciocinio_desligavel"] is False
    assert r["avisos"][0]["chave"] == "calibracao.aviso_lento"


def test_extras_chegam_ao_servidor_e_ao_resultado(cfg, cmd_falso, modelo_falso):
    r = calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso, extras=["-cms", "0"])
    assert r["extras"] == [*cfg.servidor.flags, "-cms", "0"]  # as fixas do app vêm antes


def test_nenhuma_combinacao_funciona(cfg, cmd_falso, modelo_falso, monkeypatch):
    monkeypatch.setenv("FALSO_MAX_CTX", "100")
    with pytest.raises(CalibracaoFalhou) as info:
        calibrar(cfg, modelo=modelo_falso, comando_base=cmd_falso)
    assert len(info.value.tentativas) == len(cfg.calibracao.candidatos)
    assert not cfg.dados.calibracao_json.exists()


def test_calibracao_pede_o_log_de_memoria_sem_duplicar():
    from jasmim.servidor.calibracao import _com_log_de_memoria

    assert _com_log_de_memoria(["-t", "6"]) == ["-t", "6", "-lv", "4"]
    assert _com_log_de_memoria(["--log-verbosity=5"]) == ["--log-verbosity=5"]
