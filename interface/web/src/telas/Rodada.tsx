// 28/11: a rodada final de avaliação, só leitura. Mostra cada roteiro gravado e os números gravados com ele;
// nada aqui gera texto nem chama modelo.
import { useEffect, useState } from "react";
import { Check, Copy } from "lucide-react";
import { pedirGet } from "../api";
import { num, usd } from "../util";

interface Indice {
  temas: { id: string; tema: string }[];
  criadores: string[];
  condicoes: { id: string; rotulo: string; avaliados: number }[];
  amostras: number;
  avaliados: number;
  gerados: number;
  nomes: Record<string, string>;
  apresenta: Record<string, string>;
  tabela: { condicao: string; rotulo: string; n: number; juiz_media: number | null;
    por_criador: Record<string, { acertos: number; n: number; pct: number }> }[];
}

interface Item {
  condicao: string; rotulo: string; criador: string; tema: string; amostra: number; roteiro: string;
  avaliado: boolean; palavras: number; copia_ok: boolean | null; ficha: string; pesquisa: string;
  regua: null | { acertou: boolean; atribuido: string; posicao: number; margem: number;
    distancias: { criador: string; distancia: number }[] };
  juiz: null | { nota: number; justificativa: string };
  execucao: { segundos: number | null; chamadas: number | null; tokens_entrada: number | null; tokens_saida: number | null;
    custo_usd: number | null; provedores: Record<string, number>; temperatura: number | null };
}

