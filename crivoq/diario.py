"""Diário local transacional. A raiz externa é opcional e necessária para detectar truncamento."""

from .perfil import medir
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import zlib

from .util import ler, sha, bytes_json, exigir


class Diario:
    def __init__(self, pasta):
        p = Path(pasta).expanduser()
        p.mkdir(exist_ok=True, parents=True)
        self.arquivo = p / "pesquisa.sqlite3"
        with closing(self.abrir()) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS trilha(seq INTEGER PRIMARY KEY, conteudo BLOB, elo TEXT);
            CREATE TABLE IF NOT EXISTS objetos(id TEXT PRIMARY KEY, tipo TEXT, dados BLOB);
            """)
        self.verificar()

    def abrir(self):
        return sqlite3.connect(self.arquivo, timeout=30)

    @medir("diario.gravar")
    def registrar(self, tipo, referencia=None, dados=None, *, condicao=None, **info):
        with closing(self.abrir()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if condicao:
                condicao([ler(t[0]) for t in db.execute("SELECT conteudo FROM trilha ORDER BY seq")])
            seq, ant = db.execute("SELECT seq,elo FROM trilha ORDER BY seq DESC LIMIT 1").fetchone() or (
                0,
                None,
            )
            if dados is not None:
                exigir(
                    dados["id"] == referencia == sha({k: v for k, v in dados.items() if k != "id"}),
                    "Identidade divergente",
                )
                db.execute(
                    "INSERT OR IGNORE INTO objetos VALUES(?,?,?)",
                    (referencia, tipo, zlib.compress(bytes_json(dados))),
                )
            item = dict(
                seq=seq + 1,
                anterior=ant,
                utc=datetime.now(timezone.utc).isoformat(),
                tipo=tipo,
                ref=referencia,
                **info,
            )
            elo = sha(item)
            db.execute("INSERT INTO trilha VALUES(?,?,?)", (seq + 1, bytes_json(item), elo))
            return elo

    @medir("diario.ler")
    def obter(self, ref, tipo=None):
        with closing(self.abrir()) as db:
            row = db.execute("SELECT dados,tipo FROM objetos WHERE id=?", (ref,)).fetchone()
        exigir(row and (tipo is None or row[1] == tipo), "Objeto não encontrado no diário local")
        obj = ler(zlib.decompress(row[0]))
        exigir(obj["id"] == ref == sha({k: v for k, v in obj.items() if k != "id"}), "Objeto alterado")
        return obj

    def eventos(self):
        with closing(self.abrir()) as db:
            return [
                dict(**ler(r), elo=h)
                for r, h in db.execute("SELECT conteudo,elo FROM trilha ORDER BY seq DESC")
            ]

    @medir("diario.verificar")
    def verificar(self, ultimo=None):
        ant = None
        with closing(self.abrir()) as db:
            for i, (seq, b, h) in enumerate(db.execute("SELECT * FROM trilha ORDER BY seq"), 1):
                e = ler(b)
                exigir(
                    i == seq == e["seq"] and e["anterior"] == ant and sha(e) == h, "Diário inconsistente"
                )
                ant = h
            ids = {r[0] for r in db.execute("SELECT id FROM objetos")}
            refs = {
                ler(t[0])["ref"]
                for t in db.execute("SELECT conteudo FROM trilha")
                if ler(t[0])["tipo"] in ("PROPOSTA", "PLANO", "ESTUDO","RESERVA")
            }
            exigir(ids == refs, "Diário com objeto órfão ou removido")
            for ref in refs:
                self.obter(ref)
        exigir(not ultimo or ant == ultimo, "Raiz do diário diferente da fornecida")
        return ant

