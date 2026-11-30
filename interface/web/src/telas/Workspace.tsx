import { ArrowUp, BarChart3, CheckCheck, Loader2, Pencil, Plus, SlidersHorizontal, Trash2, X } from "lucide-react";
import { Fragment, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { ir } from "../App";
import { Checkpoint } from "../componentes/Checkpoint";
import { Direcao } from "../componentes/Direcao";
import { VersaoCartao } from "../componentes/VersaoCartao";
import type { Config, Direcao as TDirecao, Mensagem, Roteiro, Usuario } from "../tipos";
import { NOME_ARQ, hora, iniciais, inteiro, nomeModelo, rotuloDia, tom, usd } from "../util";

const CHAVE_DIRECAO = "roteiro-studio-direcao";
const PADRAO: TDirecao = { arquitetura: "A2", criador: null, n_exemplos: null, pesquisa_salva: null };

function direcaoGuardada(): TDirecao {
  try { return { ...PADRAO, ...JSON.parse(localStorage.getItem(CHAVE_DIRECAO) || "{}") }; } catch { return PADRAO; }
}

/** O que está rodando agora, pela última mensagem da conversa. */
function aguarde(r: Roteiro): string {
  const ultima = [...r.mensagens].reverse().find((m) => m.tipo === "pedido" || m.tipo === "resposta");
  const arq = r.direcao.arquitetura;
  if (!ultima) return "Gerando…";
  if (ultima.tipo === "pedido") {
    if (arq === "A1") return "Escrevendo o roteiro, numa chamada só…";
    if (ultima.direcao?.pesquisa_salva) return arq === "A3" ? "Listando os criadores…" : "Carregando a pesquisa salva…";
    return "Pesquisando o tema na web. Costuma levar de 1 a 2 minutos…";
  }
  const cp = [...r.mensagens].reverse().find((m) => m.tipo === "checkpoint")?.checkpoint?.tipo;
  return ({ pesquisa: "Seguindo com a pesquisa e listando os criadores…", criador: "Lendo as transcrições do criador e pensando em ganchos…",
    gancho: "Escrevendo e relendo o roteiro…" } as Record<string, string>)[cp ?? ""] ?? "Seguindo…";
}

interface Props {
  usuario: Usuario;
  id: string | null;
  config: Config | null;
  aoMudar: () => void;
}

export function Workspace({ usuario, id, config, aoMudar }: Props) {
  const [r, setR] = useState<Roteiro | null>(null);
  const [erro, setErro] = useState("");
  const [texto, setTexto] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [direcao, setDirecao] = useState<TDirecao>(direcaoGuardada);
  const [editando, setEditando] = useState(false);
  const [titulo, setTitulo] = useState("");
  const [agora, setAgora] = useState(Date.now());
  const [painel, setPainel] = useState(false);  // direção criativa como gaveta em telas estreitas
  const fim = useRef<HTMLDivElement>(null);
  const statusAnterior = useRef<string>("");

  const personas = config?.criadores ?? [];
  const persona = (cid?: string | null) => personas.find((p) => p.id === cid) ?? null;
  const ocupado = r?.status === "rodando";
  const esperando = r?.status === "aguardando";
  const cpPendente = useMemo(() => (esperando ? [...(r?.mensagens ?? [])].reverse().find((m) => m.tipo === "checkpoint" && m.resposta == null && !m.expirado) : undefined), [r, esperando]);

  // persona padrão quando a configuração chega
  useEffect(() => {
    if (personas.length && !direcao.criador) setDirecao((d) => ({ ...d, criador: personas[0]!.id }));
  }, [personas, direcao.criador]);

  const mudarDirecao = (d: TDirecao) => {
    if (d.pesquisa_salva && d.pesquisa_salva !== direcao.pesquisa_salva) {
      const s = config?.pesquisas_salvas.find((x) => x.chave === d.pesquisa_salva);
      if (s) setTexto(s.tema);  // 28/11: a pesquisa salva traz o próprio tema para o pedido
    }
    setDirecao(d);
    try { localStorage.setItem(CHAVE_DIRECAO, JSON.stringify(d)); } catch { /* só conveniência */ }
  };

  // a função do pai muda a cada render dele; a ref evita recarregar a conversa por isso
  const avisar = useRef(aoMudar);
  avisar.current = aoMudar;

  const carregar = useCallback(async () => {
    if (!id) return;
    try {
      const novo = await api.roteiro(id);
      setR(novo);
      setErro("");
      if (statusAnterior.current && statusAnterior.current !== novo.status) avisar.current();
      statusAnterior.current = novo.status;
    } catch (e) {
      setErro((e as Error).message);
    }
  }, [id]);

  useEffect(() => {
    setR(null);
    statusAnterior.current = "";
    carregar();
  }, [carregar]);

  // a direção do roteiro (último pedido) vale ao abrir um roteiro existente
  useEffect(() => {
    // a persona acompanha o criador que de fato escreveu a última versão (na A2/A3 ele é escolhido no fluxo)
    const ultimo = r?.versoes.at(-1)?.criador;
    if (r?.direcao?.arquitetura) setDirecao((d) => ({ ...d, ...r.direcao, ...(ultimo ? { criador: ultimo } : {}) } as TDirecao));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [r?.id]);

  // enquanto roda: consulta o roteiro e anda o relógio
  useEffect(() => {
    if (!ocupado) return;
    const a = setInterval(carregar, 1500);
    const b = setInterval(() => setAgora(Date.now()), 500);
    return () => { clearInterval(a); clearInterval(b); };
  }, [ocupado, carregar]);

  const nMsgs = r?.mensagens.length ?? 0;
  const vistas = useRef(-1);
  useEffect(() => {
    if (!r) return;
    // na abertura vai direto ao fim; depois, só desliza quando chega mensagem nova
    if (vistas.current !== nMsgs) fim.current?.scrollIntoView({ behavior: vistas.current < 0 ? "auto" : "smooth", block: "end" });
    vistas.current = nMsgs;
  }, [r, nMsgs]);

  const acao = async (fn: () => Promise<Roteiro>) => {
    setErro("");
    setEnviando(true);
    try {
      const novo = await fn();
      setR(novo);
      statusAnterior.current = novo.status;
      aoMudar();
      return novo;
    } catch (e) {
      setErro((e as Error).message);
      return null;
    } finally {
      setEnviando(false);
    }
  };

  const enviar = async () => {
    const t = texto.trim();
    if (cpPendente?.checkpoint?.tipo === "pesquisa") {
      if (await acao(() => api.responder(r!.id, t))) setTexto("");
      return;
    }
    if (!t || ocupado || esperando) return;
    const d = { ...direcao, criador: direcao.criador ?? personas[0]?.id ?? null };
    if (!id) {
      setEnviando(true);
      try {
        const novo = await api.criarRoteiro();
        await api.enviar(novo.id, t, d);
        setTexto("");
        aoMudar();
        ir(`/roteiro/${novo.id}`);
      } catch (e) {
        setErro((e as Error).message);
      } finally {
        setEnviando(false);
      }
      return;
    }
    if (await acao(() => api.enviar(id, t, d))) setTexto("");
  };

  const salvarTitulo = async () => {
    setEditando(false);
    if (r && titulo.trim() && titulo.trim() !== r.titulo) await acao(() => api.renomear(r.id, titulo.trim()));
  };

  const apagar = async () => {
    if (!r || !confirm(`Apagar “${r.titulo}” e todas as versões? Não dá para desfazer.`)) return;
    try { await api.apagar(r.id); aoMudar(); ir("/"); } catch (e) { setErro((e as Error).message); }
  };

  const consumo = useMemo(() => {
    const ex = r?.execucoes ?? [];
    return {
      entrada: ex.reduce((s, e) => s + e.tokens_entrada, 0),
      saida: ex.reduce((s, e) => s + e.tokens_saida, 0),
      custo: ex.reduce((s, e) => s + e.custo_usd, 0),
      n: ex.length,
    };
  }, [r]);

  const pesquisaPendente = cpPendente?.checkpoint?.tipo === "pesquisa";
  const compositorTravado = ocupado || (esperando && !pesquisaPendente) || enviando;
  const placeholder = pesquisaPendente ? "Peça ajustes na pesquisa, ou envie vazio para aprovar…"
    : esperando ? "Responda a confirmação acima para seguir…"
    : ocupado ? "Aguarde a etapa em andamento…"
    : r?.versoes.length ? "Um tema novo gera uma nova versão…" : "Ex.: por que o céu fica vermelho no fim da tarde";
  const p = persona(direcao.criador);

  let ultimoDia = "";
  const ultimaVersao = r?.versoes.at(-1)?.n;

  return (
    <div className="tela fixa">
      <header className="cabeca">
        <div className="cabeca-titulo">
          <span className="trilha">TCC UFPEL <i>/</i> GERAÇÃO DE ROTEIROS</span>
          {editando ? (
            <input className="titulo-edicao" autoFocus value={titulo} onChange={(e) => setTitulo(e.target.value)}
              onBlur={salvarTitulo} onKeyDown={(e) => { if (e.key === "Enter") salvarTitulo(); if (e.key === "Escape") setEditando(false); }} />
          ) : (
            <h1>{r?.titulo ?? (id ? "…" : "Novo roteiro")}
              {r && <button className="icone-botao discreto" aria-label="Renomear" onClick={() => { setTitulo(r.titulo); setEditando(true); }}><Pencil size={15} /></button>}
            </h1>
          )}
        </div>
        <div className="cabeca-acoes">
          {r && <span className="salvo">{ocupado ? <Loader2 size={15} className="gira" /> : <CheckCheck size={15} />}
            {ocupado ? "Escrevendo…" : "Tudo salvo"}</span>}
          {r && !ocupado && !esperando && <button className="botao sec" onClick={apagar} aria-label="Apagar roteiro" title="Apagar roteiro"><Trash2 size={15} /></button>}
          <button className="botao sec so-estreito" onClick={() => setPainel(true)} aria-label="Direção criativa">
            <SlidersHorizontal size={16} /><span className="rotulo-botao">Direção</span></button>
          <button className="botao sec some-celular" onClick={() => ir("/")}><Plus size={16} />Novo roteiro</button>
        </div>
      </header>

      <div className="workspace">
        <div className="fio">
          <div className="fio-rolagem">
            {!id && (
              <BoasVindas nome={usuario.nome} config={config} aoEscolher={(tema, chave) => {
                setTexto(tema);
                if (direcao.arquitetura !== "A1") mudarDirecao({ ...direcao, pesquisa_salva: chave });
              }} />
            )}

            {r?.mensagens.map((m: Mensagem) => {
              const dia = rotuloDia(m.criado_em);
              const separador = dia !== ultimoDia ? (ultimoDia = dia) : null;
              return (
                <Fragment key={m.id}>
                  {separador && (
                    <div className="separador-dia"><span>{separador}</span>
                      {m === r.mensagens[0] && config && <span className="etiqueta">{nomeModelo(config.modelo)}</span>}</div>
                  )}
                  {m.tipo === "pedido" && (
                    <div className="bolha-linha minha">
                      <div className="bolha msg-voce">
                        <p>{m.texto}</p>
                        <div className="bolha-pe">
                          {!!m.contexto?.length && <span className="msg-contexto" title={m.contexto.map((c) => (c.papel === "voce" ? "Seu pedido: " : `Versão ${c.versao}: `) + c.texto.slice(0, 120)).join("\n")}>
                            ↺ lembrando {m.contexto.length === 1 ? "a última mensagem" : `as ${m.contexto.length} últimas mensagens`}</span>}
                          <span>{hora(m.criado_em)}</span>
                          {m.direcao && <span className="msg-direcao">{m.direcao.arquitetura} {NOME_ARQ[m.direcao.arquitetura]?.curto}
                            {m.direcao.arquitetura === "A1" && m.direcao.criador ? ` · ${persona(m.direcao.criador)?.nome ?? m.direcao.criador}` : ""}
                            {m.direcao.pesquisa_salva ? " · pesquisa salva" : ""}</span>}</div>
                      </div>
                      <span className="avatar mini" style={{ background: tom(usuario.nome) }}>{iniciais(usuario.nome)}</span>
                    </div>
                  )}
                  {m.tipo === "resposta" && (
                    <div className="bolha-linha minha"><div className="bolha msg-resposta"><p>{m.texto}</p><div className="bolha-pe"><span>{hora(m.criado_em)}</span></div></div></div>
                  )}
                  {m.tipo === "checkpoint" && (
                    <Checkpoint m={m} personas={personas} preferida={direcao.criador} ativo={m === cpPendente}
                      aoResponder={(resp) => acao(() => api.responder(r.id, resp))} aoCancelar={() => acao(() => api.cancelar(r.id))} />
                  )}
                  {m.tipo === "versao" && (() => {
                    const v = r.versoes.find((x) => x.n === m.versao);
                    if (!v) return null;
                    return (
                      <VersaoCartao d={{ ...v, titulo: r.titulo, langsmith_projeto: config?.langsmith?.projeto }} persona={persona(v.criador)} ultima={v.n === ultimaVersao}
                        aoFeedback={async (corpo) => { await acao(() => api.feedback(r.id, v.n, corpo)); }}
                        aoRegenerar={ocupado || esperando ? undefined : () => acao(() => api.regenerar(r.id))}
                        aoGastar={aoMudar} />
                    );
                  })()}
                  {(m.tipo === "erro" || m.tipo === "aviso") && (
                    <div className={`msg-sistema ${m.tipo}`}>{m.texto}</div>
                  )}
                </Fragment>
              );
            })}

            {ocupado && r && (
              <div className="rodando">
                <span className="avatar-studio"><img src="/scriptflow-icone.png" alt="ScriptFlow" /></span>
                <div className="bolha digitando"><span className="pontinhos"><i /><i /><i /></span><b>{aguarde(r)}</b>
                  <small>{Math.max(0, Math.round((agora - new Date(r.atualizado_em).getTime()) / 1000))} s · pode seguir navegando, eu aviso aqui</small></div>
              </div>
            )}
            {erro && <p className="erro">{erro}</p>}
            <div ref={fim} />
          </div>

          <div className={`compositor cartao ${compositorTravado ? "travado" : ""}`}>
            <textarea rows={2} value={texto} placeholder={placeholder} disabled={compositorTravado}
              onChange={(e) => setTexto(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) enviar(); }} />
            <div className="compositor-rodape">
              <small>{[direcao.arquitetura === "A1" ? `no estilo de ${p?.nome ?? "…"}` : `no estilo de ${p?.nome ?? "…"} (você confirma no caminho)`,
                `${direcao.arquitetura} ${NOME_ARQ[direcao.arquitetura]?.curto}`].join(" · ")}</small>
              <span className="compositor-acoes">
                <small className="atalho">Ctrl + Enter</small>
                <button className="botao primario" onClick={enviar} disabled={compositorTravado || (!texto.trim() && !pesquisaPendente)}>
                  <ArrowUp size={16} /><span className="rotulo-botao">{pesquisaPendente ? (texto.trim() ? "Pedir ajustes" : "Aprovar") : "Enviar"}</span>
                </button>
              </span>
            </div>
          </div>
        </div>

        <div className={`veu-painel ${painel ? "visivel" : ""}`} onClick={() => setPainel(false)} />
        <aside className={`coluna-lado ${painel ? "aberta" : ""}`}>
          <button className="icone-botao fechar-painel" aria-label="Fechar" onClick={() => setPainel(false)}><X size={18} /></button>
          <Direcao config={config} direcao={direcao} aoMudar={mudarDirecao} travado={!!(ocupado || esperando)} aoUsarTema={setTexto} />
          <section className="cartao lado consumo-lado">
            <h3><BarChart3 size={16} />Consumo deste roteiro</h3>
            <div className="dois-numeros">
              <div><b>{inteiro(consumo.entrada + consumo.saida)}</b><small>tokens</small></div>
              <div className="dir"><b>{usd(consumo.custo, 3)}</b><small>{consumo.n} {consumo.n === 1 ? "execução" : "execuções"}</small></div>
            </div>
            <button className="link" onClick={() => ir("/consumo")}>Ver consumo da conta ↗</button>
          </section>
        </aside>
      </div>
    </div>
  );
}

function saudacao(): string {
  const h = Number(new Date().toLocaleString("pt-BR", { hour: "numeric", hour12: false, timeZone: "America/Sao_Paulo" }));
  return h < 5 ? "Boa noite" : h < 12 ? "Bom dia" : h < 18 ? "Boa tarde" : "Boa noite";
}

/** Abertura de um roteiro novo: cabe na tela, cumprimenta pelo nome e mostra quem mais está criando. */
function BoasVindas({ nome, config, aoEscolher }: { nome: string; config: Config | null; aoEscolher: (tema: string, chave: string) => void }) {
  const primeiro = nome.split(/\s+/)[0] ?? nome;
  const temas = useMemo(() => {
    const ts = config?.pesquisas_salvas ?? [];
    const ini = ts.length ? new Date().getDate() % ts.length : 0;  // muda a cada dia, não a cada render
    return [...ts.slice(ini), ...ts.slice(0, ini)].slice(0, 4);
  }, [config]);
  return (
    <div className="boas-vindas">
      <h2>{saudacao()}, <span className="sublinhado">{primeiro}<Rabisco /></span>.</h2>
      <p className="convite">Informe um tema. A ferramenta escreve um roteiro no estilo do criador escolhido e mostra, pela régua de estilo,
        o quanto o texto adere a esse estilo.</p>

      {!!temas.length && (
        <div className="sugestoes">
          <small>Temas que já têm pesquisa pronta:</small>
          <div>{temas.map((t) => <button key={t.chave} className="sugestao" title={t.tema} onClick={() => aoEscolher(t.tema, t.chave)}>{t.tema}</button>)}</div>
        </div>
      )}

      <ol className="passos-curtos">
        <li><b>1</b><span><strong>Você escolhe o tema e o criador</strong>um assunto em uma frase, e o criador de referência</span></li>
        <li><b>2</b><span><strong>A arquitetura escolhida escreve o roteiro</strong>no estilo do criador selecionado</span></li>
        <li><b>3</b><span><strong>A régua mede a aderência ao estilo</strong>o texto é comparado ao padrão do criador</span></li>
      </ol>

      <p className="premissa">A ferramenta automatiza a escrita no estilo de um criador e mede a aderência a esse estilo. Ele não promete alcance nem viralização.</p>
    </div>
  );
}

function Rabisco() {
  return (
    <svg className="rabisco" viewBox="0 0 120 12" preserveAspectRatio="none" aria-hidden="true">
      <path d="M2 8 C 22 3, 40 11, 60 6 S 98 3, 118 7" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}
