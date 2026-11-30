"""Marcadores da taxonomia para a geração (07/10): a taxonomia do perfil vira texto marcado.

Combinado na reunião de 05/10 com o coorientador: cada item da taxonomia do perfil vira um marcador
explícito, passado ao gerador com a definição, um exemplo atestado no corpus e os few-shots marcados
em XML. O desenho foi revisado por um segundo modelo antes de rodar (opção "a" com ajustes):

  inline   o que tem trecho: função da frase (macro do coorientador), tipo de abertura (atributo do
           gancho, régua do autor), recursos de oratória (micro do coorientador), automenção (Hyland),
           marcas de fala (lista da régua de roteiro) e, só na condição com sinal, ênfase e pausa
  cartão   o que é média do vídeo inteiro, como DISTRIBUIÇÃO nos 12 vídeos do corpus e nunca como
           um número só: tamanho, palavras por frase, frases curtas e longas, aberturas, funções,
           recursos, endereçamento, automenção, marcas de fala. A voz entra só como tamanho-alvo
  selados  tamanho das palavras, densidade de vírgulas, palavras por vírgula e frases que começam com
           conjunção NUNCA entram no prompt. Ficam para a avaliação: se só melhorar o que foi passado,
           o modelo obedeceu à instrução; se os selados melhorarem junto, o estilo pegou

Sobreposições resolvidas (a tabela completa está em MAPEAMENTO e no relatório):
  "você", "a gente", imperativo  -> <enderecamento> (micro), que é o engajamento de Hyland
  pergunta ao público           -> <pergunta_retorica> (micro)
  marcas de fala                 -> <marca_fala> só onde o luna não marcou recurso; "a gente",
                                    "gente" e "pessoal" ficam como endereçamento; "então", "e aí" e
                                    "aí" não são marcados porque abrem frase (traço selado)
  automenção ("eu", "meu")      -> <automencao> só onde não há recurso

Fontes: dados/oratoria_coorientador_pt.json (macro e micro do script 47, maioria de 3 passadas),
dados/palavras_largev3_pt.json (tempo por palavra, para a pausa), dados/enfase_palavras_pt.json
(ênfase do script 69: pico de volume 4 dB ou tom 3 st acima da mediana do vídeo), régua do
script 51 (aberturas e traços por vídeo).

Sem API. Uso (venv de experimentos):
    python experimentos/72_marcadores.py --mostrar DrauzioVarella
    python experimentos/72_marcadores.py --mostrar DrauzioVarella --sinal
"""
from __future__ import annotations

import argparse
import collections
import functools
import importlib.util
import json
import pathlib
import re
import sys
import unicodedata

import numpy as np

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
DADOS = AQUI / "dados"
GUI = RAIZ.parent / "coorientador"

SELADOS = ["tam_palavra", "densidade_virgula", "pal_por_virgula", "prop_conjuncao"]
ABERTURAS = {"pergunta_direta": "pergunta direta a quem assiste", "dado_de_impacto": "dado de impacto",
             "promessa_utilidade": "promessa de utilidade", "contexto_expositivo": "contexto expositivo"}
# marcas de fala da régua de roteiro (script 52) que viram tag; ficam de fora as que abrem frase
# (traço selado), as palavras comuns demais para marcar e as que já são endereçamento
MARCAS_1 = set("ne tipo olha cara sabe entendeu bom enfim serio inclusive alias basicamente literalmente "
               "simplesmente nossa caramba putz uau viu bora mano vei galerinha".split())
MARCAS_2 = ["ou seja", "so que", "olha so", "imagina so", "pois e", "na verdade", "por exemplo", "quer dizer",
            "tipo assim", "e tal", "sabe o", "ce sabe", "voce sabe"]
AUTO = {"eu", "meu", "minha", "meus", "minhas", "mim", "comigo"}

