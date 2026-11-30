"""API REST da interface (FastAPI) e entrega da página em TypeScript já compilada (web/dist).

    bash interface/rodar.sh        e abrir http://localhost:8000
    (desenvolvimento da tela: cd interface/web && npm run dev, em http://localhost:5173)

Rotas, todas em JSON e, fora o login, com `Authorization: Bearer <token>`:

  POST   /api/auth/cadastro            {nome, email, senha}            -> {token, usuario}
  POST   /api/auth/entrar              {email, senha, lembrar}         -> {token, usuario}
  POST   /api/auth/sair
  GET    /api/auth/eu
  GET    /api/config                   criadores (personas), pesquisas salvas, modelo, gasto
  GET    /api/roteiros                 roteiros da pessoa (resumo)
  POST   /api/roteiros                 cria um roteiro vazio
  GET    /api/roteiros/{id}            conversa completa, com as versões
  PATCH  /api/roteiros/{id}            {titulo}
  DELETE /api/roteiros/{id}
  POST   /api/roteiros/{id}/mensagens  {texto, direcao}  abre uma geração (A1, A2 ou A3)
  POST   /api/roteiros/{id}/responder  {resposta}        responde o checkpoint pendente
  POST   /api/roteiros/{id}/regenerar                    refaz o último pedido
  POST   /api/roteiros/{id}/cancelar                     abandona a geração parada num checkpoint
  PUT    /api/roteiros/{id}/versoes/{n}/feedback  {util?, comentario?}
  POST   /api/avaliar/{painel}         aderencia | copia | caricatura | oratoria | faithfulness
  GET    /api/criadores/{nome}         perfil medido nos vídeos reais
  GET    /api/consumo?dias=7           indicadores, tokens por dia e consumo por roteiro (toda a equipe)
  GET    /api/acervo                   roteiros das rodadas e dos CLIs (results/), sem gasto para abrir
  GET    /api/acervo/item?id=...

O banco é um arquivo JSON (interface/banco.py). As gerações rodam em threads
(interface/conversas.py): a requisição volta na hora e a tela consulta o roteiro.
"""
from __future__ import annotations

import json
import os
import threading
from collections import defaultdict
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

os.environ.setdefault("OUTPUT_LANGUAGE", "pt")  # antes de qualquer import do core
os.environ.setdefault("N_GANCHOS", "5")         # a tela mostra os 5 ganchos (core/prompting.py)
os.environ["GEN_TEMPERATURE"] = "0.7"          # a geração da tela usa a temperatura da rodada (0,7), mesmo que o ambiente diga outra
# 27/11: o provedor único da rodada (Morph ou deepinfra/fp8, sem fallback) deixou de servir o modelo no OpenRouter
# (404 "No endpoints found": o endpoint deepinfra/fp8 virou camada "flex" e o filtro de camada o remove). A tela usa o
# roteamento "preco" de core/config.py: mesmo modelo e checkpoint (core/llm.py continua barrando outra data), só fp8
# ou acima, com fallback entre provedores. OPENROUTER_PROVEDOR_INTERFACE troca a regra, se preciso.
os.environ["OPENROUTER_PROVEDOR"] = os.environ.get("OPENROUTER_PROVEDOR_INTERFACE", "preco")
# 28/11: busca de reserva (só quando a Tavily falha, interface/fluxos.py): o modelo padrão da busca do OpenRouter
# (liquid/lfm-2.5-2.6b:free) saiu do ar; a reserva usa o próprio gerador, com o motor Parallel (~US$ 0,001 por busca).
os.environ["BUSCA_MODELO"] = os.environ.get("BUSCA_MODELO_INTERFACE", "deepseek/deepseek-v4.1-flash")

from fastapi import Depends, FastAPI, Header, HTTPException  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from core.config import MODEL, modelos_por_etapa  # noqa: E402
from interface import autoidentificacao, avaliacao, banco, conversas, orcamento  # noqa: E402
from interface.fluxos import pesquisas_salvas, salvar_pesquisa  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
RESULTS = RAIZ / "results"
DADOS = RAIZ / "experimentos" / "dados"
DIST = AQUI / "web" / "dist"
FUSO = ZoneInfo("America/Sao_Paulo")

NOMES = {"AtilaIamarino": "Atila Iamarino", "CienciaTodoDia": "Ciência Todo Dia",
         "DrauzioVarella": "Drauzio Varella", "ManualDoMundo": "Manual do Mundo",
         "Nerdologia": "Nerdologia", "PauloJubilut": "Paulo Jubilut", "VoceSabia": "Você Sabia?"}
