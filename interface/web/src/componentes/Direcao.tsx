// Painel "Direção criativa": persona (criador), modelo, arquitetura e as opções de cada uma.
import { CheckCircle2, ChevronDown, Lock, SlidersHorizontal } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Arquitetura, Config, Direcao as TDirecao } from "../tipos";
import { NOME_ARQ, iniciais, nomeModelo, tom } from "../util";

interface Props {
  config: Config | null;
  direcao: TDirecao;
  aoMudar: (d: TDirecao) => void;
  travado: boolean;
  aoUsarTema?: (tema: string) => void;
}

export function Direcao({ config, direcao, aoMudar, travado, aoUsarTema }: Props) {
  const [aberto, setAberto] = useState(false);
  const caixa = useRef<HTMLDivElement>(null);
  const personas = config?.criadores ?? [];
  const p = personas.find((x) => x.id === direcao.criador) ?? personas[0];
  const a1 = direcao.arquitetura === "A1";
  const mudar = (parcial: Partial<TDirecao>) => aoMudar({ ...direcao, ...parcial });

  useEffect(() => {
    if (!aberto) return;
    const fora = (e: MouseEvent) => !caixa.current?.contains(e.target as Node) && setAberto(false);
    document.addEventListener("mousedown", fora);
    return () => document.removeEventListener("mousedown", fora);
  }, [aberto]);

  return (
    <section className="cartao lado direcao">
      <h3><SlidersHorizontal size={17} />Direção criativa</h3>

      <span className="rotulo">No estilo de qual criador?</span>
      <div className="seletor-persona" ref={caixa}>
        <button className="persona-atual" onClick={() => setAberto(!aberto)} disabled={!personas.length} aria-expanded={aberto}>
          <span className="avatar" style={{ background: p ? tom(p.nome) : undefined }}>{p ? iniciais(p.nome) : "…"}</span>
          <span className="persona-texto"><b>{p?.nome ?? "Carregando…"}</b><small>{p?.apresentador || ""}</small></span>
          <ChevronDown size={16} />
        </button>
        {aberto && (
          <ul className="persona-lista" role="listbox">
            {personas.map((x) => (
              <li key={x.id}>
                <button className={x.id === p?.id ? "ativa" : ""} onClick={() => { mudar({ criador: x.id }); setAberto(false); }}>
                  <span className="avatar" style={{ background: tom(x.nome) }}>{iniciais(x.nome)}</span>
                  <span className="persona-texto"><b>{x.nome}</b><small>{x.apresentador || ""}</small></span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
      {p && <p className="descricao">{p.descricao}</p>}

      <div className="linha-modelo" title="O mesmo gerador nas três arquiteturas: só a orquestração varia.">
        <span className="rotulo">Modelo</span><span className="caixa-fixa"><Lock size={12} />{nomeModelo(config?.modelo)}</span>
      </div>

      <span className="rotulo">Arquitetura</span>
      <div className="arqs">
        {(["A1", "A2", "A3"] as Arquitetura[]).map((a) => (
          <button key={a} className={`arq ${direcao.arquitetura === a ? "ativo" : ""}`} onClick={() => mudar({ arquitetura: a })}>
            <span className="arq-cod">{a}</span>
            <span className="arq-texto"><b>{NOME_ARQ[a]!.curto}</b>{direcao.arquitetura === a && <small>{NOME_ARQ[a]!.desc}</small>}</span>
            {direcao.arquitetura === a && <CheckCircle2 size={17} />}
          </button>
        ))}
      </div>

      {/* 18/11: o seletor de exemplos da A1 (n_exemplos) segue no código, mas não aparece na tela; a A1 usa todos os 12 */}
      {a1 ? null : (
        <>
          <span className="rotulo">Pesquisa de partida <em>· opcional</em></span>
          <select value={direcao.pesquisa_salva ?? ""} onChange={(e) => mudar({ pesquisa_salva: e.target.value || null })}>
            <option value="">Pesquisar na web agora</option>
            {config?.pesquisas_salvas.map((s) => <option key={s.chave} value={s.chave}>{s.tema}{s.autor ? ` · salva por ${s.autor}` : ""}</option>)}
          </select>
          {direcao.pesquisa_salva && (() => {
            const s = config?.pesquisas_salvas.find((x) => x.chave === direcao.pesquisa_salva);
            return (
              <p className="ajuda">Usa a pesquisa salva e pula a busca. O tema da pesquisa vai para o campo do pedido; é só enviar.
                {s && aoUsarTema && <> <button type="button" className="link" onClick={() => aoUsarTema(s.tema)}>Usar o tema da pesquisa</button></>}
              </p>
            );
          })()}
        </>
      )}

      <p className="rodape-lado">{travado ? "Há uma geração em andamento; a mudança vale para o próximo pedido."
        : a1 ? "As escolhas acima valem para os próximos pedidos deste roteiro."
        : "As escolhas acima valem para os próximos pedidos deste roteiro. O criador escolhido aqui é o mesmo do começo ao fim; na A2 e na A3, você só o confirma no caminho."}</p>
    </section>
  );
}