MAPEAMENTO = [
    # (fenômeno, régua do autor, taxonomia do coorientador, marcador, onde vai)
    ("Função de cada frase no vídeo", "não mede (só a abertura)", "macro: gancho, contexto, desenvolvimento, virada, arremate, cta",
     "<gancho> … <cta>", "inline nos exemplos e na saída"),
    ("Tipo de abertura", "abertura: pergunta direta, dado de impacto, promessa de utilidade, contexto expositivo",
     "gancho (definição genérica)", '<gancho tipo="…">', "inline + distribuição no cartão"),
    ("Dirigir-se a quem assiste", "metadiscurso: engajamento (você, a gente, imperativo)", "micro: endereçamento direto",
     "<enderecamento>", "inline + taxa no cartão"),
    ("Pergunta ao público", "metadiscurso: pergunta (dentro de engajamento) e abertura com pergunta", "micro: pergunta retórica",
     "<pergunta_retorica>", "inline"),
    ("Falar de si", "metadiscurso: automenção", "parcial em humor/autodepreciação", "<automencao>", "inline + taxa no cartão"),
    ("Atenuar, intensificar, citar fonte, ordenar etapas", "base teórica de Hyland, não medido na régua",
     "micro: atenuação, intensificação, autoridade, etapa", "<atenuacao> <intensificacao> <autoridade> <etapa>", "inline"),
    ("Analogia, número para impressionar, humor", "não mede", "micro: analogia, escalada, humor", "<analogia> <escalada> <humor>",
     "inline"),
    ("Expressão recorrente do criador", "marcas de fala e palavras frequentes", "micro: bordão", "<bordao> e <marca_fala>",
     "inline + quais marcas no cartão"),
    ("Corte das frases", "ritmo: palavras por frase, variação, frases curtas e longas, pontos", "não tem",
     "nenhum (média do vídeo)", "cartão, como faixa"),
    ("Ritmo selado", "ritmo: tamanho das palavras, vírgulas, palavras por vírgula, frase que começa com conjunção",
     "não tem", "nenhum", "FORA do prompt; só avaliação"),
    ("Palavras mais frequentes", "perfil (palavras frequentes)", "não tem", "nenhum", "fora; os bordões e marcas cobrem o que é marcável"),
    ("Velocidade de fala", "voz: palavras por minuto", "sinal: palavras_por_min", "nenhum", "cartão, só como tamanho-alvo"),
    ("Ênfase e pausa", "voz: ênfase e tom alto por 100 palavras, pausas por minuto", "sinal: enfase, tom_alto, pausas",
     "<enfase> e <pausa/>", "inline só na condição com sinal; guia de gravação, nunca avaliado"),
    ("Faixa e movimento do tom", "voz", "sinal: faixa_de_tom_st, movimento", "nenhum", "fora: sem tradução em texto"),
]


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