export function Rodada() {
  const [ind, setInd] = useState<Indice | null>(null);
  const [erro, setErro] = useState("");
  const [sel, setSel] = useState({ condicao: "A1", criador: "CienciaTodoDia", tema: "frango", amostra: 1 });
  const [item, setItem] = useState<Item | null>(null);

  useEffect(() => { pedirGet<Indice>("/api/rodada/indice").then(setInd).catch((e) => setErro(e.message)); }, []);
  useEffect(() => {
    setItem(null);
    const q = new URLSearchParams({ ...sel, amostra: String(sel.amostra) });
    pedirGet<Item>(`/api/rodada/item?${q}`).then(setItem).catch((e) => setErro(e.message));
  }, [sel]);

  const nome = (c: string) => ind?.nomes[c] ?? c;
  const generico = sel.condicao === "generico";
  const [copiado, setCopiado] = useState(false);
  // mesma marca que o VersaoCartao põe na cópia: o roteiro é gerado no estilo do criador e não é fala dele
  // (o roteiro genérico não parte de criador nenhum, então leva a marca sem nome)
  const copiar = async () => {
    if (!item) return;
    const quem = generico ? "" : nome(item.criador);
    const marca = quem ? `Roteiro gerado a partir do estilo de ${quem}. Não é fala de ${quem}.`
      : "Roteiro gerado por ScriptFlow a partir de estilos de criadores. Não é fala de nenhum criador.";
    try { await navigator.clipboard.writeText(`${item.roteiro.trimEnd()}

${marca}`); setCopiado(true); setTimeout(() => setCopiado(false), 1600); } catch { /* sem área de transferência */ }
  };

  return (
    <div className="tela">
      <header className="cabeca">
        <div>
          <span className="trilha">TCC UFPEL <i>/</i> RODADA FINAL</span>
          <h1>Rodada final de avaliação</h1>
        </div>
      </header>
      <div className="pagina">
        <div className="linha-sub">
          <p>Os roteiros da rodada final como foram gravados, sem gerar nada de novo. {ind && <>São {ind.gerados.toLocaleString("pt-BR")} roteiros
            ({ind.temas.length} temas × {ind.criadores.length} criadores × {ind.amostras} amostras × {ind.condicoes.length} condições),
            dos quais {ind.avaliados.toLocaleString("pt-BR")} foram avaliados.</>} Os números de cada roteiro são os gravados na rodada.</p>
        </div>
        {erro && <div className="faixa-erro">{erro}</div>}
        {!ind ? <div className="carregando"><span className="giro" />Carregando a rodada…</div> : (<>
          <section className="cartao painel rodada-filtros">
            <span className="rotulo">Condição</span>
            <div className="aberturas">{ind.condicoes.map((c) => (
              <button key={c.id} className={`etq ${sel.condicao === c.id ? "ativa" : ""}`} aria-pressed={sel.condicao === c.id}
                onClick={() => setSel({ ...sel, condicao: c.id })}>{c.rotulo}</button>))}</div>
            <div className="rodada-linha">
              <label><span className="rotulo">{generico ? "Criador comparado pela régua" : "Criador"}</span>
                <select value={sel.criador} onChange={(e) => setSel({ ...sel, criador: e.target.value })}>
                  {ind.criadores.map((c) => <option key={c} value={c}>{nome(c)}{ind.apresenta[c] ? ` (${ind.apresenta[c]})` : ""}</option>)}
                </select></label>
              <label><span className="rotulo">Tema</span>
                <select value={sel.tema} onChange={(e) => setSel({ ...sel, tema: e.target.value })}>
                  {ind.temas.map((t) => <option key={t.id} value={t.id}>{t.tema}</option>)}
                </select></label>
            </div>
            <span className="rotulo">Amostra</span>
            <div className="aberturas">{Array.from({ length: ind.amostras }, (_, i) => i + 1).map((a) => (
              <button key={a} className={`etq ${sel.amostra === a ? "ativa" : ""}`} aria-pressed={sel.amostra === a}
                onClick={() => setSel({ ...sel, amostra: a })}>{a}</button>))}</div>
            {generico && <p className="ajuda">O roteiro genérico é gerado sem transcrições de criador nenhum; o criador escolhido aqui é só o que a régua compara.</p>}
          </section>

          {!item ? <div className="carregando"><span className="giro" />Carregando o roteiro…</div> : (
            <div className="rodada-grade">
              <section className="cartao painel">
                <span className="olho">{item.rotulo} · {nome(item.criador)} · amostra {item.amostra}</span>
                <h3>{item.tema}</h3>
                <div className="rodada-texto">{item.roteiro}</div>
                <p className="ajuda">{item.palavras} palavras.</p>
                <button className="botao texto" onClick={copiar}>{copiado ? <Check size={15} /> : <Copy size={15} />}{copiado ? "Copiado" : "Copiar"}</button>
                {!!item.ficha && <details className="explica"><summary>Ficha de estilo (A3)</summary><div className="rodada-texto">{item.ficha}</div></details>}
                {!!item.pesquisa && <details className="explica"><summary>Pesquisa fixa do tema</summary><div className="rodada-texto">{item.pesquisa}</div></details>}
              </section>
              <div className="rodada-lado">
                <section className="cartao painel">
                  <span className="olho">Régua de estilo</span>
                  {!item.avaliado || !item.regua ? <p className="ajuda">Este roteiro ficou fora da avaliação.</p> : (<>
                    <p><b>{item.regua.acertou ? "Acertou" : "Errou"}</b>: atribuído a {nome(item.regua.atribuido)}; {nome(item.criador)} ficou em {item.regua.posicao}º de 7.</p>
                    <table className="mini"><thead><tr><th>Criador</th><th className="n">Distância</th></tr></thead>
                      <tbody>{item.regua.distancias.map((d, i) => (
                        <tr key={d.criador} className={d.criador === item.criador ? "destaque" : ""}><td>{i + 1}º {nome(d.criador)}</td><td className="n">{num(d.distancia, 3)}</td></tr>
                      ))}</tbody></table>
                    <p className="ajuda">Menor distância, mais perto. Diferença entre o 1º e o 2º: {num(item.regua.margem, 3)}.</p>
                  </>)}
                </section>
                <section className="cartao painel">
                  <span className="olho">Juiz</span>
                  {item.juiz ? (<><p>Nota: <b>{num(item.juiz.nota, 0)}</b></p><p className="ajuda">{item.juiz.justificativa}</p></>)
                    : <p className="ajuda">Sem nota do juiz gravada.</p>}
                </section>
                <section className="cartao painel">
                  <span className="olho">Execução gravada</span>
                  <table className="mini"><tbody>
                    <tr><td>Tempo</td><td className="n">{num(item.execucao.segundos)} s</td></tr>
                    <tr><td>Chamadas ao gerador</td><td className="n">{item.execucao.chamadas}</td></tr>
                    <tr><td>Tokens de entrada</td><td className="n">{item.execucao.tokens_entrada?.toLocaleString("pt-BR")}</td></tr>
                    <tr><td>Tokens de saída</td><td className="n">{item.execucao.tokens_saida?.toLocaleString("pt-BR")}</td></tr>
                    <tr><td>Custo</td><td className="n">{usd(item.execucao.custo_usd ?? 0, 6)}</td></tr>
                    <tr><td>Temperatura</td><td className="n">{num(item.execucao.temperatura)}</td></tr>
                    <tr><td>Provedor</td><td className="n">{Object.keys(item.execucao.provedores).join(", ")}</td></tr>
                  </tbody></table>
                </section>
              </div>
            </div>
          )}

          <details className="cartao painel explica" id="tabela-rodada">
            <summary>Acerto da régua por condição e criador (%), nos roteiros avaliados</summary>
            <table className="mini">
              <thead><tr><th>Condição</th>{ind.criadores.map((c) => <th key={c} className="n">{nome(c)}</th>)}<th className="n">Média</th><th className="n">Juiz</th></tr></thead>
              <tbody>{ind.tabela.map((l) => {
                const ps = ind.criadores.map((c) => l.por_criador[c]!.pct);
                return (<tr key={l.condicao} data-condicao={l.condicao}><td>{l.rotulo}</td>
                  {ps.map((p, i) => <td key={i} className="n" data-criador={ind.criadores[i]}>{num(p, 1)}</td>)}
                  <td className="n" data-media>{num(ps.reduce((a, b) => a + b, 0) / ps.length, 1)}</td>
                  <td className="n" data-juiz>{l.juiz_media == null ? "–" : num(l.juiz_media, 2)}</td></tr>);
              })}</tbody>
            </table>
            <p className="ajuda">Cada célula é a média dos seis temas do criador, e a média final é a dos sete criadores, cada um com o mesmo peso. Um roteiro da A1 (Paulo Jubilut, lentilha, amostra 7) ficou fora da avaliação.</p>
          </details>
        </>)}
      </div>
    </div>
  );
}