APRESENTA = {"CienciaTodoDia": "Pedro Loos", "Nerdologia": "Filipe Figueiredo", "ManualDoMundo": "Iberê Thenório",
             "VoceSabia": "Daniel Molo e Lukas Marques"}

app = FastAPI(title="ScriptFlow", version="2.0")


@app.on_event("startup")
def _subir():
    banco.interromper_pendentes()
    # carrega corpus, perfis e módulos dos experimentos em segundo plano
    threading.Thread(target=lambda: (avaliacao.referencia(), avaliacao._v2()), daemon=True).start()


@app.exception_handler(orcamento.TetoAtingido)
def _teto(_, exc):
    return JSONResponse(status_code=402, content={"erro": str(exc)})


@app.exception_handler(conversas.Ocupado)
def _ocupado(_, exc):
    return JSONResponse(status_code=409, content={"erro": str(exc)})


@app.exception_handler(Exception)
def _falha(_, exc):
    # a tela mostra a causa (ex.: falta a OPENAI_API_KEY no .env) em vez de um "Erro 500" mudo
    return JSONResponse(status_code=500, content={"erro": f"{type(exc).__name__}: {exc}"})


@app.exception_handler(RequestValidationError)
def _invalido(_, exc):
    campos = {"senha": "A senha precisa de pelo menos 6 caracteres.", "nome": "Informe o nome.",
              "email": "Informe o e-mail.", "titulo": "Informe o título."}
    for e in exc.errors():
        for c in e.get("loc", []):
            if c in campos:
                return JSONResponse(status_code=422, content={"erro": campos[c]})
    return JSONResponse(status_code=422, content={"erro": "Dados inválidos na requisição."})


@app.exception_handler(HTTPException)
def _http(_, exc):
    return JSONResponse(status_code=exc.status_code, content={"erro": exc.detail})


# ------------------------------------------------------------- autenticação ---

def usuario(authorization: str = Header(default="")) -> dict:
    token = authorization.removeprefix("Bearer ").strip()
    u = banco.usuario_da_sessao(token)
    if not u:
        raise HTTPException(401, "Sessão expirada. Entre de novo.")
    return u


def _token(authorization: str = Header(default="")) -> str:
    return authorization.removeprefix("Bearer ").strip()


class Cadastro(BaseModel):
    nome: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=3, max_length=120)
    senha: str = Field(min_length=6, max_length=200)


class Entrada(BaseModel):
    email: str
    senha: str
    lembrar: bool = True


@app.post("/api/auth/cadastro")
def cadastro(c: Cadastro):
    if "@" not in c.email:
        raise HTTPException(400, "E-mail inválido.")
    try:
        u = banco.criar_usuario(c.nome, c.email, c.senha)
    except ValueError as e:
        raise HTTPException(409, str(e))
    return {"token": banco.abrir_sessao(u["id"], True), "usuario": u}


@app.post("/api/auth/entrar")
def entrar(e: Entrada):
    u = banco.conferir_senha(e.email, e.senha)
    if not u:
        raise HTTPException(401, "E-mail ou senha incorretos.")
    return {"token": banco.abrir_sessao(u["id"], e.lembrar), "usuario": u}


@app.post("/api/auth/sair")
def sair(token: str = Depends(_token)):
    banco.fechar_sessao(token)
    return {"ok": True}


@app.get("/api/auth/eu")
def eu(u: dict = Depends(usuario)):
    return u


# ------------------------------------------------------------- configuração ---

def _persona(nome: str) -> dict:
    p = avaliacao.perfil(nome)
    tr = {t["traco"]: t for t in p["tracos"]}
    aberturas = [a["nome"].lower() for a in p["abertura"][:2]]
    frase = tr.get("Palavras por frase")
    desc = []
    if aberturas:
        desc.append("Costuma abrir com " + " ou ".join(aberturas) + ".")
    if frase:
        comp = "curtas" if frase["valor"] < frase["media_geral"] else "longas"
        v, g = (f"{x:.1f}".replace(".", ",") for x in (frase["valor"], frase["media_geral"]))
        desc.append(f"Frases {comp}: {v} palavras em média (média dos 7 criadores: {g}).")
    # 26/11: a velocidade de fala não aparece mais no texto do cartão; segue em palavras_por_s só para estimar a duração dos trechos
    return {"id": nome, "nome": NOMES.get(nome, nome), "apresentador": APRESENTA.get(nome, ""),
            "descricao": " ".join(desc),
            "palavras_por_s": p["voz"]["palavras_por_s"]["valor"] if p["voz"] else None}


