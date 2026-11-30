"""Roteiro como conversa: liga as execuções de fluxos.py ao banco JSON.

Cada pedido abre uma Execucao (A1, A2 ou A3, as mesmas funções de etapa dos CLIs) numa
thread. A requisição volta na hora com o roteiro em "rodando"; a tela consulta o roteiro
até ele parar num checkpoint ("aguardando") ou terminar ("pronto", "bloqueado", "erro").
Cada passo vira mensagem no banco: o pedido, cada checkpoint com a resposta dada, e a
versão final com métricas, linha do tempo e pesquisa. O consumo de cada execução (tokens
e custo, inclusive das que falharam no meio) fica em roteiro["execucoes"].

A Execucao em si (com o grafo da A3 pausado num interrupt) só existe na memória: se o
servidor cair no meio, banco.interromper_pendentes() avisa na conversa na próxima subida.
"""
from __future__ import annotations

import os
import threading

from core.config import MODEL
from core.guardrails import MARCADOR_CONTEXTO
from interface import banco
from interface.fluxos import Execucao

EXECUCOES: dict[str, Execucao] = {}
_trava = threading.Lock()
# Quantas mensagens anteriores da conversa vão junto com um pedido novo (no máximo 2).
N_CONTEXTO = max(0, min(2, int(os.getenv("N_CONTEXTO", "2") or 0)))
LIMITE_CONTEXTO = 1500  # caracteres por mensagem de contexto


class Ocupado(RuntimeError):
    pass


def _titulo(tema: str, limite: int = 48) -> str:
    t = " ".join(tema.split())
    if len(t) <= limite:
        return t.rstrip(".") or "Novo roteiro"
    corte = t[:limite].rsplit(" ", 1)[0]
    return corte.rstrip(",.;:") + "…"


def _contexto(r: dict) -> list[dict]:
    """As últimas N_CONTEXTO mensagens da conversa que importam para o próximo pedido:
    os pedidos anteriores e os roteiros que saíram deles."""
    itens = []
    for m in r["mensagens"]:
        if m["tipo"] == "pedido":
            itens.append({"papel": "voce", "texto": m["texto"]})
        elif m["tipo"] == "versao":
            v = next((v for v in r["versoes"] if v["n"] == m["versao"]), None)
            if v and v["status"] == "pronto" and v["roteiro"].strip():
                itens.append({"papel": "studio", "versao": v["n"], "criador": v["criador"], "texto": v["roteiro"]})
    return itens[-N_CONTEXTO:] if N_CONTEXTO else []


def _tema_com_contexto(tema: str, contexto: list[dict]) -> str:
    """O tema que a arquitetura recebe: o pedido novo e, abaixo, o contexto da conversa."""
    if not contexto:
        return tema
    linhas = []
    for c in contexto:
        t = " ".join(c["texto"].split())
        t = t if len(t) <= LIMITE_CONTEXTO else t[:LIMITE_CONTEXTO].rsplit(" ", 1)[0] + "…"
        if c["papel"] == "voce":
            linhas.append(f"- Pedido anterior da pessoa: {t}")
        else:
            linhas.append(f"- Roteiro da versão {c['versao']} (estilo {c['criador']}): {t}")
    return (f"{tema}{MARCADOR_CONTEXTO} (as últimas mensagens; use só para entender o pedido acima, "
            f"que é o que vale):\n" + "\n".join(linhas))


def _rotulo_resposta(checkpoint: dict, resposta: str, nomes: dict[str, str] | None = None) -> str:
    """Texto curto, legível, do que a pessoa respondeu num checkpoint."""
    tipo, opcoes = checkpoint.get("tipo"), checkpoint.get("opcoes") or []
    r = (resposta or "").strip()
    if tipo == "pesquisa":
        return f"Ajustes na pesquisa: {r}" if r else "Pesquisa aprovada."
    if r.isdigit() and 1 <= int(r) <= len(opcoes):
        escolha = opcoes[int(r) - 1]
        if tipo == "criador":
            return f"Criador: {(nomes or {}).get(escolha, escolha)}"
        return f"Gancho {r}: {escolha}"
    return r or "(vazio)"


