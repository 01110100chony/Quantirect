"""Configuração por diário. Os testes usam um cofre em memória e uma chave fictícia."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor
from crivoq.inteligencia.azure import Azure
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import bytes_json

DADOS = dict(endpoint="https://exemplo.openai.azure.com/", implantacao="modelo-teste",
             auth="chave", chave="chave-de-teste-ficticia-1234")


class PerfilWindows(TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        self.enterContext(patch.dict("os.environ", QUANTIRECT_AZURE_ENDPOINT=""))
        self.armazenado = {}
        self.sistema = self.enterContext(patch("crivoq.inteligencia.cofre._sistema")).return_value
        self.sistema.ler.side_effect = self.armazenado.get
        self.sistema.gravar.side_effect = self.armazenado.__setitem__
        self.sistema.apagar.side_effect = self.armazenado.__delitem__
        self.app = Auditor(self.pasta, lean=False)
        self.sessao = Assistencia(self.app).abrir()

    def salvar(self):
        r = self.sessao.configurar(dict(DADOS, salvar=""))
        self.assertNotIn(DADOS["chave"].encode(), bytes_json(r))
        return r["cofre"]["perfil"]["revisao"]

    def test_opt_in_reabrir_e_esquecer(self):
        self.sessao.configurar(DADOS)
        self.assertFalse(self.armazenado)
        rev = self.salvar()
        self.sessao.configurar({"remover": True})
        with patch.object(Azure, "chamar") as transmitir:
            reaberta = Assistencia(self.app).abrir()
            status = reaberta.status()
            self.assertFalse(status["disponivel"])
            self.assertEqual(status["cofre"]["perfil"]["implantacao"], DADOS["implantacao"])
            self.assertNotIn(DADOS["chave"].encode(), bytes_json(status))
            salvo = reaberta.configurar({"carregar": rev})
            self.assertEqual(salvo["endpoint"], DADOS["endpoint"]+"openai/v1/")
            self.assertEqual(reaberta.config.chave, DADOS["chave"])
            previa = reaberta.iniciar({"teste": True})
            self.assertNotIn(DADOS["chave"].encode(), bytes_json(previa))
            self.assertFalse(reaberta.configurar({"esquecer": rev})["disponivel"])
            with self.assertRaises(ValueError):
                reaberta.autorizar(previa["consentimento"])
            transmitir.assert_not_called()
        self.assertFalse(self.armazenado)
        for caminho in self.pasta.rglob("*"):
            if caminho.is_file():
                self.assertNotIn(DADOS["chave"].encode(), caminho.read_bytes())

    def test_recusa_troca_de_destino_e_revisao_antiga(self):
        rev = self.salvar()
        outra = Assistencia(self.app).abrir()
        for dados in ({"carregar": rev, "endpoint": "https://outro.openai.azure.com/"},
                      {"carregar": rev, "implantacao": "outro"},
                      {"carregar": rev, "esquecer": rev}, {"carregar": True},
                      {"esquecer": ""}, dict(DADOS, salvar=True), dict(DADOS, salvar="")):
            with self.assertRaises(ValueError):
                outra.configurar(dados)
        outra.configurar(dict(DADOS, implantacao="nova", salvar=rev))
        with self.assertRaises(ValueError):
            self.sessao.configurar({"esquecer": rev})
        with self.assertRaises(ValueError):
            self.sessao.configurar({"carregar": rev})
        self.assertEqual(outra.status()["cofre"]["perfil"]["implantacao"], "nova")

    def test_diarios_separados(self):
        rev = self.salvar()
        outra = Assistencia(Auditor(self.pasta / "outra", lean=False)).abrir()
        self.assertIsNone(outra.status()["cofre"]["perfil"])
        with self.assertRaises(ValueError):
            outra.configurar({"carregar": rev})

    def test_sem_cofre_sem_fallback_em_arquivo(self):
        with patch("crivoq.inteligencia.cofre._sistema", return_value=None):
            outra = Assistencia(self.app).abrir()
            with self.assertRaises(ValueError):
                outra.configurar(dict(DADOS, salvar=""))
            self.assertFalse(outra.status()["disponivel"])
            self.assertTrue(outra.configurar(DADOS)["disponivel"])
        self.assertFalse(self.armazenado)

    def test_erro_do_cofre_nao_expoe_dados_nem_muda_sessao(self):
        self.sessao.configurar(DADOS)
        self.sistema.gravar.side_effect = OSError(DADOS["chave"])
        with self.assertRaises(ValueError) as erro:
            self.sessao.configurar(dict(DADOS, salvar="", implantacao="nova"))
        self.assertNotIn(DADOS["chave"], str(erro.exception))
        self.assertEqual(self.sessao.config.implantacao, DADOS["implantacao"])
        self.sistema.ler.side_effect = lambda _: b'{"chave":"123","chave":"456"}'
        self.assertEqual(self.sessao.status()["cofre"]["estado"], "indisponivel")
        with self.assertRaises(ValueError):
            self.sessao.configurar({"carregar": "invalido"})
