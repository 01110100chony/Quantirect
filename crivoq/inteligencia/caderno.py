"""Pontos de retomada locais, fora do diário econômico e sem permissões de execução."""
from contextlib import closing
from datetime import datetime, timezone
import re
import sqlite3

from ..util import bytes_json, exigir, ler, sha
from .evidencias import investigar, rota
from .protocolo import seguro


FORMATO = "quantirect.caderno/1"
CAMPOS = {"titulo", "proposta", "estudo", "memoria", "catalogo", "consultas", "rascunho"}


def _id(valor):
    exigir(type(valor) is str and re.fullmatch("[a-f0-9]{64}", valor), "Identificador inválido.")
    return valor


def _validar(s, x):
    exigir(type(x) is dict and set(x) == CAMPOS, "Conteúdo de conversa inválido.")
    exigir(type(x["catalogo"]) is list and type(x["consultas"]) is list
           and len(x["catalogo"]) + len(x["consultas"]) <= 24,
           "Salve até 24 perguntas por conversa.")
    for campo, tamanho in (("titulo", 80), ("rascunho", 8000)):
        exigir(type(x[campo]) is str and len(x[campo]) <= tamanho, "Revise o nome e o rascunho.")
    exigir(x["titulo"].strip(), "Dê um nome à conversa.")
    exigir(x["catalogo"] or x["rascunho"].strip() or x["proposta"] is not None,
           "Não há hipótese ou rascunho para salvar.")
    for texto in x["catalogo"] + x["consultas"]:
        exigir(type(texto) is str and 0 < len(texto.strip()) <= 8000, "Pergunta inválida.")
    for texto in x["catalogo"]:
        exigir(rota(dict(texto=texto))[0] in {"list_capabilities", "search_datasets", "inspect_dataset", "conversar"},
               "Pergunta fora do catálogo.")
    if x["proposta"] is not None:
        _id(x["proposta"])
    if x["estudo"] is None:
        exigir(x["memoria"] is None and not x["consultas"], "As perguntas exigem o estudo de origem.")
    else:
        _id(x["estudo"])
        _id(x["memoria"])
        _id(x["proposta"])
    for texto in [x["titulo"], x["rascunho"], *x["catalogo"], *x["consultas"]]:
        exigir(not re.search(r"<[A-Za-z!?/][^>]*>", texto), "Use texto simples no caderno.")
        for config in (s.config, s.servico.config):
            seguro(texto, config.chave if config else "")


def _resumo(id, registro):
    x = registro["dados"]
    return dict(id=id, titulo=x["titulo"], estudo=x["estudo"], utc=registro["utc"])


class _Leitura:
    """Uma única leitura já verificada. Não oferece diário, simulação nem comparador."""

    def __init__(self, estudo):
        self.estudo = estudo

    def obter(self, id):
        exigir(self.estudo and self.estudo["id"] == id, "Estudo fora da conversa.")
        return self.estudo