class NovaPesquisa(BaseModel):
    tema: str
    pesquisa: str


@app.post("/api/pesquisas")
def nova_pesquisa(d: NovaPesquisa, u: dict = Depends(usuario)):
    """24/10: salva a pesquisa de uma geração como pesquisa pronta (aparece em "Pesquisa de partida")."""
    if not d.tema.strip() or len(d.pesquisa.strip()) < 50:
        raise HTTPException(400, "Pesquisa vazia ou curta demais para salvar.")
    return {"chave": salvar_pesquisa(d.tema, d.pesquisa, u.get("nome", ""))}


@app.get("/api/config")
def config(u: dict = Depends(usuario)):
    salvas = pesquisas_salvas()
    return {"criadores": [_persona(c) for c in avaliacao.criadores()],
            "pesquisas_salvas": [{"chave": k, "tema": v["tema"], "criador_origem": v["criador_origem"], "autor": v["autor"]}
                                 for k, v in salvas.items()],
            "modelo": MODEL, "modelos_etapa": modelos_por_etapa(), "n_contexto": conversas.N_CONTEXTO,
            "provedores": _provedores(), "langsmith": _langsmith(),
            "gasto": orcamento.gasto(), "equipe": _equipe(u)}


_NOME_PROVEDOR = {"openai": "OpenAI", "openrouter": "OpenRouter"}


def _provedores() -> list[dict]:
    """22/10: de onde vem cada modelo do sistema (core/provedores.py), para a tela mostrar."""
    from core import provedores
    from core.config import BUSCA_MODELO, BUSCA_WEB
    itens = [("Geração", MODEL, "GERADOR")] + [(f"Geração · {e}", m, f"MODELO_{e.upper()}") for e, m in modelos_por_etapa().items()]
    itens.append(("Busca na web", "Tavily" if BUSCA_WEB != "openrouter" else BUSCA_MODELO, "BUSCA_WEB"))
    itens += [("Rótulos da avaliação", avaliacao.LUNA, "MODELO_LUNA"), ("Fidelidade à pesquisa", avaliacao.MINI, "MODELO_MINI")]
    out = []
    for papel, modelo, var in itens:
        try:
            prov = "Tavily" if modelo == "Tavily" else _NOME_PROVEDOR[provedores.provedor(modelo)]
        except ValueError:
            prov = "recusado"
        out.append({"papel": papel, "modelo": modelo, "provedor": prov, "variavel": var})
    return out


def _langsmith() -> dict:
    from core import observability as obs
    import os
    return {"ativo": obs.ativo(), "projeto": os.getenv("LANGSMITH_PROJECT", "scriptflow-tcc") if obs.ativo() else ""}


def _equipe(u: dict) -> dict:
    """Quem mais cria por aqui: dá à tela um retrato real da equipe (nada inventado)."""
    semana = datetime.now(FUSO).date() - timedelta(days=6)
    nomes = banco.nomes_usuarios()
    ativos: dict[str, int] = defaultdict(int)
    versoes = 0
    for r in banco.todos_roteiros():
        vs = [v for v in r["versoes"] if _dia(v["criado_em"]) >= semana]
        if vs:
            ativos[r["usuario_id"]] += len(vs)
            versoes += len(vs)
    return {"membros": [{"nome": n, "eu": i == u["id"], "versoes_semana": ativos.get(i, 0)} for i, n in nomes.items()],
            "versoes_semana": versoes, "ativos_semana": len(ativos)}


@app.get("/api/gasto")
def gasto(_: dict = Depends(usuario)):
    return orcamento.gasto()


# ----------------------------------------------------------------- roteiros ---

def _resumo(r: dict) -> dict:
    v = r["versoes"][-1] if r["versoes"] else None
    return {"id": r["id"], "titulo": r["titulo"], "status": r["status"], "criado_em": r["criado_em"],
            "atualizado_em": r["atualizado_em"], "n_versoes": len(r["versoes"]),
            "criador": (v or {}).get("criador") or (r.get("direcao") or {}).get("criador") or "",
            "arquitetura": (v or {}).get("arquitetura") or (r.get("direcao") or {}).get("arquitetura") or ""}


