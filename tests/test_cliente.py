import pytest

from jasmim.nucleo.cliente import ClienteLlama, ErroCliente, RespostaInvalida

ESQUEMA = {
    "type": "object",
    "required": ["ok"],
    "properties": {"ok": {"type": "boolean"}},
    "additionalProperties": False,
}


def _msg(texto):
    return [{"role": "user", "content": texto}]


def test_resposta_simples_e_timings(cliente):
    r = cliente.completar(_msg("oi"))
    assert r.texto == "1, 2, 3"
    assert r.timings.predicted_per_second == pytest.approx(12.5)
    assert r.timings.cache_n is not None
    assert r.uso_prompt >= 1


def test_saude(cliente):
    assert cliente.saude()
    assert not ClienteLlama("http://127.0.0.1:1").saude()


def test_raciocinio_desligado_por_padrao_e_ligavel(cliente):
    assert cliente.completar(_msg("a")).bruto["eco"]["chat_template_kwargs"] == {
        "enable_thinking": False
    }
    ligado = cliente.completar(_msg("a"), pensar=True)
    assert ligado.bruto["eco"]["chat_template_kwargs"] == {"enable_thinking": True}


def test_esquema_formato_openai(cliente):
    r = cliente.completar(_msg("a"), esquema=ESQUEMA, nome_esquema="acao")
    assert r.dados == {"ok": True}
    formato = r.bruto["eco"]["response_format"]
    assert formato["type"] == "json_schema"
    assert formato["json_schema"]["name"] == "acao"
    assert formato["json_schema"]["schema"] == ESQUEMA


def test_esquema_formato_plano(servidor_falso):
    plano = ClienteLlama(servidor_falso.url_base, formato_esquema="plano")
    formato = plano.completar(_msg("a"), esquema=ESQUEMA).bruto["eco"]["response_format"]
    assert formato == {"type": "json_schema", "schema": ESQUEMA}


@pytest.mark.parametrize(
    ("pedido", "codigo"),
    [
        ("@@vazio", "conteudo_vazio"),
        ("@@resposta:isto não é json", "json_invalido"),
        ('@@resposta:{"x": 1}', "esquema_invalido"),
    ],
)
def test_respostas_fora_do_formato(cliente, pedido, codigo):
    with pytest.raises(RespostaInvalida) as info:
        cliente.completar(_msg(pedido), esquema=ESQUEMA)
    assert info.value.codigo == codigo


def test_erro_http(cliente):
    with pytest.raises(ErroCliente) as info:
        cliente.completar(_msg("@@http500"))
    assert info.value.codigo == "http_500"


def test_sem_servidor():
    with pytest.raises(ErroCliente) as info:
        ClienteLlama("http://127.0.0.1:1", timeout_s=1).completar(_msg("a"))
    assert info.value.codigo == "conexao"
