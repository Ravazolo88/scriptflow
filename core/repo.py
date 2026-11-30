"""Persistência atrás de uma interface (Repository).

Agora: JsonRepo grava o transcript em results/*.json — evidência de auditoria do
TCC (mensagens + tool calls + métricas). Depois: um SupabaseRepo implementa a
MESMA interface para o histórico de sessões do front, sem tocar no agente.
"""
import datetime
import glob
import json
import os
from abc import ABC, abstractmethod


class Repository(ABC):
    @abstractmethod
    def store(self, transcript: dict) -> str:
        """Grava o transcript e devolve um identificador/handle."""

    @abstractmethod
    def load(self, session_id: str) -> dict | None:
        """Recupera um transcript pelo session_id (ou None)."""


class JsonRepo(Repository):
    def __init__(self, out_dir: str = "results"):
        self.out_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)

    def store(self, transcript: dict) -> str:
        sid = transcript.get("session_id", "session")
        arch = transcript.get("architecture", "A2")
        ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        path = os.path.join(self.out_dir, f"{ts}_{arch}_{sid}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(transcript, f, ensure_ascii=False, indent=2)
        return path

    def load(self, session_id: str) -> dict | None:
        matches = glob.glob(os.path.join(self.out_dir, f"*_{session_id}.json"))
        if not matches:
            return None
        with open(sorted(matches)[-1], "r", encoding="utf-8") as f:
            return json.load(f)


# LATER (front web):
# class SupabaseRepo(Repository):
#     def __init__(self, url, key):
#         from supabase import create_client
#         self.client = create_client(url, key)
#     def store(self, transcript):
#         self.client.table("sessions").upsert(transcript).execute()
#         return transcript["session_id"]
#     def load(self, session_id):
#         ...
# Mesma interface — agents/ e cli_a2.py não mudam; só o repo injetado muda.
