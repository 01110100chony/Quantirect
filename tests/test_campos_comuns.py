import unittest
from copy import deepcopy
from test_dados import legado
from crivoq.memoria import comparar


class CamposComuns(unittest.TestCase):
    def test_formatos_e_ausencias(self):
        a,b=legado("a_ciclo"),legado("b_ciclo")
        x=comparar(a,b)
        self.assertTrue(x["comuns_iguais"],x["camadas"])
        self.assertEqual(x["comuns"],1760)
        self.assertEqual(x["economicas"],0)
        self.assertGreater(x["estruturais"],0)
        self.assertFalse(x["equivalencia_integral"])
        self.assertFalse(comparar(b,b)["equivalencia_integral"])
        novo=deepcopy(b)
        del novo["saldos"][12]["nav_cent"]
        novo["saldos"][12]["caixa_cent"]+=1
        dif=comparar(b,novo)
        self.assertFalse(dif["comuns_iguais"])
        self.assertEqual(dif["camadas"]["saldos"]["primeira"]["campo"],"caixa_cent")
        self.assertIn(dict(camada="saldos",dia=novo["saldos"][12]["dia"],seq=1,campo="nav_cent",
                           lado="depois"),dif["lacunas"])
