import { Check, Eye, EyeOff } from "lucide-react";
import { useState, type FormEvent } from "react";
import { api } from "../api";
import { Marca } from "../componentes/Lateral";
import type { Usuario } from "../tipos";

interface Props {
  aoEntrar: (token: string, usuario: Usuario, lembrar: boolean) => void;
}

export function Login({ aoEntrar }: Props) {
  const [modo, setModo] = useState<"entrar" | "criar">("entrar");
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [ver, setVer] = useState(false);
  const [lembrar, setLembrar] = useState(true);
  const [erro, setErro] = useState("");
  const [aviso, setAviso] = useState("");
  const [enviando, setEnviando] = useState(false);
  const criar = modo === "criar";

  const enviar = async (e: FormEvent) => {
    e.preventDefault();
    setErro("");
    setEnviando(true);
    try {
      const r = criar ? await api.cadastro(nome, email, senha) : await api.entrar(email, senha, lembrar);
      aoEntrar(r.token, r.usuario, criar || lembrar);
    } catch (err) {
      setErro((err as Error).message);
    } finally {
      setEnviando(false);
    }
  };

  const trocar = (m: "entrar" | "criar") => { setModo(m); setErro(""); setAviso(""); };

  return (
    <div className="app login">
      <aside className="lateral lateral-login">
        <Marca />
        <div className="slogan">
          <i className="traco-roxo" />
          <h2>Roteiros no estilo de criadores, com a aderência medida.</h2>
          <p>Ferramenta de estudo do TCC: gera o roteiro no estilo de um criador e verifica o quanto o texto adere a esse estilo.</p>
          <span className="manuscrito">trabalho de conclusão de curso · UFPel</span>
        </div>
        <div />
      </aside>
      <main className="conteudo">
        <header className="cabeca">
          <div>
            <span className="trilha">SCRIPTFLOW <i>/</i> ACESSO À FERRAMENTA</span>
            <h1>Espaço de estudo</h1>
          </div>
        </header>
        <div className="login-centro">
          <img className="logo-login" src="/scriptflow-logo.png" alt="ScriptFlow: automação da geração de roteiros no estilo de criadores" />
          <form className="cartao login-cartao" onSubmit={enviar}>
            <h2>{criar ? "Crie sua conta." : "Acesso à conta."}</h2>
            <p className="sub">{criar
              ? "A primeira conta criada neste servidor administra as demais."
              : "Entre na sua conta para voltar aos roteiros já gerados."}</p>
            {criar && (
              <label className="campo">
                <span>Nome</span>
                <input value={nome} onChange={(e) => setNome(e.target.value)} placeholder="Como devemos te chamar" required autoComplete="name" />
              </label>
            )}
            <label className="campo">
              <span>E-mail</span>
              <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="voce@exemplo.com" required autoComplete="email" />
            </label>
            <label className="campo">
              <span>Senha</span>
              <div className="senha">
                <input type={ver ? "text" : "password"} value={senha} onChange={(e) => setSenha(e.target.value)}
                  placeholder={criar ? "Pelo menos 6 caracteres" : "Digite sua senha"} required minLength={criar ? 6 : undefined}
                  autoComplete={criar ? "new-password" : "current-password"} />
                <button type="button" className="mostrar" onClick={() => setVer(!ver)}>
                  {ver ? <EyeOff size={15} /> : <Eye size={15} />}{ver ? "Ocultar" : "Mostrar"}
                </button>
              </div>
            </label>
            {!criar && (
              <div className="linha-entre">
                <label className="caixa">
                  <input type="checkbox" checked={lembrar} onChange={(e) => setLembrar(e.target.checked)} />
                  <span className="marca-caixa">{lembrar && <Check size={12} strokeWidth={3} />}</span>
                  Lembrar acesso
                </label>
                <button type="button" className="link" onClick={() => setAviso(
                  "Peça a quem administra o servidor para redefinir a conta.")}>
                  Esqueci minha senha
                </button>
              </div>
            )}
            {aviso && <p className="nota-info">{aviso}</p>}
            {erro && <p className="erro">{erro}</p>}
            <button className="botao primario largo alto" disabled={enviando}>
              {enviando ? "Aguarde…" : criar ? "Criar conta" : "Entrar"}
            </button>
            <hr />
            <p className="troca">
              {criar ? <>Já tem uma conta? <button type="button" className="link" onClick={() => trocar("entrar")}>Entrar</button></>
                : <>Ainda não tem uma conta? <button type="button" className="link" onClick={() => trocar("criar")}>Criar conta</button></>}
            </p>
          </form>
          <p className="rodape-login">Os roteiros gerados aqui servem ao estudo e não são fala dos criadores.</p>
        </div>
      </main>
    </div>
  );
}
