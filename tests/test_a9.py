"""Regressões de prévia de pesquisa."""
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from crivoq import Auditor
from crivoq.inteligencia import sessao
if __package__:
    from .simulador import Simulador
else:
    from simulador import Simulador


class Previa(TestCase):
    def test_corrigir_antes_da_consulta_sem_repetir_envio(self):
        with TemporaryDirectory() as pasta, patch.object(sessao.pesquisa, "consultar", return_value=[]) as web:
            app = Auditor(pasta, lean=False)
            s = sessao.Assistencia(app, Simulador()).abrir()
            p = s.iniciar(dict(texto="Pesquise sobre covariância"))
            chave = p["consentimento"]
            for termo in ("covariância?", "senha privada", "risco 123456"):
                with self.assertRaises(sessao.TermoInvalido):
                    s.pesquisar(chave, termo, "en", ["wiki"])
            web.assert_not_called()
            q = s.pesquisar(chave, "covariance", "en", ["wiki"])
            self.assertNotEqual(q["consentimento"], chave)
            self.assertEqual(q["recibo"]["chamadas"], 0)
            with self.assertRaisesRegex(ValueError, "consumido"):
                s.pesquisar(chave, "beta", "pt")
            s.cancelar()
            with self.assertRaisesRegex(ValueError, "consumido"):
                s.autorizar(q["consentimento"])
            web.assert_called_once_with("covariance", "en", simulado=True)
            self.assertFalse(app.diario.eventos())
