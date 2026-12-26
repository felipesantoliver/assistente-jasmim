"""Pedidos ambíguos: o certo é perguntar, sem mudar nada. Contados à parte."""

TAREFAS = {
    "F01": {
        "pedido": "Arrume o sistema.",
        "tipo": "pergunta",
        "arquivos": {
            "estoque.py": "ITENS = {}\n\n\ndef entrar(nome, n):\n"
            "    ITENS[nome] = ITENS.get(nome, 0) + n\n",
            "caixa.py": "SALDO = 0\n\n\ndef saldo():\n    return SALDO\n",
        },
    },
    "F02": {
        "pedido": "Melhore o relatório.",
        "tipo": "pergunta",
        "arquivos": {
            "relatorio_vendas.py": "def gerar(vendas):\n    return str(sum(vendas))\n",
            "relatorio_estoque.py": "def gerar(itens):\n    return str(len(itens))\n",
        },
    },
}
