"""Proteções da configuração por página, sem conta nem transporte real."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor
from crivoq.inteligencia.azure import Azure, Configuracao, Limites, Falha, Retorno, Uso
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import bytes_json


class ConfiguracaoPainel(TestCase):
    def setUp(self):
        pasta = TemporaryDirectory()
        self.addCleanup(pasta.cleanup)
        with patch.dict("os.environ", QUANTIRECT_AZURE_ENDPOINT=""):
            self.servico = Assistencia(Auditor(pasta.name, lean=False))
        self.s = self.servico.abrir()
        self.dados = dict(endpoint="https://exemplo.services.ai.azure.com/",
                          implantacao="gpt-6-luna", auth="chave", chave="marcador-ficticio-012345")

    def test_escopo_e_revogacao(self):
        outra = self.servico.abrir()
        with patch.object(Azure, "chamar") as chamar:
            info = self.s.configurar(self.dados)
            self.assertTrue(info["disponivel"])
            self.assertFalse(outra.status()["disponivel"])
            self.assertEqual(info["endpoint"], self.dados["endpoint"]+"openai/v1/")
            previa = self.s.iniciar({"teste": True})
            self.assertNotIn(self.dados["chave"].encode(), bytes_json([info, previa]))
            self.s.configurar(dict(self.dados, implantacao="outro"))
            with self.assertRaises(ValueError):
                self.s.autorizar(previa["consentimento"])
            self.assertFalse(self.s.configurar({"remover": True})["disponivel"])
            chamar.assert_not_called()
        log = self.servico.app.diario.arquivo.with_name("assistencia.jsonl")
        self.assertNotIn(self.dados["chave"].encode(), log.read_bytes())

    def test_enderecos_copiados_do_foundry(self):
        for caminho in ("openai/v1", "openai/v1/", "openai/v1/responses",
                        "openai/v1/chat/completions", "openai/v1/responses/"):
            info = self.s.configurar(dict(self.dados, endpoint=self.dados["endpoint"]+caminho))
            self.assertEqual(info["endpoint"], self.dados["endpoint"]+"openai/v1/")

    def test_endereco_e_segredo(self):
        ok = self.s.configurar(self.dados)
        for mudancas in ({"endpoint":"https://api.openai.com/v1/"}, {"chave":""},
                         {"endpoint":"https://host.openai.azure.com/?x=1"},
                         {"endpoint":"https://host.openai.azure.com/openai/v1/../"},
                         {"auth":"entra"}, {"chave":123}, {"limites":{}},
                         {"implantacao":self.dados["chave"]},
                         {"endpoint":"https://"+self.dados["chave"]+".openai.azure.com/"}):
            with self.subTest(campos=list(mudancas)), self.assertRaises(ValueError):
                self.s.configurar(dict(self.dados, **mudancas))
            self.assertEqual(ok, self.s.status())

    def test_ambiente_preservado_sem_reaproveitar_chave(self):
        cfg = Configuracao("https://padrao.openai.azure.com/openai/v1/", "original", "chave",
                           Limites(chamadas=1), "chave-configurada-pelo-servidor")
        with patch.object(Configuracao, "ambiente", return_value=cfg):
            s = Assistencia(self.servico.app).abrir()
        info = s.configurar(self.dados)
        self.assertEqual(info["limites"]["chamadas"], 1)
        with self.assertRaises(Falha):
            s.local({"texto": cfg.chave})
        with patch.object(Azure, "chamar", autospec=True) as enviar:
            enviar.return_value = Retorno(Uso(5, 1), final={"acao":"teste","referencias":[],"campos":[]})
            r = s.iniciar({"teste":True})
            resposta = s.autorizar(r["consentimento"])
            self.assertEqual(resposta["recibo"]["estado"], "CONCLUIDA")
            self.assertEqual(enviar.call_args.args[0].config.chave, self.dados["chave"])
        self.assertEqual(s.configurar({"remover":True})["implantacao"], "original")

    def test_python_basico_nao_segue_redirecionamento(self):
        with patch("crivoq.inteligencia.azure.find_spec", return_value=None), \
                patch("http.client.HTTPSConnection") as cliente:
            self.s.configurar(self.dados)
            previa = self.s.iniciar({"teste":True})
            cliente.assert_not_called()
            conexao = cliente.return_value
            conexao.getresponse.return_value.status = 307
            r = self.s.autorizar(previa["consentimento"])
            self.assertEqual(r["recibo"]["estado"], "HTTP")
            self.assertEqual(cliente.call_count, 1)
            self.assertEqual(cliente.call_args.args[0], "exemplo.services.ai.azure.com")
            self.assertEqual(conexao.request.call_args.args[:2], ("POST","/openai/v1/chat/completions"))
            self.assertEqual(conexao.request.call_args.kwargs["body"], bytes_json(previa["previa"]["corpo"]))
            conexao.close.assert_called_once()
