// Cartão de uma versão do roteiro: o texto em trechos com a duração estimada, o feedback e,
// abaixo, a avaliação de aderência e os detalhes da execução (pesquisa, buscas, etapas).
import {
  AlertTriangle, Check, ChevronDown, Copy, Lightbulb, MessageSquare, RefreshCw, ThumbsDown, ThumbsUp,
} from "lucide-react";
import { useMemo, useState } from "react";
import type { BuscaWeb, Comentario, Etapa, EventoRastro, Oratoria, Persona, ResumoEtapa } from "../tipos";
import {
  NOME_ARQ, NOME_FUNCAO, contarPalavras, dataHora, inteiro, nomeModelo, num, segundos, trechosDeLeitura, usd, velocidade,
} from "../util";
import { Avaliacao } from "./Avaliacao";
import { Markdown } from "./Markdown";
import { api } from "../api";

const MOSTRAR_FEEDBACK = false;

export interface DadosVersao {
  titulo: string;
  n?: number;
  status: string;
  arquitetura: string;
  criador: string;
  tema: string;
  gancho: string;
  roteiro: string;
  aviso_autoidentificacao?: string;
  pesquisa: string;
  regime?: string;
  modelo?: string;
  modelos_etapa?: Record<string, { chamadas: number; prompt: number; completion: number }>;
  criado_em?: string;
  origem?: string;
  chave_demo?: string | null;
  metricas?: Partial<{ chamadas: number; tokens_entrada: number; tokens_saida: number; custo_usd: number; segundos: number;
    n_llm_calls: number; prompt_tokens: number; completion_tokens: number; cost_usd: number; elapsed_s: number }>;
  linha_do_tempo?: Etapa[];
  rastro?: EventoRastro[];
  rastro_resumo?: Record<string, ResumoEtapa>;
  session_id?: string;
  langsmith_projeto?: string;
  web?: BuscaWeb[];
  alertas?: string[];
  ficha_estilo?: string;
  supervisor?: { rota: string[]; desvios: number };
  pesquisa_salva?: boolean;
  feedback?: { util: boolean | null; comentarios: Comentario[] };
}

interface Props {
  d: DadosVersao;
  persona?: Persona | null;
  ultima?: boolean;
  aoFeedback?: (corpo: { util?: boolean | null; limpar_util?: boolean; comentario?: string }) => Promise<void>;
  aoRegenerar?: () => void;
  aoGastar?: () => void;
}

/** Função (gancho, virada…) do primeiro bloco da estrutura que começa em cada parágrafo. */
function rotulosPorParagrafo(pars: string[], orat: Oratoria | null): (string | null)[] {
  if (!orat) return pars.map(() => null);
  const inicios: { pos: number; funcao: string | null }[] = [];
  let pos = 0;
  for (const b of orat.blocos) {
    inicios.push({ pos, funcao: b.funcao });
    pos += b.trechos.reduce((s, t) => s + contarPalavras(t.texto), 0);
  }
  let ini = 0;
  return pars.map((p) => {
    const fim = ini + contarPalavras(p);
    const b = inicios.find((x) => x.pos >= ini && x.pos < fim && x.funcao);
    ini = fim;
    return b?.funcao ? NOME_FUNCAO[b.funcao] ?? b.funcao : null;
  });
}

/** 24/10: guarda a pesquisa desta geração como pesquisa pronta, para outros roteiros partirem dela sem nova busca. */
function SalvarPesquisa({ tema, pesquisa }: { tema: string; pesquisa: string }) {
  const [fase, setFase] = useState<"parado" | "salvando" | "salva" | "erro">("parado");
  const [msg, setMsg] = useState("");
  const salvar = () => {
    setFase("salvando");
    api.salvarPesquisa(tema, pesquisa)
      .then(() => { setFase("salva"); window.dispatchEvent(new Event("config-mudou")); })
      .catch((e) => { setFase("erro"); setMsg(e.message); });
  };
  return (
    <div className="salvar-pesquisa">
      {fase === "salva"
        ? <span className="ajuda">Pesquisa salva. Ela aparece em "Pesquisa de partida", na Direção criativa, para outras gerações neste servidor.</span>
        : <><button className="botao sec" onClick={salvar} disabled={fase === "salvando"}>{fase === "salvando" ? "Salvando…" : "Salvar como pesquisa pronta"}</button>
            <span className="ajuda">Outros roteiros sobre este tema podem partir dela sem pesquisar de novo.</span></>}
      {fase === "erro" && <span className="erro">{msg}</span>}
    </div>
  );
}

