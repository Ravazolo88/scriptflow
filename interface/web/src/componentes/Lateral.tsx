import { Archive, BarChart3, ClipboardList, LayoutPanelLeft, LogOut, Plus, Search, Users, X } from "lucide-react";
import { useMemo, useState } from "react";
import { ir, type Rota } from "../App";
import type { Gasto, ResumoRoteiro, Usuario } from "../tipos";
import { grupoData, iniciais, num, tom, usd } from "../util";

const GRUPOS = ["Hoje", "Ontem", "Últimos 7 dias", "Antes"] as const;

export function Marca() {
  return (
    <div className="marca">
      <img className="marca-icone" src="/scriptflow-icone.png" alt="" />
      <span className="marca-nome"><span><b className="m-script">Script</b><b className="m-flow">Flow</b></span><small>roteiros no estilo de criadores</small></span>
    </div>
  );
}

interface Props {
  aoFechar: () => void;
  nomes: Record<string, string>;
  usuario: Usuario;
  rota: Rota;
  roteiros: ResumoRoteiro[];
  gasto: Gasto | null;
  aoSair: () => void;
}

export function Lateral({ aoFechar, nomes, usuario, rota, roteiros, gasto, aoSair }: Props) {
  const [buscando, setBuscando] = useState(false);
  const [busca, setBusca] = useState("");

  const grupos = useMemo(() => {
    const q = busca.trim().toLowerCase();
    const lista = roteiros.filter((r) => !q || r.titulo.toLowerCase().includes(q) || r.criador.toLowerCase().includes(q));
    return GRUPOS.map((g) => ({ g, itens: lista.filter((r) => grupoData(r.atualizado_em) === g) })).filter((x) => x.itens.length);
  }, [roteiros, busca]);

  const pct = gasto ? Math.min(100, (100 * gasto.total_usd) / (gasto.teto_usd || 1)) : 0;
  const atual = rota.tela === "workspace" ? rota.id : null;
  const item = (tela: Rota["tela"], rotulo: string, Icone: typeof BarChart3, caminho: string) => (
    <button className={`nav-item ${rota.tela === tela ? "ativo" : ""}`} onClick={() => ir(caminho)}>
      <Icone size={17} strokeWidth={1.7} />{rotulo}
    </button>
  );

  return (
    <aside className="lateral">
      <div className="lateral-topo"><Marca /><button className="icone-botao fechar-menu" aria-label="Fechar menu" onClick={aoFechar}><X size={18} /></button></div>
      <button className="botao primario largo" onClick={() => ir("/")}>
        <Plus size={16} />Novo roteiro
      </button>
      <nav className="nav">
        {item("workspace", "Workspace", LayoutPanelLeft, atual ? `/roteiro/${atual}` : "/")}
        {item("consumo", "Consumo", BarChart3, "/consumo")}
        {item("criadores", "Criadores", Users, "/criadores")}
        {item("rodada", "Rodada final", ClipboardList, "/rodada")}
        {item("acervo", "Acervo de rodadas", Archive, "/acervo")}
      </nav>

      <div className="lista-cabeca">
        {buscando ? (
          <input autoFocus className="busca-lateral" placeholder="Buscar roteiro…" value={busca}
            onChange={(e) => setBusca(e.target.value)} onKeyDown={(e) => e.key === "Escape" && (setBuscando(false), setBusca(""))} />
        ) : <b>Roteiros gerados</b>}
        <button className="icone-botao" aria-label={buscando ? "Fechar busca" : "Buscar"}
          onClick={() => { setBuscando(!buscando); setBusca(""); }}>
          {buscando ? <X size={15} /> : <Search size={15} />}
        </button>
      </div>
      <div className="lista-roteiros">
        {grupos.map(({ g, itens }) => (
          <section key={g}>
            <h6>{g.toUpperCase()}</h6>
            {itens.map((r) => (
              <button key={r.id} className={`roteiro-item ${atual === r.id ? "ativo" : ""}`} onClick={() => ir(`/roteiro/${r.id}`)}>
                <span className="ri-titulo">
                  {(r.status === "rodando" || r.status === "aguardando") && <i className={`ponto ${r.status}`} />}
                  {r.titulo}
                </span>
                <small>{[r.arquitetura, nomes[r.criador] ?? r.criador].filter(Boolean).join(" · ") || "sem geração ainda"}</small>
              </button>
            ))}
          </section>
        ))}
        {!roteiros.length && <p className="vazio-lista">Os roteiros gerados aparecem aqui.</p>}
        {!!roteiros.length && !grupos.length && <p className="vazio-lista">Nenhum roteiro com “{busca}”.</p>}
      </div>

      <div className="plano" title="Gasto da interface com geração e avaliação, contra o limite definido no servidor">
        <div className="plano-linha"><b>Teto de gasto com API</b><span>{num(pct, 0)}% usado</span></div>
        <div className="trilho"><div className="enche" style={{ width: `${pct}%` }} /></div>
        <small>{gasto ? `${usd(gasto.total_usd, 2)} de ${usd(gasto.teto_usd, 2)}` : "–"}</small>
      </div>
      <div className="pessoa">
        <span className="avatar" style={{ background: tom(usuario.nome) }}>{iniciais(usuario.nome)}</span>
        <span><b>{usuario.nome}</b><small>{usuario.papel}</small></span>
      </div>
      <button className="sair" onClick={aoSair}><LogOut size={15} />Sair da conta</button>
    </aside>
  );
}
