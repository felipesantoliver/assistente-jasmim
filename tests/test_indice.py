import os

from jasmim.indice import Indice, ignorar

CODIGO = """LIMITE = 3


class Relatorio:
    def salvar(self):
        return formatar(LIMITE)


def formatar(valor):
    return f"Maria {valor}"
"""


def _listados(projeto):
    return {rel for rel, _, eh_pasta in ignorar.percorrer(projeto) if not eh_pasta}


def test_gitignore_e_pastas_pesadas(projeto, escrever):
    escrever(".gitignore", "*.log\n/so_raiz.txt\nbuild/\n!importante.log\ndocs/**/tmp\n")
    escrever("sub/.gitignore", "local.py\n")
    for nome in ("a.py", "x.log", "importante.log", "so_raiz.txt", "sub/so_raiz.txt"):
        escrever(nome)
    for nome in ("build/b.py", "node_modules/n.js", "v/pyvenv.cfg", "v/lib.py", ".git/HEAD"):
        escrever(nome)
    for nome in ("docs/a/b/tmp", "sub/local.py", "local.py"):
        escrever(nome)
    assert _listados(projeto) == {
        ".gitignore",
        "a.py",
        "importante.log",
        "local.py",
        "sub/.gitignore",
        "sub/so_raiz.txt",
    }


def test_reindexacao_incremental(projeto, escrever):
    a = escrever("a.py", "def um():\n    pass\n")
    escrever("b.txt", "texto\n")
    indice = Indice(projeto)
    assert (indice.atualizar().novos, indice.atualizar().alterados) == (2, 0)
    a.write_text("def dois():\n    pass\n", encoding="utf-8")
    os.utime(a, ns=(10**18, 10**18))
    (projeto / "b.txt").unlink()
    r = indice.atualizar()
    assert (r.novos, r.alterados, r.removidos, r.total) == (0, 1, 1, 1)
    assert not indice.buscar_simbolos("um", 10)
    assert indice.buscar_simbolos("dois", 10)
    assert (projeto / ".agente" / ".gitignore").read_text() == "*\n"


def test_simbolos_referencias_e_texto(projeto, escrever):
    escrever("m.py", CODIGO)
    escrever("quebrado.py", "def (:\n    Maria\n")
    indice = Indice(projeto)
    indice.atualizar()
    ((arquivo, linha, fim, tipo, assinatura),) = indice.buscar_simbolos("salvar", 10)
    assert (arquivo, linha, fim, tipo, assinatura) == ("m.py", 5, 6, "metodo", "def salvar(self)")
    assert indice.buscar_simbolos("Relatorio.salvar", 10)
    assert indice.buscar_simbolos("LIMITE", 10)[0][3] == "constante"
    assert [(r[1], r[2]) for r in indice.buscar_referencias("formatar", 10)] == [(6, "chamada")]
    assert {r[0] for r in indice.buscar_texto("maria", 10)} == {"m.py", "quebrado.py"}
    assert indice.buscar_texto("ma", 1)  # menos de 3 caracteres cai no LIKE
    assert not indice.buscar_texto('" OR 1', 10)  # aspas não viram sintaxe do FTS


def test_nao_indexa_segredo_binario_nem_arquivo_grande(projeto, escrever):
    escrever(".env", "CHAVE=abc\n")
    escrever("chave.pem", "abc\n")
    (projeto / "bin.dat").write_bytes(b"abc\x00abc")
    escrever("grande.txt", "abc" * 400_000)
    indice = Indice(projeto)
    assert indice.atualizar().total == 0
    assert not indice.buscar_texto("abc", 5)
