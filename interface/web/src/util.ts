// Formatação e pequenas contas compartilhadas pelas telas.
import type { Persona } from "./tipos";

const FUSO = "America/Sao_Paulo";

export const num = (v: number | null | undefined, casas = 1) =>
  Number(v ?? 0).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const inteiro = (v: number | null | undefined) => Math.round(Number(v ?? 0)).toLocaleString("pt-BR");

export const usd = (v: number | null | undefined, casas = 4) =>
  "US$ " + Number(v ?? 0).toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });

export const milhar = (v: number) => (v >= 1000 ? `${num(v / 1000, v >= 10000 ? 0 : 1)} mil` : inteiro(v));

export const hora = (iso: string) =>
  new Date(iso).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit", timeZone: FUSO });

export const dataCurta = (iso: string) =>
  new Date(iso).toLocaleDateString("pt-BR", { day: "numeric", month: "short", timeZone: FUSO }).replace(".", "");

export const dataHora = (iso: string) => `${dataCurta(iso)} · ${hora(iso)}`;

/** "HOJE, 16 DE OUTUBRO", "ONTEM, 15 DE OUTUBRO" ou "12 DE OUTUBRO". */
export function rotuloDia(iso: string): string {
  const dia = diaLocal(iso);
  const d = new Date(iso).toLocaleDateString("pt-BR", { day: "numeric", month: "long", timeZone: FUSO });
  const delta = Math.round((diaLocal(new Date().toISOString()) - dia) / 86400000);
  return (delta === 0 ? `Hoje, ${d}` : delta === 1 ? `Ontem, ${d}` : d).toUpperCase();
}

/** Meia-noite (em ms) do dia de Brasília em que o instante cai. */
export function diaLocal(iso: string): number {
  const [d, m, a] = new Date(iso).toLocaleDateString("pt-BR", { timeZone: FUSO }).split("/").map(Number);
  return Date.UTC(a, m - 1, d);
}

export function grupoData(iso: string): "Hoje" | "Ontem" | "Últimos 7 dias" | "Antes" {
  const delta = Math.round((diaLocal(new Date().toISOString()) - diaLocal(iso)) / 86400000);
  if (delta <= 0) return "Hoje";
  if (delta === 1) return "Ontem";
  if (delta < 7) return "Últimos 7 dias";
  return "Antes";
}

// 28/11: nome do gerador como a monografia escreve
export const nomeModelo = (m: string | null | undefined) =>
  m === "deepseek/deepseek-v4.1-flash" ? "DeepSeek V4.1 Flash (10/09/2026)" : m ?? "…";

export const iniciais = (nome: string) =>
  nome === "Atila Iamarino" ? "AT" : nome.replace(/[^\p{L}\s]/gu, " ").split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]!.toUpperCase()).join("") || "?";

export const contarPalavras = (t: string) => t.split(/\s+/).filter(Boolean).length;

/** Parágrafos do roteiro, como a A1/A2/A3 devolvem (linha em branco ou quebra simples). */
export const paragrafos = (t: string) => String(t || "").split(/\n\s*\n|\n/).map((p) => p.trim()).filter(Boolean);

/** Trechos de leitura: os parágrafos, com os longos (roteiro num bloco só) partidos em grupos de frases. */
export function trechosDeLeitura(t: string, alvo = 35): string[] {
  return paragrafos(t).flatMap((p) => {
    if (contarPalavras(p) <= alvo * 1.6) return [p];
    const frases = p.match(/[^.!?…]+[.!?…]+["”»)]*\s*|[^.!?…]+$/g) ?? [p];
    const grupos: string[] = [];
    let atual = "";
    for (const f of frases) {
      atual += f;
      if (contarPalavras(atual) >= alvo) { grupos.push(atual.trim()); atual = ""; }
    }
    if (atual.trim()) {
      if (grupos.length && contarPalavras(atual) < alvo / 3) grupos[grupos.length - 1] += " " + atual.trim();
      else grupos.push(atual.trim());
    }
    return grupos;
  });
}

/** Velocidade de fala para estimar a duração: a medida do criador, ou 2,8 palavras/s. */
export const velocidade = (p?: Persona | null) => p?.palavras_por_s || 2.8;

export const segundos = (s: number) => `${String(Math.floor(s)).padStart(2, "0")}s`;

export const NOME_ARQ: Record<string, { curto: string; longo: string; desc: string }> = {
  A1: { curto: "LLM em modo few-shot", longo: "LLM em modo few-shot", desc: "Uma chamada ao gerador, com as 12 transcrições do criador no pedido. Sem ferramentas e sem pesquisa." },
  A2: { curto: "Agente único", longo: "Agente único", desc: "Um só contexto, em quatro etapas: pesquisa, criador, transcrições e escrita." },
  A3: { curto: "Sistema multiagente", longo: "Sistema multiagente com supervisor", desc: "Um supervisor coordena pesquisador, curador, estilista, estrategista, redator e revisor." },
};

export const NOME_FUNCAO: Record<string, string> = {
  gancho: "Gancho", contexto: "Contexto", desenvolvimento: "Desenvolvimento", virada: "Virada",
  arremate: "Arremate", cta: "Convite à ação",
};

export const NOME_RECURSO: Record<string, string> = {
  pergunta_retorica: "Pergunta retórica", bordao: "Bordão", analogia: "Analogia", escalada: "Escalada numérica",
  enderecamento: "Endereçamento", humor: "Humor", etapa: "Marcação de etapa", autoridade: "Autoridade",
  atenuacao: "Atenuação", intensificacao: "Intensificação",
};

export function baixar(nome: string, conteudo: string, tipo = "text/csv;charset=utf-8") {
  const url = URL.createObjectURL(new Blob(["﻿" + conteudo], { type: tipo }));
  const a = Object.assign(document.createElement("a"), { href: url, download: nome });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Tom quente e estável para o avatar de cada pessoa ou criador. */
const TONS = ["#f3d9c4", "#e6dcf5", "#d6e9d8", "#f6e3b4", "#f5d0d6", "#d4e4f2", "#eadbc8"];
export function tom(nome: string): string {
  let h = 0;
  for (const c of nome) h = (h * 31 + c.charCodeAt(0)) >>> 0;
  return TONS[h % TONS.length]!;
}

/** Nome de exibição dos criadores (a chave do corpus não tem espaço nem acento). */
export const NOME_CRIADOR: Record<string, string> = {
  AtilaIamarino: "Atila Iamarino", CienciaTodoDia: "Ciência Todo Dia", DrauzioVarella: "Drauzio Varella",
  ManualDoMundo: "Manual do Mundo", Nerdologia: "Nerdologia", PauloJubilut: "Paulo Jubilut", VoceSabia: "Você Sabia?",
};
export const nomeCriador = (k: string) => NOME_CRIADOR[k] ?? k;
