"""Exercita o adaptador instalado com o extra azure e sem rede ou conta."""
from contextlib import contextmanager
import ssl
from tempfile import TemporaryDirectory
from threading import Event
from time import monotonic
from unittest import TestCase, main
from unittest.mock import patch

from azure.identity import DefaultAzureCredential
import httpx

from crivoq import Auditor
from crivoq.inteligencia.azure import Azure, Configuracao, Falha, Limites, Pedido
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import bytes_json, ler

ENDPOINT = "https://exemplo.openai.azure.com/openai/v1/"
MARCADOR = "valor-ficticio-exclusivo-do-transporte"
CLIENTE = httpx.Client


@contextmanager
def interceptar(responder):
    def cliente(**opcoes):
        if (opcoes.get("follow_redirects") is not False or opcoes.get("trust_env") is not False
                or not isinstance(opcoes.get("verify"), ssl.SSLContext)
                or opcoes["verify"].verify_mode != ssl.CERT_REQUIRED
                or not opcoes["verify"].check_hostname):
            raise AssertionError("Política de transporte divergente")
        return CLIENTE(transport=httpx.MockTransport(responder), **opcoes)

    with patch("socket.getaddrinfo") as dns, patch("socket.socket.connect") as conectar, \
            patch("httpx.Client", side_effect=cliente):
        yield
        dns.assert_not_called()
        conectar.assert_not_called()


def sucesso():
    return httpx.Response(200, json={
        "model": "exemplo-1",
        "choices": [{"finish_reason": "stop", "message": {
            "role": "assistant", "content": '{"acao":"teste","referencias":[],"campos":[]}'}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 12, "total_tokens": 112},
    })


class Transporte(TestCase):
    def setUp(self):
        self.azure = Azure(Configuracao(ENDPOINT, "gpt-6-luna", "chave", Limites(), MARCADOR))

    def test_corpo_idêntico_à_previa_e_credencial_fora_do_recibo(self):
        with TemporaryDirectory() as pasta:
            servico = Assistencia(Auditor(pasta, lean=False), self.azure)
            s = servico.abrir()
            envios = []

            def responder(req):
                envios.append(req)
                return sucesso()

            with interceptar(responder):
                q = s.iniciar({"teste": True})
                self.assertFalse(envios)
                r = s.autorizar(q["consentimento"])
            self.assertEqual(r["recibo"]["estado"], "CONCLUIDA")
            self.assertEqual(r["recibo"]["tokens"], 112)
            req, = envios
            self.assertEqual(req.method, "POST")
            self.assertEqual(str(req.url), ENDPOINT + "chat/completions")
            self.assertEqual(req.content, bytes_json(q["previa"]["corpo"]))
            self.assertEqual(req.headers["api-key"], MARCADOR)
            self.assertNotIn("authorization", req.headers)
            self.assertEqual(ler(req.content)["reasoning_effort"], "none")
            recibo = servico.app.diario.arquivo.with_name("assistencia.jsonl").read_bytes()
            self.assertEqual(ler(recibo), r["recibo"])
            for parte in (req.content, recibo, bytes_json(q), bytes_json(servico.status()), bytes_json(r)):
                self.assertNotIn(MARCADOR.encode(), parte)

    def test_escopo_entra(self):
        config = Configuracao("https://exemplo.services.ai.azure.com/openai/v1/", "exemplo", "entra", Limites())
        pedidos = []

        def responder(req):
            pedidos.append(req)
            return sucesso()

        with interceptar(responder), patch("azure.identity.DefaultAzureCredential",
                                           autospec=DefaultAzureCredential) as credencial:
            token = credencial.return_value.__enter__.return_value.get_token
            token.return_value.token = MARCADOR
            Azure(config).chamar(Pedido({}, monotonic() + 30, Event()))
            token.assert_called_once_with("https://ai.azure.com/.default")
            req, = pedidos
            self.assertEqual(str(req.url), config.endpoint + "chat/completions")
            self.assertEqual(req.headers["authorization"], "Bearer " + MARCADOR)
            self.assertNotIn("api-key", req.headers)
            token.side_effect = RuntimeError(MARCADOR)
            with self.assertRaises(Falha) as falha:
                Azure(config).chamar(Pedido({}, monotonic() + 30, Event()))
            self.assertEqual(falha.exception.codigo, "entra")
            self.assertNotIn(MARCADOR, str(falha.exception))
            self.assertEqual(len(pedidos), 1)

    def test_uma_requisicao_sem_redirecionamento_nem_repeticao(self):
        for status, codigo in [(307, "http"), (401, "401"), (403, "403"), (429, "429"),
                               (503, "5xx"), (200, "truncada"), (None, "tempo")]:
            with self.subTest(status=status):
                urls = []

                def responder(req):
                    urls.append(str(req.url))
                    if status is None:
                        raise httpx.ReadTimeout(MARCADOR)
                    return httpx.Response(status, headers={"Location": "https://example.org/"},
                                          content=MARCADOR.encode() * 2000)

                with interceptar(responder), self.assertRaises(Falha) as falha:
                    self.azure.chamar(Pedido({}, monotonic() + 30, Event()))
                self.assertEqual(falha.exception.codigo, codigo)
                self.assertNotIn(MARCADOR, str(falha.exception))
                self.assertEqual(urls, [ENDPOINT + "chat/completions"])


if __name__ == "__main__":
    main()
