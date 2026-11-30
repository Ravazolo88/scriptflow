// Painéis de avaliação do roteiro (interface/avaliacao.py): aderência, cópia, caricatura,
// estrutura (sob demanda), ancoragem na pesquisa (sob demanda) e o perfil do criador.
import { useEffect, useState, type ReactNode } from "react";
import { api } from "../api";
import type { Aderencia, Caricatura, Fidelidade, Oratoria, Perfil, Regua } from "../tipos";
import { NOME_FUNCAO, NOME_RECURSO, nomeCriador, num } from "../util";

export interface Alvo {
  texto: string;
  criador: string;
  pesquisa: string;
  chave_demo: string | null;
}

type Estado<T> = { fase: "parado" } | { fase: "carregando" } | { fase: "ok"; dado: T } | { fase: "erro"; msg: string };

function usePainel<T>(painel: string, alvo: Alvo, automatico: boolean, aoTerminar?: (d: T) => void, aoGastar?: () => void) {
  const [e, setE] = useState<Estado<T>>({ fase: "parado" });
  const rodar = () => {
    setE({ fase: "carregando" });
    api.avaliar<T>(painel, alvo)
      .then((d) => { setE({ fase: "ok", dado: d }); aoTerminar?.(d); })
      .catch((err) => setE({ fase: "erro", msg: err.message }))
      .finally(() => aoGastar?.());
  };
  useEffect(() => {
    if (automatico) rodar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [alvo.texto, alvo.criador]);
  return [e, rodar] as const;
}

function Painel({ titulo, olho, largo, children }: { titulo: string; olho: string; largo?: boolean; children: ReactNode }) {
  return (
    <section className={`painel ${largo ? "largo" : ""}`}>
      <header><h4>{titulo}</h4><span className="olho">{olho}</span></header>
      <div className="corpo">{children}</div>
    </section>
  );
}

function Corpo<T>({ e, render, sobDemanda }: { e: Estado<T>; render: (d: T) => ReactNode; sobDemanda?: ReactNode }) {
  if (e.fase === "parado") return <>{sobDemanda}</>;
  if (e.fase === "carregando") return <div className="carregando"><span className="giro" />Calculando…</div>;
  if (e.fase === "erro") return <p className="erro">{e.msg}</p>;
  return <>{render(e.dado)}</>;
}

const Nota = ({ t }: { t?: string }) => (t ? <p className="nota">{t}</p> : null);
const Chip = ({ ok, children }: { ok: boolean | "meio"; children: ReactNode }) =>
  <span className={`chip ${ok === "meio" ? "meio" : ok ? "ok" : "ruim"}`}>{children}</span>;

function Barras({ regua, alvo }: { regua: Regua; alvo: string }) {
  const ds = regua.distancias.map((x) => x.distancia);
  const mx = Math.max(...ds), mn = Math.min(...ds);
  return (
    <div className="barras">
      {regua.distancias.map((x, i) => {
        const w = mx === mn ? 100 : 12 + (88 * (mx - x.distancia)) / (mx - mn);
        return (
          <div key={x.criador} className={`barra ${x.criador === alvo ? "alvo" : ""} ${i === 0 ? "topo" : ""}`}>
            <span>{nomeCriador(x.criador)}</span>
            <div className="trilho"><div className="enche" style={{ width: `${w}%` }} /></div>
          </div>
        );
      })}
    </div>
  );
}


// 24/10: explicação didática de cada medida, aberta só quando a pessoa quer (o que é, um exemplo, como ler)
function Explica({ titulo, children }: { titulo: string; children: ReactNode }) {
  return <details className="explica"><summary>{titulo} Com exemplo</summary><div>{children}</div></details>;
}

const EXPLICA_REGUA = (
  <Explica titulo="O que é a régua de estilo?">
    <p>Uma conta feita só com código, sem perguntar a nenhum modelo, que responde: <b>este texto parece de qual dos 7 criadores?</b></p>
    <p>Ela olha coisas que a pessoa repete sem perceber, e não o assunto:</p>
    <ul>
      <li><b>Palavras de função</b> ("de", "que", "pra", "isso"): no Ciência Todo Dia, "pra" aparece 0,76 vez a cada 100 palavras; no Drauzio Varella, nenhuma.</li>
      <li><b>Ritmo das frases</b>: um criador usa frases mais curtas e mais vírgulas do que outro.</li>
      <li><b>Letras com o assunto apagado</b>: "O céu é azul porque a luz se espalha" vira "O *** é **** porque a *** se *******". Sobra o esqueleto da frase, que é do jeito de falar, e não do tema.</li>
      <li><b>Marcas de fala</b>: "né", "aí", "a gente", "tá".</li>
    </ul>
    <p>O perfil de cada criador é feito com as transcrições dos vídeos reservados para a avaliação (15 por criador; 14 no Manual do Mundo), que o gerador nunca lê. O roteiro vai para o criador de perfil mais próximo. Nas transcrições dos vídeos lidos pelo gerador, a régua acerta o criador em 71,4% dos casos (acerto da régua nos vídeos reais); nos vídeos reservados, deixando um vídeo reservado de fora por vez, em 76,9%. No acaso, seriam 14,3%.</p>
    <p><b>Como ler as barras:</b> quem está em cima é o criador de estilo mais próximo do roteiro. O ideal é o criador pedido (em destaque) no topo.</p>
    <p><b>Margem:</b> é a diferença entre a distância do 2º e a do 1º colocado. Abaixo de 0,2 a atribuição é incerta (nos vídeos reais lidos pelo gerador, a régua acertou metade deles nessa faixa); de 0,5 em diante ela é firme.</p>
  </Explica>
);


const EXPLICA_FORMA = (
  <Explica titulo="O que são forma e tamanho?">
    <p>Compara o começo, o fim e o tamanho do roteiro com o que o criador faz nos vídeos dele.</p>
    <ul>
      <li><b>1ª frase é pergunta</b>: um roteiro do Drauzio Varella que abre com "Você sabia...?" foge do jeito dele, que raramente abre com pergunta.</li>
      <li><b>Fórmula pronta</b>: "Você sabia que...", "Já parou para pensar...". Os vídeos reais quase não usam.</li>
      <li><b>Pede algo no fim</b>: "comenta aí", "segue para mais".</li>
      <li><b>Palavras</b>: a faixa vai do vídeo mais curto ao mais longo da maioria (10% a 90%). O pedido ao gerador já informa o tamanho e a forma; por isso eles aparecem à parte, fora do resultado da régua de estilo.</li>
    </ul>
  </Explica>
);

const EXPLICA_CARICATURA = (
  <Explica titulo="O que é a caricatura?">
    <p>Reproduzir exagerando, como num programa de humor: o modelo pega uma marca do criador e repete demais, ou usa marcas que ele nunca diz.</p>
    <p><b>Exemplo:</b> o Atila Iamarino diz "não é" 0,09 vez a cada 100 palavras. Se o roteiro diz 1,54, o modelo está exagerando um tique, no caso o seu próprio ("não é X, é Y").</p>
    <p>"A cada 100 palavras" é uma taxa, como "por cento": serve para comparar um roteiro de 200 palavras com um vídeo de 300 sem que o maior pareça usar mais só por ser maior.</p>
    <p><b>Como ler:</b> coluna da esquerda, o roteiro; da direita, o criador. O esperado é ficar próximo. Em vermelho, marcas que o criador nunca usa.</p>
  </Explica>
);

// Limiares (0,2 e 0,5) tirados da distribuição das margens nos vídeos reais; ver MARGEM_PEQUENA em avaliacao.py
const LEITURA_MARGEM: Record<string, string> = {
  pequena: "Margem pequena: o 1º e o 2º ficaram quase empatados, então a atribuição é incerta.",
  media: "Margem média: o 1º colocado se destaca, mas ainda com alguma chance de troca.",
  grande: "Margem grande: o 1º colocado se destaca com folga, então a atribuição é firme.",
};

function PAderencia({ r, criador }: { r: Aderencia; criador: string }) {
  const v = r.reguas.v2, t = r.tamanho;
  return (
    <>
      <p className="ajuda">Posição de {nomeCriador(criador)} na régua de estilo: {v.posicao}º de {r.n_criadores}. Mais próximo: {nomeCriador(v.mais_proximo)}.</p>
      {v.margem && (
        <p className="ajuda margem">
          Margem entre o 1º e o 2º colocado: <b>{num(v.margem.valor, 2)}</b>. {LEITURA_MARGEM[v.margem.nivel]}
        </p>
      )}
      <div className="tres">
        <div><h5>Régua de estilo · mais perto em cima</h5><Barras regua={v} alvo={criador} />{EXPLICA_REGUA}</div>
        <div>
          <h5>Forma e tamanho</h5>
          <table className="mini">
            <thead><tr><th>Traço</th><th className="n">Roteiro</th><th className="n">{nomeCriador(criador)}</th></tr></thead>
            <tbody>
              {r.forma.map((f) => (
                <tr key={f.traco}><td>{f.traco}</td><td className="n">{f.roteiro ? "sim" : "não"}</td><td className="n">{f.criador_pct}% dos vídeos</td></tr>
              ))}
              <tr><td>Palavras</td><td className="n">{t.palavras}</td><td className="n">{t.p10} a {t.p90}</td></tr>
            </tbody>
          </table>
          <p className="ajuda">{t.dentro ? "Tamanho dentro da faixa do criador." : "Tamanho fora da faixa do criador."} O pedido ao gerador já informa o tamanho e a forma;
            por isso eles aparecem à parte, fora do resultado da régua de estilo.</p>
          {EXPLICA_FORMA}
        </div>
      </div>
      <details className="det">
        <summary>Traços legíveis, roteiro × criador</summary>
        <table className="mini">
          <thead><tr><th>Traço</th><th className="n">Roteiro</th><th className="n">{nomeCriador(criador)}</th></tr></thead>
          <tbody>
            {r.tracos.map((x) => (
              <tr key={x.traco}><td>{x.traco}</td><td className="n">{num(x.roteiro)}{x.unidade}</td><td className="n">{num(x.criador)}{x.unidade}</td></tr>
            ))}
          </tbody>
        </table>
      </details>
      <Nota t={r.nota_texto} />
    </>
  );
}

function PCaricatura({ r }: { r: Caricatura }) {
  return (
    <>
      <p className="chips">
        {r.molde ? <><Chip ok={false}>abre em molde</Chip> <span className="mono">“{r.molde}…”</span></> : <Chip ok>abertura sem molde</Chip>}
        {r.pois_e ? <Chip ok={false}>“pois é” × {r.pois_e}</Chip> : <Chip ok>sem “pois é”</Chip>}
      </p>
      <p className="ajuda">Marcas de fala a cada 100 palavras: roteiro · criador. Em vermelho, marcas que o criador nunca usa.</p>
      <div className="marcas">
        {r.marcas.length ? r.marcas.map((m) => (
          <div key={m.marca} className={`marca-l ${m.roteiro > 0 && m.criador === 0 ? "alerta" : ""}`}>
            <span>{m.marca}</span><span>{num(m.roteiro, 2)}</span><span>{num(m.criador, 2)}</span>
          </div>
        )) : <span className="ajuda">nenhuma</span>}
      </div>
      {EXPLICA_CARICATURA}
      <Nota t={r.nota} />
    </>
  );
}

function POratoria({ r }: { r: Oratoria }) {
  const presentes = new Set<string>();
  r.blocos.forEach((b) => b.trechos.forEach((t) => t.recurso && presentes.add(t.recurso)));
  return (
    <>
      <div className="legenda">
        {presentes.size ? [...presentes].map((k) => <span key={k} className={`r-${k}`}>{NOME_RECURSO[k] ?? k}</span>)
          : <span className="ajuda">nenhum recurso marcado</span>}
      </div>
      <div className="anotado">
        {r.blocos.map((b, i) => (
          <div className="frase" key={i}>
            <span className={`func ${b.funcao ?? ""}`}>{b.funcao ? NOME_FUNCAO[b.funcao] ?? b.funcao : "—"}</span>
            <span>{b.trechos.map((t, j) => t.recurso
              ? <span key={j} className={`rec r-${t.recurso}`} title={NOME_RECURSO[t.recurso] ?? t.recurso}>{t.texto} </span>
              : <span key={j}>{t.texto} </span>)}</span>
          </div>
        ))}
      </div>
      <p className="ajuda">{num(r.marcas_por_100, 1)} palavras marcadas a cada 100.</p>
      <Nota t={r.nota} />
    </>
  );
}

function PFidelidade({ r }: { r: Fidelidade }) {
  if (r.indisponivel) return <p className="ajuda">{r.indisponivel}</p>;
  const rot: Record<string, [boolean | "meio", string]> = { s: [true, "sustentada"], c: [false, "contradita"], a: ["meio", "ausente"] };
  return (
    <>
      <div className="grande">{r.pct === null ? "–" : num(r.pct, 1)}<small>%</small></div>
      <p>{r.sustentadas} de {r.total} afirmações sustentadas pela pesquisa</p>
      <details className="det" open={r.total <= 8}>
        <summary>Afirmações</summary>
        {(r.afirmacoes ?? []).map((a, i) => {
          const [ok, n] = rot[a.v] ?? ["meio", a.v];
          return <div className="afirm" key={i}><Chip ok={ok}>{n}</Chip><span>{a.a}</span></div>;
        })}
      </details>
      <Nota t={r.nota} />
    </>
  );
}

export function PPerfil({ r, compacto }: { r: Perfil; compacto?: boolean }) {
  // 28/11: tamanho nas transcrições dos 27 vídeos do criador ou só nas 12 dos vídeos lidos pelo gerador (base do perfil no pedido)
  const [soLidos, setSoLidos] = useState(false);
  const tm = soLidos && r.tamanho_lidos ? r.tamanho_lidos : r.tamanho;
  return (
    <>
      <span className="olho">Como costuma abrir</span>
      <div className="aberturas">{r.abertura.map((a) => <span className="etq" key={a.nome}>{a.nome} · {num(100 * a.proporcao, 0)}%</span>)}</div>
      <table className="mini">
        <thead><tr><th>Traço</th><th className="n">{r.persona?.nome ?? r.criador}</th><th className="n">média dos 7</th></tr></thead>
        <tbody>{r.tracos.map((t) => (
          <tr key={t.traco}><td>{t.traco}</td><td className="n">{num(t.valor)}{t.unidade}</td><td className="n">{num(t.media_geral)}{t.unidade}</td></tr>
        ))}</tbody>
      </table>
      <span className="olho">Forma e tamanho</span>
      <div className="aberturas">
        <span className="etq">1ª frase é pergunta · {num(100 * r.forma.pergunta1, 0)}%</span>
        <span className="etq">Pede algo no fim · {num(100 * r.forma.cta, 0)}%</span>
        <span className="etq">{tm.p10} a {tm.p90} palavras (mediana {num(tm.mediana, Number.isInteger(tm.mediana) ? 0 : 1)})</span>
        {r.tamanho_lidos && (
          <button type="button" className="etq" onClick={() => setSoLidos(!soLidos)}
            title="Alterna a base do tamanho: as transcrições de todos os vídeos do criador na base ou só as dos 12 vídeos lidos pelo gerador, que formam o perfil usado no pedido.">
            {soLidos ? `Nos ${tm.n ?? 12} vídeos lidos pelo gerador · ver todos os ${r.tamanho.n ?? ""} vídeos do criador` : `Nos ${r.tamanho.n ?? ""} vídeos do criador · ver só os ${r.tamanho_lidos.n ?? 12} lidos pelo gerador`}
          </button>
        )}
      </div>
      {!!r.marcas.length && (<>
        <span className="olho">Marcas de fala mais usadas · a cada 100 palavras</span>
        <div className="aberturas">{r.marcas.map((m) => <span className="etq" key={m.marca}>{m.marca} · {num(m.taxa, 2)}</span>)}</div>
      </>)}
      {compacto && <Nota t={r.nota} />}
    </>
  );
}

const MOSTRAR_EXTRAS = false;

interface Props {
  alvo: Alvo;
  aoOratoria?: (r: Oratoria) => void;
  aoGastar?: () => void;
}

export function Avaliacao({ alvo, aoOratoria, aoGastar }: Props) {
  const [ad] = usePainel<Aderencia>("aderencia", alvo, true, undefined, aoGastar);
  const [ca] = usePainel<Caricatura>("caricatura", alvo, MOSTRAR_EXTRAS);
  const [or, rodarOr] = usePainel<Oratoria>("oratoria", alvo, false, aoOratoria, aoGastar);
  const [fi, rodarFi] = usePainel<Fidelidade>("faithfulness", alvo, false, undefined, aoGastar);
  const [pf, setPf] = useState<Estado<Perfil>>({ fase: "carregando" });
  useEffect(() => {
    setPf({ fase: "carregando" });
    api.perfil(alvo.criador).then((d) => setPf({ fase: "ok", dado: d })).catch((e) => setPf({ fase: "erro", msg: e.message }));
  }, [alvo.criador]);

  const demanda = (texto: string, custo: string, rodar: () => void) => (
    <div className="sob-demanda"><p className="ajuda">{texto}</p><button className="botao sec" onClick={rodar}>Calcular · {custo}</button></div>
  );

  return (
    <div className="paineis">
      <Painel titulo="Aderência ao criador" olho="régua de estilo · sem modelo" largo>
        <Corpo e={ad} render={(d) => <PAderencia r={d} criador={alvo.criador} />} />
      </Painel>
      {/* 26/11: Caricatura, Estrutura do roteiro e Ancoragem na pesquisa ficam escondidos (não estão na monografia);
          os componentes e as rotas do servidor continuam no código. Mude MOSTRAR_EXTRAS para reativar. */}
      {MOSTRAR_EXTRAS && <>
      <Painel titulo="Caricatura" olho="sem modelo"><Corpo e={ca} render={(d) => <PCaricatura r={d} />} /></Painel>
      <Painel titulo="Estrutura do roteiro" olho="descritiva · luna" largo>
        <Corpo e={or} render={(d) => <POratoria r={d} />} sobDemanda={demanda(
          "Pinta a função de cada frase (gancho, virada, arremate) e os recursos de oratória, e rotula os trechos do roteiro acima. Descreve o roteiro; não entra na aderência.",
          "≈ US$ 0,002", rodarOr)} />
      </Painel>
      <Painel titulo="Ancoragem na pesquisa" olho="conteúdo, não estilo">
        {alvo.pesquisa
          ? <Corpo e={fi} render={(d) => <PFidelidade r={d} />} sobDemanda={demanda("Confere cada afirmação do roteiro contra a pesquisa usada.", "≈ US$ 0,001", rodarFi)} />
          : <p className="ajuda">Sem pesquisa nesta execução (a A1 não pesquisa), então não há o que conferir.</p>}
      </Painel>
      </>}
      <Painel titulo="Perfil do criador" olho="vídeos reais"><Corpo e={pf} render={(d) => <PPerfil r={d} compacto />} /></Painel>
    </div>
  );
}
