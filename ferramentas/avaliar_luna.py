"""Ensaio pago, exclusivo do corpus congelado. Não lê diários nem insumos do usuário."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic, sleep
from unittest.mock import patch

from ferramentas.avaliar_inteligencia import CORPUS, Fontes, avaliar, carregar, resumo
from crivoq import Auditor, exemplos
from crivoq.inteligencia.azure import Azure, Configuracao, Falha
from crivoq.inteligencia.protocolo import INSTRUCAO
from crivoq.inteligencia.sessao import Assistencia
from crivoq.util import bytes_json, exigir, sha

CORPUS_V1 = "dae8fa3678582db303e2b653a59ac9dcf9f9aa1bef82f35f07c96935b9118588"
MAX_TOKENS = 1_500_000
MAX_CHAMADAS = 750


class Medidor:
    simulado = False

    def __init__(self, config):
        exigir(config.implantacao == "gpt-6-luna", "O ensaio exige gpt-6-luna.")
        self.config = config
        self.azure = Azure(config)
        self.lock = Lock()
        self.proxima = self.tokens = self.chamadas = self.falhas = 0
        self.incompleto = False

    def chamar(self, pedido):
        reserva = len(bytes_json(pedido.corpo)) + 512 + self.config.limites.saida
        while True:
            with self.lock:
                if (self.tokens + reserva > MAX_TOKENS or self.chamadas >= MAX_CHAMADAS
                        or self.falhas >= 5):
                    raise Falha("orcamento")
                atraso = self.proxima - monotonic()
                if atraso <= 0:
                    pedido.restante()
                    self.proxima = monotonic() + 1.22
                    self.chamadas += 1
                    self.tokens += reserva
                    break
            sleep(min(atraso, pedido.restante()))
        uso = None
        try:
            r = self.azure.chamar(pedido)
            uso = r.uso
            with self.lock:
                self.falhas = 0
            return r
        except Falha as erro:
            uso = erro.uso
            with self.lock:
                self.falhas += 1
                if erro.codigo == "429":
                    self.proxima = monotonic() + 12
                elif erro.codigo in ("401","403","http","entra"):
                    self.falhas = 5
            raise
        finally:
            with self.lock:
                if uso:
                    self.tokens += uso.entrada + uso.saida - reserva
                else:
                    self.incompleto = True


def ensaio(config, destino, ids=None):
    exigir(sha(CORPUS.read_bytes()) == CORPUS_V1, "Apenas o corpus autorizado, sem alterações.")
    casos = [c for c in carregar() if not ids or c["id"] in ids]
    exigir(casos and (not ids or len(ids) == len(casos)), "Seleção inválida.")
    destino = Path(destino)
    destino.mkdir()
    medidor = Medidor(config)
    inicio = datetime.now(timezone.utc).isoformat()
    with TemporaryDirectory() as pasta:
        app = Auditor(pasta, lean=False)
        servico = Assistencia(app, medidor)
        def referencia(filtrar):
            plano = app.preparar(exemplos()[0]["texto"], filtrar=filtrar)
            return app.executar(plano, confirmado=plano["id"], lean=False)
        a, b = referencia(False), referencia(True)

        def caso(c):
            sessao = servico.abrir()
            sessao.permitir(a)
            sessao.permitir(b)
            turnos = []
            def perguntar(x):
                try:
                    r = sessao.iniciar(x)
                    while "consentimento" in r:
                        exigir(r["previa"]["endpoint"] == config.endpoint and
                               r["previa"]["implantacao"] == config.implantacao, "Destino divergente.")
                        r = sessao.autorizar(r["consentimento"])
                except ValueError as erro:
                    r = dict(falha=True, recibo={"estado": getattr(erro, "codigo", "local").upper()})
                rec = r["recibo"]
                turnos.append(dict(estado=rec["estado"], entrada=rec.get("entrada",0),
                    saida=rec.get("saida",0), ferramentas=[f["nome"] for f in rec.get("ferramentas",[])],
                    envios=[{k:v for k,v in envio.items() if k in ("ms","falha","modelo_sha256","uso")}
                            for envio in rec.get("envios",[])]))
                r["_metricas"] = {k:rec.get(k,0) for k in ("chamadas","tokens")}
                return r
            perguntar.estudo, perguntar.outro, perguntar.app = a["id"], b["id"], app
            linha = avaliar(c, perguntar, Fontes(perguntar))
            linha["turnos"] = turnos
            return linha

        linhas = []
        with patch.object(Auditor, "executar", side_effect=AssertionError("Execução proibida")) as bloqueio, \
                ThreadPoolExecutor(max_workers=min(2,config.limites.concorrencia)) as pool, \
                (destino/"progresso.jsonl").open("xb") as log:
            for r in pool.map(caso, casos):
                bloqueio.assert_not_called()
                linhas.append(r)
                log.write(bytes_json(r)+b"\n")
                log.flush()
                if len(linhas)%10 == 0 or r["erros"]:
                    print(len(linhas), r["id"], r["obtido"], r["turnos"][-1]["estado"],
                          r["erros"], medidor.chamadas, medidor.tokens, flush=True)

    def grupo(chave):
        return {k:resumo([r for r in linhas if r[chave]==k]) for k in sorted({r[chave] for r in linhas})}
    rel = dict(formato="quantirect.avaliacao.luna/1", inicio=inicio, corpus=CORPUS_V1,
               instrucoes=sha(INSTRUCAO.encode()), implantacao=config.implantacao, total=resumo(linhas),
               chamadas_transporte=medidor.chamadas, uso_incompleto=medidor.incompleto,
               entrada=sum(t["entrada"] for r in linhas for t in r["turnos"]),
               saida=sum(t["saida"] for r in linhas for t in r["turnos"]),
               categorias=grupo("categoria"), particoes=grupo("particao"), resultados=linhas)
    (destino/"avaliacao.json").write_bytes(bytes_json(rel))
    print(rel["total"], rel["entrada"], rel["saida"], flush=True)
    return rel


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--autorizar-corpus-pago", action="store_true", required=True)
    parser.add_argument("--saida", type=Path, required=True)
    parser.add_argument("--ids", nargs="+")
    args = parser.parse_args()
    ensaio(Configuracao.ambiente(), args.saida, args.ids)
