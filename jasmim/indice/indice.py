"""Índice SQLite do projeto (em .agente/indice.db), com reindexação incremental.

O texto fica numa tabela FTS5 com o tokenizador `trigram`, que acha pedaços de palavra sem
diferenciar maiúsculas. Consultas com menos de 3 caracteres caem em LIKE.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import astuple, dataclass
from pathlib import Path

from jasmim.indice import ignorar, simbolos
from jasmim.segredos import eh_segredo

VERSAO = 1
_TABELAS = """
CREATE TABLE IF NOT EXISTS arquivos(
    id INTEGER PRIMARY KEY, caminho TEXT UNIQUE, mtime_ns INTEGER, tamanho INTEGER);
CREATE VIRTUAL TABLE IF NOT EXISTS textos USING fts5(texto, tokenize='trigram');
CREATE TABLE IF NOT EXISTS simbolos(
    arquivo INTEGER, nome TEXT, qualificado TEXT, tipo TEXT,
    linha INTEGER, linha_fim INTEGER, assinatura TEXT);
CREATE TABLE IF NOT EXISTS refs(arquivo INTEGER, nome TEXT, linha INTEGER, tipo TEXT);
CREATE INDEX IF NOT EXISTS i_simbolos ON simbolos(nome);
CREATE INDEX IF NOT EXISTS i_refs ON refs(nome);
"""


@dataclass(frozen=True)
class Relatorio:
    novos: int = 0
    alterados: int = 0
    removidos: int = 0
    total: int = 0


def pasta_agente(projeto: Path) -> Path:
    """Cria .agente/ com um .gitignore próprio, para o git do usuário não a versionar."""
    pasta = Path(projeto) / ".agente"
    pasta.mkdir(exist_ok=True)
    marcador = pasta / ".gitignore"
    if not marcador.exists():
        marcador.write_text("*\n", encoding="ascii")
    return pasta


class Indice:
    def __init__(self, projeto: Path) -> None:
        self.projeto = Path(projeto)
        self.caminho = pasta_agente(self.projeto) / "indice.db"
        with closing(self._conectar()) as db, db:
            versao = db.execute("PRAGMA user_version").fetchone()[0]
            if versao not in (0, VERSAO):
                for tabela in ("arquivos", "textos", "simbolos", "refs"):
                    db.execute(f"DROP TABLE IF EXISTS {tabela}")
            db.executescript(_TABELAS)
            db.execute(f"PRAGMA user_version = {VERSAO}")

    def _conectar(self) -> sqlite3.Connection:
        return sqlite3.connect(self.caminho, timeout=10)

    def _consultar(self, sql: str, args: tuple) -> list[tuple]:
        with closing(self._conectar()) as db:
            return db.execute(sql, args).fetchall()

    def _remover(self, db: sqlite3.Connection, ident: int) -> None:
        db.execute("DELETE FROM textos WHERE rowid = ?", (ident,))
        db.execute("DELETE FROM simbolos WHERE arquivo = ?", (ident,))
        db.execute("DELETE FROM refs WHERE arquivo = ?", (ident,))
        db.execute("DELETE FROM arquivos WHERE id = ?", (ident,))

    def _indexar(self, db: sqlite3.Connection, relativo: str, caminho: Path, info) -> bool:
        try:
            bruto = caminho.read_bytes()
        except OSError:
            return False
        if ignorar.eh_binario(bruto):
            return False
        texto = bruto.decode("utf-8-sig", errors="replace").replace("\r\n", "\n")
        cursor = db.execute(
            "INSERT INTO arquivos(caminho, mtime_ns, tamanho) VALUES (?, ?, ?)",
            (relativo, info.st_mtime_ns, info.st_size),
        )
        ident = cursor.lastrowid
        db.execute("INSERT INTO textos(rowid, texto) VALUES (?, ?)", (ident, texto))
        extraido = simbolos.extrair(texto) if relativo.endswith((".py", ".pyw")) else None
        if extraido:
            defs, refs = extraido
            db.executemany(
                "INSERT INTO simbolos VALUES (?, ?, ?, ?, ?, ?, ?)",
                [(ident, *astuple(s)) for s in defs],
            )
            db.executemany(
                "INSERT INTO refs VALUES (?, ?, ?, ?)", [(ident, *astuple(r)) for r in refs]
            )
        return True

    def atualizar(self) -> Relatorio:
        """Relê só o que mudou (data de modificação ou tamanho) e tira o que sumiu."""
        novos = alterados = 0
        with closing(self._conectar()) as db, db:
            consulta = "SELECT caminho, id, mtime_ns, tamanho FROM arquivos"
            antigos = {c: (i, m, t) for c, i, m, t in db.execute(consulta)}
            for relativo, caminho, eh_pasta in ignorar.percorrer(self.projeto):
                if eh_pasta or eh_segredo(relativo):
                    continue
                if caminho.suffix.lower() in ignorar.EXTENSOES_BINARIAS:
                    continue
                try:
                    info = caminho.stat()
                except OSError:
                    continue
                if info.st_size > ignorar.TAMANHO_MAXIMO:
                    continue
                antigo = antigos.pop(relativo, None)
                if antigo and antigo[1:] == (info.st_mtime_ns, info.st_size):
                    continue
                if antigo:
                    self._remover(db, antigo[0])
                if self._indexar(db, relativo, caminho, info):
                    alterados += bool(antigo)
                    novos += not antigo
            for ident, _, _ in antigos.values():
                self._remover(db, ident)
            total = db.execute("SELECT COUNT(*) FROM arquivos").fetchone()[0]
        return Relatorio(novos, alterados, len(antigos), total)

    def buscar_texto(self, consulta: str, limite: int) -> list[tuple[str, int, str]]:
        """(arquivo, linha, texto da linha), sem diferenciar maiúsculas."""
        base = "SELECT a.caminho, x.texto FROM textos x JOIN arquivos a ON a.id = x.rowid "
        if len(consulta) >= 3:
            frase = '"' + consulta.replace('"', '""') + '"'
            linhas = self._consultar(base + "WHERE textos MATCH ? ORDER BY a.caminho", (frase,))
        else:
            escapada = consulta.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            sql = base + "WHERE x.texto LIKE ? ESCAPE '\\' ORDER BY a.caminho"
            linhas = self._consultar(sql, (f"%{escapada}%",))
        alvo = consulta.casefold()
        achados: list[tuple[str, int, str]] = []
        for caminho, texto in linhas:
            for numero, linha in enumerate(texto.split("\n"), 1):
                if alvo in linha.casefold():
                    achados.append((caminho, numero, linha))
                    if len(achados) >= limite:
                        return achados
        return achados

    def buscar_simbolos(self, nome: str, limite: int) -> list[tuple[str, int, int, str, str]]:
        """(arquivo, linha, linha_fim, tipo, assinatura). Nome exato primeiro; senão, parcial."""
        base = (
            "SELECT a.caminho, s.linha, s.linha_fim, s.tipo, s.assinatura FROM simbolos s "
            "JOIN arquivos a ON a.id = s.arquivo WHERE "
        )
        fim = " ORDER BY a.caminho, s.linha LIMIT ?"
        exatos = self._consultar(
            base + "(s.nome = ? OR s.qualificado = ?)" + fim, (nome, nome, limite)
        )
        if exatos:
            return exatos
        return self._consultar(base + "instr(lower(s.qualificado), lower(?))" + fim, (nome, limite))

    def buscar_referencias(self, nome: str, limite: int) -> list[tuple[str, int, str, str]]:
        """(arquivo, linha, tipo, texto da linha) de quem usa o nome."""
        linhas = self._consultar(
            "SELECT a.caminho, r.linha, r.tipo, x.texto FROM refs r "
            "JOIN arquivos a ON a.id = r.arquivo JOIN textos x ON x.rowid = a.id "
            "WHERE r.nome = ? ORDER BY a.caminho, r.linha LIMIT ?",
            (nome.rsplit(".", 1)[-1], limite),
        )
        return [(c, n, tipo, texto.split("\n")[n - 1]) for c, n, tipo, texto in linhas]
