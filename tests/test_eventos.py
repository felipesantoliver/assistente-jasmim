import json

import pytest

from jasmim.eventos import ESQUEMAS_DADOS, TIPOS, Emissor, criar_evento

EXEMPLOS = {
    "etapa_iniciada": {"titulo": "etapa.lendo_arquivo", "ferramenta": "ver"},
    "saida": {"texto": "ok", "fluxo": "stdout"},
    "etapa_concluida": {"estado": "ok", "duracao_s": 1.5, "diff": None},
    "entrega": {"arquivos": [{"caminho": "saidas/a.xlsx", "tamanho": 10}], "resumo": "pronto"},
    "erro": {"codigo": "x", "mensagem": "erro.x", "acoes": ["tentar_de_novo"]},
    "pedido_confirmacao": {"id": "1", "acao": "executar", "descricao": "d", "opcoes": ["sim"]},
    "pergunta": {"id": "1", "pergunta": "?", "opcoes": ["a", "b"], "texto_livre": True},
    "progresso": {"fase": "calibracao", "mensagem": "calibracao.ok", "fracao": 0.5},
    "tarefa_concluida": {
        "estado": "concluida",
        "texto": "Feito.",
        "modo": "oficina",
        "chamadas": 2,
        "tokens_entrada": 900,
        "tokens_saida": 120,
        "duracao_s": 12.5,
        "arquivos": ["a.py"],
    },
}


def test_todos_os_tipos_tem_exemplo():
    assert set(EXEMPLOS) == set(TIPOS) == set(ESQUEMAS_DADOS)


@pytest.mark.parametrize("tipo", TIPOS)
def test_exemplos_validos_e_json(tipo):
    evento = criar_evento(tipo, EXEMPLOS[tipo], tarefa_id="t1", etapa_id="e1")
    carregado = json.loads(evento.para_json())
    assert carregado["tipo"] == tipo
    assert carregado["tarefa_id"] == "t1"
    assert carregado["dados"] == EXEMPLOS[tipo]


def test_dados_invalidos_sao_recusados():
    with pytest.raises(ValueError):
        criar_evento("saida", {"texto": "x", "fluxo": "outro"})
    with pytest.raises(ValueError):
        criar_evento("etapa_concluida", {"estado": "ok"})
    with pytest.raises(ValueError):
        criar_evento("inexistente", {})


def test_emissor_notifica_ouvintes():
    recebidos = []
    emissor = Emissor(tarefa_id="t9")
    emissor.assinar(recebidos.append)
    emissor.emitir("progresso", fase="f", mensagem="m", params={"a": 1})
    assert len(recebidos) == 1
    assert recebidos[0].tarefa_id == "t9"