export function VersaoCartao({ d, persona, ultima = true, aoFeedback, aoRegenerar, aoGastar }: Props) {
  const [orat, setOrat] = useState<Oratoria | null>(null);
  const [avaliar, setAvaliar] = useState(ultima && d.status !== "bloqueado");
  const [comentando, setComentando] = useState(false);
  const [comentario, setComentario] = useState("");
  const [copiado, setCopiado] = useState(false);
  const pars = useMemo(() => trechosDeLeitura(d.roteiro), [d.roteiro]);
  const rotulos = useMemo(() => rotulosPorParagrafo(pars, orat), [pars, orat]);
  const ps = velocidade(persona);
  let t = 0;
  const trechos = pars.map((p, i) => {
    const ini = t;
    t += contarPalavras(p) / ps;
    return { p, ini, fim: t, rotulo: rotulos[i] };
  });
  const total = Math.round(t);
  const m = d.metricas ?? {};
  const tokens = (m.tokens_entrada ?? m.prompt_tokens ?? 0) + (m.tokens_saida ?? m.completion_tokens ?? 0);
  const fb = d.feedback;
  const bloqueado = d.status === "bloqueado";

  // marca na cópia: o roteiro é gerado no estilo do criador e não é fala dele
  const quem = persona?.nome || d.criador;
  const marca = quem ? `Roteiro gerado a partir do estilo de ${quem}. Não é fala de ${quem}.`
    : "Roteiro gerado por ScriptFlow a partir de estilos de criadores. Não é fala de nenhum criador.";
  const copiar = async () => {
    try { await navigator.clipboard.writeText(bloqueado ? d.roteiro : `${d.roteiro.trimEnd()}

${marca}`); setCopiado(true); setTimeout(() => setCopiado(false), 1600); } catch { /* sem área de transferência */ }
  };
  const enviarComentario = async () => {
    if (!comentario.trim() || !aoFeedback) return;
    await aoFeedback({ comentario });
    setComentario("");
    setComentando(false);
  };

  return (
    <article className="cartao versao">
      <header className="versao-cabeca">
        <span className="autor-studio"><img src="/scriptflow-icone.png" alt="" /> ScriptFlow</span>
        <span className="cinza">/ {d.n ? `Versão ${d.n}` : d.origem ?? "Acervo"}</span>
        {d.criado_em && <span className="cinza pequeno">{dataHora(d.criado_em)}</span>}
        <span className={`selo-status ${bloqueado ? "ruim" : ""}`}>{bloqueado ? "Barrado pela guarda" : "Pronto para revisar"}</span>
      </header>

      <div className="versao-corpo">
        <div className="titulo-versao"><h2>{d.titulo}</h2></div>
        <p className="meta-linha">
          {[d.arquitetura && `${d.arquitetura} · ${NOME_ARQ[d.arquitetura]?.curto ?? ""}`, `≈ ${total} segundos`,
            persona ? `estilo ${persona.nome}` : d.criador, d.regime].filter(Boolean).join("  ·  ").toUpperCase()}
        </p>
        {d.aviso_autoidentificacao && <p className="dica"><AlertTriangle size={16} /><span>{d.aviso_autoidentificacao}</span></p>}
        {d.tema && d.tema !== d.titulo && <p className="tema-linha">Tema: {d.tema}</p>}

        <div className="trechos">
          {trechos.map((x, i) => (
            <div className="trecho" key={i}>
              <div className="tempo">
                <b>{segundos(x.ini).replace("s", "")}–{segundos(x.fim)}</b>
                <small>{x.rotulo ?? (i === 0 && d.gancho ? "Gancho" : "")}</small>
              </div>
              <p>{bloqueado ? x.p : `“${x.p}”`}</p>
            </div>
          ))}
        </div>

        <div className="dica">
          <Lightbulb size={16} />
          <span>
            {d.gancho ? <>Gancho escolhido: {d.gancho}</> : <>Tempos estimados pela velocidade de fala {persona ? `de ${persona.nome}` : "padrão"} ({num(ps, 1)} palavras/s).</>}
            {/* 27/11: a dica de "calcular a estrutura" saiu com o painel Estrutura, escondido (MOSTRAR_EXTRAS) */}
          </span>
        </div>
      </div>

      <footer className="versao-rodape">
        {/* 18/11: "Foi útil?" e comentários seguem no código, mas não aparecem na tela */}
        {MOSTRAR_FEEDBACK && aoFeedback ? (
          <div className="acoes">
            <span className="cinza pequeno">Foi útil?</span>
            <button className={`icone-botao ${fb?.util === true ? "marcado" : ""}`} aria-label="Útil"
              onClick={() => aoFeedback(fb?.util === true ? { limpar_util: true } : { util: true })}><ThumbsUp size={15} /></button>
            <button className={`icone-botao ${fb?.util === false ? "marcado ruim" : ""}`} aria-label="Não foi útil"
              onClick={() => aoFeedback(fb?.util === false ? { limpar_util: true } : { util: false })}><ThumbsDown size={15} /></button>
            <button className="botao texto" onClick={() => setComentando(!comentando)}>
              <MessageSquare size={15} />Comentar feedback{fb?.comentarios.length ? ` (${fb.comentarios.length})` : ""}
            </button>
          </div>
        ) : <span />}
        <div className="acoes">
          <button className="botao texto" onClick={copiar}>{copiado ? <Check size={15} /> : <Copy size={15} />}{copiado ? "Copiado" : "Copiar"}</button>
          {aoRegenerar && <button className="botao texto" onClick={aoRegenerar}><RefreshCw size={15} />Gerar novamente</button>}
        </div>
      </footer>

      {comentando && (
        <div className="comentarios">
          {fb?.comentarios.map((c, i) => (
            <p key={i}><b>{c.autor}</b> <span className="cinza pequeno">{dataHora(c.criado_em)}</span><br />{c.texto}</p>
          ))}
          <div className="linha-comentario">
            <input value={comentario} onChange={(e) => setComentario(e.target.value)} placeholder="O que funcionou ou faltou nesta versão?"
              onKeyDown={(e) => e.key === "Enter" && enviarComentario()} />
            <button className="botao primario" onClick={enviarComentario} disabled={!comentario.trim()}>Salvar</button>
          </div>
        </div>
      )}

      <div className="detalhes">
        <details open={avaliar} onToggle={(e) => setAvaliar((e.target as HTMLDetailsElement).open)}>
          <summary><ChevronDown size={15} />Avaliação de aderência ao estilo</summary>
          {bloqueado ? <p className="ajuda">O pedido foi barrado pela guarda; não há roteiro para avaliar.</p>
            : avaliar && <Avaliacao alvo={{ texto: d.roteiro, criador: d.criador, pesquisa: d.pesquisa || "", chave_demo: d.chave_demo ?? null }}
              aoOratoria={setOrat} aoGastar={aoGastar} />}
        </details>
        {(tokens > 0 || !!d.linha_do_tempo?.length) && (
          <details>
            <summary><ChevronDown size={15} />Execução: tempo, chamadas e custo</summary>
            <div className="metricas">
              <div><b>{contarPalavras(d.roteiro)}</b><span>palavras</span></div>
              <div><b>{num(m.segundos ?? m.elapsed_s ?? 0, 1)} s</b><span>tempo</span></div>
              <div><b>{m.chamadas ?? m.n_llm_calls ?? 0}</b><span>chamadas</span></div>
              <div><b>{inteiro(tokens)}</b><span>tokens</span></div>
              <div><b>{usd(m.custo_usd ?? m.cost_usd ?? 0)}</b><span>custo da geração</span></div>
              {d.web && d.arquitetura !== "A1" && <div><b>{d.web.length}</b><span>buscas na web</span></div>}
              {!!d.supervisor?.rota.length && <div><b>{d.supervisor.desvios}</b><span>desvios do supervisor</span></div>}
            </div>
            {!!d.linha_do_tempo?.length && (
              <table className="mini">
                <thead><tr><th>Etapa</th><th className="n">Tempo</th><th className="n">Custo</th></tr></thead>
                <tbody>{d.linha_do_tempo.map((e, i) => (
                  <tr key={i}><td>{e.etapa}{e.salva ? " (salva)" : ""}{e.motor_busca?.length ? ` · busca: ${e.motor_busca.join(", ")}` : ""}</td><td className="n">{num(e.segundos)} s</td><td className="n">{usd(e.custo_usd)}</td></tr>
                ))}</tbody>
              </table>
            )}
            {!!d.supervisor?.rota.length && <p className="ajuda">Rota do supervisor: {d.supervisor.rota.join(" → ")}</p>}
            {d.modelos_etapa && Object.keys(d.modelos_etapa).length > 1 ? (
              <table className="mini">
                <thead><tr><th>Modelo</th><th className="n">Chamadas</th><th className="n">Tokens</th></tr></thead>
                <tbody>{Object.entries(d.modelos_etapa).map(([k, v]) => (
                  <tr key={k}><td>{k}</td><td className="n">{v.chamadas}</td><td className="n">{inteiro(v.prompt + v.completion)}</td></tr>
                ))}</tbody>
              </table>
            ) : d.modelo && <p className="ajuda">Modelo de geração: {nomeModelo(d.modelo)}</p>}
          </details>
        )}
        {!!d.rastro?.length && <Caminho d={d} />}
        {d.pesquisa && (
          <details>
            <summary><ChevronDown size={15} />Pesquisa usada{d.pesquisa_salva ? " (salva)" : ""}</summary>
            {!d.pesquisa_salva && <SalvarPesquisa tema={d.tema || d.titulo} pesquisa={d.pesquisa} />}
            <Markdown texto={d.pesquisa} className="caixa-md" />
          </details>
        )}
        {!!d.web?.length && (
          <details>
            <summary><ChevronDown size={15} />Buscas na web ({d.web.length}){d.alertas?.length ? ` · ${d.alertas.length} alerta(s)` : ""}</summary>
            {d.web.map((b, i) => (
              <div key={i} className="busca">
                <b>{b.query}</b>
                <ul>{b.urls.map((u) => (
                  <li key={u}>{d.alertas?.includes(u) && <AlertTriangle size={13} className="alerta-icone" />}
                    <a href={u} target="_blank" rel="noopener">{u}</a></li>
                ))}</ul>
              </div>
            ))}
          </details>
        )}
        {d.ficha_estilo && (
          <details>
            <summary><ChevronDown size={15} />Ficha de estilo (A3)</summary>
            <Markdown texto={d.ficha_estilo} className="caixa-md" />
          </details>
        )}
      </div>
    </article>
  );
}


