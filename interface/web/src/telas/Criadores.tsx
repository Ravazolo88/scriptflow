import { useEffect, useState } from "react";
import { api } from "../api";
import { PPerfil } from "../componentes/Avaliacao";
import type { Config, Perfil } from "../tipos";
import { iniciais } from "../util";

export function Criadores({ config }: { config: Config | null }) {
  const [perfis, setPerfis] = useState<Perfil[] | null>(null);

  useEffect(() => {
    if (!config) return;
    Promise.all(config.criadores.map((c) => api.perfil(c.id).catch(() => null)))
      .then((ps) => setPerfis(ps.filter((p): p is Perfil => !!p)));
  }, [config]);

  return (
    <div className="tela">
      <header className="cabeca">
        <div>
          <span className="trilha">TCC UFPEL <i>/</i> CRIADORES</span>
          <h1>Perfil de cada criador</h1>
        </div>
      </header>
      <div className="pagina">
        <div className="linha-sub">
          <p>Medido nos vídeos reais da base. Pelo texto, a régua de estilo reconhece o criador em 76,9% das transcrições dos vídeos reservados para a avaliação,
            deixando um vídeo reservado de fora por vez (104 vídeos; acaso 14,3%). Nas transcrições dos vídeos lidos pelo gerador, o acerto é de 71,4%.</p>
        </div>
        {!perfis ? <div className="carregando"><span className="giro" />Carregando perfis…</div> : (
          <div className="grade-perfis">
            {perfis.map((p) => (
              <section key={p.criador} className="cartao painel perfil">
                <header className="perfil-cabeca">
                  <span className="avatar roxo">{iniciais(p.persona.nome)}</span>
                  <span><h4>{p.persona.nome}</h4><small>{p.persona.apresentador || "canal do próprio criador"}</small></span>
                </header>
                <p className="descricao">{p.persona.descricao}</p>
                <PPerfil r={p} />
              </section>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
