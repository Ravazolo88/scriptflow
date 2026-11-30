// Cliente da API REST. O token da sessão vai no cabeçalho Authorization.
import type {
  Config, Consumo, Direcao, ItemAcervo, Perfil, ResumoRoteiro, Roteiro, Usuario,
} from "./tipos";

const CHAVE = "roteiro-studio-token";

export class ErroApi extends Error {
  constructor(public status: number, mensagem: string) {
    super(mensagem);
  }
}

function lerToken(): string | null {
  try {
    return localStorage.getItem(CHAVE) ?? sessionStorage.getItem(CHAVE);
  } catch {
    return null;
  }
}

let token: string | null = lerToken();
let aoExpirar: () => void = () => {};

export function guardarToken(t: string | null, lembrar = true): void {
  token = t;
  try {
    localStorage.removeItem(CHAVE);
    sessionStorage.removeItem(CHAVE);
    if (t) (lembrar ? localStorage : sessionStorage).setItem(CHAVE, t);
  } catch {
    /* sem armazenamento: a sessão dura até recarregar a página */
  }
}

export const temToken = () => !!token;
export const quandoExpirar = (fn: () => void) => { aoExpirar = fn; };

async function pedir<T>(metodo: string, url: string, corpo?: unknown): Promise<T> {
  const cab: Record<string, string> = { "Content-Type": "application/json" };
  if (token) cab.Authorization = `Bearer ${token}`;
  let r: Response;
  try {
    r = await fetch(url, { method: metodo, headers: cab, body: corpo === undefined ? undefined : JSON.stringify(corpo) });
  } catch {
    throw new ErroApi(0, "Servidor indisponível. Confira se o uvicorn está rodando.");
  }
  let d: any = null;
  try { d = await r.json(); } catch { /* resposta sem corpo */ }
  if (r.status === 401 && token && !url.startsWith("/api/auth/entrar")) {
    guardarToken(null);
    aoExpirar();
  }
  if (!r.ok) throw new ErroApi(r.status, (d && (d.erro || d.detail)) || `Erro ${r.status}`);
  return d as T;
}

// 28/11: leitura simples (aba da rodada final)
export const pedirGet = <T,>(url: string) => pedir<T>("GET", url);

export const api = {
  cadastro: (nome: string, email: string, senha: string) =>
    pedir<{ token: string; usuario: Usuario }>("POST", "/api/auth/cadastro", { nome, email, senha }),
  entrar: (email: string, senha: string, lembrar: boolean) =>
    pedir<{ token: string; usuario: Usuario }>("POST", "/api/auth/entrar", { email, senha, lembrar }),
  sair: () => pedir<{ ok: boolean }>("POST", "/api/auth/sair"),
  eu: () => pedir<Usuario>("GET", "/api/auth/eu"),

  config: () => pedir<Config>("GET", "/api/config"),
  salvarPesquisa: (tema: string, pesquisa: string) => pedir<{ chave: string }>("POST", "/api/pesquisas", { tema, pesquisa }),
  gasto: () => pedir<Config["gasto"]>("GET", "/api/gasto"),

  roteiros: () => pedir<ResumoRoteiro[]>("GET", "/api/roteiros"),
  criarRoteiro: () => pedir<Roteiro>("POST", "/api/roteiros", {}),
  roteiro: (id: string) => pedir<Roteiro>("GET", `/api/roteiros/${id}`),
  renomear: (id: string, titulo: string) => pedir<Roteiro>("PATCH", `/api/roteiros/${id}`, { titulo }),
  apagar: (id: string) => pedir<{ ok: boolean }>("DELETE", `/api/roteiros/${id}`),
  enviar: (id: string, texto: string, direcao: Direcao) =>
    pedir<Roteiro>("POST", `/api/roteiros/${id}/mensagens`, { texto, direcao }),
  responder: (id: string, resposta: string) => pedir<Roteiro>("POST", `/api/roteiros/${id}/responder`, { resposta }),
  regenerar: (id: string) => pedir<Roteiro>("POST", `/api/roteiros/${id}/regenerar`),
  cancelar: (id: string) => pedir<Roteiro>("POST", `/api/roteiros/${id}/cancelar`),
  feedback: (id: string, n: number, corpo: { util?: boolean | null; limpar_util?: boolean; comentario?: string }) =>
    pedir<Roteiro>("PUT", `/api/roteiros/${id}/versoes/${n}/feedback`, corpo),

  avaliar: <T,>(painel: string, corpo: { texto: string; criador: string; pesquisa: string; chave_demo: string | null }) =>
    pedir<T>("POST", `/api/avaliar/${painel}`, corpo),
  perfil: (nome: string) => pedir<Perfil>("GET", `/api/criadores/${encodeURIComponent(nome)}`),

  consumo: (dias: number) => pedir<Consumo>("GET", `/api/consumo?dias=${dias}`),
  acervo: () => pedir<ItemAcervo[]>("GET", "/api/acervo"),
  itemAcervo: (id: string) => pedir<ItemAcervo>("GET", `/api/acervo/item?id=${encodeURIComponent(id)}`),
};
