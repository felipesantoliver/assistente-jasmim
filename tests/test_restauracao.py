"""Pontos de restauração por cópia: o que volta, o que é preservado e o que é recusado."""

import os

import pytest

from jasmim.dados import Dados
from jasmim.restauracao import CopiasRestaurador, ErroRestauracao, aplicar, foto


@pytest.fixture
def dados(tmp_path):
    return Dados(tmp_path / "dados").raiz


def _novo(dados, projeto):
    r = CopiasRestaurador(dados, projeto, "pedido de teste")
    r.marcar()
    return r


def _ler(projeto, nome):
    return (projeto / nome).read_bytes()


def test_modificado_apagado_e_novo_voltam(dados, projeto, escrever):
    escrever("a.py", "um\r\n")
    escrever("pasta/b.txt", "dois\n")
    r = _novo(dados, projeto)
    escrever("a.py", "mudado\n")
    (projeto / "pasta" / "b.txt").unlink()
    escrever("nova/sub/c.py", "c\n")
    ident = r.selar()
    resultado = r.desfazer_ponto(ident)
    assert resultado.ok and resultado.removidos == ("nova/sub/c.py",)
    assert _ler(projeto, "a.py") == b"um\r\n" and _ler(projeto, "pasta/b.txt") == b"dois\n"
    assert not (projeto / "nova").exists()
    assert r.listar()[0].desfeito
    assert r.desfazer_ponto(ident).motivo == "ja_desfeito"


def test_tarefa_sem_mudanca_nao_deixa_ponto(dados, projeto, escrever):
    escrever("a.py")
    r = _novo(dados, projeto)
    assert r.selar() == "" and r.listar() == []


def test_uma_tarefa_especifica_nao_mexe_na_outra(dados, projeto, escrever):
    escrever("a.txt", "a\n")
    escrever("b.txt", "b\n")
    primeira = _novo(dados, projeto)
    escrever("a.txt", "a1\n")
    id1 = primeira.selar()
    segunda = _novo(dados, projeto)
    escrever("b.txt", "b2\n")
    segunda.selar()
    assert primeira.desfazer_ponto(id1).ok
    assert _ler(projeto, "a.txt") == b"a\n" and _ler(projeto, "b.txt") == b"b2\n"


def test_mudanca_posterior_e_conflito_e_nada_muda(dados, projeto, escrever):
    escrever("a.txt", "a\n")
    escrever("b.txt", "b\n")
    r = _novo(dados, projeto)
    escrever("a.txt", "da tarefa\n")
    escrever("b.txt", "da tarefa\n")
    ident = r.selar()
    escrever("b.txt", "editei depois\n")
    escrever("meu.txt", "criei depois\n")
    recusa = r.desfazer_ponto(ident)
    assert (recusa.motivo, recusa.conflitos) == ("conflito", ("b.txt",))
    assert _ler(projeto, "a.txt") == b"da tarefa\n"
    assert r.desfazer_ponto(ident, forcar=True).ok
    assert _ler(projeto, "b.txt") == b"b\n" and (projeto / "meu.txt").exists()


def test_gitignore_mudado_pela_tarefa_nao_apaga_o_que_ja_existia(dados, projeto, escrever):
    escrever(".gitignore", "privado/\n")
    escrever("privado/notas.txt", "importante\n")
    r = _novo(dados, projeto)
    escrever(".gitignore", "")
    ident = r.selar()
    assert r.desfazer_ponto(ident).ok
    assert _ler(projeto, "privado/notas.txt") == b"importante\n"


def test_ignorado_gravado_por_ferramenta_tem_copia(dados, projeto, escrever):
    escrever(".gitignore", "*.local\n")
    escrever("cfg.local", "antes\n")
    r = _novo(dados, projeto)
    r.guardar("cfg.local")
    r.guardar("saidas/novo.txt")
    escrever("cfg.local", "depois\n")
    escrever("saidas/novo.txt", "x\n")
    assert r.desfazer(None)
    assert _ler(projeto, "cfg.local") == b"antes\n"
    assert not (projeto / "saidas" / "novo.txt").exists()