def _meu(rid: str, u: dict) -> dict:
    r = banco.roteiro(rid)
    if not r or r["usuario_id"] != u["id"]:
        raise HTTPException(404, "Roteiro não encontrado.")
    return r


def _completo(r: dict) -> dict:
    return {**r, "autor": banco.nomes_usuarios().get(r["usuario_id"], "")}


class NovoRoteiro(BaseModel):
    titulo: str = ""


class Titulo(BaseModel):
    titulo: str = Field(min_length=1, max_length=120)


class Direcao(BaseModel):
    arquitetura: str = "A2"
    criador: str | None = None
    n_exemplos: int | None = None
    pesquisa_salva: str | None = None


class Mensagem(BaseModel):
    texto: str
    direcao: Direcao


class Resposta(BaseModel):
    resposta: str = ""


class Feedback(BaseModel):
    util: bool | None = None
    limpar_util: bool = False
    comentario: str | None = None


@app.get("/api/roteiros")
def listar(u: dict = Depends(usuario)):
    return [_resumo(r) for r in banco.roteiros_do_usuario(u["id"])]


@app.post("/api/roteiros")
def criar(n: NovoRoteiro, u: dict = Depends(usuario)):
    return _completo(banco.criar_roteiro(u["id"], n.titulo.strip()))


@app.get("/api/roteiros/{rid}")
def ver(rid: str, u: dict = Depends(usuario)):
    return _completo(_meu(rid, u))


@app.patch("/api/roteiros/{rid}")
def renomear(rid: str, t: Titulo, u: dict = Depends(usuario)):
    _meu(rid, u)
    return _completo(banco.alterar_roteiro(rid, lambda r: r.update(titulo=t.titulo.strip())))


@app.delete("/api/roteiros/{rid}")
def apagar(rid: str, u: dict = Depends(usuario)):
    if _meu(rid, u)["status"] in ("rodando", "aguardando"):
        raise HTTPException(409, "Cancele ou termine a geração em andamento antes de apagar.")
    banco.apagar_roteiro(rid)
    return {"ok": True}


@app.post("/api/roteiros/{rid}/mensagens")
def enviar(rid: str, m: Mensagem, u: dict = Depends(usuario)):
    _meu(rid, u)
    d = m.direcao
    tema = m.texto.strip()
    if d.arquitetura not in ("A1", "A2", "A3"):
        raise HTTPException(400, "Arquitetura inválida.")
    if not tema:
        raise HTTPException(400, "Escreva o tema do vídeo.")
    if d.arquitetura == "A1" and d.criador not in avaliacao.criadores():
        raise HTTPException(400, "A A1 precisa da persona (criador) escolhida antes.")
    if d.pesquisa_salva and d.pesquisa_salva not in pesquisas_salvas():
        raise HTTPException(400, "Pesquisa salva desconhecida.")
    orcamento.exigir()
    return _completo(conversas.pedir(rid, tema, d.model_dump()))


@app.post("/api/roteiros/{rid}/responder")
def responder(rid: str, r: Resposta, u: dict = Depends(usuario)):
    _meu(rid, u)
    return _completo(conversas.responder(rid, r.resposta, NOMES))


@app.post("/api/roteiros/{rid}/regenerar")
def regenerar(rid: str, u: dict = Depends(usuario)):
    _meu(rid, u)
    orcamento.exigir()
    return _completo(conversas.regenerar(rid))


@app.post("/api/roteiros/{rid}/cancelar")
def cancelar(rid: str, u: dict = Depends(usuario)):
    _meu(rid, u)
    return _completo(conversas.cancelar(rid))


@app.put("/api/roteiros/{rid}/versoes/{n}/feedback")
def feedback(rid: str, n: int, f: Feedback, u: dict = Depends(usuario)):
    _meu(rid, u)

    def aplicar(r: dict):
        v = next((v for v in r["versoes"] if v["n"] == n), None)
        if v is None:
            raise HTTPException(404, "Versão não encontrada.")
        fb = v.setdefault("feedback", {"util": None, "comentarios": []})
        if f.limpar_util:
            fb["util"] = None
        elif f.util is not None:
            fb["util"] = f.util
        if f.comentario and f.comentario.strip():
            fb["comentarios"].append({"texto": f.comentario.strip(), "autor": u["nome"], "criado_em": banco.agora()})

    return _completo(banco.alterar_roteiro(rid, aplicar))


# ---------------------------------------------------------------- avaliação ---

