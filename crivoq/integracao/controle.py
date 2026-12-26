"""Autorização local, orçamento e pedidos de reprodução no diário do gestor."""
from contextlib import closing, contextmanager
from secrets import token_hex, token_urlsafe
import re
import sqlite3
from time import monotonic, time

from ..asoflab.identidade import VERSAO
from ..util import bytes_json, exigir, ler, sha

CHAMADAS = 60
PEDIDOS = 2
DURACAO = 3600
NEGADO = "Acesso indisponível. Confira a autorização, os limites e a seleção de estudos."


def identificador(s, tamanho=64):
    return type(s) is str and len(s)==tamanho and re.fullmatch("[0-9a-f]+", s) is not None


def resumir(obj, *campos):
    return {k:obj[k] for k in campos if k in obj}


class Controle:
    def __init__(self, app):
        self.app = app
        with closing(app.diario.abrir()) as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS integracoes(
                    id TEXT PRIMARY KEY, organizacao TEXT NOT NULL, digest TEXT UNIQUE NOT NULL,
                    estudos BLOB NOT NULL, expira INTEGER NOT NULL, revogada INTEGER DEFAULT 0,
                    chamadas INTEGER DEFAULT 0, pedidos INTEGER DEFAULT 0);
                CREATE TABLE IF NOT EXISTS reproducoes(
                    id TEXT PRIMARY KEY, acesso TEXT, estudo TEXT, criada INTEGER,
                    estado TEXT, resultado BLOB);
                CREATE TABLE IF NOT EXISTS acessos_integracao(
                    seq INTEGER PRIMARY KEY, acesso TEXT, instante INTEGER, operacao TEXT,
                    versao TEXT, entrada TEXT, estado TEXT, duracao_ms INTEGER, saida TEXT,
                    custo_externo_cent INTEGER DEFAULT 0);
            """)

    @contextmanager
    def _db(self, escrita=True):
        with closing(self.app.diario.abrir()) as db, db:
            db.row_factory = sqlite3.Row
            if escrita:
                db.execute("BEGIN IMMEDIATE")
            yield db

    @staticmethod
    def _registrar(db, acesso, nome, entrada, estado, inicio=None, saida=None):
        ms = round((monotonic()-inicio)*1000) if inicio is not None else 0
        db.execute("""INSERT INTO acessos_integracao
            (acesso,instante,operacao,versao,entrada,estado,duracao_ms,saida)
            VALUES(?,?,?,?,?,?,?,?)""", (acesso,int(time()),nome,VERSAO,sha(entrada),estado,ms,
                                         sha(saida) if saida is not None else None))

    def emitir(self, organizacao, estudos):
        exigir(type(organizacao) is str and re.fullmatch(r"[\w .&()/-]{1,70}", organizacao)
               and organizacao.strip(), "Informe o nome da organização.")
        exigir(type(estudos) is list and len(estudos)<=20 and all(identificador(i) for i in estudos)
               and len(set(estudos))==len(estudos), "Selecione até 20 estudos distintos.")
        for i in estudos:
            self.app.obter(i)
        acesso, chave = token_hex(16), token_urlsafe(32)
        expira = int(time()) + DURACAO
        with self._db() as db:
            db.execute("""INSERT INTO integracoes(id,organizacao,digest,estudos,expira)
                        VALUES(?,?,?,?,?)""", (acesso,organizacao.strip(),sha(chave),bytes_json(estudos),expira))
            self._registrar(db,acesso,"autorizar",estudos,"ATIVA")
        return dict(id=acesso,chave=chave,expira=expira)

    def revogar(self, acesso):
        exigir(identificador(acesso,32), "Autorização inválida.")
        with self._db() as db:
            exigir(db.execute("UPDATE integracoes SET revogada=1 WHERE id=? AND revogada=0",
                              (acesso,)).rowcount, "Autorização indisponível.")
            db.execute("UPDATE reproducoes SET estado='CANCELADA' WHERE acesso=? AND estado='PENDENTE'", (acesso,))
            self._registrar(db,acesso,"revogar",acesso,"REVOGADA")
        return dict(estado="REVOGADA")

    def painel(self):
        with self._db(False) as db:
            autorizacoes = []
            for r in db.execute("""SELECT id,organizacao,estudos,expira,revogada,chamadas,pedidos
                    FROM integracoes ORDER BY rowid DESC"""):
                a = dict(r,estudos=ler(r["estudos"]))
                a["estado"] = "REVOGADA" if r["revogada"] else "EXPIRADA" if r["expira"]<=time() else "ATIVA"
                autorizacoes.append(a)
            pedidos = [dict(r,resultado=ler(r["resultado"]) if r["resultado"] else None)
                       for r in db.execute("""SELECT id,acesso,estudo,criada,estado,resultado
                FROM reproducoes ORDER BY rowid DESC""")]
            registros = [dict(r) for r in db.execute(
                "SELECT * FROM acessos_integracao ORDER BY seq DESC LIMIT 50")]
        return dict(autorizacoes=autorizacoes,pedidos=pedidos,acessos=registros,
                    chamadas=CHAMADAS,limite_pedidos=PEDIDOS,segundos=DURACAO)

    @staticmethod
    def _ativo(a):
        return a is not None and not a["revogada"] and a["expira"]>time()

    def reservar(self, digest):
        with self._db() as db:
            a = db.execute("SELECT * FROM integracoes WHERE digest=?", (digest,)).fetchone()
            if not self._ativo(a) or a["chamadas"]>=CHAMADAS:
                return a["id"] if a else None, None
            db.execute("UPDATE integracoes SET chamadas=chamadas+1 WHERE id=?", (a["id"],))
            return a["id"], ler(a["estudos"])

    def registrar_chamada(self, acesso, nome, argumentos, estado, inicio, resposta):
        with self._db() as db:
            a = db.execute("SELECT * FROM integracoes WHERE id=?", (acesso,)).fetchone()
            if not self._ativo(a):
                estado, resposta = "NEGADA", None
            self._registrar(db,acesso,nome,argumentos,estado,inicio,resposta)
        return estado=="OK"

    def solicitar(self, acesso, estudo):
        with self._db() as db:
            a = db.execute("SELECT * FROM integracoes WHERE id=?", (acesso,)).fetchone()
            exigir(self._ativo(a) and estudo in ler(a["estudos"]),NEGADO)
            anterior = db.execute("""SELECT id,estado FROM reproducoes WHERE acesso=? AND estudo=?
                AND estado IN ('PENDENTE','EM_CURSO')""",(acesso,estudo)).fetchone()
            if anterior:
                return dict(pedido=anterior["id"],estudo=estudo,estado=anterior["estado"])
            exigir(a["pedidos"]<PEDIDOS,NEGADO)
            pedido = token_hex(16)
            db.execute("UPDATE integracoes SET pedidos=pedidos+1 WHERE id=?", (acesso,))
            db.execute("INSERT INTO reproducoes VALUES(?,?,?,?,'PENDENTE',NULL)",
                       (pedido,acesso,estudo,int(time())))
        return dict(pedido=pedido,estudo=estudo,estado="PENDENTE")

    def consultar_pedido(self, acesso, pedido):
        with self._db(False) as db:
            r = db.execute("SELECT * FROM reproducoes WHERE acesso=? AND id=?", (acesso,pedido)).fetchone()
            exigir(r is not None,NEGADO)
            return dict(pedido=pedido,estudo=r["estudo"],estado=r["estado"],
                        resultado=ler(r["resultado"]) if r["resultado"] else None)

    def decidir(self, pedido, estudo, aprovar, piloto, mercado):
        """Só o painel pode decidir. Consumir antes do cálculo impede execução dupla."""
        exigir(identificador(pedido,32) and identificador(estudo) and type(aprovar) is bool,
               "Confira o pedido e o estudo.")
        inicio = monotonic()
        with self._db() as db:
            a = db.execute("""SELECT i.* FROM integracoes i JOIN reproducoes r ON r.acesso=i.id
                WHERE r.id=? AND r.estudo=? AND r.estado='PENDENTE'""",(pedido,estudo)).fetchone()
            exigir(self._ativo(a) and estudo in ler(a["estudos"]), "Pedido encerrado, expirado ou inválido.")
            acesso = a["id"]
            estado = "EM_CURSO" if aprovar else "NEGADA"
            db.execute("UPDATE reproducoes SET estado=? WHERE id=?", (estado,pedido))
            self._registrar(db,acesso,"aprovar" if aprovar else "recusar",[pedido,estudo],estado)
        if not aprovar:
            return dict(estado=estado)
        try:
            e = self.app.obter(estudo)
            perfil = e["origem"]["perfil"]
            base = None
            if perfil=="piloto":
                base = piloto.base(e["plano"]["dados"]["id"])
            elif perfil=="mercado":
                base = mercado.base(**e["origem"]["mercado_br"]["recorte"])
            r = self.app.reproduzir(estudo,base=base,lean=True,estrito=True)
            resultado = resumir(r,"estado","escopo","integral","motivos","estudo","id_novo","mesmo_id",
                                "recibo","recibo_novo","recibos_identicos","lean","garantias",
                                "referencia","aceite_herdado")
        except Exception:
            resultado = dict(estado="RECUSADO",escopo="ESTRITO",integral=False,aceite_herdado=False,
                             motivos=["DOCUMENTO_OU_EXECUCAO"])
        estado = "CONCLUIDA" if resultado.get("integral") is True and resultado["estado"]=="COINCIDE" else "RECUSADA"
        with self._db() as db:
            db.execute("UPDATE reproducoes SET estado=?,resultado=? WHERE id=?",
                       (estado,bytes_json(resultado),pedido))
            self._registrar(db,acesso,"reproduzir",[pedido,estudo],estado,inicio,resultado)
        return dict(estado=estado,resultado=resultado)