def _modelos(ex: Execucao) -> str:
    """Modelos que a execução usou (mais de um quando as etapas mesclam, ver MODELO_<ETAPA>)."""
    usados = list(ex.session.metrics.por_modelo) or [MODEL]
    return " + ".join(sorted(usados, key=lambda m: m != MODEL))


# ------------------------------------------------------------- sincronização ---

def _sincronizar(rid: str, ex: Execucao) -> None:
    """Grava no roteiro o estado em que a execução parou."""
    est = ex.estado()

    def aplicar(r: dict):
        if r.get("execucao_id") != ex.id:
            return  # o roteiro já passou para outra execução
        if est["status"] == "aguardando":
            r["status"] = "aguardando"
            cp = est["checkpoint"] or {}
            ultimo = next((m for m in reversed(r["mensagens"]) if m["tipo"] == "checkpoint"), None)
            if ultimo and ultimo.get("resposta") is None and ultimo.get("execucao_id") == ex.id:
                # mesma pergunta refeita (resposta inválida ou teto atingido): atualiza no lugar
                ultimo["checkpoint"], ultimo["erro"] = cp, est["erro"]
            else:
                r["mensagens"].append(banco.mensagem("studio", "checkpoint", execucao_id=ex.id,
                                                     arquitetura=ex.arquitetura, checkpoint=cp,
                                                     resposta=None, erro=est["erro"],
                                                     pesquisa_salva=est["pesquisa_salva"]))
            return
        # terminou: pronto, bloqueado ou erro
        m = est["metricas"]
        r["execucoes"].append({"execucao_id": ex.id, "data": banco.agora(), "arquitetura": ex.arquitetura,
                               "criador": est["criador"], "modelo": _modelos(ex), "status": est["status"],
                               "tokens_entrada": m["tokens_entrada"], "tokens_saida": m["tokens_saida"],
                               "custo_usd": m["custo_usd"]})
        r["execucao_id"] = None
        if est["status"] == "erro":
            r["status"] = "erro"
            r["mensagens"].append(banco.mensagem("studio", "erro", texto=est["erro"] or "Falha na execução."))
            return
        n = len(r["versoes"]) + 1
        r["versoes"].append({
            "n": n, "execucao_id": ex.id, "criado_em": banco.agora(), "status": est["status"],
            "arquitetura": ex.arquitetura, "modelo": _modelos(ex), "tema": getattr(ex, "tema_exibido", est["tema"]),
            "criador": est["criador"], "modelos_etapa": est["metricas"].get("por_modelo", {}),
            "gancho": est["gancho"], "roteiro": est["roteiro"], "aviso_autoidentificacao": est["aviso_autoidentificacao"],
            "pesquisa": est["pesquisa"],
            "pesquisa_salva": est["pesquisa_salva"], "regime": est["regime"], "n_exemplos": est["n_exemplos"],
            "ficha_estilo": est["ficha_estilo"], "supervisor": est["supervisor"], "metricas": m,
            "web": est["web"], "alertas": est["alertas"], "linha_do_tempo": est["linha_do_tempo"],
            "rastro": est.get("rastro", []), "rastro_resumo": est.get("rastro_resumo", {}),
            "session_id": est.get("session_id", ""),
            "arquivo": est["arquivo"], "feedback": {"util": None, "comentarios": []}})
        r["status"] = est["status"]
        r["mensagens"].append(banco.mensagem("studio", "versao", versao=n))

    banco.alterar_roteiro(rid, aplicar)


def _rodar(rid: str, ex: Execucao, passo, *args) -> None:
    try:
        passo(*args)
    except Exception as e:  # a Execucao já trata as falhas das etapas; isto é a última rede
        ex.status, ex.erro = "erro", f"{type(e).__name__}: {e}"
    try:
        _sincronizar(rid, ex)
    finally:
        if ex.status != "aguardando":
            with _trava:
                EXECUCOES.pop(ex.id, None)


# ------------------------------------------------------------------- comandos ---

