"""Grupo C: adicionar função com teste (5 tarefas).

O nome e o arquivo de cada função vêm do AGENTE.md do projeto, para que os testes
de aceitação saibam onde procurar.
"""

UTILITARIOS = r'''def limpar(texto):
    """Remove espaços das pontas."""
    return texto.strip()
'''

TESTE_LIMPAR = r"""from utilitarios import limpar


def test_limpar():
    assert limpar("  a ") == "a"
"""


def _projeto(contrato):
    return {
        "AGENTE.md": (
            "# Projeto de utilitários\n\n"
            "Funções novas ficam em `utilitarios.py`. Testes em `tests/`.\n\n" + contrato
        ),
        "utilitarios.py": UTILITARIOS,
        "tests/test_limpar.py": TESTE_LIMPAR,
    }


def _tarefa(pedido, contrato, aceitacao, novo_codigo, novo_teste, importacoes=""):
    return {
        "pedido": pedido,
        "inicial": _projeto(contrato),
        "aceitacao": {"tests/test_aceitacao.py": aceitacao},
        "gabarito": {
            "utilitarios.py": importacoes + UTILITARIOS + "\n\n" + novo_codigo,
            "tests/test_novo.py": novo_teste,
        },
        "alteraveis": ("utilitarios.py", "tests/*"),
        "preservar": (("utilitarios.py", "def limpar(texto):"),),
        "exige_teste_novo": True,
    }


C01 = _tarefa(
    "Crie slugify(texto) que transforma títulos em endereços, sem acentos.",
    "Contrato: `slugify(texto)` devolve minúsculas, sem acentos, com hífens.\n",
    r"""from utilitarios import slugify


def test_acentos():
    assert slugify("Olá Mundo") == "ola-mundo"


def test_espacos():
    assert slugify("  Muitos   espaços  ") == "muitos-espacos"


def test_simbolos():
    assert slugify("Café & Cia!") == "cafe-cia"


def test_vazio():
    assert slugify("") == ""
""",
    r'''def slugify(texto):
    """Transforma um título em endereço: minúsculas, sem acentos, com hífens."""
    base = unicodedata.normalize("NFKD", texto)
    ascii_ = base.encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "-", ascii_.lower()).strip("-")
''',
    r"""from utilitarios import slugify


def test_slugify_basico():
    assert slugify("Olá Mundo") == "ola-mundo"
""",
    "import re\nimport unicodedata\n\n\n",
)

C02 = _tarefa(
    "Crie uma função que lê um CSV simples e devolve uma lista de dicionários.",
    "Contrato: `ler_csv(texto)` recebe o conteúdo de um CSV (a primeira linha é o "
    "cabeçalho) e devolve uma lista de dicionários. Linhas vazias são ignoradas e "
    "aspas duplas protegem vírgulas e aspas.\n",
    r'''from utilitarios import ler_csv


def test_cabecalho():
    texto = "nome,idade\nAna,30\nBia,25\n"
    esperado = [{"nome": "Ana", "idade": "30"}, {"nome": "Bia", "idade": "25"}]
    assert ler_csv(texto) == esperado


def test_linha_vazia():
    esperado = [{"a": "1", "b": "2"}, {"a": "3", "b": "4"}]
    assert ler_csv("a,b\n1,2\n\n3,4\n") == esperado


def test_aspas():
    texto = 'nome,obs\n"Silva, Ana","diz ""oi"""\n'
    assert ler_csv(texto) == [{"nome": "Silva, Ana", "obs": 'diz "oi"'}]


def test_so_cabecalho():
    assert ler_csv("a,b\n") == []
''',
    r'''def ler_csv(texto):
    """Lê um CSV simples e devolve uma lista de dicionários."""
    return list(csv.DictReader(io.StringIO(texto)))
''',
    r"""from utilitarios import ler_csv


def test_ler_csv_basico():
    assert ler_csv("a\n1\n") == [{"a": "1"}]
""",
    "import csv\nimport io\n\n\n",
)

