"""Pontos de restauração: os dois armazenamentos seguem o mesmo contrato."""

import shutil

import pytest

from jasmim.cli import main
from jasmim.restauracao import Restauracao, abrir, listar_pontos

ARMAZENS = ["copia"] + (["git"] if shutil.which("git") else [])


def arquivos(projeto):
    return sorted(
        p.relative_to(projeto).as_posix()
        for p in projeto.rglob("*")
        if ".agente" not in p.parts and p.is_file()
    )


@pytest.fixture(params=ARMAZENS)
def armazem(request):
    return request.param


def test_desfaz_edicao_criacao_e_remocao_sem_mudar_bytes(projeto, escrever, armazem, dados_tmp):
    original = b"\xef\xbb\xbfa = 1\r\n"
    (projeto / "a.py").write_bytes(original)
    escrever("sub dir/é.txt", "dado\n")
    (projeto / "vazia").mkdir()
    r = Restauracao(projeto, dados_tmp.raiz, "troque", armazem=armazem)
    r.antes_de_alterar()
    assert r.ponto.armazem == armazem
    (projeto / "a.py").write_bytes(b"outra coisa")
    (projeto / "sub dir" / "é.txt").unlink()
    escrever("novo/fundo/c.py")
    escrever("vazia/d.txt")
    assert r.alterados() == ["a.py", "novo/fundo/c.py", "sub dir/é.txt", "vazia/d.txt"]
    r.fechar()
    feito = abrir(projeto, dados_tmp.raiz, listar_pontos(projeto, dados_tmp.raiz)[0]).desfazer()
    assert feito.restaurados == ["a.py", "sub dir/é.txt"] and not feito.conflitos
    assert (projeto / "a.py").read_bytes() == original
    assert arquivos(projeto) == ["a.py", "sub dir/é.txt"]
    assert not (projeto / "novo").exists() and (projeto / "vazia").is_dir()
    assert listar_pontos(projeto, dados_tmp.raiz)[0].desfeito


def test_edicao_do_usuario_depois_da_tarefa_e_preservada(projeto, escrever, dados_tmp):
    escrever("a.txt", "1\n")
    escrever("b.txt", "1\n")
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar()
    escrever("a.txt", "modelo\n")
    escrever("b.txt", "modelo\n")
    r.fechar()
    escrever("a.txt", "usuario\n")
    escrever("meu.txt", "criado depois\n")
    feito = r.desfazer()
    assert (feito.restaurados, feito.conflitos) == (["b.txt"], ["a.txt"])
    assert (projeto / "a.txt").read_text() == "usuario\n" and (projeto / "meu.txt").exists()
    assert r.desfazer(forcar=True).restaurados == ["a.txt"]


def test_area_ignorada_e_segredos_nao_sao_apagados(projeto, escrever, dados_tmp):
    escrever(".gitignore", "dados/\n")
    escrever("dados/meus.csv", "importante\n")
    escrever(".env", "CHAVE=1\n")
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar(["dados/meus.csv"])  # alvo de ferramenta em área ignorada
    escrever("dados/meus.csv", "mudado\n")
    escrever(".gitignore", "")  # deixar de ignorar não transforma o resto em "criado"
    assert ".env" not in r.ponto.antes
    r.fechar()
    r.desfazer()
    assert (projeto / "dados" / "meus.csv").read_text() == "importante\n"
    assert (projeto / ".env").read_text() == "CHAVE=1\n"


def test_arquivo_novo_escondido_pelo_gitignore_tambem_e_desfeito(projeto, escrever, dados_tmp):
    escrever(".gitignore", "*.log\n")
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar(["novo.log"])  # o que o despachante avisa antes de criar_arquivo
    escrever("novo.log", "x\n")
    assert r.alterados() == ["novo.log"]
    r.fechar()
    assert r.desfazer().removidos == ["novo.log"] and not (projeto / "novo.log").exists()


def test_sem_mudanca_o_ponto_e_descartado(projeto, escrever, dados_tmp):
    escrever("a.txt")
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar(["a.txt"])
    r.fechar()
    assert r.ponto is None and listar_pontos(projeto, dados_tmp.raiz) == []


def test_copia_corrompida_e_recusada(projeto, escrever, dados_tmp):
    escrever("a.txt", "1\n")
    r = Restauracao(projeto, dados_tmp.raiz, armazem="copia")
    r.antes_de_alterar()
    objetos = r.raiz / "objetos"
    next(p for p in objetos.rglob("*") if p.is_file()).write_bytes(b"x")
    escrever("a.txt", "2\n")
    with pytest.raises(OSError):
        r.desfazer()


@pytest.mark.skipif(not hasattr(__import__("os"), "getuid"), reason="link simbólico no Linux")
def test_link_criado_pela_tarefa_nao_leva_a_escrita_para_fora(
    projeto, escrever, tmp_path, dados_tmp
):
    escrever("a.txt", "1\n")
    fora = tmp_path / "fora.txt"
    fora.write_text("intocado")
    r = Restauracao(projeto, dados_tmp.raiz)
    r.antes_de_alterar()
    (projeto / "a.txt").unlink()
    (projeto / "a.txt").symlink_to(fora)
    r.desfazer()
    assert fora.read_text() == "intocado" and not (projeto / "a.txt").is_symlink()


def test_comando_desfazer(projeto, escrever, dados_tmp, monkeypatch, capsys):
    escrever("a.txt", "1\n")
    r = Restauracao(projeto, dados_tmp.raiz, "mude o a")
    r.antes_de_alterar()
    escrever("a.txt", "2\n")
    r.fechar()
    assert main(["desfazer", "--pasta", str(projeto), "--listar"]) == 0
    assert "mude o a" in capsys.readouterr().out
    monkeypatch.setattr("builtins.input", lambda _: "n")
    assert main(["desfazer", "--pasta", str(projeto)]) == 0
    assert (projeto / "a.txt").read_text() == "2\n"
    monkeypatch.setattr("builtins.input", lambda _: "s")
    assert main(["desfazer", "--pasta", str(projeto)]) == 0
    assert (projeto / "a.txt").read_text() == "1\n"
    assert main(["desfazer", "--pasta", str(projeto)]) == 1  # nada a desfazer


def test_pontos_ficam_fora_do_projeto_e_nao_se_copiam(projeto, escrever):
    escrever("a.txt", "1\n")
    dados = projeto / "dados"  # pior caso: a pasta de dados dentro do projeto
    r = Restauracao(projeto, dados)
    r.antes_de_alterar()
    escrever("a.txt", "2\n")
    assert list(r.ponto.antes) == ["a.txt"] and r.alterados() == ["a.txt"]
    assert r.raiz.is_relative_to(dados.resolve()) or r.raiz.is_relative_to(dados)
    assert not (projeto / ".agente" / "restauracao").exists()
