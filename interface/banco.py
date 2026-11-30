"""Banco de dados da interface: um arquivo JSON só, guardado em results/ (fora do git).

Coleções:
  usuarios   {id: {id, nome, email, papel, sal, senha, criado_em}}
  sessoes    {token: {usuario_id, criado_em, expira_em}}
  roteiros   {id: roteiro}, com as mensagens da conversa, as versões geradas, o feedback
             de cada versão e o consumo (tokens e custo) de cada execução

O arquivo inteiro é lido e regravado a cada escrita, sob uma trava, e a gravação passa por
um arquivo temporário seguido de os.replace: um corte no meio não deixa o JSON pela metade.
Serve para o volume de um protótipo local; trocar por um banco de verdade é trocar este módulo.
"""
from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ARQ = Path(os.getenv("BANCO_INTERFACE", RAIZ / "results" / "banco_interface.json"))
VAZIO = {"versao": 1, "usuarios": {}, "sessoes": {}, "roteiros": {}}
SESSAO_CURTA_S = 12 * 3600
SESSAO_LONGA_S = 30 * 24 * 3600
_trava = threading.RLock()


def agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def novo_id() -> str:
    return uuid.uuid4().hex[:12]


# ------------------------------------------------------------- leitura e escrita ---

def _ler() -> dict:
    if not ARQ.exists():
        return copy.deepcopy(VAZIO)
    d = json.loads(ARQ.read_text(encoding="utf-8"))
    for k, v in VAZIO.items():
        d.setdefault(k, copy.deepcopy(v))
    return d


def _gravar(d: dict) -> None:
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    tmp = ARQ.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, ARQ)


def ler() -> dict:
    """Cópia do banco inteiro, para consulta."""
    with _trava:
        return _ler()


class transacao:
    """`with transacao() as db:` lê, deixa alterar e grava ao sair (se não houve exceção)."""

    def __enter__(self) -> dict:
        _trava.acquire()
        try:
            self.db = _ler()
        except Exception:
            _trava.release()
            raise
        return self.db

    def __exit__(self, tipo, *_):
        try:
            if tipo is None:
                _gravar(self.db)
        finally:
            _trava.release()


# ---------------------------------------------------------------------- usuários ---

def _hash(senha: str, sal: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", senha.encode("utf-8"), bytes.fromhex(sal), 200_000).hex()


def publico(u: dict) -> dict:
    pub = {k: u[k] for k in ("id", "nome", "email", "papel", "criado_em")}
    if pub["papel"] == "Membro":  # contas antigas: só o rótulo exibido muda
        pub["papel"] = "Usuário(a)"
    return pub


def criar_usuario(nome: str, email: str, senha: str) -> dict:
    email = email.strip().lower()
    with transacao() as db:
        if any(u["email"] == email for u in db["usuarios"].values()):
            raise ValueError("Já existe uma conta com este e-mail.")
        sal = secrets.token_hex(16)
        # a primeira conta do banco administra as outras
        papel = "Administrador(a)" if not db["usuarios"] else "Usuário(a)"
        u = {"id": novo_id(), "nome": nome.strip(), "email": email, "papel": papel,
             "sal": sal, "senha": _hash(senha, sal), "criado_em": agora()}
        db["usuarios"][u["id"]] = u
        return publico(u)


def conferir_senha(email: str, senha: str) -> dict | None:
    email = email.strip().lower()
    u = next((u for u in ler()["usuarios"].values() if u["email"] == email), None)
    if u and hmac.compare_digest(u["senha"], _hash(senha, u["sal"])):
        return publico(u)
    return None


def abrir_sessao(usuario_id: str, lembrar: bool) -> str:
    token = secrets.token_urlsafe(32)
    t = time.time()
    with transacao() as db:
        # aproveita a escrita para limpar sessões vencidas
        db["sessoes"] = {k: s for k, s in db["sessoes"].items() if s["expira_em"] > t}
        db["sessoes"][token] = {"usuario_id": usuario_id, "criado_em": agora(),
                                "expira_em": t + (SESSAO_LONGA_S if lembrar else SESSAO_CURTA_S)}
    return token


def usuario_da_sessao(token: str) -> dict | None:
    db = ler()
    s = db["sessoes"].get(token or "")
    if not s or s["expira_em"] < time.time():
        return None
    u = db["usuarios"].get(s["usuario_id"])
    return publico(u) if u else None


def fechar_sessao(token: str) -> None:
    with transacao() as db:
        db["sessoes"].pop(token, None)


def nomes_usuarios() -> dict[str, str]:
    return {u["id"]: u["nome"] for u in ler()["usuarios"].values()}


# ---------------------------------------------------------------------- roteiros ---

def criar_roteiro(usuario_id: str, titulo: str = "") -> dict:
    t = agora()
    r = {"id": novo_id(), "usuario_id": usuario_id, "titulo": titulo or "Novo roteiro",
         "criado_em": t, "atualizado_em": t, "status": "vazio", "direcao": {},
         "mensagens": [], "versoes": [], "execucoes": [], "execucao_id": None}
    with transacao() as db:
        db["roteiros"][r["id"]] = r
    return r


def roteiro(rid: str) -> dict | None:
    return ler()["roteiros"].get(rid)


def roteiros_do_usuario(usuario_id: str) -> list[dict]:
    rs = [r for r in ler()["roteiros"].values() if r["usuario_id"] == usuario_id]
    return sorted(rs, key=lambda r: r["atualizado_em"], reverse=True)


def todos_roteiros() -> list[dict]:
    return list(ler()["roteiros"].values())


def alterar_roteiro(rid: str, fn) -> dict:
    """Aplica fn(roteiro) dentro de uma transação e devolve o roteiro alterado."""
    with transacao() as db:
        r = db["roteiros"].get(rid)
        if r is None:
            raise KeyError(rid)
        fn(r)
        r["atualizado_em"] = agora()
        return copy.deepcopy(r)


def apagar_roteiro(rid: str) -> None:
    with transacao() as db:
        db["roteiros"].pop(rid, None)


def mensagem(autor: str, tipo: str, **campos) -> dict:
    return {"id": novo_id(), "autor": autor, "tipo": tipo, "criado_em": agora(), **campos}


def interromper_pendentes() -> int:
    """Na subida do servidor: execuções que estavam no meio não existem mais na memória."""
    n = 0
    with transacao() as db:
        for r in db["roteiros"].values():
            if r["status"] in ("rodando", "aguardando"):
                r["status"] = "interrompido"
                r["execucao_id"] = None
                for m in r["mensagens"]:
                    if m["tipo"] == "checkpoint" and m.get("resposta") is None:
                        m["expirado"] = True
                r["mensagens"].append(mensagem("studio", "aviso", texto=(
                    "O servidor foi reiniciado no meio desta geração e ela se perdeu. "
                    "Use “Gerar novamente” ou mande o pedido de novo.")))
                n += 1
    return n
