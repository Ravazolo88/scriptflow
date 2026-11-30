// Formatos devolvidos pela API REST (interface/servidor.py).

export type Arquitetura = "A1" | "A2" | "A3";
export type StatusRoteiro = "vazio" | "rodando" | "aguardando" | "pronto" | "bloqueado" | "erro" | "interrompido";

export interface Usuario {
  id: string;
  nome: string;
  email: string;
  papel: string;
  criado_em: string;
}

export interface Persona {
  id: string;
  nome: string;
  apresentador: string;
  descricao: string;
  palavras_por_s: number | null;
}

export interface Gasto {
  total_usd: number;
  teto_usd: number;
  por_tipo: Record<string, number>;
}

export interface Config {
  criadores: Persona[];
  pesquisas_salvas: { chave: string; tema: string; criador_origem: string; autor: string }[];
  modelo: string;
  modelos_etapa: Record<string, string>;
  provedores?: { papel: string; modelo: string; provedor: string; variavel: string }[];
  langsmith?: { ativo: boolean; projeto: string };
  n_contexto: number;
  gasto: Gasto;
  equipe: {
    membros: { nome: string; eu: boolean; versoes_semana: number }[];
    versoes_semana: number;
    ativos_semana: number;
  };
}

export interface Direcao {
  arquitetura: Arquitetura;
  criador: string | null;
  n_exemplos: number | null;
  pesquisa_salva: string | null;
}

export interface Checkpoint {
  tipo: string;
  titulo: string;
  conteudo: string;
  opcoes: string[];
  pergunta: string;
  aviso: string;
}

export interface Mensagem {
  id: string;
  autor: "voce" | "studio";
  tipo: "pedido" | "resposta" | "checkpoint" | "versao" | "erro" | "aviso";
  criado_em: string;
  texto?: string;
  direcao?: Direcao;
  execucao_id?: string;
  arquitetura?: Arquitetura;
  checkpoint?: Checkpoint;
  resposta?: string | null;
  expirado?: boolean;
  erro?: string;
  pesquisa_salva?: boolean;
  versao?: number;
  contexto?: { papel: "voce" | "studio"; texto: string; versao?: number; criador?: string }[];
}

export interface Metricas {
  chamadas: number;
  tokens_entrada: number;
  tokens_saida: number;
  custo_usd: number;
  segundos: number;
  ferramentas: Record<string, number>;
  reescritas: number;
  guardrails: unknown[];
}

export interface Etapa {
  etapa: string;
  segundos: number;
  custo_usd: number;
  salva?: boolean;
  motor_busca?: string[];
}

export interface BuscaWeb {
  query: string;
  urls: string[];
}

export interface Comentario {
  texto: string;
  autor: string;
  criado_em: string;
}

export interface Versao {
  n: number;
  execucao_id: string;
  criado_em: string;
  status: "pronto" | "bloqueado";
  arquitetura: Arquitetura;
  modelo: string;
  modelos_etapa?: Record<string, { chamadas: number; prompt: number; completion: number }>;
  tema: string;
  criador: string;
  gancho: string;
  roteiro: string;
  pesquisa: string;
  pesquisa_salva: boolean;
  regime: string;
  n_exemplos: number | null;
  ficha_estilo: string;
  supervisor: { rota: string[]; desvios: number };
  metricas: Metricas;
  web: BuscaWeb[];
  alertas: string[];
  linha_do_tempo: Etapa[];
  rastro?: EventoRastro[];
  rastro_resumo?: Record<string, ResumoEtapa>;
  session_id?: string;
  arquivo: string;
  feedback: { util: boolean | null; comentarios: Comentario[] };
}

/** Um evento do caminho da geração (core/rastro.py). */
export interface EventoRastro {
  n: number;
  t_s: number;
  tipo: "modelo" | "ferramenta" | "etapa" | "decisao";
  etapa: string;
  modelo?: string;
  entrada_tokens?: number;
  saida_tokens?: number;
  ms?: number;
  pediu?: string[];
  nome?: string;
  pedido?: string;
  saida_chars?: number;
  links?: number;
  o_que?: string;
  recebeu_chars?: Record<string, number>;
  entregou_chars?: number;
  entregou_inicio?: string;
  viu?: string[];
  proposto?: string;
  aceito?: string;
  porque?: string;
}