class Avaliar(BaseModel):
    texto: str
    criador: str
    pesquisa: str = ""
    chave_demo: str | None = None


@app.post("/api/avaliar/{painel}")
def avaliar(painel: str, a: Avaliar, _: dict = Depends(usuario)):
    if a.criador not in avaliacao.criadores():
        raise HTTPException(400, "Criador desconhecido.")
    if not a.texto.strip():
        raise HTTPException(400, "Roteiro vazio.")
    if painel == "aderencia":
        return avaliacao.aderencia(a.texto, a.criador)
    if painel == "copia":
        return avaliacao.copia(a.texto, a.criador)
    if painel == "caricatura":
        return avaliacao.caricatura(a.texto, a.criador)
    if painel == "oratoria":
        return avaliacao.oratoria(a.texto, a.criador)
    if painel == "faithfulness":
        return avaliacao.faithfulness(a.texto, a.pesquisa)
    raise HTTPException(404, "Painel desconhecido.")


@app.get("/api/criadores/{nome}")
def perfil(nome: str, _: dict = Depends(usuario)):
    if nome not in avaliacao.criadores():
        raise HTTPException(404, "Criador desconhecido.")
    return {**avaliacao.perfil(nome), "persona": _persona(nome)}


# ------------------------------------------------------------------ consumo ---

def _dia(iso: str) -> date:
    return datetime.fromisoformat(iso).astimezone(FUSO).date()


@app.get("/api/consumo")
def consumo(dias: int = 7, u: dict = Depends(usuario)):
    hoje = datetime.now(FUSO).date()
    inicio = hoje - timedelta(days=dias - 1) if dias > 0 else None
    nomes = banco.nomes_usuarios()
    por_dia: dict[date, int] = defaultdict(int)
    linhas, tot = [], {"entrada": 0, "saida": 0, "custo": 0.0}
    autores, personas = set(), set()
    for r in banco.todos_roteiros():
        exs = [e for e in r["execucoes"] if inicio is None or _dia(e["data"]) >= inicio]
        if not exs:
            continue
        ent, sai = sum(e["tokens_entrada"] for e in exs), sum(e["tokens_saida"] for e in exs)
        custo = sum(e["custo_usd"] for e in exs)
        for e in exs:
            por_dia[_dia(e["data"])] += e["tokens_entrada"] + e["tokens_saida"]
        crs = sorted({e["criador"] for e in exs if e["criador"]})
        arqs = sorted({e["arquitetura"] for e in exs})
        autores.add(r["usuario_id"])
        personas.update(crs)
        tot["entrada"] += ent
        tot["saida"] += sai
        tot["custo"] += custo
        linhas.append({"id": r["id"], "titulo": r["titulo"], "autor": nomes.get(r["usuario_id"], ""),
                       "meu": r["usuario_id"] == u["id"], "personas": crs, "modelos": sorted({e["modelo"] for e in exs}),
                       "arquiteturas": arqs, "tokens": ent + sai, "custo_usd": custo,
                       "execucoes": len(exs), "ultima": max(e["data"] for e in exs)})
    linhas.sort(key=lambda x: x["ultima"], reverse=True)
    if inicio is None:
        inicio = min(por_dia) if por_dia else hoje
    serie = []
    d = inicio
    while d <= hoje:
        serie.append({"dia": d.isoformat(), "tokens": por_dia.get(d, 0)})
        d += timedelta(days=1)
    g = orcamento.gasto()
    return {"inicio": inicio.isoformat(), "fim": hoje.isoformat(),
            "indicadores": {"tokens": tot["entrada"] + tot["saida"], "tokens_entrada": tot["entrada"],
                            "tokens_saida": tot["saida"], "custo_usd": tot["custo"], "roteiros": len(linhas),
                            "autores": len(autores), "personas": len(personas)},
            "teto": {"gasto_usd": g["total_usd"], "teto_usd": g["teto_usd"], "por_tipo": g["por_tipo"]},
            "por_dia": serie, "por_roteiro": linhas,
            "atualizado_em": datetime.now(FUSO).isoformat(timespec="minutes")}


# ------------------------------------------------------------------- acervo ---