@functools.lru_cache(maxsize=1)
def _tx():
    s = importlib.util.spec_from_file_location("taxonomia_shorts", GUI / "codigo" / "taxonomia_shorts.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


@functools.lru_cache(maxsize=1)
def _base():
    r51 = _mod("r51_72", "51_regua_completa_e_dele.py")
    return r51, r51.Base()


@functools.lru_cache(maxsize=1)
def _dados():
    return (_ler(DADOS / "oratoria_coorientador_pt.json", {}).get("reais", {}),
            _ler(DADOS / "palavras_largev3_pt.json", {}), _ler(DADOS / "enfase_palavras_pt.json", {}))


def corpus(criador: str) -> list[str]:
    t = _ler(RAIZ / "corpus" / "pt" / "transcriptions.json", {})
    return [f"{criador}|corpus|{v['video']}" for v in t.get(criador, [])]


def _n(p: str) -> str:
    r51, _ = _base()
    return " ".join(r51._norm(p))


def _maioria(rotulos, minimo):
    out = []
    for col in zip(*rotulos):
        c, n = collections.Counter(col).most_common(1)[0]
        out.append(c if n >= minimo else "O")
    return out


def rotulos(k: str) -> dict | None:
    """Palavras, frase de cada palavra, micro por palavra (com marca de fala e automenção) e macro por frase."""
    orat, tempos, enf = _dados()
    reg = orat.get(k)
    if not reg or not reg.get("passadas"):
        return None
    ps = reg["passadas"][:3]
    minimo = 2 if len(ps) >= 3 else 1
    pal, de = reg["palavras"], reg["frase_de_palavra"]
    micro = _maioria([p["micro"] for p in ps], minimo)
    macro = _maioria([p["macro"] for p in ps], minimo)
    norm = [_n(p) for p in pal]
    for i in range(len(pal) - 1):  # marcas de duas palavras
        if micro[i] == micro[i + 1] == "O" and f"{norm[i]} {norm[i + 1]}" in MARCAS_2:
            micro[i] = micro[i + 1] = "marca_fala"
    for i, w in enumerate(norm):
        if micro[i] == "O" and w in MARCAS_1:
            micro[i] = "marca_fala"
        elif micro[i] == "O" and w in AUTO:
            micro[i] = "automencao"
    # sinal: ênfase (script 69) e pausa de 180 ms ou mais depois da palavra (tempos do large-v3)
    e = enf.get(k, {})
    enfase = e.get("enfase") if e.get("palavras") and len(e["palavras"]) == len(pal) else None
    ws = [w for w in tempos.get(k, []) if w["p"].strip()]
    pausa = ([ws[i + 1]["ini"] - ws[i]["fim"] >= 0.18 for i in range(len(ws) - 1)] + [False]
             if len(ws) == len(pal) else None)
    return {"palavras": pal, "frase_de_palavra": de, "micro": micro, "macro": macro, "enfase": enfase, "pausa": pausa}


def tipo_abertura(k: str) -> str:
    _, B = _base()
    f = B.F.get(k)
    if f is None:  # reserva nova: os mesmos rótulos do luna, direto de abertura_pt.json
        c, _, v = k.split("|")
        f = {t: 1.0 if b else 0.0 for t, b in (_ler(DADOS / "abertura_pt.json", {}).get(f"{c}:{v}", {}).get("movimentos") or {}).items()}
    tipos = [t for t in ABERTURAS if f.get(t, 0) >= 0.5]
    return "+".join(tipos) if tipos else "outra"


def render(k: str, sinal: bool = False, so_bordas: bool = False) -> str | None:
    """Transcrição com as tags. A função envolve a frase; o recurso, o trecho; a ênfase, a palavra.

    so_bordas (08/10, condição C6): só o primeiro bloco de função (a abertura) e o último (o fechamento)
    levam tags; o meio vai em texto corrido, como na transcrição sem marcas.
    """
    r = rotulos(k)
    if not r:
        return None
    if so_bordas:
        frases = sorted(set(r["frase_de_palavra"]))
        func = lambda f: r["macro"][f] if f < len(r["macro"]) and r["macro"][f] != "O" else "desenvolvimento"
        ini, fim_ = [frases[0]], [frases[-1]]
        for f in frases[1:]:
            if func(f) != func(ini[0]):
                break
            ini.append(f)
        for f in reversed(frases[:-1]):
            if func(f) != func(fim_[0]) or f in ini:
                break
            fim_.append(f)
        bordas = set(ini) | set(fim_)
        pal, de = r["palavras"], r["frase_de_palavra"]
        meio = " ".join(p for p, f in zip(pal, de) if f not in bordas)
        com = {f: _render_frases(k, r, [f], sinal) for f in bordas}
        partes = [com[f] for f in sorted(ini)] + ([meio] if meio else []) + [com[f] for f in sorted(fim_) if f not in ini]
        return re.sub(r"</(\w+)> <\1>", " ", " ".join(partes))
    return _render_frases(k, r, sorted(set(r["frase_de_palavra"])), sinal)


def _render_frases(k: str, r: dict, quais: list, sinal: bool) -> str:
    pal, de, micro = r["palavras"], r["frase_de_palavra"], r["micro"]
    enf = r["enfase"] if sinal else None
    pau = r["pausa"] if sinal else None

    def palavra(i):
        w = f"<enfase>{pal[i]}</enfase>" if enf and enf[i] else pal[i]
        return w + (" <pausa/>" if pau and pau[i] else "")
    partes, primeira = [], quais[0] == min(de) if de else True
    for f in quais:
        idx = [i for i, x in enumerate(de) if x == f]
        dentro, i = [], 0
        while i < len(idx):
            cat, j = micro[idx[i]], i
            while j + 1 < len(idx) and micro[idx[j + 1]] == cat:
                j += 1
            trecho = " ".join(palavra(x) for x in idx[i:j + 1])
            dentro.append(trecho if cat == "O" else f"<{cat}>{trecho}</{cat}>")
            i = j + 1
        func = r["macro"][f] if f < len(r["macro"]) and r["macro"][f] != "O" else "desenvolvimento"
        abre = f'<{func} tipo="{tipo_abertura(k)}">' if func == "gancho" and primeira else f"<{func}>"
        primeira = primeira and func != "gancho"
        partes.append(f"{abre}{' '.join(dentro)}</{func}>")
    # frases seguidas com a mesma função ficam num bloco só, como no exemplo do coorientador
    texto = " ".join(partes)
    return re.sub(r"</(\w+)> <\1>", " ", texto)


def exemplos(criador: str, sinal: bool = False, so_bordas: bool = False) -> list[str]:
    return [t for t in (render(k, sinal, so_bordas) for k in corpus(criador)) if t]


def reserva(criador: str) -> list[str]:
    """Chaves da reserva vigente (antiga e nova). Nunca vão ao gerador; servem de teste e ao pacote."""
    out = []
    for arq, part in (("holdout.json", "holdout"), ("reserva2.json", "reserva2")):
        out += [f"{criador}|{part}|{v['video']}" for v in _ler(RAIZ / "corpus" / "pt" / arq, {}).get(criador, [])]
    return out


def _faixa(xs, fmt="{:.0f}"):
    xs = sorted(xs)
    lo, hi = np.percentile(xs, 10), np.percentile(xs, 90)
    return f"{fmt.format(lo)} a {fmt.format(hi)}"


def cartao(criador: str) -> str:
    """Números do perfil como distribuição nos 12 vídeos do corpus. Nenhum traço selado entra aqui."""
    r51, B = _base()
    ks = [k for k in corpus(criador) if k in B.F]
    F = [B.F[k] for k in ks]
    R = [r for r in (rotulos(k) for k in ks) if r]
    tam = [len(B.R[k]["texto"].split()) for k in ks]
    ab = collections.Counter(tipo_abertura(k) for k in ks)
    linhas = [f"CARTÃO DO CRIADOR ({criador}, {len(ks)} vídeos do corpus; as faixas vão do 10º ao 90º percentil)",
              f"- Tamanho do vídeo: {_faixa(tam)} palavras (mediana {int(np.median(tam))}).",
              f"- Palavras por frase: {_faixa([f['pal_sentenca'] for f in F])}; frases curtas (até 8 palavras) em "
              f"{_faixa([100 * f['prop_curta'] for f in F])}% das frases; longas em {_faixa([100 * f['prop_longa'] for f in F])}%.",
              "- Abertura nos " + str(len(ks)) + " vídeos: " + ", ".join(
                  f"{n} com {' e '.join(ABERTURAS.get(t, 'outra forma') for t in tipo.split('+'))}" for tipo, n in ab.most_common()) + "."]
    if R:
        funcs = collections.Counter(f for r in R for f in set(r["macro"]) if f != "O")
        linhas.append("- Funções presentes (em quantos vídeos): " + ", ".join(f"{f} {n}" for f, n in funcs.most_common()) + ".")
        cats = [c for c in list(_tx().MICRO) + ["marca_fala", "automencao"]]
        taxa = {c: [100 * sum(1 for i, m in enumerate(r["micro"]) if m == c and (i == 0 or r["micro"][i - 1] != c))
                    / max(len(r["palavras"]), 1) for r in R] for c in cats}
        uso = sorted(((c, float(np.median(v)), sum(1 for x in v if x > 0)) for c, v in taxa.items()), key=lambda x: -x[2])
        linhas.append("- Recursos (em quantos vídeos aparecem; mediana por 100 palavras): " + ", ".join(
            f"{c} {n}/{len(R)} ({m:.1f})" for c, m, n in uso if n) + ". Recursos ausentes: " +
            (", ".join(c for c, _, n in uso if not n) or "nenhum") + ".")
        marcas = collections.Counter()
        for r in R:
            atual = []
            for p, m in zip(r["palavras"] + [""], r["micro"] + ["O"]):
                if m == "marca_fala":
                    atual.append(_n(p))
                elif atual:
                    marcas[" ".join(atual)] += 1
                    atual = []
        if marcas:
            linhas.append("- Marcas de fala que ele usa (ocorrências nos vídeos): " +
                          ", ".join(f"\"{w}\" {n}" for w, n in marcas.most_common(8)) + ".")
    linhas.append(f"- Endereçamento por contagem (por 100 palavras): {_faixa([f['engajamento'] for f in F], '{:.1f}')}; "
                  f"automenção: {_faixa([f['automencao'] for f in F], '{:.2f}')}.")
    linhas.append("Use estas faixas como variação natural do criador, não como meta: vídeos dele diferem entre si.")
    return "\n".join(linhas)


def _exemplo_atestado(criador: str, cat: str, macro: bool) -> str | None:
    for k in corpus(criador):
        r = rotulos(k)
        if not r:
            continue
        if macro:
            for f, func in enumerate(r["macro"]):
                if func == cat:
                    ws = [p for p, x in zip(r["palavras"], r["frase_de_palavra"]) if x == f]
                    if 5 <= len(ws) <= 30:
                        return " ".join(ws)
        else:
            i = 0
            while i < len(r["micro"]):
                if r["micro"][i] == cat:
                    j = i
                    while j + 1 < len(r["micro"]) and r["micro"][j + 1] == cat:
                        j += 1
                    if j - i < 20:
                        return " ".join(r["palavras"][i:j + 1])
                    i = j
                i += 1
    return None


def tabela(criador: str, sinal: bool = False) -> str:
    """Definição de cada marcador com um exemplo do próprio criador (ou o exemplo da taxonomia, se ele não usa)."""
    tx = _tx()
    lin = ["MARCADORES (definição | exemplo deste criador, quando ele usa)",
           "Função de cada frase (a tag envolve a frase):"]
    for c, d in tx.MACRO.items():
        ex = _exemplo_atestado(criador, c, True)
        lin.append(f"<{c}> {d['definicao']} | " + (f'"{ex}"' if ex else "não aparece no corpus dele"))
    lin.append('O gancho leva o atributo tipo: ' + ", ".join(f"{t} ({v})" for t, v in ABERTURAS.items()) + ", outra.")
    lin.append("Recursos de oratória (a tag envolve o trecho; uma palavra tem no máximo um recurso):")
    extras = {"marca_fala": {"definicao": "Marca da fala espontânea que o criador repete (\"né\", \"tipo\", \"olha\", \"na verdade\")."},
              "automencao": {"definicao": "Quem fala se põe no texto: eu, meu, minha, comigo."}}
    for c, d in {**tx.MICRO, **extras}.items():
        ex = _exemplo_atestado(criador, c, False)
        lin.append(f"<{c}> {d['definicao']} | " + (f'"{ex}"' if ex else "ele não usa"))
    if sinal:
        lin.append("Sinal da voz (medido no áudio; serve de guia de gravação):")
        lin.append("<enfase> palavra que ele fala mais alto ou mais agudo que o normal dele.")
        lin.append("<pausa/> pausa de pelo menos 180 ms depois da palavra.")
    return "\n".join(lin)


GUARDAS = """REGRAS
- Siga a estrutura que este criador usa nas transcrições marcadas: a ordem das funções, o tipo de gancho, onde
  entram os recursos. As tags existem para mostrar essa estrutura.
- Use cada recurso na proporção em que ele aparece nas transcrições. Não ponha todos os recursos em todo vídeo
  e não use recurso que o criador não usa.
- Não copie frases das transcrições. Expressões curtas que ele repete em vários vídeos (bordões e marcas de
  fala) podem aparecer; frases inteiras, não.
- Escreva sobre o tema pedido, com os fatos do tema, não com os fatos dos exemplos."""

def regra_registro(criador: str) -> str:
    """C5 (08/10): segura o registro do criador. Usa só traços já mostrados no cartão (nenhum selado)."""
    _, B = _base()
    F = [B.F[k] for k in corpus(criador) if k in B.F]
    frase = _faixa([f["pal_sentenca"] for f in F])
    curtas = _faixa([100 * f["prop_curta"] for f in F])
    eng = _faixa([f["engajamento"] for f in F], "{:.1f}")
    return ("REGISTRO\n"
            "- Escreva como este criador FALA, não como um texto escrito. As tags mudam a estrutura, não o jeito de falar.\n"
            f"- Nas transcrições dele, as frases têm de {frase} palavras em média e {curtas}% delas têm até 8 palavras. "
            "Mantenha essa proporção de frases curtas e não alongue as frases.\n"
            f"- Ele se dirige a quem assiste (\"você\", \"a gente\", imperativo) {eng} vezes a cada 100 palavras. "
            "Continue falando com quem assiste nessa frequência, inclusive no meio do vídeo.\n"
            "- Use as marcas de fala e o tom coloquial que aparecem nas transcrições.")


SAIDA_BORDAS = ("Nas transcrições, só a abertura e o fechamento estão marcados; o meio está em texto corrido. "
                "Faça igual: marque com as tags só a abertura e o fechamento do roteiro, feche toda tag que abrir, "
                "e escreva o meio em texto corrido, sem tag.")

SAIDA_COM_TAGS = ("Devolva o roteiro marcado com as mesmas tags das transcrições (função de cada frase e recursos"
                  "{sinal}). Feche toda tag que abrir. Fora das tags, só o texto falado.")
SAIDA_SEM_TAGS = "Devolva o roteiro em texto corrido, sem nenhuma tag: as tags servem só para você entender a estrutura."


def _norm_ws(s: str) -> list[str]:
    s = unicodedata.normalize("NFKD", s.lower())
    return re.sub(r"[^\w\s]", " ", "".join(c for c in s if not unicodedata.combining(c))).split()


def expressoes(criador: str, n_max: int = 6) -> str:
    """C8 (14/10): expressões que o criador repete e os outros não, com uma frase de exemplo do corpus.

    Determinístico, só com o corpus (nunca a reserva, que é referência do juiz). Uma sequência de 3 a 6 palavras
    entra se aparece em 2 ou mais vídeos do criador, em nenhum vídeo dos outros 6, e se pelo menos metade das
    palavras é funcional e há ao menos uma palavra de fala ("pra", "você", "aqui", "isso"...): assim fica o jeito
    de dizer e sai o assunto ("gases de efeito estufa", "na década de"). Criador sem expressão fixa recebe um aviso, não uma lista inventada.
    """
    ext = _mod("ext72", "extrator_deterministico.py")
    # palavra de fala: sem ela, a sequência tende a ser assunto ("do paraguai e", "na decada de")
    FALA = {"voce", "voces", "gente", "eu", "mim", "me", "pra", "aqui", "isso", "entao", "ne", "olha", "sabe", "conta",
            "agora", "tambem", "so", "ce", "tipo", "cara"}
    funcionais = set(ext.MFW) | set(ext.ORAIS_1) | {"mim", "quem", "todos", "todo", "aqui", "tudo", "sabe", "olha"}
    t = _ler(RAIZ / "corpus" / "pt" / "transcriptions.json", {})
    docs = {c: [v["transcription"] for v in vs if v["transcription"].strip()] for c, vs in t.items()}
    df = {c: collections.Counter() for c in docs}
    for c, ds in docs.items():
        for d in ds:
            ws = _norm_ws(d)
            df[c].update({" ".join(ws[i:i + n]) for n in range(3, 7) for i in range(len(ws) - n + 1)})
    outros = collections.Counter()
    for o in docs:
        if o != criador:
            outros.update(df[o])
    cand = sorted(((x, n) for x, n in df[criador].items() if n >= 2 and outros[x] == 0
                   and sum(w in funcionais for w in x.split()) >= len(x.split()) / 2
                   and any(w not in funcionais for w in x.split())
                   and any(w in FALA for w in x.split())), key=lambda x: (-x[1], -len(x[0])))
    esc = []
    for x, n in cand:
        ws = set(x.split())  # variações do mesmo bordão ("nao e so economia nao e") contam uma vez
        if not any(x in y or y in x or len(ws & set(y.split())) >= 0.6 * min(len(ws), len(y.split())) for y, _ in esc):
            esc.append((x, n))
    esc = esc[:n_max]
    if not esc:
        return ("EXPRESSÕES DO CRIADOR: nas transcrições dele não há expressão que se repita entre vídeos e que os "
                "outros criadores não usem. A voz dele está na construção das frases: siga as transcrições.")
    linhas = [f"EXPRESSÕES DO CRIADOR (frases feitas que ele repete em vários vídeos e que os outros criadores não "
              f"usam; ao lado, quantos dos {len(docs[criador])} vídeos têm a expressão e um exemplo real de uso):"]
    for x, n in esc:
        frase = next((f for d in docs[criador] for f in re.split(r"(?<=[.!?])\s+", d)
                      if f" {x} " in f" {' '.join(_norm_ws(f))} "), "")
        linhas.append(f"- \"{x}\" ({n} vídeos). Exemplo: \"{' '.join(frase.split()[:30])}\"")
    linhas.append("Use duas ou três destas expressões onde couberem com naturalidade, adaptadas ao tema. Não copie as "
                  "frases de exemplo.")
    return "\n".join(linhas)


def nota(criador: str, cond: str) -> str:
    """Texto que vai antes dos exemplos na A1, por condição do piloto (script 73).

    C7 (14/10): C2 com a saída sem tags (o atrator do Drauzio sumiu quando a saída não tinha tags, C3).
    C8 (14/10): C7 + expressões do criador com exemplo de uso (as marcas não moviam as expressões).
    """
    sinal = cond == "C4"
    partes = [tabela(criador, sinal)]
    if cond in ("C2", "C4", "C5", "C7", "C8"):
        partes.append(cartao(criador))
    if cond == "C8":
        partes.append(expressoes(criador))
    partes.append(GUARDAS)
    if cond == "C5":
        partes.append(regra_registro(criador))
    partes.append(SAIDA_SEM_TAGS if cond in ("C3", "C7", "C8") else SAIDA_BORDAS if cond == "C6" else
                  SAIDA_COM_TAGS.format(sinal=", e <enfase> e <pausa/> como guia de gravação" if sinal else ""))
    return "\n\n".join(partes) + "\n\nTRANSCRIÇÕES MARCADAS:\n"


TAG = re.compile(r"</?[a-z_]+(?:\s+tipo=\"[^\"]*\")?\s*/?>")


def limpar(texto: str) -> str:
    return re.sub(r"\s+", " ", TAG.sub(" ", texto or "")).strip()


def tags_do_texto(texto: str) -> dict:
    """Tags que o gerador escreveu: função por frase e recursos, para comparar com o rótulo independente."""
    funcs = re.findall(r"<(gancho|contexto|desenvolvimento|virada|arremate|cta)(?:\s+tipo=\"([^\"]*)\")?>", texto or "")
    micro = re.findall(r"<(" + "|".join(list(_tx().MICRO) + ["marca_fala", "automencao"]) + r")>", texto or "")
    return {"funcoes": [f for f, _ in funcs], "tipo_gancho": next((t for f, t in funcs if f == "gancho" and t), ""),
            "recursos": collections.Counter(micro), "fechou": len(re.findall(r"<[a-z_]+[ >]", texto or "")) ==
            len(re.findall(r"</[a-z_]+>", texto or ""))}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mostrar", required=True)
    ap.add_argument("--sinal", action="store_true")
    ap.add_argument("--cond", default="")
    a = ap.parse_args()
    cond = a.cond or ("C4" if a.sinal else "C2")
    exs = exemplos(a.mostrar, a.sinal, cond == "C6")
    print(nota(a.mostrar, cond))
    print(f"[{len(exs)} exemplos marcados de {len(corpus(a.mostrar))}]\n")
    print(exs[0] if exs else "(sem exemplo)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
