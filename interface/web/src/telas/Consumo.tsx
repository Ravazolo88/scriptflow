import { ArrowDown, ArrowUpRight, Calendar, ChevronDown, Download, FileText, Gauge, Info, Layers, Search, Wallet } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { ir } from "../App";
import type { Config, Consumo as TConsumo } from "../tipos";
import { baixar, dataHora, inteiro, milhar, num, usd } from "../util";

const PERIODOS = [{ dias: 7, rotulo: "Últimos 7 dias" }, { dias: 30, rotulo: "Últimos 30 dias" }, { dias: 0, rotulo: "Desde o início" }];
const fmtDia = (iso: string, comAno = false) =>
  new Date(iso + "T12:00:00").toLocaleDateString("pt-BR", { day: "numeric", month: "short", ...(comAno ? { year: "numeric" } : {}) }).replace(/\./g, "");

/** Passo do eixo (1, 2 ou 5 × 10^k) que divide o máximo em umas três faixas. */
function passoRedondo(max: number): number {
  const alvo = max / 3;
  const e = 10 ** Math.floor(Math.log10(Math.max(alvo, 1)));
  return [1, 2, 5, 10].map((m) => m * e).find((v) => v >= alvo) ?? 10 * e;
}

function Grafico({ serie }: { serie: TConsumo["por_dia"] }) {
  const [foco, setFoco] = useState<number | null>(null);
  const max = Math.max(...serie.map((s) => s.tokens), 1);
  const passo = passoRedondo(max);
  const topo = Math.max(passo * Math.ceil(max / passo), passo);
  const linhas = Array.from({ length: Math.round(topo / passo) + 1 }, (_, i) => i * passo).reverse();
  const poucos = serie.length <= 31;
  return (
    <div className="grafico">
      <div className="eixo-y">{linhas.map((v) => <span key={v} style={{ bottom: `${(100 * v) / topo}%` }}>{milhar(v)}</span>)}</div>
      <div className="plot">
        {linhas.map((v) => <i key={v} className="grade" style={{ bottom: `${(100 * v) / topo}%` }} />)}
        <div className="barras-dia">
          {serie.map((s, i) => {
            const ultimo = i === serie.length - 1;
            return (
              <div key={s.dia} className={`coluna ${ultimo ? "hoje" : ""}`} onMouseEnter={() => setFoco(i)} onMouseLeave={() => setFoco(null)}>
                <div className="barra-v" style={{ height: `${Math.max((100 * s.tokens) / topo, s.tokens ? 1.5 : 0.6)}%` }}>
                  {(poucos || foco === i) && <span className="valor">{s.tokens ? milhar(s.tokens) : "—"}</span>}
                </div>
                {(poucos || i % Math.ceil(serie.length / 10) === 0 || ultimo) && <span className="dia">{fmtDia(s.dia)}</span>}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

export function Consumo({ config }: { config: Config | null }) {
  const nome = (id: string) => config?.criadores.find((c) => c.id === id)?.nome ?? id;
  const [dias, setDias] = useState(7);
  const [d, setD] = useState<TConsumo | null>(null);
  const [erro, setErro] = useState("");
  const [busca, setBusca] = useState("");
  const [autor, setAutor] = useState("");
  const [menu, setMenu] = useState(false);

  useEffect(() => {
    setErro("");
    api.consumo(dias).then(setD).catch((e) => setErro(e.message));
  }, [dias]);

  const autores = useMemo(() => [...new Set((d?.por_roteiro ?? []).map((x) => x.autor))].sort(), [d]);
  const linhas = useMemo(() => {
    const q = busca.trim().toLowerCase();
    return (d?.por_roteiro ?? []).filter((x) => (!autor || x.autor === autor) && (!q || x.titulo.toLowerCase().includes(q)));
  }, [d, busca, autor]);
  const total = linhas.reduce((s, x) => ({ tokens: s.tokens + x.tokens, custo: s.custo + x.custo_usd }), { tokens: 0, custo: 0 });

  const exportar = () => {
    if (!d) return;
    const cab = ["roteiro", "autor", "criadores", "modelo", "arquiteturas", "execucoes", "tokens", "custo_usd", "ultima_execucao"];
    const q = (v: string | number) => `"${String(v).replace(/"/g, '""')}"`;
    const corpo = linhas.map((x) => [x.titulo, x.autor, x.personas.map(nome).join(" | "), x.modelos.join(" | "), x.arquiteturas.join(" | "),
      x.execucoes, x.tokens, x.custo_usd.toFixed(6), x.ultima].map(q).join(","));
    baixar(`consumo_${d.inicio}_${d.fim}.csv`, [cab.join(","), ...corpo].join("\n"));
  };

  const ind = d?.indicadores;
  const pctTeto = d ? Math.min(100, (100 * d.teto.gasto_usd) / (d.teto.teto_usd || 1)) : 0;
  const periodo = PERIODOS.find((p) => p.dias === dias)!;

  return (
    <div className="tela">
      <header className="cabeca">
        <div>
          <span className="trilha">TCC UFPEL <i>/</i> VISÃO DA CONTA</span>
          <h1>Consumo da conta</h1>
        </div>
        <div className="cabeca-acoes">
          <div className="menu-wrap">
            <button className="botao sec" onClick={() => setMenu(!menu)}>
              <Calendar size={16} />{d ? `${fmtDia(d.inicio)} – ${fmtDia(d.fim, true)}` : periodo.rotulo}<ChevronDown size={14} />
            </button>
            {menu && (
              <ul className="menu">
                {PERIODOS.map((p) => (
                  <li key={p.dias}><button className={p.dias === dias ? "ativo" : ""} onClick={() => { setDias(p.dias); setMenu(false); }}>{p.rotulo}</button></li>
                ))}
              </ul>
            )}
          </div>
          <button className="botao sec" onClick={exportar} disabled={!linhas.length}><Download size={16} />Exportar CSV</button>
        </div>
      </header>

      <div className="pagina">
        <div className="linha-sub">
          <p>Consumo de tokens e custo de geração e avaliação por período. {periodo.rotulo}, em todas as contas.</p>
          <span className="etiqueta">custos em dólar, como a API cobra</span>
        </div>
        {erro && <p className="erro">{erro}</p>}

        <div className="kpis">
          <div className="cartao kpi">
            <span className="kpi-rot">Tokens utilizados<Layers size={16} /></span>
            <b>{ind ? inteiro(ind.tokens) : "–"}</b>
            <small>{ind ? `${inteiro(ind.tokens_entrada)} entrada · ${inteiro(ind.tokens_saida)} saída` : ""}</small>
          </div>
          <div className="cartao kpi">
            <span className="kpi-rot">Custo no período<Wallet size={16} /></span>
            <b>{ind ? usd(ind.custo_usd, 2) : "–"}</b>
            <small>{ind ? `${usd(ind.custo_usd, 4)} · só geração` : ""}</small>
          </div>
          <div className="cartao kpi">
            <span className="kpi-rot">Roteiros gerados<FileText size={16} /></span>
            <b>{ind ? ind.roteiros : "–"}</b>
            <small>{ind ? `${ind.autores} ${ind.autores === 1 ? "autor" : "autores"} · ${ind.personas} ${ind.personas === 1 ? "criador" : "criadores"}` : ""}</small>
          </div>
          <div className="cartao kpi">
            <span className="kpi-rot">Teto de gasto com API utilizado<Gauge size={16} /></span>
            <b>{d ? `${num(pctTeto, 0)}%` : "–"}</b>
            <div className="trilho"><div className="enche" style={{ width: `${pctTeto}%` }} /></div>
            <small>{d ? `${usd(d.teto.gasto_usd, 2)} de ${usd(d.teto.teto_usd, 2)} · geração + avaliação, desde o início` : ""}</small>
          </div>
        </div>

        <section className="cartao bloco-grafico">
          <header>
            <div><h3>Geração ao longo do tempo</h3><small>Tokens consumidos por dia · todas as contas</small></div>
            <span className="legenda-ponto"><i />Tokens utilizados</span>
          </header>
          {d ? <Grafico serie={d.por_dia} /> : <div className="carregando"><span className="giro" />Carregando…</div>}
        </section>

        <div className="tabela-cabeca">
          <div>
            <h2>Consumo por roteiro <span className="etiqueta">{linhas.length} {linhas.length === 1 ? "roteiro" : "roteiros"}</span></h2>
            <small>Cada roteiro, com seu uso detalhado. Inclui todas as versões e as gerações que pararam no meio.</small>
          </div>
          <div className="filtros">
            <label className="busca"><Search size={15} /><input placeholder="Buscar roteiro…" value={busca} onChange={(e) => setBusca(e.target.value)} /></label>
            <label className="seletor"><ChevronDown size={15} />
              <select value={autor} onChange={(e) => setAutor(e.target.value)}>
                <option value="">Todos os autores</option>
                {autores.map((a) => <option key={a}>{a}</option>)}
              </select>
            </label>
          </div>
        </div>

        <div className="cartao tabela-wrap">
          <table className="tabela">
            <thead>
              <tr><th>Roteiro / mais recentes <ArrowDown size={12} /></th><th>Autor</th><th>Criador</th><th>Modelo</th><th>Arquitetura</th>
                <th className="n">Tokens</th><th className="n">Custo</th></tr>
            </thead>
            <tbody>
              {linhas.map((x, i) => (
                <tr key={x.id} className={i === 0 ? "destaque" : ""}>
                  <td>
                    {x.meu ? <button className="link-linha" onClick={() => ir(`/roteiro/${x.id}`)}>{x.titulo} <ArrowUpRight size={13} /></button> : <span>{x.titulo}</span>}
                    <small>{dataHora(x.ultima)} · {x.execucoes} {x.execucoes === 1 ? "execução" : "execuções"}</small>
                  </td>
                  <td>{x.autor}</td>
                  <td>{x.personas.map((p) => <span key={p} className="etiqueta">{nome(p)}</span>)}</td>
                  <td className="cinza">{x.modelos.join(", ")}</td>
                  <td>{x.arquiteturas.map((a) => <span key={a} className="etiqueta roxa">{a}</span>)}</td>
                  <td className="n">{inteiro(x.tokens)}</td>
                  <td className="n">{usd(x.custo_usd, 4)}</td>
                </tr>
              ))}
              {!linhas.length && <tr><td colSpan={7} className="vazio-tabela">{d ? "Nenhuma geração neste período." : "Carregando…"}</td></tr>}
            </tbody>
            {!!linhas.length && (
              <tfoot><tr><td colSpan={5}>Total no período · {linhas.length} {linhas.length === 1 ? "roteiro" : "roteiros"}</td>
                <td className="n">{inteiro(total.tokens)}</td><td className="n">{usd(total.custo, 4)}</td></tr></tfoot>
            )}
          </table>
        </div>
        <div className="rodape-pagina">
          <span>{d ? `Atualizado em ${dataHora(d.atualizado_em)} · Horário de Brasília` : ""}</span>
          <span>Exibindo {linhas.length} de {d?.por_roteiro.length ?? 0} roteiros</span>
        </div>
        <p className="nota-rodape"><Info size={14} />Os custos somam tokens de entrada e saída pela tabela de preços de core/config.py.
          O limite de gasto vale para o servidor inteiro e inclui a avaliação.</p>
      </div>
    </div>
  );
}