class Caderno:
    def __init__(self, app):
        self.app = app
        self.arquivo = app.diario.arquivo.with_name("caderno.sqlite3")

    def _ler(self, id, dados):
        exigir(sha(dados) == id, "A conversa salva foi alterada.")
        registro = ler(dados)
        exigir(registro["formato"] == FORMATO, "Versão de conversa incompatível.")
        return registro

    def listar(self):
        if not self.arquivo.exists():
            return []
        with closing(sqlite3.connect(self.arquivo)) as db:
            return [_resumo(id, self._ler(id, b)) for id, b in
                    db.execute("SELECT id,conteudo FROM conversas ORDER BY rowid DESC")]

    def _vinculos(self, x):
        estudo = self.app.obter(x["estudo"]) if x["estudo"] else None
        if estudo:
            exigir(estudo["economia"] == x["memoria"] and estudo["proposta"]["id"] == x["proposta"],
                   "O estudo, a memória e a proposta não correspondem.")
        propostas = []
        id = x["proposta"]
        while id:
            exigir(len(propostas) < 64, "Esta conversa ultrapassa 64 revisões.")
            p = self.app.diario.obter(_id(id), "PROPOSTA")
            propostas.append(p)
            id = p["pai"]
        return estudo, list(reversed(propostas))

    def salvar(self, s, x):
        with s.lock:
            _validar(s, x)
            if x["estudo"]:
                s.conferir_acesso(x["estudo"])
            contexto = x["proposta"]
            exigir(not contexto or contexto in s.contextos, "Abra a proposta antes de salvar.")
            exigir(contexto not in s.restritos, "O caderno não salva estudos restritos.")
            self._vinculos(x)
            registro = dict(formato=FORMATO, utc=datetime.now(timezone.utc).isoformat(),
                            dados=x, recorte=s.contextos.get(contexto, {}))
            conteudo = bytes_json(registro)
            exigir(len(conteudo) <= 65536, "Conversa maior que 64 KiB.")
        id = sha(conteudo)
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.execute("CREATE TABLE IF NOT EXISTS conversas(id TEXT PRIMARY KEY, conteudo BLOB)")
            db.execute("BEGIN IMMEDIATE")
            exigir(db.execute("SELECT COUNT(*) FROM conversas").fetchone()[0] < 100,
                   "O caderno guarda até 100 conversas. Exclua uma antes de salvar.")
            db.execute("INSERT INTO conversas VALUES(?,?)", (id, conteudo))
        return _resumo(id, registro)

    def abrir(self, s, id, estudo):
        exigir(self.arquivo.exists(), "Caderno vazio.")
        with closing(sqlite3.connect(self.arquivo)) as db:
            item = db.execute("SELECT conteudo FROM conversas WHERE id=?", (_id(id),)).fetchone()
        exigir(item, "A conversa não existe mais.")
        registro = self._ler(id, item[0])
        x = registro["dados"]
        exigir(x["estudo"] == estudo, "Escolha explicitamente o estudo da conversa.")
        with s.lock:
            _validar(s, x)
            revisao = s.revisao
        e, propostas = self._vinculos(x)
        leitura = _Leitura(e)
        # Reconstruir a partir dos campos do estudo. Nunca confiar em respostas do navegador.
        def reconstruir(textos, **escopo):
            itens, assunto, episodio = [], None, None
            for t in textos:
                pedido = dict(texto=t, **escopo)
                anterior = assunto if rota(pedido)[0]=="conversar" else episodio
                r = investigar(leitura, pedido, anterior=anterior)
                itens.append(dict(texto=t, resultado=r))
                assunto = r.get("guia")
                episodio = (estudo,e["economia"],r["fundo"]) if r.get("fundo") else None
            return itens, assunto, episodio

        catalogo, tema, _ = reconstruir(x["catalogo"])
        consultas, assunto, anterior = reconstruir(x["consultas"], id=estudo)
        recorte = registro["recorte"]
        with s.lock:
            exigir(s.revisao == revisao, "A pesquisa ativa mudou. Tente abrir novamente.")
            if e:
                s.permitir(e)
                s.episodio = anterior
            else:
                s.cancelar()
            ultimo = assunto if e else tema
            if ultimo:
                s.assunto = (estudo, None if e else x["proposta"], ultimo, None)
            # Para uma nova correção ou reinterpretação, sem reativar o antigo plano.
            for p in propostas[-2:]:
                s.contextos[p["id"]] = recorte
        return dict(titulo=x["titulo"], propostas=propostas, rascunho=x["rascunho"],
                    estudo=e, recorte=recorte, catalogo=catalogo, consultas=consultas)

    def excluir(self, id):
        exigir(self.arquivo.exists(), "Caderno vazio.")
        with closing(sqlite3.connect(self.arquivo)) as db, db:
            db.execute("PRAGMA secure_delete = ON")
            removido = db.execute("DELETE FROM conversas WHERE id=?", (_id(id),))
            exigir(removido.rowcount == 1, "A conversa não existe mais.")
        return {"excluido": True}
