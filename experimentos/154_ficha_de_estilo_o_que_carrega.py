"""O que a ficha de estilo da A3 carrega dos vídeos de exemplo.

Na A3 o redator não recebe as transcrições: recebe a ficha escrita pelo estilista. Pergunta: a ficha é uma
descrição do estilo, ou leva trechos literais dos vídeos de exemplo até o redator?

Sem API. Usa os roteiros da A3 na condição padrão (10 amostras), cada um com a sua ficha, os 12 vídeos de exemplo
(corpus/pt/transcriptions.json) e os itens do 134 (acerto e distâncias da régua).

Medidas (sequências de 5 palavras, texto em minúsculas, sem acento e sem pontuação; contagem simples, sem a
seleção de impressões do winnowing dos scripts 138 e 143, por isso os valores não são comparáveis aos deles):
  ficha_palavras       tamanho da ficha
  ficha_citada         fração das palavras da ficha que está entre aspas
  ficha_em_exemplos    fração das sequências da ficha que aparecem nos 12 exemplos do criador
  rot_em_exemplos      fração das sequências do roteiro que aparecem nos 12 exemplos
  rot_em_ficha         fração das sequências do roteiro que aparecem na ficha
  rot_ex_fora_ficha    fração das sequências do roteiro que aparecem nos exemplos e NÃO aparecem na ficha
                       (o que o redator não poderia ter tirado da ficha; a linha de base é o roteiro genérico e a A1)

Saída: dados/154_ficha_de_estilo_saida.txt
"""
import glob
import json
import pathlib
import re
import statistics as st
import unicodedata

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
out = []


