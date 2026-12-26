"""O caderno só restaura texto e contexto. Uma nova revisão precede toda execução."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import sqlite3

from crivoq import Auditor, exemplos
from crivoq.conversa import TETO
from crivoq.inteligencia.caderno import Caderno
from crivoq.inteligencia.sessao import Assistencia
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


class PesquisaLocal(TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.raiz = Path(pasta.name)
        self.app = Auditor(self.raiz, lean=False)
        self.assistencia = Assistencia(self.app, Simulador())
        self.s = self.assistencia.abrir()
        self.caderno = Caderno(self.app)

    def dados(self, **kwargs):
        return dict(dict(titulo="Hipótese", proposta=None, estudo=None, memoria=None,
                         catalogo=[], consultas=[], rascunho="Analisar mais tarde"), **kwargs)

    def test_privacidade_opt_in_e_descartar(self):
        self.assertEqual(self.caderno.listar(), [])
        self.assertFalse(self.caderno.arquivo.exists())
        for extra in ({"html":"<b>Teste</b>"}, {"autorizado":True}, {"consentimento":"x"},
                      {"titulo":"senha = fictícia"}, {"rascunho":"<img src=x>"},
                      {"consultas":["resultado?"]}, {"titulo":"a"*81}, {"catalogo":[""]},
                      {"proposta":"a"*64}, {"chave":"teste"}, {"rascunho":"x"*8001}):
            with self.subTest(campos=list(extra)), self.assertRaises(ValueError):
                self.caderno.salvar(self.s, self.dados(**extra))
        self.assertFalse(self.caderno.arquivo.exists())
        arquivo = self.caderno.salvar(self.s, self.dados())
        self.assertEqual(self.caderno.listar(), [arquivo])
        self.assertNotIn("rascunho", arquivo)
        self.assertFalse(self.app.diario.eventos())
        self.caderno.excluir(arquivo["id"])
        self.assertEqual(self.caderno.listar(), [])
        with self.assertRaises(ValueError):
            self.caderno.abrir(self.s, arquivo["id"], None)

    def test_retoma_esclarecimento_e_mantem_recorte_sem_liberar_execucao(self):
        inicial = self.s.local(dict(texto=TETO))
        consulta = self.dados(proposta=inicial["proposta"]["id"], rascunho="40% e saldo em caixa")
        outra = self.assistencia.abrir()
        with self.assertRaises(ValueError):
            self.caderno.salvar(outra, consulta)
        salvo = self.caderno.salvar(self.s, consulta)
        ficha = self.caderno.abrir(outra, salvo["id"], None)
        self.assertEqual(ficha["propostas"], [inicial["proposta"]])
        r = outra.local(dict(texto=ficha["rascunho"], contexto=ficha["propostas"][-1]["id"], dois=True))
        pl = r["plano"]
        self.assertEqual(len(pl["politicas"]["universo"]), 2)
        salvo = self.caderno.salvar(outra, self.dados(proposta=r["proposta"]["id"],rascunho=""))
        elo = self.app.diario.verificar()
        ficha = self.caderno.abrir(outra, salvo["id"], None)
        self.assertEqual(self.app.diario.verificar(), elo)
        self.assertNotIn("plano", ficha)
        with self.assertRaises(ValueError):
            outra.consumir(pl["id"])
        q = outra.local(dict(texto="Troque o teto para 35%.", contexto=ficha["propostas"][-1]["id"]))
        self.assertEqual(q["plano"]["politicas"]["limite_pb"],3500)
        self.assertEqual(q["plano"]["dados"], pl["dados"])

    def test_vinculo_reconstrucao_local_e_sem_consentimento(self):
        pl = self.app.preparar(exemplos()[4]["texto"])
        e = self.app.executar(pl, confirmado=pl["id"], lean=False)
        x = self.dados(proposta=e["proposta"]["id"], estudo=e["id"], memoria=e["economia"],
                       catalogo=["Quais bases estão disponíveis?"], consultas=["Qual foi o saldo final?"])
        with self.assertRaises(ValueError):
            self.caderno.salvar(self.s, x)
        self.s.permitir(e)
        with self.assertRaises(ValueError):
            self.caderno.salvar(self.s, dict(x, memoria="1"*64))
        salvo = self.caderno.salvar(self.s, x)
        elo = self.app.diario.verificar()
        aba = self.assistencia.abrir()
        previa = aba.iniciar(dict(teste=True))
        with self.assertRaises(ValueError):
            self.caderno.abrir(aba, salvo["id"], None)
        with self.assertRaises(ValueError):
            aba.conferir_acesso(e["id"])
        with patch.object(Simulador,"chamar",side_effect=AssertionError), \
                patch.object(Auditor,"executar",side_effect=AssertionError):
            ficha = self.caderno.abrir(aba, salvo["id"], e["id"])
            with self.assertRaises(ValueError):
                aba.autorizar(previa["consentimento"])
            aba.conferir_acesso(e["id"])
            self.assertEqual(ficha["estudo"], e)
            self.assertEqual(ficha["consultas"][0]["resultado"]["memoria"], e["economia"])
            self.assertTrue(ficha["catalogo"][0]["resultado"]["referencias"])
            with self.assertRaises(ValueError):
                aba.consumir(pl["id"])
        self.assertEqual(self.app.diario.verificar(), elo)
        self.caderno.excluir(salvo["id"])
        self.assertEqual(self.app.obter(e["id"]), e)

    def test_recusa_registro_adulterado(self):
        salvo = self.caderno.salvar(self.s, self.dados())
        db = sqlite3.connect(self.caderno.arquivo)
        try:
            db.execute("UPDATE conversas SET conteudo=?", (b"{}",))
            db.commit()
        finally:
            db.close()
        with self.assertRaises(ValueError):
            self.caderno.abrir(self.s, salvo["id"], None)