const NOME_ETAPA: Record<string, string> = {
  geracao: "Geração", reparo: "Reescrita", pesquisa: "Pesquisa", pesquisa_revisada: "Pesquisa revisada",
  criadores: "Criadores", hooks: "Ganchos", roteiro: "Roteiro", estilo: "Ficha de estilo", supervisao: "Supervisor",
};
const nomeEtapa = (e: string) => NOME_ETAPA[e] ?? e;

/** 22/10: o caminho que a arquitetura percorreu (core/rastro.py): o que cada etapa viu, usou e entregou. */
function Caminho({ d }: { d: DadosVersao }) {
  const ev = d.rastro ?? [];
  const resumo = Object.entries(d.rastro_resumo ?? {}).filter(([e]) => e !== "-");
  const entregas = ev.filter((e) => e.tipo === "etapa" && e.etapa !== "supervisao");
  const decisoes = ev.filter((e) => e.tipo === "decisao");
  const ferramentas = ev.filter((e) => e.tipo === "ferramenta");
  return (
    <details>
      <summary><ChevronDown size={15} />Caminho da geração: {ev.filter((e) => e.tipo === "modelo").length} chamadas, {ferramentas.length} ferramentas</summary>
      <p className="ajuda">O que cada etapa recebeu, usou e passou adiante. Contexto = tokens que o modelo viu na maior chamada da etapa.</p>
      <table className="mini">
        <thead><tr><th>Etapa</th><th className="n">Chamadas</th><th className="n">Contexto</th><th className="n">Saída</th><th>Ferramentas</th><th className="n">Entregou</th></tr></thead>
        <tbody>{resumo.map(([e, r]) => (
          <tr key={e}><td>{nomeEtapa(e)}</td><td className="n">{r.chamadas}</td><td className="n">{inteiro(r.maior_contexto_tokens)}</td>
            <td className="n">{inteiro(r.saida_tokens)}</td>
            <td>{Object.entries(r.ferramentas).map(([f, n]) => `${f} ×${n}`).join(", ") || "—"}</td>
            <td className="n">{r.entregou_chars ? `${inteiro(r.entregou_chars)} car.` : "—"}</td></tr>
        ))}</tbody>
      </table>
      {entregas.some((e) => e.viu) && (
        <>
          <p className="ajuda">O que estava no pedido de cada especialista (A3: cada um só recebe o próprio pedido; o que ele leu por ferramenta aparece em “Ferramentas usadas”)</p>
          <ul className="caminho">{entregas.filter((e) => e.viu).map((e) => (
            <li key={e.n}><b>{nomeEtapa(e.etapa)}</b>: {e.viu!.length ? e.viu!.join(", ") : "só o tema e o criador"}</li>
          ))}</ul>
        </>
      )}
      {!!ferramentas.length && (
        <>
          <p className="ajuda">Ferramentas usadas</p>
          <ul className="caminho">{ferramentas.map((e) => (
            <li key={e.n}><b>{e.nome}</b> na etapa {nomeEtapa(e.etapa)}{e.pedido ? `: “${e.pedido}”` : ""} → {inteiro(e.saida_chars ?? 0)} car.{e.links != null ? `, ${e.links} links` : ""}</li>
          ))}</ul>
        </>
      )}
      {!!decisoes.length && (
        <>
          <p className="ajuda">Decisões do supervisor (proposta → a que valeu)</p>
          <ul className="caminho">{decisoes.map((e) => (
            <li key={e.n}>{e.proposto === e.aceito ? <b>{e.aceito}</b> : <><s>{e.proposto}</s> → <b>{e.aceito}</b></>}{e.porque ? `: ${e.porque}` : ""}</li>
          ))}</ul>
        </>
      )}
      {d.session_id && d.langsmith_projeto && (
        <p className="ajuda">No LangSmith: projeto <code>{d.langsmith_projeto}</code>, sessão <code>{d.session_id}</code> (aba Threads).</p>
      )}
    </details>
  );
}
