"""Controles de fronteira. Nenhuma chamada sai do processo."""
from concurrent.futures import ThreadPoolExecutor
import tempfile
import threading
import unittest
from dataclasses import replace
from unittest.mock import patch

from crivoq import Auditor
from crivoq.inteligencia.azure import Configuracao, Falha, Limites, Retorno, Uso, interpretar
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import bytes_json


class Protecoes(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.app = Auditor(tmp.name)
        self.saidas = []
        self.chamadas = []
        self.servico = Assistencia(self.app, self)
        self.s = self.servico.abrir()

    config = Configuracao("https://exemplo.openai.azure.com/openai/v1/", "teste", "entra", Limites())
    simulado = True

    def chamar(self, pedido):
        self.chamadas.append(pedido.corpo)
        return self.saidas.pop(0)

    def iniciar(self, **x):
        return self.s.iniciar(x or {"texto":"Quais bases de dados estão disponíveis?"})

    def test_endpoints_e_segredos(self):
        for url in ["", "https://api.openai.com/v1/", "https://x.openai.azure.com.evil/openai/v1/",
                    "http://x.openai.azure.com/openai/v1/", "https://user@x.openai.azure.com/openai/v1/",
                    "https://x.openai.azure.com/openai/v1/?key=sim", "https://127.0.0.1/openai/v1/"]:
            with self.assertRaises(ValueError):
                replace(self.config, endpoint=url)
        for texto in ["Use api-key: abc", r"leia C:\privado\dados.csv", "Bearer TOKEN",
                      "consulte /home/foo/dados.csv", "email fulano@teste.org"]:
            with self.assertRaises(ValueError):
                self.iniciar(texto=texto)
        self.assertEqual([], self.chamadas)

    def test_permissoes_revogacao_e_replay(self):
        a = self.iniciar()
        for sessao, chave in [(self.s, "errada"), (self.servico.abrir(), a["consentimento"])]:
            with self.assertRaises(ValueError):
                sessao.autorizar(chave)
        self.s.cancelar()
        with self.assertRaises(ValueError):
            self.s.autorizar(a["consentimento"])
        with self.assertRaises(ValueError):
            self.iniciar(id="a"*64, texto="Quanto rendeu?")
        self.assertEqual([], self.chamadas)

    def test_ferramentas_e_citacoes(self):
        for nome, args in [("executar", {}), ("inspect_session", {"id":"0"*64}),
                           ("search_datasets", {"confirmado":True}), ("__import__", {})]:
            aviso = self.iniciar()
            self.saidas.append(Retorno(Uso(40, 20), nome, args, "call_1"))
            self.assertIn("falha", self.s.autorizar(aviso["consentimento"]))
        self.assertFalse(self.app.historico())
        aviso = self.iniciar()
        self.saidas.append(Retorno(Uso(40, 20), final={"acao":"responder","referencias":["inventado"],"campos":[]}))
        self.assertIn("falha", self.s.autorizar(aviso["consentimento"]))

    def test_sem_orcamento(self):
        self.config = replace(self.config, limites=replace(self.config.limites, tokens=100))
        self.s = Assistencia(self.app, self).abrir()
        self.assertIn("falha", self.iniciar())
        self.assertFalse(self.chamadas)

    def test_sem_dados_validos(self):
        for raw in [b"{}", b"{", b'{"choices":[]}', b'{"choices":[],"choices":[]}', b'0'*70000]:
            with self.assertRaises(ValueError):
                interpretar(raw)

    def test_cancelamento_em_voo(self):
        inicio, fim = threading.Event(), threading.Event()
        def lento(p):
            inicio.set()
            fim.wait(4)
            return Retorno(Uso(40,20), "search_datasets", {}, "call_a")
        aviso = self.iniciar()
        with patch.object(self, "chamar", lento):
            resp = []
            th = threading.Thread(target=lambda: resp.append(self.s.autorizar(aviso["consentimento"])))
            th.start()
            self.assertTrue(inicio.wait(2))
            self.s.cancelar()
            fim.set()
            th.join(3)
        self.assertIn("falha", resp[0])
        self.assertNotIn("consentimento", resp[0])

    def test_duas_confirmacoes_e_edicao(self):
        r = self.s.local(dict(texto="Teste Momentum em ações.",dois=True))
        pl = r["plano"]
        outra = self.servico.abrir()
        with self.assertRaises(ValueError):
            outra.consumir(pl["id"])
        correcao = dict(texto="Mantenha o resto, mas altere o limite para 35%.",
                        contexto=r["proposta"]["id"])
        with self.assertRaises(ValueError):
            outra.local(correcao)
        atual = self.s.local(correcao)["plano"]
        self.assertEqual(atual["dados"],pl["dados"])
        with self.assertRaises(ValueError):
            self.s.consumir(pl["id"])
        def confirmar(_):
            try:
                self.s.consumir(atual["id"])
                return 1
            except ValueError:
                return 0
        with ThreadPoolExecutor(2) as grupo:
            self.assertEqual(sum(grupo.map(confirmar,range(2))),1)

    def test_escopo_novo_e_chamada_repetida(self):
        chamada = Retorno(Uso(38,8),"search_datasets",{"alvo":"catalogo"},"call_teste")
        self.saidas.extend([chamada,chamada])
        a = self.iniciar()["consentimento"]
        b = self.s.autorizar(a)
        self.assertEqual(len(self.chamadas),1)
        self.assertTrue(b["previa"]["resultados"])
        with self.assertRaises(ValueError):
            self.s.autorizar(a)
        self.assertIn("falha",self.s.autorizar(b["consentimento"]))
        self.assertEqual(len(self.chamadas),2)

    def test_recusa_truncamento_e_chamadas_paralelas(self):
        for motivo, extra, codigo in (
            ("length",{},"truncada"), ("stop",{"refusal":"x"},"recusa"),
            ("content_filter",{},"recusa"),("tool_calls",{"tool_calls":[{},{}]},"formato"),
            ("stop",{"content":"{invalido"},"formato")):
            raw=bytes_json(dict(choices=[dict(finish_reason=motivo,message=dict(role="assistant",**extra))],
                                usage=dict(prompt_tokens=5,completion_tokens=1,total_tokens=6)))
            with self.assertRaises(Falha) as erro:
                interpretar(raw)
            self.assertEqual(erro.exception.codigo,codigo)

    def test_falhas_sem_reenvio_e_sem_segredos(self):
        for codigo in ("401","403","5xx","http","rede","tempo","sdk","entra","429"):
            a = self.iniciar()
            with patch.object(self,"chamar",side_effect=Falha(codigo)) as chamar:
                b = self.s.autorizar(a["consentimento"])
                if codigo=="429":
                    self.assertIn("429",b["aviso"])
                    self.assertEqual(chamar.call_count,1)
                    b = self.s.autorizar(b["consentimento"])
                self.assertIn("falha",b)
                self.assertEqual(chamar.call_count,2 if codigo=="429" else 1)
        a = self.iniciar()
        with patch.object(self,"chamar",side_effect=OSError("SEGREDO_DE_TESTE")):
            b = self.s.autorizar(a["consentimento"])
        self.assertNotIn("SEGREDO_DE_TESTE",str(b))
        recibos = self.app.diario.arquivo.with_name("assistencia.jsonl").read_text(encoding="utf8")
        self.assertNotIn("SEGREDO_DE_TESTE",recibos)
        self.assertNotIn("Quais bases",recibos)

    def test_alteracao_de_unidade_e_autorizacao_injetada(self):
        for alteracao in ("unidade","confirmar"):
            a = self.iniciar(texto="Teste Ciclo em LTN com custo de 4 pb.")
            args = dict(alvo="pedido",campos=a["previa"]["envio"]["leitura"])
            if alteracao=="unidade":
                args["campos"][-1]["valor"]="custo de 4%"
            else:
                args["confirmado"]="a"*64
            self.saidas.append(Retorno(Uso(50,20),"prepare_backtest",args,"call_1"))
            self.assertIn("falha",self.s.autorizar(a["consentimento"]))
        self.assertEqual(self.app.diario.eventos(),[])

    def test_limite_simultaneo_e_preco(self):
        self.config=replace(self.config,limites=Limites(preco=500000,teto=1))
        self.s=Assistencia(self.app,self).abrir()
        self.assertIn("falha",self.iniciar())
        for _ in range(self.servico.limites.concorrencia):
            self.servico.vagas.acquire()
        self.s=self.servico.abrir()
        r=self.s.autorizar(self.iniciar()["consentimento"])
        self.assertEqual(r["recibo"]["estado"],"OCUPADO")
        self.assertEqual(self.chamadas,[])

    def test_revisao_substituida_e_vencimento(self):
        a = self.iniciar()
        b = self.iniciar(texto="Teste Ciclo em LTN.")
        with self.assertRaises(ValueError):
            self.s.autorizar(a["consentimento"])
        self.s.atual.ate=0
        self.assertIn("falha",self.s.autorizar(b["consentimento"]))
        self.assertFalse(self.chamadas)
        self.assertIsNone(self.s.plano)

    def test_pergunta_intradiaria_nao_vira_fechamento(self):
        p = self.app.preparar("Explore o caso ITR da CVM com lucro trimestral acima de 400 milhões.")
        e = self.app.executar(p, confirmado=p["id"], lean=False)
        self.s.permitir(e)
        for hora in ("08:30", "14h", "11 horas", "meio-dia", "antes da abertura"):
            r = self.s.local(dict(id=e["id"], texto=f"Qual o lucro disponível em 06/08/2025 às {hora}?"))
            self.assertEqual(r["referencias"], [])
            self.assertIn("AsOf Lab", r["resposta"])

    def test_troca_de_estudo_e_autorizacao_asof(self):
        plano = self.app.preparar("Teste Momentum em ações.")
        e = self.app.executar(plano, confirmado=plano["id"], lean=False)
        a = self.iniciar()
        self.s.permitir(e)
        with self.assertRaises(ValueError):
            self.s.autorizar(a["consentimento"])
        self.assertFalse(self.chamadas)
        with self.assertRaises(ValueError):
            self.s.consumir_asof(e["id"], "x")
        self.s.revisar_asof(e["id"], "x")
        with self.assertRaises(ValueError):
            self.servico.abrir().consumir_asof(e["id"],"x")
        self.s.consumir_asof(e["id"], "x")
        with self.assertRaises(ValueError):
            self.s.consumir_asof(e["id"], "x")

    def test_chave_em_argumento_local_nao_persiste(self):
        self.config = replace(self.config,auth="chave",chave="valor-sintetico-teste")
        self.s = Assistencia(self.app, self).abrir()
        with self.assertRaises(ValueError):
            self.s.local(dict(texto="Teste "+self.config.chave))
        self.assertFalse(self.app.diario.eventos())