def p(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    out.append(s)


def norm(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
    return re.sub(r"[^a-z0-9 ]+", " ", t).split()


def seqs(t, n=5):
    w = norm(t)
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def frac(a, b):
    return len(a & b) / len(a) if a else 0.0


EX = json.loads((RAIZ / "corpus" / "pt" / "transcriptions.json").read_text(encoding="utf-8"))
ex_seq = {c: set().union(*[seqs(v["transcription"]) for v in vs]) for c, vs in EX.items()}
ex_pal = {c: sum(len(norm(v["transcription"])) for v in vs) for c, vs in EX.items()}
SETE = sorted(EX)

itens = {(i["grupo"], i["amostra"], i["criador"], i["tema"]): i
         for i in json.loads((AQUI / "dados" / "134_itens_rodada_final_pt.json").read_text(encoding="utf-8"))}

L = {"A1": [], "A2": [], "A3": [], "Genérico": []}
for arq in sorted(glob.glob(str(AQUI / "dados" / "rodada_final_roteiros_*_a*_pt.json"))):
    nome = pathlib.Path(arq).name
    if "_seco" in nome or "sem_lista" in nome:
        continue
    cond = "generico" if "generico" in nome else "padrao"
    am = int(re.search(r"_a(\d+)_pt", nome).group(1))
    for r in json.loads(pathlib.Path(arq).read_text(encoding="utf-8"))["roteiros"]:
        if r.get("stage") != "done" or not (r.get("roteiro") or "").strip():
            continue
        g = "Genérico" if cond == "generico" else r["arq"]
        if g not in L:
            continue
        c = r["criador"]
        sr = seqs(r["roteiro"])
        d = {"criador": c, "tema": r["tema_id"], "amostra": am, "rot_em_exemplos": frac(sr, ex_seq[c])}
        it = itens.get((g, am, c, r["tema_id"]))
        if it:
            d["regua"] = it["regua"]
            dd = it["dist_7"]
            d["d_ped"] = dd[c]
            d["margem"] = min(v for k, v in dd.items() if k != c) - dd[c]
            d["juiz"] = it.get("juiz")
        if g == "A3":
            f = r.get("ficha") or ""
            sf = seqs(f)
            cit = re.findall(r"[\"“]([^\"”]{3,400})[\"”]", f)
            d.update(ficha_palavras=len(norm(f)), ficha_citada=sum(len(norm(x)) for x in cit) / max(1, len(norm(f))),
                     n_citacoes=len(cit), ficha_em_exemplos=frac(sf, ex_seq[c]), rot_em_ficha=frac(sr, sf),
                     rot_ex_fora_ficha=len((sr & ex_seq[c]) - sf) / len(sr) if sr else 0.0,
                     travessao_ficha=f.count("—") + f.count("–"), negrito_ficha=f.count("**") // 2,
                     ctx_redator=(r.get("rastro") or {}).get("roteiro", {}).get("maior_contexto_tokens"),
                     ctx_estilista=(r.get("rastro") or {}).get("estilo", {}).get("maior_contexto_tokens"))
        L[g].append(d)

p("roteiros:", {g: len(v) for g, v in L.items()})
p()
p("== 1. Tamanho: os 12 exemplos e a ficha")
A3 = L["A3"]
p(f"ficha: mediana {st.median(d['ficha_palavras'] for d in A3):.0f} palavras (de {min(d['ficha_palavras'] for d in A3)} a "
  f"{max(d['ficha_palavras'] for d in A3)}); 12 exemplos por criador: de {min(ex_pal.values())} a {max(ex_pal.values())} palavras")
p(f"contexto do estilista (tokens, mediana): {st.median(d['ctx_estilista'] for d in A3 if d['ctx_estilista']):.0f} | "
  f"contexto do redator: {st.median(d['ctx_redator'] for d in A3 if d['ctx_redator']):.0f}")
p()
p("== 2. Quanto da ficha é trecho literal dos exemplos")
p(f"palavras da ficha entre aspas: mediana {100 * st.median(d['ficha_citada'] for d in A3):.1f}% "
  f"(de {100 * min(d['ficha_citada'] for d in A3):.1f}% a {100 * max(d['ficha_citada'] for d in A3):.1f}%); "
  f"citações por ficha: mediana {st.median(d['n_citacoes'] for d in A3):.0f}")
p(f"sequências de 5 palavras da ficha que estão nos exemplos do criador: mediana "
  f"{100 * st.median(d['ficha_em_exemplos'] for d in A3):.1f}%")
p(f"fichas com travessão: {100 * st.mean(d['travessao_ficha'] > 0 for d in A3):.1f}% (mediana {st.median(d['travessao_ficha'] for d in A3):.0f} por ficha); "
  f"com negrito: {100 * st.mean(d['negrito_ficha'] > 0 for d in A3):.1f}%")
p("por criador (ficha citada % / ficha em exemplos % / palavras da ficha):")
for c in SETE:
    x = [d for d in A3 if d["criador"] == c]
    p(f"   {c:16s} {100 * st.median(d['ficha_citada'] for d in x):5.1f} / {100 * st.median(d['ficha_em_exemplos'] for d in x):5.1f} / "
      f"{st.median(d['ficha_palavras'] for d in x):.0f}   (exemplos: {ex_pal[c]} palavras)")
p()
p("== 3. O que chega ao roteiro (média das frações, em %; sequências de 5 palavras)")
for g in ("A1", "A2", "A3", "Genérico"):
    x = L[g]
    s = f"{g:9s} roteiro em exemplos {100 * st.mean(d['rot_em_exemplos'] for d in x):.3f}%  (roteiros com alguma: {100 * st.mean(d['rot_em_exemplos'] > 0 for d in x):.1f}%)"
    if g == "A3":
        s += (f" | roteiro em ficha {100 * st.mean(d['rot_em_ficha'] for d in x):.3f}% (com alguma: {100 * st.mean(d['rot_em_ficha'] > 0 for d in x):.1f}%)"
              f" | em exemplos e fora da ficha {100 * st.mean(d['rot_ex_fora_ficha'] for d in x):.3f}% (com alguma: {100 * st.mean(d['rot_ex_fora_ficha'] > 0 for d in x):.1f}%)")
    p(s)
p()
p("== 4. Ficha com mais trecho literal dá roteiro mais perto do criador? (dentro de cada criador: metade com mais")
p("      citação menos metade com menos; média dos 7 criadores)")
for campo, rot in (("regua", "acerto (pontos)"), ("d_ped", "d_ped"), ("margem", "margem"), ("juiz", "nota do juiz"), ("rot_em_exemplos", "roteiro em exemplos")):
    difs = []
    for c in SETE:
        x = sorted([d for d in A3 if d["criador"] == c and d.get(campo) is not None], key=lambda d: d["ficha_citada"])
        h = len(x) // 2
        k = 100.0 if campo in ("regua", "rot_em_exemplos") else 1.0
        difs.append(k * (st.mean(float(d[campo]) for d in x[h:]) - st.mean(float(d[campo]) for d in x[:h])))
    p(f"   {rot:20s} {st.mean(difs):+.3f}   criadores + / - : {sum(d > 0 for d in difs)} / {sum(d < 0 for d in difs)}   " + " ".join(f"{d:+.2f}" for d in difs))

(AQUI / "dados" / "154_ficha_de_estilo_saida.txt").write_text("\n".join(out), encoding="utf-8")
