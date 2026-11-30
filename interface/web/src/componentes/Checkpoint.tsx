// Confirmações humanas da A2 e da A3: aprovar a pesquisa, escolher o criador, escolher o gancho.
import { Check } from "lucide-react";
import { useState } from "react";
import type { Mensagem, Persona } from "../tipos";
import { Markdown } from "./Markdown";

const ORDEM: Record<string, number> = { pesquisa: 1, criador: 2, gancho: 3 };
const FALA: Record<string, string> = {
  pesquisa: "Pesquisa sobre o tema, para aprovar ou ajustar antes de seguir.",
  criador: "Confirme o criador deste roteiro.",
  gancho: "Escolha a abertura para a geração.",
};

interface Props {
  m: Mensagem;
  personas: Persona[];
  preferida: string | null;
  ativo: boolean;
  aoResponder: (resposta: string) => void;
  aoCancelar: () => void;
}

export function Checkpoint({ m, personas, preferida, ativo, aoResponder, aoCancelar }: Props) {
  const c = m.checkpoint!;
  const [gancho, setGancho] = useState(1);
  const [ajuste, setAjuste] = useState("");
  const n = ORDEM[c.tipo];
  const nomeDe = (id: string) => personas.find((p) => p.id === id);
  const respondido = m.resposta !== null && m.resposta !== undefined;
  const fechado = !ativo || respondido || m.expirado;
  const [expandido, setExpandido] = useState(false);
  const resumo = !respondido ? "" : c.tipo === "pesquisa" ? (m.resposta ? "ajustes pedidos" : "aprovada")
    : c.tipo === "criador" ? (nomeDe(c.opcoes[Number(m.resposta) - 1] ?? "")?.nome ?? m.resposta)
    : c.tipo === "gancho" ? `gancho ${m.resposta}` : m.resposta;

  return (
    <article className={`cartao checkpoint ${fechado ? "fechado" : ""} ${expandido ? "aberto" : ""}`}>
      <header className="versao-cabeca" onClick={() => fechado && setExpandido(!expandido)}
        title={fechado ? (expandido ? "Recolher" : "Ver detalhes") : undefined}>
        <span className="autor-studio"><img src="/scriptflow-icone.png" alt="" /> ScriptFlow</span>
        <span className="cinza">/ {n ? `Confirmação ${n} de 3` : c.tipo}</span>
        {fechado && <span className="resumo-cp">· {c.titulo}{resumo ? `: ${resumo}` : ""}</span>}
        <span className={`selo-status ${fechado ? "neutro" : "espera"}`}>
          {respondido ? "Respondido" : m.expirado ? "Expirado" : "Aguardando você"}
        </span>
      </header>
      {(!fechado || expandido) && <div className="versao-corpo">
        <h3>{c.titulo}</h3>
        {!fechado && FALA[c.tipo] && <p className="fala">{FALA[c.tipo]}</p>}
        {c.aviso && <p className="aviso">{c.aviso}</p>}
        {m.erro && !fechado && <p className="erro">{m.erro}</p>}

        {c.tipo === "pesquisa" && (
          <>
            {m.pesquisa_salva && <p className="ajuda">Pesquisa salva: a busca na web foi pulada.</p>}
            <Markdown texto={c.conteudo} className="caixa-md" />
            {!fechado && (
              <>
                <label className="campo">
                  <span>Ajustes na pesquisa <em>· deixe vazio para aprovar</em></span>
                  <textarea rows={2} value={ajuste} onChange={(e) => setAjuste(e.target.value)} placeholder="Ex.: inclua um dado sobre o Brasil" />
                </label>
                <div className="botoes">
                  <button className="botao primario" onClick={() => aoResponder("")}>Aprovar e seguir</button>
                  <button className="botao sec" disabled={!ajuste.trim()} onClick={() => aoResponder(ajuste.trim())}>Pedir ajustes</button>
                  <button className="botao texto" onClick={aoCancelar}>Cancelar geração</button>
                </div>
              </>
            )}
          </>
        )}

        {c.tipo === "criador" && (
          <>
            <p className="ajuda">{c.pergunta}</p>
            <div className="grade-criadores">
              {c.opcoes.map((o, i) => {
                const p = nomeDe(o);
                return (
                  <button key={o} disabled={fechado} className={`${o === preferida ? "preferida" : ""} ${m.resposta === String(i + 1) ? "escolhida" : ""}`}
                    onClick={() => aoResponder(String(i + 1))}>
                    <b>{p?.nome ?? o}</b>
                    {p?.apresentador && <small>{p.apresentador}</small>}
                    {m.resposta === String(i + 1) && <Check size={14} />}
                  </button>
                );
              })}
            </div>
            {!fechado && <div className="botoes"><button className="botao texto" onClick={aoCancelar}>Cancelar geração</button></div>}
          </>
        )}

        {c.tipo === "gancho" && (
          <>
            <p className="ajuda">{c.pergunta}</p>
            <ul className="ganchos">
              {c.opcoes.slice(0, 5).map((o, i) => {
                const escolhido = fechado ? m.resposta === String(i + 1) : gancho === i + 1;
                return (
                  <li key={i}>
                    <label className={escolhido ? "escolhido" : ""}>
                      <input type="radio" name={`g-${m.id}`} disabled={fechado} checked={escolhido} onChange={() => setGancho(i + 1)} />
                      <span className="num">{String(i + 1).padStart(2, "0")}</span>
                      <span className="gancho-texto">{o}</span>
                      {i === 0 && <span className="favorito">1º proposto</span>}
                    </label>
                  </li>
                );
              })}
            </ul>
            {!fechado && (
              <div className="botoes">
                <button className="botao primario" onClick={() => aoResponder(String(gancho))}>Escrever com este gancho</button>
                <button className="botao texto" onClick={aoCancelar}>Cancelar geração</button>
              </div>
            )}
          </>
        )}

        {!ORDEM[c.tipo] && (
          <>
            <p>{c.pergunta}</p>
            {c.conteudo && <Markdown texto={c.conteudo} className="caixa-md" />}
            {!fechado && <LivreResposta aoResponder={aoResponder} />}
          </>
        )}
      </div>}
    </article>
  );
}

function LivreResposta({ aoResponder }: { aoResponder: (r: string) => void }) {
  const [t, setT] = useState("");
  return (
    <div className="linha-comentario">
      <input value={t} onChange={(e) => setT(e.target.value)} onKeyDown={(e) => e.key === "Enter" && aoResponder(t)} />
      <button className="botao primario" onClick={() => aoResponder(t)}>Enviar</button>
    </div>
  );
}