def test_segredos_e_os_proprios_snapshots_ficam_fora(projeto, escrever):
    chave = "ghp_" + "a" * 36  # formato de token, sem valor real
    escrever(".env", "SENHA=nao-copiar\n")
    escrever("config.py", f"TOKEN = '{chave}'\n")
    escrever("a.py", "a\n")
    r = _novo(projeto / "dados", projeto)
    guardado = b"".join(p.read_bytes() for p in (projeto / "dados").rglob("objetos/*"))
    assert b"nao-copiar" not in guardado and chave.encode() not in guardado
    escrever("config.py", "TOKEN = ''\n")
    ident = r.selar()
    recusa = r.desfazer_ponto(ident)
    assert (recusa.motivo, recusa.sem_copia) == ("sem_copia", ("config.py",))


def test_arquivo_grande_fica_sem_copia(dados, projeto, escrever, monkeypatch):
    monkeypatch.setattr(foto, "MAXIMO_ARQUIVO", 4)
    escrever("g.txt", "123456\n")
    r = _novo(dados, projeto)
    escrever("g.txt", "7\n")
    assert not r.desfazer(None)


def test_objeto_corrompido_nao_muda_nada(dados, projeto, escrever):
    escrever("a.txt", "a\n")
    r = _novo(dados, projeto)
    escrever("a.txt", "b\n")
    ident = r.selar()
    for objeto in r.armazem.pasta.glob("objetos/*"):
        objeto.write_bytes(b"lixo")
    with pytest.raises(ErroRestauracao):
        r.desfazer_ponto(ident)
    assert _ler(projeto, "a.txt") == b"b\n"


def test_interrompido_no_meio_pode_ser_repetido(dados, projeto, escrever, monkeypatch):
    escrever("a.txt", "a\n")
    escrever("b.txt", "b\n")
    r = _novo(dados, projeto)
    escrever("a.txt", "x\n")
    escrever("b.txt", "x\n")
    ident = r.selar()
    original, chamadas = aplicar._gravar, []

    def interrompe(*args):
        chamadas.append(1)
        if len(chamadas) == 2:
            raise KeyboardInterrupt
        original(*args)

    monkeypatch.setattr(aplicar, "_gravar", interrompe)
    with pytest.raises(KeyboardInterrupt):
        r.desfazer_ponto(ident)
    monkeypatch.setattr(aplicar, "_gravar", original)
    assert r.desfazer_ponto(ident).ok
    assert _ler(projeto, "a.txt") == b"a\n" and _ler(projeto, "b.txt") == b"b\n"


def test_erro_de_gravacao_e_informado(dados, projeto, escrever, monkeypatch):
    escrever("a.txt", "a\n")
    r = _novo(dados, projeto)
    escrever("a.txt", "b\n")
    ident = r.selar()

    def nega(*_):
        raise PermissionError("negado")

    monkeypatch.setattr(aplicar, "_gravar", nega)
    resultado = r.desfazer_ponto(ident)
    assert resultado.motivo == "falha" and "negado" in resultado.erros[0]
    assert not r.listar()[0].desfeito


def test_tarefa_morta_sem_selar_so_com_forcar(dados, projeto, escrever):
    escrever("a.txt", "a\n")
    _novo(dados, projeto)
    escrever("a.txt", "b\n")
    outro = CopiasRestaurador(dados, projeto)
    ident = outro.listar()[0].id
    assert outro.desfazer_ponto(ident).motivo == "sem_fim"
    assert outro.desfazer_ponto(ident, forcar=True).ok and _ler(projeto, "a.txt") == b"a\n"


@pytest.mark.skipif(os.name == "nt", reason="link simbólico pede permissão no Windows")
def test_link_criado_pela_tarefa_nao_grava_fora(dados, projeto, escrever, tmp_path):
    escrever("sub/a.txt", "a\n")
    r = _novo(dados, projeto)
    fora = tmp_path / "fora"
    fora.mkdir()
    (projeto / "sub" / "a.txt").unlink()
    (projeto / "sub").rmdir()
    (projeto / "sub").symlink_to(fora, target_is_directory=True)
    assert not r.desfazer(None)
    assert list(fora.iterdir()) == []