export interface ResumoEtapa {
  chamadas: number;
  maior_contexto_tokens: number;
  saida_tokens: number;
  ferramentas: Record<string, number>;
  entregou_chars: number;
}

export interface ExecucaoConsumo {
  execucao_id: string;
  data: string;
  arquitetura: Arquitetura;
  criador: string;
  modelo: string;
  status: string;
  tokens_entrada: number;
  tokens_saida: number;
  custo_usd: number;
}

export interface Roteiro {
  id: string;
  usuario_id: string;
  autor: string;
  titulo: string;
  criado_em: string;
  atualizado_em: string;
  status: StatusRoteiro;
  direcao: Partial<Direcao>;
  mensagens: Mensagem[];
  versoes: Versao[];
  execucoes: ExecucaoConsumo[];
  execucao_id: string | null;
}

export interface ResumoRoteiro {
  id: string;
  titulo: string;
  status: StatusRoteiro;
  criado_em: string;
  atualizado_em: string;
  n_versoes: number;
  criador: string;
  arquitetura: string;
}

export interface Consumo {
  inicio: string;
  fim: string;
  indicadores: {
    tokens: number;
    tokens_entrada: number;
    tokens_saida: number;
    custo_usd: number;
    roteiros: number;
    autores: number;
    personas: number;
  };
  teto: { gasto_usd: number; teto_usd: number; por_tipo: Record<string, number> };
  por_dia: { dia: string; tokens: number }[];
  por_roteiro: {
    id: string;
    titulo: string;
    autor: string;
    meu: boolean;
    personas: string[];
    modelos: string[];
    arquiteturas: string[];
    tokens: number;
    custo_usd: number;
    execucoes: number;
    ultima: string;
  }[];
  atualizado_em: string;
}

export interface ItemAcervo {
  id: string;
  origem: string;
  arquitetura: string;
  tema: string;
  criador: string;
  data: string;
  custo_usd: number;
  gancho: string;
  chave_demo: string | null;
  rotulo: string;
  roteiro?: string;
  pesquisa?: string;
  linha_do_tempo?: Etapa[];
  metricas?: Record<string, number>;
}

// ------------------------------------------------------------ avaliação ---

export interface Regua {
  distancias: { criador: string; distancia: number }[];
  posicao: number;
  mais_proximo: string;
  margem?: { valor: number; nivel: "pequena" | "media" | "grande"; limiar_pequena: number; limiar_grande: number };
}

/** 24/10: régua v2, a mesma dos testes (interface/avaliacao.py). */
export interface Aderencia {
  reguas: { v2: Regua; nunca: Regua };
  aceite: boolean;
  copia_ok: boolean;
  n_criadores: number;
  forma: { traco: string; roteiro: boolean; criador_pct: number }[];
  tamanho: { palavras: number; mediana: number; p10: number; p90: number; dentro: boolean };
  tracos: { traco: string; roteiro: number; criador: number; unidade: string }[];
  nota_texto: string;
}

export interface Copia {
  cobertura_pct: number;
  maior_trecho: number;
  trecho: string;
  cobertura_com_bordao: number;
  ok: boolean;
  nota: string;
}

export interface Caricatura {
  molde: string | null;
  pois_e: number;
  marcas: { marca: string; roteiro: number; criador: number }[];
  nota: string;
}

export interface Oratoria {
  blocos: { funcao: string | null; trechos: { texto: string; recurso: string | null }[] }[];
  marcas_por_100: number;
  nota: string;
}

export interface Fidelidade {
  indisponivel?: string;
  afirmacoes?: { a: string; v: string }[];
  sustentadas: number;
  total: number;
  pct: number | null;
  nota: string;
}

export interface Perfil {
  criador: string;
  tracos: { traco: string; valor: number; unidade: string; media_geral: number }[];
  abertura: { nome: string; proporcao: number }[];
  voz: {
    faixa_de_tom_st: { valor: number; posicao: number };
    palavras_por_s: { valor: number; posicao: number };
    n: number;
  } | null;
  marcas: { marca: string; taxa: number }[];
  tamanho: { mediana: number; p10: number; p90: number; n?: number };
  tamanho_lidos?: { mediana: number; p10: number; p90: number; n?: number };
  forma: { pergunta1: number; cta: number };
  nota: string;
  persona: Persona;
}
