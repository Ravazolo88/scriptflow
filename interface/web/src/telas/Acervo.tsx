import { ArrowLeft, ChevronDown, Search } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { api } from "../api";
import { ir } from "../App";
import { VersaoCartao } from "../componentes/VersaoCartao";
import type { Config, ItemAcervo } from "../tipos";
import { num } from "../util";

interface Props {
  id: string | null;
  config: Config | null;
  aoGastar: () => void;
}

/** Roteiros das rodadas dos experimentos e das execuções pelo terminal: abrem sem gastar com a régua. */
export function Acervo({ id, config, aoGastar }: Props) {
  const [itens, setItens] = useState<ItemAcervo[] | null>(null);
  const [item, setItem] = useState<ItemAcervo | null>(null);
  const [erro, setErro] = useState("");
  const [f, setF] = useState({ origem: "", arquitetura: "", criador: "", busca: "" });

  useEffect(() => { api.acervo().then(setItens).catch((e) => setErro(e.message)); }, []);
  useEffect(() => {
    setItem(null);
    if (id) api.itemAcervo(id).then(setItem).catch((e) => setErro(e.message));
  }, [id]);

  const unicos = (k: keyof ItemAcervo) => [...new Set((itens ?? []).map((x) => String(x[k] ?? "")).filter(Boolean))].sort();
  const linhas = useMemo(() => (itens ?? []).filter((x) => (!f.origem || x.origem === f.origem) && (!f.arquitetura || x.arquitetura === f.arquitetura)
    && (!f.criador || x.criador === f.criador) && (!f.busca || x.tema.toLowerCase().includes(f.busca.toLowerCase()))), [itens, f]);
  const persona = (c: string) => config?.criadores.find((p) => p.id === c) ?? null;
  const seletor = (k: "origem" | "arquitetura" | "criador", todos: string) => (
    <label className="seletor"><ChevronDown size={15} />
      <select value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
        <option value="">{todos}</option>{unicos(k).map((o) => <option key={o}>{o}</option>)}
      </select>
    </label>
  );

  if (id) {
    return (
      <div className="tela">
        <header className="cabeca">
          <div>
            <span className="trilha">TCC UFPEL <i>/</i> ACERVO DE RODADAS</span>
            <h1>{item ? `No estilo de ${persona(item.criador)?.nome ?? item.criador}` : "…"}</h1>
          </div>
          <div className="cabeca-acoes"><button className="botao sec" onClick={() => ir("/acervo")}><ArrowLeft size={16} />Voltar ao acervo</button></div>
        </header>
        <div className="pagina estreita">
          {erro && <p className="erro">{erro}</p>}
          {!item ? <div className="carregando"><span className="giro" />Carregando…</div> : (
            <VersaoCartao persona={persona(item.criador)} aoGastar={aoGastar}
              d={{ titulo: item.tema, status: "pronto", arquitetura: item.arquitetura, criador: item.criador, tema: item.tema,
                gancho: item.gancho, roteiro: item.roteiro ?? "", pesquisa: item.pesquisa ?? "", regime: item.rotulo,
                origem: item.origem, chave_demo: item.chave_demo, linha_do_tempo: item.linha_do_tempo,
                metricas: item.metricas ?? { custo_usd: item.custo_usd } }} />
          )}
        </div>
      </div>
    );
  }

  return (
    <div className="tela">
      <header className="cabeca">
        <div>
          <span className="trilha">TCC UFPEL <i>/</i> ACERVO DE RODADAS</span>
          <h1>Roteiros anteriores</h1>
        </div>
      </header>
      <div className="pagina">
        <div className="linha-sub">
          <p>Execuções feitas pelo terminal e pela interface, e os roteiros da rodada final, que abrem sem gastar nada com a régua.</p>
        </div>
        {erro && <p className="erro">{erro}</p>}
        <div className="tabela-cabeca">
          <h2>Acervo <span className="etiqueta">{linhas.length} roteiros</span></h2>
          <div className="filtros">
            <label className="busca"><Search size={15} /><input placeholder="Buscar tema…" value={f.busca} onChange={(e) => setF({ ...f, busca: e.target.value })} /></label>
            {seletor("origem", "Todas as origens")}
            {seletor("arquitetura", "Todas as arquiteturas")}
            {seletor("criador", "Todos os criadores")}
          </div>
        </div>
        <div className="cartao tabela-wrap">
          <table className="tabela clicavel">
            <thead><tr><th>Data</th><th>Origem</th><th>Arquitetura</th><th>Criador</th><th>Tema</th><th className="n">US$</th></tr></thead>
            <tbody>
              {linhas.map((x) => (
                <tr key={x.id} onClick={() => ir(`/acervo/${encodeURIComponent(x.id)}`)}>
                  <td className="cinza">{x.data || "–"}</td>
                  <td>{x.origem}{x.rotulo && <small>{x.rotulo}</small>}</td>
                  <td><span className="etiqueta roxa">{x.arquitetura}</span></td>
                  <td>{persona(x.criador)?.nome ?? x.criador}</td>
                  <td>{x.tema}</td>
                  <td className="n">{num(x.custo_usd, 4)}</td>
                </tr>
              ))}
              {!linhas.length && <tr><td colSpan={6} className="vazio-tabela">{itens ? "Nada por aqui." : "Carregando…"}</td></tr>}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
