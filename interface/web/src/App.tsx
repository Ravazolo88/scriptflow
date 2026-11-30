import { useCallback, useEffect, useState } from "react";
import { api, guardarToken, quandoExpirar, temToken } from "./api";
import { Menu, Plus } from "lucide-react";
import { Lateral, Marca } from "./componentes/Lateral";
import { Acervo } from "./telas/Acervo";
import { Consumo } from "./telas/Consumo";
import { Criadores } from "./telas/Criadores";
import { Login } from "./telas/Login";
import { Rodada } from "./telas/Rodada";
import { Workspace } from "./telas/Workspace";
import type { Config, ResumoRoteiro, Usuario } from "./tipos";

/** Rotas por caminho (History API): /, /roteiro/<id>, /consumo, /criadores, /acervo, /acervo/<id>.
 *  O servidor devolve a página para qualquer caminho fora de /api, e a tela decide o que mostrar. */
export type Rota =
  | { tela: "workspace"; id: string | null }
  | { tela: "consumo" }
  | { tela: "criadores" }
  | { tela: "rodada" }
  | { tela: "acervo"; id: string | null };

// links antigos no formato /#/consumo viram /consumo, sem recarregar
if (location.hash.startsWith("#/")) history.replaceState(null, "", location.hash.slice(1));

function lerRota(): Rota {
  const [, tela, ...resto] = location.pathname.split("/");
  const id = resto.length ? decodeURIComponent(resto.join("/")) : null;
  if (tela === "consumo") return { tela: "consumo" };
  if (tela === "criadores") return { tela: "criadores" };
  if (tela === "rodada") return { tela: "rodada" };
  if (tela === "acervo") return { tela: "acervo", id };
  return { tela: "workspace", id: tela === "roteiro" ? id : null };
}

export function ir(caminho: string) {
  if (location.pathname === caminho) return;
  history.pushState(null, "", caminho);
  window.dispatchEvent(new Event("rota"));
}

export function App() {
  const [usuario, setUsuario] = useState<Usuario | null>(null);
  const [verificando, setVerificando] = useState(temToken());
  const [config, setConfig] = useState<Config | null>(null);
  const [erroConfig, setErroConfig] = useState("");
  const [roteiros, setRoteiros] = useState<ResumoRoteiro[]>([]);
  const [rota, setRota] = useState<Rota>(lerRota);
  const [menu, setMenu] = useState(false);  // sidebar como gaveta no celular

  useEffect(() => {
    const mudar = () => { setRota(lerRota()); setMenu(false); };
    window.addEventListener("popstate", mudar);  // voltar e avançar do navegador
    window.addEventListener("rota", mudar);      // navegação feita por ir()
    quandoExpirar(() => setUsuario(null));
    return () => { window.removeEventListener("popstate", mudar); window.removeEventListener("rota", mudar); };
  }, []);

  useEffect(() => {
    if (!temToken()) return;
    api.eu().then(setUsuario).catch(() => guardarToken(null)).finally(() => setVerificando(false));
  }, []);

  const recarregarLista = useCallback(() => {
    api.roteiros().then(setRoteiros).catch(() => {});
  }, []);

  const recarregarGasto = useCallback(() => {
    api.gasto().then((g) => setConfig((c) => (c ? { ...c, gasto: g } : c))).catch(() => {});
  }, []);

  useEffect(() => {
    if (!usuario) return;
    setErroConfig("");
    api.config().then(setConfig).catch((e) => setErroConfig(e.message));
    recarregarLista();
    // 24/10: uma pesquisa salva pela tela entra na lista de pesquisas prontas sem recarregar a página
    const recarregar = () => { api.config().then(setConfig).catch(() => {}); };
    window.addEventListener("config-mudou", recarregar);
    return () => window.removeEventListener("config-mudou", recarregar);
  }, [usuario, recarregarLista]);

  const sair = async () => {
    try { await api.sair(); } catch { /* a sessão some do mesmo jeito */ }
    guardarToken(null);
    setUsuario(null);
    setConfig(null);
    setRoteiros([]);
    ir("/");
  };

  if (verificando) return <div className="carregando-pagina"><span className="giro" /></div>;
  if (!usuario) {
    return <Login aoEntrar={(t, u, lembrar) => { guardarToken(t, lembrar); setUsuario(u); }} />;
  }

  return (
    <div className={`app ${menu ? "menu-aberto" : ""}`}>
      <header className="barra-movel">
        <button className="icone-botao" aria-label="Abrir menu" onClick={() => setMenu(true)}><Menu size={20} /></button>
        <Marca />
        <button className="icone-botao" aria-label="Novo roteiro" onClick={() => ir("/")}><Plus size={20} /></button>
      </header>
      <div className="veu" onClick={() => setMenu(false)} />
      <Lateral aoFechar={() => setMenu(false)} nomes={Object.fromEntries((config?.criadores ?? []).map((c) => [c.id, c.nome]))} usuario={usuario} rota={rota} roteiros={roteiros} gasto={config?.gasto ?? null} aoSair={sair} />
      <main className="conteudo">
        {erroConfig && <div className="faixa-erro">Não consegui carregar a configuração: {erroConfig}</div>}
        {rota.tela === "workspace" && (
          <Workspace key={rota.id ?? "novo"} usuario={usuario} id={rota.id} config={config}
            aoMudar={() => { recarregarLista(); recarregarGasto(); }} />
        )}
        {rota.tela === "consumo" && <Consumo config={config} />}
        {rota.tela === "criadores" && <Criadores config={config} />}
        {rota.tela === "rodada" && <Rodada />}
        {rota.tela === "acervo" && <Acervo id={rota.id} config={config} aoGastar={recarregarGasto} />}
        <p className="rodape-fio rodape-app">Os roteiros servem ao estudo e não devem ser publicados como fala dos criadores.</p>
      </main>
    </div>
  );
}
