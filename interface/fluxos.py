"""Conduz A1, A2 e A3 a partir da interface, no lugar dos drivers de terminal.

As arquiteturas não mudam: a A2 avança pelas funções de etapa de agents/a2_react
e a A3 pausa nos `interrupt()` do grafo, exatamente como nos cli_*.py. Aqui só
se troca o input() do terminal por uma resposta vinda da tela, e se mede o tempo
e o custo de cada etapa para a linha do tempo.

Pesquisa salva: os 12 temas da rodada exploratória têm o relatório de pesquisa
congelado (experimentos/dados/exploratorio_roteiros_pt.json). Usá-lo pula o
Tavily, como o --pesquisa da cli_a3 e o script 37 fazem.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

from core import rastro
from interface import autoidentificacao, orcamento

RAIZ = Path(__file__).resolve().parent.parent

MSG_BUSCA = ("A busca na web está indisponível no momento. Escolha uma pesquisa salva em \"Pesquisa de partida\" "
             "ou use a A1, que não pesquisa.")


USOS_BUSCA: list[str] = []  # motor de cada busca feita pela interface, em ordem (registro de execução)


class BuscaIndisponivel(BaseException):
    """28/11: a busca web falhou (ex.: cota da Tavily esgotada). Herda de BaseException de propósito:
    core/tools.py devolve erros de ferramenta como texto ao modelo (except Exception), e o modelo seguiria
    gastando chamadas sem fonte nenhuma. Na interface, a geração para aqui, antes da próxima chamada."""


def _busca_da_interface():
    from core import tools
    original = tools.DISPATCH["tavily_search"]
    if getattr(original, "_interface", False):
        return

    def busca(*a, **kw):
        # 28/11: Tavily primeiro; se falhar (cota, erro), a busca de reserva do OpenRouter que já existe em
        # core/tools.py (_busca_openrouter: motor Parallel, ~US$ 0,001 por busca), no mesmo formato de saída.
        try:
            saida = original(*a, **kw)
            USOS_BUSCA.append("Tavily")
            return saida
        except Exception:
            pass
        try:
            saida = tools._busca_openrouter(*a, **kw)
            USOS_BUSCA.append("reserva (OpenRouter, Parallel)")
            return saida
        except Exception as e:
            raise BuscaIndisponivel(str(e)) from None
    busca._interface = True
    tools.DISPATCH["tavily_search"] = busca
PESQUISAS = RAIZ / "experimentos" / "dados" / "exploratorio_roteiros_pt.json"
ETAPAS = {"pesquisa": "Pesquisa", "criadores": "Criadores", "criador": "Criador", "ganchos": "Ganchos",
          "gancho": "Gancho", "roteiro": "Roteiro", "geracao": "Geração"}


# 24/10: pesquisas que as pessoas salvam pela tela, para servir de pesquisa pronta. Ficam fora da base dos testes
# (PESQUISAS), num arquivo próprio, com quem salvou.
SALVAS_TELA = RAIZ / "results" / "pesquisas_interface.json"
_trava_salvas = threading.Lock()


def _salvas_tela() -> dict:
    return json.loads(SALVAS_TELA.read_text(encoding="utf-8")) if SALVAS_TELA.exists() else {}


def pesquisas_salvas() -> dict[str, dict]:
    temas = json.loads(PESQUISAS.read_text(encoding="utf-8"))["temas"] if PESQUISAS.exists() else {}
    out = {k: {"tema": v["tema"], "pesquisa": v["pesquisa"], "criador_origem": k.split(":")[0], "autor": ""}
           for k, v in temas.items()}
    out.update({k: {"tema": v["tema"], "pesquisa": v["pesquisa"], "criador_origem": "", "autor": v.get("autor", "")}
                for k, v in _salvas_tela().items()})
    return out


def salvar_pesquisa(tema: str, pesquisa: str, autor: str) -> str:
    """Guarda uma pesquisa feita na tela como pesquisa pronta. A mesma pesquisa salva de novo não duplica."""
    with _trava_salvas:
        d = _salvas_tela()
        for k, v in d.items():
            if v["pesquisa"] == pesquisa:
                return k
        chave = f"tela:{uuid.uuid4().hex[:10]}"
        d[chave] = {"tema": tema.strip(), "pesquisa": pesquisa, "autor": autor,
                    "salva_em": time.strftime("%Y-%m-%d %H:%M")}
        SALVAS_TELA.parent.mkdir(parents=True, exist_ok=True)
        SALVAS_TELA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return chave


class Execucao:
    def __init__(self, arquitetura: str, tema: str, criador: str | None, n_exemplos: int | None,
                 pesquisa_salva: str | None):
        from core.session import Session
        self.id = uuid.uuid4().hex[:12]
        self.arquitetura = arquitetura
        self.session = Session(architecture=arquitetura, language="pt", topic=tema)
        self.criador_pedido = criador
        self.n_exemplos = n_exemplos
        self.pesquisa_salva = pesquisa_salva
        self.pendente: dict | None = None
        self.status = "rodando"
        self.erro = ""
        self.linha: list[dict] = []
        self.arquivo = ""
        self.grafo = None
        self.config = None
        self.trava = threading.Lock()
        self._opcoes_criador: list[str] = []

    # ------------------------------------------------------------- medição ---
    def _etapa(self, nome: str, fn, *a, **kw):
        orcamento.exigir()
        m = self.session.metrics
        antes, busca_antes, t0 = m.cost_usd, m.web_cost_usd, time.time()
        n_buscas = len(USOS_BUSCA)
        try:
            return fn(*a, **kw)
        finally:
            custo = max(m.cost_usd - antes, 0.0)
            busca = max(m.web_cost_usd - busca_antes, 0.0)  # busca web cobrada pelo OpenRouter
            orcamento.registrar(custo, "geracao")
            orcamento.registrar(busca, "busca")
            self.linha.append({"etapa": nome, "segundos": round(time.time() - t0, 1),
                               "custo_usd": round(custo + busca, 5), "busca_usd": round(busca, 5),
                               **({"motor_busca": sorted(set(USOS_BUSCA[n_buscas:]))} if USOS_BUSCA[n_buscas:] else {})})

    def _fim(self):
        from core.repo import JsonRepo
        s = self.session
        self.status = "bloqueado" if s.stage == "blocked" else "pronto"
        self.pendente = None
        t = s.to_dict()
        t["metrics"]["cost_usd"] = s.metrics.cost_usd
        t["origem"] = "interface"
        t["linha_do_tempo"] = self.linha
        self.arquivo = JsonRepo(str(RAIZ / "results")).store(t)

    # ------------------------------------------------------------ início ---
    def iniciar(self):
        with self.trava:
            try:
                _busca_da_interface()
                getattr(self, f"_iniciar_{self.arquitetura.lower()}")()
            except BuscaIndisponivel:
                self.status, self.erro = "erro", MSG_BUSCA
            except orcamento.TetoAtingido as e:
                self.status, self.erro = "erro", str(e)
            except Exception as e:  # a tela mostra a falha em vez de travar
                self.status, self.erro = "erro", f"{type(e).__name__}: {e}"
        return self.estado()

    def responder(self, resposta: str):
        with self.trava:
            if self.status != "aguardando":
                return self.estado()
            self.status = "rodando"
            try:
                getattr(self, f"_responder_{self.arquitetura.lower()}")(resposta)
            except BuscaIndisponivel:
                self.status, self.erro = "erro", MSG_BUSCA
            except orcamento.TetoAtingido as e:
                self.status, self.erro = "aguardando", str(e)
            except Exception as e:
                self.status, self.erro = "erro", f"{type(e).__name__}: {e}"
        return self.estado()

    # ------------------------------------------------------------------ A1 ---
    def _iniciar_a1(self):
        from agents import a1_fewshot
        self._etapa("geracao", a1_fewshot.generate_script, self.session, self.session.topic,
                    self.criador_pedido, n_shots=self.n_exemplos)
        self._fim()

    # ------------------------------------------------------------------ A2 ---
    def _iniciar_a2(self):
        from agents import a2_react
        from core.prompting import language_name
        s = self.session
        if self.pesquisa_salva:
            p = pesquisas_salvas()[self.pesquisa_salva]["pesquisa"]
            a2_react._init_messages(s)
            s.messages.append({"role": "user", "content": (
                f"ETAPA 1 — SÓ PESQUISA. Tema: '{s.topic}'. Use tavily_search quantas vezes precisar e "
                f"apresente o relatório final em markdown, com os links das fontes, em {language_name()}. "
                f"Não liste criadores e não escreva ganchos nem roteiro. Pare depois do relatório.")})
            s.messages.append({"role": "assistant", "content": p})
            s.research_report, s.stage = p, "research"
            self.linha.append({"etapa": "pesquisa", "segundos": 0.0, "custo_usd": 0.0, "salva": True})
        else:
            self._etapa("pesquisa", a2_react.step_research, s, s.topic)
        if s.stage == "blocked":
            return self._fim()
        self._pedir("pesquisa", "Pesquisa concluída", conteudo=s.research_report,
                    pergunta="Ajustes na pesquisa? Deixe vazio para aprovar.")

    def _responder_a2(self, resposta: str):
        from agents import a2_react
        s, tipo = self.session, self.pendente["tipo"]
        if tipo == "pesquisa":
            if resposta.strip():  # 24/10: a revisão volta à confirmação, em vez de seguir sem ser mostrada
                self._etapa("pesquisa revisada", a2_react.step_confirm_research, s, resposta.strip())
                return self._pedir("pesquisa", "Pesquisa revisada", conteudo=s.research_report,
                                   pergunta="Ajustes na pesquisa? Deixe vazio para aprovar.")
            self._etapa("pesquisa aprovada", a2_react.step_confirm_research, s, None)
            opcoes = self._etapa("criadores", a2_react.step_list_creators, s)
            self._pedir("criador", "Criadores disponíveis", opcoes=opcoes, pergunta="Escolha o criador")
        elif tipo == "criador":
            nome = self._criador_da_resposta(resposta, s.available_creators)
            if not nome:
                return self._pedir("criador", "Criadores disponíveis", opcoes=s.available_creators,
                                   pergunta="Escolha o criador", aviso="Resposta não corresponde a nenhum criador.")
            a2_react.step_pick_creator(s, nome)
            ganchos = self._etapa("ganchos", a2_react.step_hooks, s)
            self._pedir("gancho", "Ganchos propostos", opcoes=ganchos, pergunta="Escolha o gancho")
        elif tipo == "gancho":
            try:
                i = int(resposta)
                assert 1 <= i <= len(s.hooks)
            except (ValueError, AssertionError):
                return self._pedir("gancho", "Ganchos propostos", opcoes=s.hooks, pergunta="Escolha o gancho",
                                   aviso="Número fora da lista.")
            self._etapa("roteiro", a2_react.step_write, s, i)
            self._fim()

    # ------------------------------------------------------------------ A3 ---
    def _iniciar_a3(self):
        from agents import a3_supervisor as a3
        s = self.session
        barrado = a3.barrar_pedido(s, s.topic)
        if barrado:
            s.final_script = barrado
            return self._fim()
        if self.pesquisa_salva:
            s.research_report = pesquisas_salvas()[self.pesquisa_salva]["pesquisa"]
            s.stage = "research_confirmed"
            self.linha.append({"etapa": "pesquisa", "segundos": 0.0, "custo_usd": 0.0, "salva": True})
        self.grafo = a3.construir(s, com_estilo=True)
        self.config = {"configurable": {"thread_id": s.session_id}, "recursion_limit": 60}
        estado = self._etapa(self._proxima_a3(), self.grafo.invoke, {"proximo": ""}, config=self.config)
        self._depois_a3(estado)

    def _responder_a3(self, resposta: str):
        from langgraph.types import Command
        if (self.pendente or {}).get("tipo") == "criador":
            resposta = self._criador_da_resposta(resposta, self._opcoes_criador) or resposta
        etapa = "pesquisa revisada" if (self.pendente or {}).get("tipo") == "pesquisa" and resposta.strip() \
            else self._proxima_a3()
        estado = self._etapa(etapa, self.grafo.invoke, Command(resume=resposta), config=self.config)
        self._depois_a3(estado)

    def _proxima_a3(self) -> str:
        """Nome da etapa que o próximo invoke vai rodar, pelo checkpoint em que o grafo parou."""
        anterior = (self.pendente or {}).get("tipo")
        if anterior is None:
            return "criadores" if self.session.research_report else "pesquisa"
        return {"pesquisa": "criadores", "criador": "ganchos", "gancho": "roteiro"}.get(anterior, anterior)

    def _depois_a3(self, estado: dict):
        if "__interrupt__" in estado:
            p = estado["__interrupt__"][0].value
            return self._pedir(p.get("checkpoint", "?"), p.get("titulo", ""), conteudo=p.get("conteudo", ""),
                               opcoes=p.get("opcoes"), pergunta=p.get("pergunta", ""), aviso=p.get("aviso", ""))
        self._fim()

    # ---------------------------------------------------------------- estado ---
    def _criador_da_resposta(self, resposta: str, opcoes: list[str]) -> str:
        """27/11: o criador é o da direção criativa do começo ao fim; a confirmação não troca o criador."""
        if self.criador_pedido:
            return _resolver(self.criador_pedido, opcoes) or self.criador_pedido
        return _resolver(resposta, opcoes)

    def _pedir(self, tipo, titulo, conteudo="", opcoes=None, pergunta="", aviso=""):
        if tipo == "criador":
            self._opcoes_criador = list(opcoes or [])
            if self.criador_pedido:  # mostra só o criador escolhido na direção criativa
                opcoes = [_resolver(self.criador_pedido, self._opcoes_criador) or self.criador_pedido]
                pergunta = "É o criador escolhido na direção criativa; a confirmação não troca o criador"
        self.pendente = {"tipo": tipo, "titulo": titulo, "conteudo": conteudo, "opcoes": list(opcoes or []),
                         "pergunta": pergunta, "aviso": aviso}
        self.status = "aguardando"

    def estado(self) -> dict:
        s, m = self.session, self.session.metrics
        desvios = [d for d in s.supervisor_log if d.get("proposto") != d.get("aceito")]
        # salvaguarda da interface: tira do roteiro entregue a frase em que ele se apresenta como o criador
        # ou o canal (o arquivo salvo em results/ guarda o texto original; as arquiteturas não mudam)
        roteiro, removidas = ((s.final_script, []) if self.status == "bloqueado"
                              else autoidentificacao.filtrar(s.final_script))
        return {
            "id": self.id, "arquitetura": self.arquitetura, "tema": s.topic, "status": self.status,
            "erro": self.erro, "checkpoint": self.pendente,
            "criador": s.chosen_creator or self.criador_pedido or "", "gancho": s.chosen_hook,
            "roteiro": roteiro, "autoidentificacao": removidas, "aviso_autoidentificacao": autoidentificacao.aviso(removidas),
            "pesquisa": s.research_report, "pesquisa_salva": bool(self.pesquisa_salva),
            "regime": s.shot_regime, "n_exemplos": self.n_exemplos, "ficha_estilo": s.style_notes,
            "supervisor": {"rota": [d.get("aceito") for d in s.supervisor_log], "desvios": len(desvios)},
            "metricas": {"chamadas": m.n_llm_calls, "tokens_entrada": m.prompt_tokens,
                         "tokens_saida": m.completion_tokens, "custo_usd": m.cost_usd + m.web_cost_usd,
                         "custo_gerador_usd": m.cost_usd, "custo_busca_usd": m.web_cost_usd,
                         "por_modelo": m.por_modelo,
                         "segundos": round(sum(e["segundos"] for e in self.linha), 1),
                         "ferramentas": m.tool_calls, "reescritas": m.n_repair_calls,
                         "guardrails": m.guardrail_events},
            "web": m.web_sources, "alertas": m.web_alerts, "linha_do_tempo": self.linha,
            # 22/10: o caminho da geração (core/rastro.py) e a sessão no LangSmith (core/observability.py)
            "rastro": m.rastro, "rastro_resumo": rastro.resumo(m), "session_id": s.session_id,
            "arquivo": Path(self.arquivo).name if self.arquivo else "",
        }


def _resolver(resposta: str, opcoes: list[str]) -> str:
    r = (resposta or "").strip()
    if r.isdigit() and 1 <= int(r) <= len(opcoes):
        return opcoes[int(r) - 1]
    for o in opcoes:
        if o.lower() == r.lower():
            return o
    return ""