@lru_cache(maxsize=1)
def _demo() -> list[dict]:
    """Roteiros da rodada final (condição padrão, 10 amostras): abrem sem gastar com a régua de roteiro."""
    pesq = DADOS / "rodada_final_pesquisa_6temas_pt.json"
    pesquisas = json.loads(pesq.read_text(encoding="utf-8")) if pesq.exists() else {}
    out = []
    for n in range(1, 11):
        arq = DADOS / f"rodada_final_roteiros_padrao_a{n}_pt.json"
        if not arq.exists():
            continue
        data = datetime.fromtimestamp(arq.stat().st_mtime, FUSO).strftime("%d/%m")
        for r in json.loads(arq.read_text(encoding="utf-8"))["roteiros"]:
            if not (r.get("roteiro") or "").strip() or r.get("stage") != "done":
                continue
            chave = f"rodada_final|{r['arq']}|{r['criador']}|{r['tema_id']}|a{r['amostra']}"
            out.append({"id": "demo:" + chave, "origem": "rodada final",
                        "arquitetura": r["arq"], "tema": r["tema"], "criador": r["criador"],
                        "data": data, "custo_usd": float(r.get("custo_usd") or 0), "roteiro": r["roteiro"],
                        "pesquisa": "" if r["arq"] == "A1" else (pesquisas.get(r["tema_id"]) or {}).get("pesquisa", ""),
                        "gancho": "", "chave_demo": chave, "rotulo": f"amostra {r['amostra']}"})
    return out


def _execucoes_salvas() -> list[dict]:
    out = []
    for p in sorted(RESULTS.glob("2*_A?_*.json"), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not (d.get("final_script") or "").strip() or d.get("language") not in ("pt", ""):
            continue
        n = p.name
        out.append({"id": "arquivo:" + n, "origem": "interface" if d.get("origem") == "interface" else "terminal",
                    "arquitetura": d.get("architecture", ""), "tema": d.get("topic", ""),
                    "criador": d.get("chosen_creator", ""),
                    "data": f"{n[6:8]}/{n[4:6]} {n[9:11]}:{n[11:13]}",
                    "custo_usd": float((d.get("metrics") or {}).get("cost_usd") or 0),
                    "roteiro": d.get("final_script", ""), "pesquisa": d.get("research_report", ""),
                    "gancho": d.get("chosen_hook", ""), "chave_demo": None, "rotulo": d.get("shot_regime", ""),
                    "linha_do_tempo": d.get("linha_do_tempo", []), "metricas": d.get("metrics", {})})
    return out


@app.get("/api/acervo")
def acervo(_: dict = Depends(usuario)):
    criadores = set(avaliacao.criadores())
    itens = [i for i in _execucoes_salvas() if i["criador"] in criadores] + _demo()
    return [{k: v for k, v in i.items() if k not in ("roteiro", "pesquisa", "linha_do_tempo", "metricas")}
            for i in itens]


@app.get("/api/acervo/item")
def acervo_item(id: str, _: dict = Depends(usuario)):
    for i in _execucoes_salvas() + _demo():
        if i["id"] == id:
            # exibição: omite a apresentação em nome da pessoa; o arquivo gravado não é alterado
            texto, trocas = autoidentificacao.mascarar_pessoa(i.get("roteiro", ""))
            return {**i, "roteiro": texto, "mascarado": bool(trocas)}
    raise HTTPException(404, "Item não encontrado.")


# ------------------------------------------------------------- rodada final ---
# 28/11: a rodada final de avaliação como foi gravada, só leitura (interface/rodada.py)

@app.get("/api/rodada/indice")
def rodada_indice(_: dict = Depends(usuario)):
    from interface import rodada
    return {**rodada.indice(), "tabela": rodada.tabela(), "nomes": NOMES, "apresenta": APRESENTA}


@app.get("/api/rodada/item")
def rodada_item(condicao: str, criador: str, tema: str, amostra: int, _: dict = Depends(usuario)):
    from interface import rodada
    r = rodada.item(condicao, criador, tema, amostra)
    if r is None:
        raise HTTPException(404, "Esse roteiro não existe na rodada final.")
    return r


# -------------------------------------------------------------------- página ---

if (DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{caminho:path}", include_in_schema=False)
def pagina(caminho: str):
    if caminho.startswith("api/"):
        raise HTTPException(404, "Rota desconhecida.")
    arq = DIST / caminho
    if caminho and arq.is_file() and DIST in arq.resolve().parents:
        return FileResponse(arq)
    if not (DIST / "index.html").exists():
        return HTMLResponse("<p>A tela ainda não foi compilada. Rode <code>cd interface/web && npm install "
                            "&& npm run build</code> e recarregue.</p>", status_code=503)
    return FileResponse(DIST / "index.html", headers={"Cache-Control": "no-cache"})