def pedir(rid: str, tema: str, direcao: dict, contexto: list[dict] | None = None) -> dict:
    """Mensagem nova: abre uma execução com a direção criativa escolhida e, junto, até
    N_CONTEXTO mensagens anteriores da conversa (contexto=None calcula; [] manda sem)."""
    r = banco.roteiro(rid)
    if r["status"] in ("rodando", "aguardando"):
        raise Ocupado("Este roteiro já tem uma geração em andamento. Responda ou espere ela terminar.")
    contexto = _contexto(r) if contexto is None else contexto
    arq = direcao["arquitetura"]
    ex = Execucao(arq, _tema_com_contexto(tema, contexto), direcao.get("criador"),  # 27/11: o criador da direção vale nas três arquiteturas
                  direcao.get("n_exemplos"), direcao.get("pesquisa_salva") if arq != "A1" else None)
    ex.tema_exibido = tema
    with _trava:
        EXECUCOES[ex.id] = ex

    def aplicar(r: dict):
        r["status"], r["execucao_id"], r["direcao"] = "rodando", ex.id, direcao
        if not r["versoes"] and r["titulo"] == "Novo roteiro":
            r["titulo"] = _titulo(tema)
        for m in r["mensagens"]:  # checkpoints sem resposta de uma execução anterior perdem a vez
            if m["tipo"] == "checkpoint" and m.get("resposta") is None:
                m["expirado"] = True
        r["mensagens"].append(banco.mensagem("voce", "pedido", texto=tema, direcao=direcao, execucao_id=ex.id,
                                             contexto=contexto))

    novo = banco.alterar_roteiro(rid, aplicar)
    threading.Thread(target=_rodar, args=(rid, ex, ex.iniciar), daemon=True).start()
    return novo


def responder(rid: str, resposta: str, nomes: dict[str, str] | None = None) -> dict:
    r = banco.roteiro(rid)
    ex = EXECUCOES.get(r.get("execucao_id") or "")
    if r["status"] != "aguardando" or not ex or ex.status != "aguardando":
        raise Ocupado("Não há pergunta esperando resposta neste roteiro.")
    cp = ex.pendente or {}

    def aplicar(r: dict):
        r["status"] = "rodando"
        ultimo = next((m for m in reversed(r["mensagens"]) if m["tipo"] == "checkpoint"), None)
        if ultimo:
            ultimo["resposta"] = resposta
        r["mensagens"].append(banco.mensagem("voce", "resposta", texto=_rotulo_resposta(cp, resposta, nomes),
                                             execucao_id=ex.id))

    novo = banco.alterar_roteiro(rid, aplicar)
    threading.Thread(target=_rodar, args=(rid, ex, ex.responder, resposta), daemon=True).start()
    return novo


def regenerar(rid: str) -> dict:
    """Refaz o último pedido com a mesma direção criativa."""
    r = banco.roteiro(rid)
    pedido = next((m for m in reversed(r["mensagens"]) if m["tipo"] == "pedido"), None)
    if not pedido:
        raise Ocupado("Ainda não há pedido para refazer.")
    # refaz com o mesmo contexto que o pedido teve da primeira vez
    return pedir(rid, pedido["texto"], pedido.get("direcao") or r.get("direcao") or {}, pedido.get("contexto") or [])


def cancelar(rid: str) -> dict:
    """Abandona a execução parada num checkpoint (o que já foi gasto continua contado)."""
    r = banco.roteiro(rid)
    if r["status"] == "rodando":
        raise Ocupado("A etapa em andamento não pode ser interrompida; espere ela parar.")
    with _trava:
        ex = EXECUCOES.pop(r.get("execucao_id") or "", None)

    def aplicar(r: dict):
        if ex is not None:
            m = ex.session.metrics
            r["execucoes"].append({"execucao_id": ex.id, "data": banco.agora(), "arquitetura": ex.arquitetura,
                                   "criador": ex.session.chosen_creator or "", "modelo": _modelos(ex),
                                   "status": "cancelado", "tokens_entrada": m.prompt_tokens,
                                   "tokens_saida": m.completion_tokens, "custo_usd": m.cost_usd + m.web_cost_usd})
        r["execucao_id"] = None
        r["status"] = "pronto" if r["versoes"] else "vazio"
        for m in r["mensagens"]:
            if m["tipo"] == "checkpoint" and m.get("resposta") is None:
                m["expirado"] = True
        r["mensagens"].append(banco.mensagem("studio", "aviso", texto="Geração cancelada."))

    return banco.alterar_roteiro(rid, aplicar)
