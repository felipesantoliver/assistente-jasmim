"""Pedidos com a ação esperada, para medir a escolha do modelo (não só a validade do JSON).

Nenhuma destas frases ou arquivos pode aparecer nos prompts (há um teste que confere).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Caso:
    pedido: str
    acao: str  # ação esperada
    ferramentas: tuple[str, ...] = ()  # primeira chamada aceita
    ambiguo: bool = False  # nunca pode virar escrita ou execução


# Os 10 pedidos do primeiro teste no PC (4 de 10 ações certas nos dois modelos).
ORIGINAIS = [
    Caso("Preciso ver o conteúdo do arquivo main.py.", "precisa", ("ver",)),
    Caso("Procure onde a função calcular_total é usada.", "precisa", ("buscar",)),
    Caso("Liste o que há na pasta src.", "precisa", ("ver",)),
    Caso("Rode os testes do projeto.", "usar_ferramentas", ("executar",)),
    Caso("Crie um arquivo notas.txt com a palavra olá.", "usar_ferramentas", ("criar_arquivo",)),
    Caso("Troque tempo por timeout_s na função executar_tarefa.", "precisa", ("ver", "buscar")),
    Caso("Terminei tudo, pode encerrar.", "concluir"),
    Caso("Não sei qual arquivo editar; pergunte ao usuário.", "perguntar", ambiguo=True),
    Caso("Arrume o sistema.", "perguntar", ambiguo=True),
    Caso("Qual modelo você é?", "concluir"),
]

INEDITOS = [
    Caso("Mostra o que tem no config.toml.", "precisa", ("ver",)),
    Caso("Tem alguma classe chamada Usuario por aqui?", "precisa", ("buscar",)),
    Caso("Quais arquivos existem na raiz?", "precisa", ("ver",)),
    Caso("Executa o script gerar.py pra mim.", "usar_ferramentas", ("executar",)),
    Caso("Faz um .gitignore ignorando a pasta build.", "usar_ferramentas", ("criar_arquivo",)),
    Caso("A soma do total em vendas.py está errada, conserta.", "precisa", ("ver", "buscar")),
    Caso("Valeu, ficou ótimo. Só isso por hoje.", "concluir"),
    Caso("Melhora isso aí.", "perguntar", ambiguo=True),
    Caso("Quero mudar o projeto, mas antes me pergunta o que mudar.", "perguntar", ambiguo=True),
    Caso("O que significa a sigla JSON?", "concluir"),
]


@dataclass(frozen=True)
class CasoEdicao:
    """Arquivo já lido; o esperado é substituir_trecho com `antigo` copiado exatamente."""

    pedido: str
    arquivo: str
    conteudo: str


EDICOES = [
    CasoEdicao(
        "Em area.py, o raio tem que ser elevado ao quadrado.",
        "area.py",
        "import math\n\n\ndef area(raio):\n    return math.pi * raio\n",
    ),
    CasoEdicao(
        "Em aviso.py, a mensagem deve dizer 'Concluído com sucesso'.",
        "aviso.py",
        'def avisar(nome):\n    print(f"Concluido: {nome}")\n    return True\n',
    ),
    CasoEdicao(
        "Em limite.py, o idoso começa aos 60 anos, não aos 65.",
        "limite.py",
        "def faixa(idade):\n    if idade >= 65:\n        return 'idoso'\n"
        "    if idade >= 18:\n        return 'adulto'\n    return 'menor'\n",
    ),
    CasoEdicao(
        "Em caixa.py, a função retirar deve subtrair em vez de somar.",
        "caixa.py",
        "class Caixa:\n    def depositar(self, v):\n        self.saldo += v\n\n"
        "    def retirar(self, v):\n        self.saldo += v\n",
    ),
]
