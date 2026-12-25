"""Regressões 0.3.2. Verificar também quando os mesmos objetos voltam na repetição."""
import os
import json
import sys
import subprocess
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import crivoq as c
from crivoq import contratos, estudo, fontes, memoria, arquivo
from crivoq.util import sha


class Vínculo(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.a = c.Auditor(self.d, lean=False)

    def teto(self, n):
        q = self.a.propor(c.exemplos()[11]["texto"])
        return self.a.preparar(self.a.propor(f"{n}% e saldo em caixa",q),simbolos=["SIMA3","SIMB3"])

    def rodar(self, p, **kw):
        return self.a.executar(p, confirmado=p["id"], **kw)

    def test_motor_material(self):
        p = self.teto(35)
        self.assertEqual(p["motor"],contratos.motor())
        for nome in ("motor.py","Livro.lean","Metricas.lean","engine.py","Replay.lean.in","replay.py"):
            original = Path.read_bytes
            def mudanca(f):
                return original(f) + (b" " if f.name==nome else b"")
            with patch.object(Path,"read_bytes",mudanca):
                self.assertNotEqual(p["motor"],contratos.motor(),nome)
                with self.assertRaisesRegex(ValueError,"mudaram|motor"):
                    self.rodar(p)
        with patch.object(Path,"read_bytes",lambda f:original(f)+(b" " if f.name in ("pagina.py","app.js") else b"")):
            self.assertEqual(p["motor"],contratos.motor())

    def test_sem_lean_estrito(self):
        x=self.rodar(self.teto(35))
        self.assertEqual(x["lean"]["estado"],"NAO_EXECUTADO")
        self.assertEqual(x["controles"]["referencia"]["estado"],"PASSOU")
        self.assertFalse(self.a.reproduzir(x,estrito=True)["integral"])
        self.assertTrue(self.a.reproduzir(x)["mesmo_id"])

    def test_falso_sucesso(self):
        p=self.teto(35)
        with patch.object(estudo,"_lean",return_value=dict(estado="PASSOU",passos={},detalhe="ok")) as troca:
            e=self.rodar(p,lean=True)
            self.assertEqual(troca.call_count,1)
            self.assertEqual(e["lean"]["estado"],"FALHOU")
            self.assertIn("atestado",e["lean"]["detalhe"].lower())
            self.assertEqual(c.reabrir(c.exportar(e))["conclusao"],"DIVERGENTE")
            self.assertFalse(self.a.reproduzir(e["id"],lean=True,estrito=True)["integral"])

    @unittest.skipUnless(os.getenv('CRIVO_TESTAR_LEAN')=='1','Lean explícito')
    def test_trocas_repetidas_e_por_etapa(self):
        p,q=self.teto(35),self.teto(40)
        x,y=[self.rodar(z,lean=True) for z in (p,q)]
        for e,final in [(x,9345613),(y,9232718)]:
            self.assertEqual(e['resumo']['final_cent'],final)
            self.assertEqual(e["garantias"]["estado"],"PASSOU",e["garantias"])
            self.assertEqual((e['resumo']['sessoes'],e['resumo']['negocios']),(320,9))
        for nome in [None,*x["lean"]["passos"]]:
            falsa=deepcopy(y["lean"] if nome is None else x["lean"])
            if nome:
                falsa["passos"][nome]=y["lean"]["passos"][nome]
            with patch.object(estudo,"_lean",return_value=falsa) as troca:
                z=self.rodar(p,lean=True)
                self.assertEqual(c.reabrir(c.exportar(z))["lean"]["estado"],"FALHOU",nome)
                self.assertFalse(self.a.reproduzir(z["id"],lean=True,estrito=True)["integral"])
                self.assertEqual(troca.call_count,2)
            adulterado=deepcopy(x)
            adulterado["lean"]=falsa
            with self.assertRaises(ValueError):
                arquivo.checar(contratos.selar(adulterado))
        for nome in ['metricas','ordens']:
            alterado=deepcopy(x)
            alterado["garantias"][nome]=y["garantias"][nome]
            with self.assertRaises(ValueError):
                c.checar(contratos.selar(alterado))

    @unittest.skipUnless(os.getenv("CRIVO_TESTAR_LEAN")=="1","Lean explícito")
    def test_revisao_distinta_e_eventos(self):
        self.a=c.Auditor(self.d,autor=("a01","José Dias"),executor=("e02","Ana Souza"))
        e=self.rodar(self.a.preparar(c.exemplos()[0]["texto"]))
        i=e["id"]
        self.assertTrue(self.a.reproduzir(i,estrito=True)["integral"])
        m="Conferência com séries originais do período."
        self.a.diario.registrar("ORIGEM_CONFERIDA","a"*64,recibo=c.recibo(e)["id"],responsavel="outro")
        self.a.diario.registrar("ORIGEM_CONFERIDA",i,recibo="f"*64,responsavel="outro")
        with self.assertRaises(ValueError):
            self.a.aceitar_historico(i,("r04","Bruno"),m)
        self.a.revisar_origem(i,("o03","Maria"),m)
        for pessoa in [("A01","Outro"),("e02","Outro"),("O03","Outro"),("a\u200b00","Outro"),
                       ("r04"," Ana   Souza "),("r04","JOSE\u0301 DIAS"),("r04","Maria")]:
            with self.subTest(pessoa=pessoa), self.assertRaises(ValueError):
                self.a.aceitar_historico(i,pessoa,m)
        self.a.aceitar_historico(i,("r04","Bruno"),m)
        self.assertEqual(self.a.diario.eventos()[0]["responsavel_id"],"r04")