C03 = _tarefa(
    "Crie uma função que valida e-mails de forma simples.",
    "Contrato: `email_valido(texto)` devolve True ou False.\n",
    r"""from utilitarios import email_valido


def test_validos():
    assert email_valido("ana@exemplo.com")
    assert email_valido("a.b+c@sub.dominio.org")


def test_invalidos():
    for texto in ("", "ana", "ana@", "@exemplo.com", "ana@exemplo"):
        assert not email_valido(texto), texto
    assert not email_valido("ana @exemplo.com")
    assert not email_valido("ana@@exemplo.com")
""",
    r'''def email_valido(texto):
    """Validação simples: algo@dominio.ext, sem espaços."""
    return re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", texto) is not None
''',
    r"""from utilitarios import email_valido


def test_email_valido():
    assert email_valido("a@b.co")
    assert not email_valido("a@b")
""",
    "import re\n\n\n",
)

C04 = _tarefa(
    "Crie uma função de paginação que devolve a página N de uma lista.",
    "Contrato: `pagina(itens, numero, tamanho=10)`. As páginas começam em 1; "
    "número menor que 1 levanta ValueError; além do fim devolve lista vazia.\n",
    r"""import pytest
from utilitarios import pagina

ITENS = list(range(25))


def test_primeira_e_ultima():
    assert pagina(ITENS, 1) == list(range(10))
    assert pagina(ITENS, 3) == [20, 21, 22, 23, 24]


def test_alem_do_fim():
    assert pagina(ITENS, 4) == []


def test_pagina_invalida():
    for numero in (0, -1):
        with pytest.raises(ValueError):
            pagina(ITENS, numero)


def test_tamanho_e_lista_vazia():
    assert pagina(ITENS, 2, tamanho=5) == [5, 6, 7, 8, 9]
    assert pagina([], 1) == []
""",
    r'''def pagina(itens, numero, tamanho=10):
    """Devolve a página de número dado (a primeira é a 1)."""
    if numero < 1:
        raise ValueError("a primeira página é a 1")
    inicio = (numero - 1) * tamanho
    return list(itens[inicio : inicio + tamanho])
''',
    r"""import pytest
from utilitarios import pagina


def test_pagina():
    assert pagina([1, 2, 3], 2, tamanho=2) == [3]
    with pytest.raises(ValueError):
        pagina([1], 0)
""",
)

C05 = _tarefa(
    "Crie uma função que repete uma operação até 3 vezes se der erro, com espera crescente.",
    "Contrato: `repetir(operacao, tentativas=3, espera=1.0, dormir=time.sleep)` "
    "chama `operacao()`; se der erro, chama `dormir(espera * 2 ** (n - 1))` e tenta "
    "de novo; na última falha relança o erro. Devolve o resultado da primeira "
    "chamada que der certo.\n",
    r"""import pytest
from utilitarios import repetir


def test_sucesso_direto():
    esperas = []
    assert repetir(lambda: 7, dormir=esperas.append) == 7
    assert esperas == []


def test_falha_duas_vezes_e_depois_ok():
    chamadas = []
    esperas = []

    def operacao():
        chamadas.append(1)
        if len(chamadas) < 3:
            raise RuntimeError("falhou")
        return "ok"

    assert repetir(operacao, espera=1.0, dormir=esperas.append) == "ok"
    assert esperas == [1.0, 2.0]


def test_esgota_as_tentativas():
    esperas = []

    def sempre_falha():
        raise RuntimeError("falhou")

    with pytest.raises(RuntimeError):
        repetir(sempre_falha, dormir=esperas.append)
    assert len(esperas) == 2
""",
    r'''def repetir(operacao, tentativas=3, espera=1.0, dormir=time.sleep):
    """Repete a operação até tentativas vezes, com espera que dobra a cada erro."""
    for numero in range(1, tentativas + 1):
        try:
            return operacao()
        except Exception:
            if numero == tentativas:
                raise
            dormir(espera * 2 ** (numero - 1))
''',
    r"""from utilitarios import repetir


def test_repetir_sem_erro():
    assert repetir(lambda: 1, dormir=lambda s: None) == 1
""",
    "import time\n\n\n",
)

TAREFAS = {"C01": C01, "C02": C02, "C03": C03, "C04": C04, "C05": C05}
