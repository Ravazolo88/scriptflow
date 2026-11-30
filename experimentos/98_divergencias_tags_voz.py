"""Pedidos do coorientador na reunião de 16/10: por que o juiz deu a nota, tags do gerador e voz pelo texto.

  A  divergências  o juiz (Claude Sonnet 5.5, pela linha de comando claude -p) dá a nota de sempre (mesmo prompt do script 79)
                   e diz o que diverge do criador, com o trecho do roteiro e o que o criador faria. Sem tag, em
                   A1/A2/A3 (base2), C0a e C7 (piloto) e no controle (vídeo real contra o próprio criador e
                   contra outro). Roteiros e referências: os de dados/textos_juiz_deepseek_pt.json (script 90)
  B  tags          o C2 é "exemplos com tag → roteiro com tag". O juiz compara o roteiro com as tags que o próprio
                   gerador escreveu contra vídeos reais marcados pelo luna (o script 90 usou o roteiro remarcado
                   pelo luna). --tags compara, por código, as tags do gerador com as dos exemplos do criador
  C  voz           o DeepSeek lê só a transcrição de cada vídeo real (sem áudio) e estima velocidade, variação de
                   tom e ênfase; compara com o que o Praat mediu no áudio. Teste de capacidade do modelo, não
                   critério de avaliação do roteiro (premissa de 22/09: o roteiro não tem áudio)

Uso:
  python experimentos/98_divergencias_tags_voz.py --juiz        (Windows, com o claude no PATH; A e B)
  python experimentos/98_divergencias_tags_voz.py --voz         (qualquer Python; OpenRouter, DeepSeek)
  python experimentos/98_divergencias_tags_voz.py --tags        (venv de experimentos; sem API)
  python experimentos/98_divergencias_tags_voz.py --resumo
Saídas: dados/divergencias_juiz_pt.json, dados/voz_pelo_texto_pt.json, dados/tags_gerador_pt.json,
        dados/teste_98_resultado_pt.json
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(RAIZ))
from core import config  # noqa: E402  (roteamento de provedor do OpenRouter, 17/10)
DADOS = AQUI / "dados"
TEXTOS = DADOS / "textos_juiz_deepseek_pt.json"
SAIDA_JUIZ = DADOS / "divergencias_juiz_pt.json"
SAIDA_VOZ = DADOS / "voz_pelo_texto_pt.json"
SAIDA_TAGS = DADOS / "tags_gerador_pt.json"
RESULTADO = DADOS / "teste_98_resultado_pt.json"
GASTO = DADOS / "gasto_rodada_1610_teste98.json"
VAZIA = pathlib.Path(tempfile.gettempdir()) / "juiz_claude_vazio"
DEEPSEEK = "deepseek/deepseek-v4.1-flash"
SETE = ["CienciaTodoDia", "Nerdologia", "AtilaIamarino", "DrauzioVarella", "PauloJubilut", "ManualDoMundo", "VoceSabia"]
_trava = threading.Lock()

SIS_SIM = ("Você avalia se um roteiro de vídeo curto soa como UM criador de conteúdo específico. Você recebe textos "
           "reais desse criador e um roteiro escrito para soar como ele. Julgue só o ESTILO de fala, comparando com "
           "os textos reais: jeito de abrir o vídeo, ritmo e tamanho das frases, como fala com quem assiste, "
           "expressões e marcas de fala, e a estrutura (como conduz e fecha). Não julgue o assunto nem se o roteiro "
           "é bom.")
SIS_DIV = SIS_SIM + (
    " Depois da nota, diga o que DIVERGE do jeito de falar do criador: até 4 pontos concretos, cada um com o "
    "trecho do roteiro e como o criador diria. Diga também até 2 pontos em que o roteiro acerta. Responda só em "
    "JSON: {\"abertura\": 1-5, \"ritmo\": 1-5, \"tratamento_publico\": 1-5, \"expressoes\": 1-5, \"estrutura\": 1-5, "
    "\"nota_geral\": 1-10, \"justificativa\": \"uma frase\", \"divergencias\": [{\"aspecto\": \"abertura|ritmo|"
    "tratamento_publico|expressoes|estrutura|humor|vocabulario|outro\", \"trecho_roteiro\": \"...\", "
    "\"como_o_criador_faria\": \"...\"}], \"acertos\": [\"...\"]}.")
SIS_TAG_GERADOR = SIS_DIV + (
    "\n\nOs textos reais vêm marcados com tags da taxonomia (função de cada frase, como <gancho> e <virada>, e "
    "recursos, como <humor> e <analogia>) por um anotador. O roteiro vem marcado pelo PRÓPRIO redator que o "
    "escreveu. Use as tags para comparar a estrutura e os recursos, mas julgue o estilo de fala do texto.")

SIS_VOZ = ("Você recebe a transcrição de um vídeo curto falado por um criador de conteúdo. Sem ouvir o áudio, estime "
           "como essa pessoa fala, a partir do texto: velocidade, variação de tom (melodia da voz) e ênfase. "
           "Responda só em JSON: {\"palavras_por_segundo\": número (fala normal em português fica entre 2 e 4), "
           "\"variacao_de_tom\": 1-5 (1 monótona, 5 muito melódica e expressiva), \"enfase\": 1-5 (1 quase sem "
           "palavras destacadas, 5 destaca muitas palavras com força), \"justificativa\": \"uma frase\"}.")


def _mod(nome, arquivo):
    s = importlib.util.spec_from_file_location(nome, AQUI / arquivo)
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


def _ler(p, padrao):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else padrao


def _json(t):
    return json.loads(t[t.find("{"):t.rfind("}") + 1])


def _somar_gasto(chave, valor):
    with _trava:
        g = _ler(GASTO, {})
        g[chave] = round(g.get(chave, 0.0) + valor, 6)
        GASTO.write_text(json.dumps(g, indent=1), encoding="utf-8")


def sonnet(sistema_arq, usuario):
    cmd = [shutil.which("claude"), "-p", "--model", "claude-sonnet-5-5", "--tools", "", "--setting-sources", "",
           "--strict-mcp-config", "--no-session-persistence", "--output-format", "json", "--system-prompt-file", str(sistema_arq)]
    p = subprocess.run(cmd, input=usuario, capture_output=True, text=True, encoding="utf-8", cwd=VAZIA, timeout=300)
    out = json.loads(p.stdout)
    if out.get("is_error"):
        raise RuntimeError(str(out.get("result"))[:200])
    _somar_gasto("sonnet_preco_tabela_usd", float(out.get("total_cost_usd") or 0))
    return _json(out["result"])


def _prompt(c, refs, modo, roteiro):
    r = "\n\n".join(f"Texto real {i + 1} de {c}:\n{x[modo]}" for i, x in enumerate(refs))
    return f"Criador: {c}\n\n{r}\n\n### Roteiro escrito para soar como {c}\n{roteiro}\n\nO quanto este roteiro soa como {c}?"


def juiz() -> int:
    VAZIA.mkdir(exist_ok=True)
    (VAZIA / "sis_div.txt").write_text(SIS_DIV, encoding="utf-8")
    (VAZIA / "sis_tag_gerador.txt").write_text(SIS_TAG_GERADOR, encoding="utf-8")
    itens = _ler(TEXTOS, {})
    est = _ler(SAIDA_JUIZ, {})
    tarefas = []
    # A: sem tag
    for k, it in itens.items():
        if it["grupo"] in ("A1", "A2", "A3", "C0a", "C7", "real_proprio", "real_outro") and len(it["refs"]) >= 3:
            if f"A|{k}" not in est:
                tarefas.append((f"A|{k}", "sis_div.txt", _prompt(it["criador"], it["refs"], "sem", it["sem"])))
    # B: C2 com as tags do próprio gerador; referências reais marcadas pelo luna
    piloto = {f"ds|C2|{r['criador']}|{r['video']}": r for r in _ler(DADOS / "piloto_tags_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]
              if r["condicao"] == "piloto_C2" and r.get("stage") == "done"}
    for k, r in piloto.items():
        it = itens.get(k)
        if it and len(it["refs"]) >= 3 and all(x.get("com") for x in it["refs"]) and f"B|{k}" not in est:
            tarefas.append((f"B|{k}", "sis_tag_gerador.txt", _prompt(it["criador"], it["refs"], "com", r["roteiro"])))
    ordem = {"A|real": 0, "A|ds|A": 1, "B|ds": 2, "A|ds|C": 3}
    tarefas.sort(key=lambda t: next((v for p, v in ordem.items() if t[0].startswith(p)), 9))
    print(f"{len(tarefas)} chamadas ao Sonnet", flush=True)
    feitas = [0]

    def f(t):
        chave, sis, usr = t
        err = None
        for tent in range(3):
            try:
                d = sonnet(VAZIA / sis, usr)
                with _trava:
                    est[chave] = d
                    feitas[0] += 1
                    if feitas[0] % 20 == 0:
                        SAIDA_JUIZ.write_text(json.dumps(est, ensure_ascii=False), encoding="utf-8")
                        print(f"  {feitas[0]}/{len(tarefas)}", flush=True)
                return
            except Exception as e:
                err = e
                if "limit" in str(e).lower():
                    print("LIMITE da conta:", str(e)[:150], flush=True)
                    return
                time.sleep(5 * (tent + 1))
        print("falhou", chave, str(err)[:120], flush=True)
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(f, tarefas))
    SAIDA_JUIZ.write_text(json.dumps(est, ensure_ascii=False), encoding="utf-8")
    print(f"fim: {len(est)} julgamentos | Sonnet a preço de tabela US$ {_ler(GASTO, {}).get('sonnet_preco_tabela_usd', 0):.2f}")
    return 0


def _reais():
    p31 = {f"{v['criador']}|{v['particao']}|{v['video']}": v["audio"]
           for v in _ler(DADOS / "prosodia_audio_pt.json", {"videos": []})["videos"]}
    p31.update(_ler(DADOS / "reserva2_voz_pt.json", {}))
    p31.update(_ler(DADOS / "reserva3_voz_pt.json", {}))
    out = []
    for arq, part in (("transcriptions.json", "corpus"), ("holdout.json", "holdout"), ("reserva2.json", "reserva2"),
                      ("reserva3.json", "reserva3")):
        for c, vs in _ler(RAIZ / "corpus" / "pt" / arq, {}).items():
            for v in vs:
                k = f"{c}|{part}|{v['video']}"
                segs = v.get("segments") or []
                t = v["transcription"].strip()
                if c in SETE and t and k in p31 and segs:
                    dur = float(segs[-1].get("fim_s", 0)) - float(segs[0].get("inicio_s", 0))
                    if dur > 5:
                        out.append({"chave": k, "criador": c, "texto": t, "pps": len(t.split()) / dur, "voz": p31[k]})
    return out


def voz() -> int:
    chave = next(l.split("=", 1)[1].strip().strip('"') for l in (RAIZ / ".env").read_text(encoding="utf-8").splitlines()
                 if l.startswith("OPENROUTER_API_KEY"))
    est = _ler(SAIDA_VOZ, {})
    reais = [r for r in _reais() if r["chave"] not in est]
    print(f"{len(reais)} vídeos para o DeepSeek estimar", flush=True)

    def f(r):
        pedido = {"model": DEEPSEEK, "temperature": 0, "usage": {"include": True}, "messages": [
            {"role": "system", "content": SIS_VOZ}, {"role": "user", "content": f"Transcrição:\n{r['texto']}"}]}
        if config.OPENROUTER_PROVEDOR:  # 17/10: mesmo roteamento por preço do core/llm.py
            pedido["provider"] = config.OPENROUTER_PROVEDOR
        corpo = json.dumps(pedido).encode()
        req = urllib.request.Request("https://openrouter.ai/api/v1/chat/completions", data=corpo,
                                     headers={"Authorization": f"Bearer {chave}", "Content-Type": "application/json"})
        for tent in range(3):
            try:
                with urllib.request.urlopen(req, timeout=120) as resp:
                    d = json.loads(resp.read().decode("utf-8"))
                u = d.get("usage", {})
                _somar_gasto("deepseek_voz_usd", float(u["cost"]) if u.get("cost") is not None
                             else (u.get("prompt_tokens", 0) * 0.15 + u.get("completion_tokens", 0) * 0.60) / 1e6)
                with _trava:
                    est[r["chave"]] = _json(d["choices"][0]["message"]["content"] or "")
                return
            except Exception as e:
                time.sleep(4 * (tent + 1))
                err = e
        print("falhou", r["chave"], str(err)[:100], flush=True)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(f, reais))
    SAIDA_VOZ.write_text(json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"fim: {len(est)} estimativas | DeepSeek US$ {_ler(GASTO, {}).get('deepseek_voz_usd', 0):.4f}")
    return 0


def tags() -> int:
    m72 = _mod("m72", "72_marcadores.py")
    rec_nomes = list(m72._tx().MICRO) + ["marca_fala", "automencao"]
    funcs = ["gancho", "contexto", "desenvolvimento", "virada", "arremate", "cta"]

    def perfil_real(k):
        r = m72.rotulos(k)
        if not r:
            return None
        n = max(len(r["palavras"]), 1)
        rec = {c: 100 * sum(1 for i, m in enumerate(r["micro"]) if m == c and (i == 0 or r["micro"][i - 1] != c)) / n for c in rec_nomes}
        fs = set(r["macro"]) - {"O"}
        return rec, {f: float(f in fs) for f in funcs}

    def perfil_gerado(texto):
        tg = m72.tags_do_texto(texto)
        n = max(len(m72.limpar(texto).split()), 1)
        return {c: 100 * tg["recursos"].get(c, 0) / n for c in rec_nomes}, {f: float(f in tg["funcoes"]) for f in funcs}

    out = {"por_criador": {}, "geral": {}}
    piloto = [r for r in _ler(DADOS / "piloto_tags_roteiros_deepseek_pt.json", {"roteiros": []})["roteiros"]
              if r["condicao"] == "piloto_C2" and r.get("stage") == "done"]
    todos_ex, todos_ger = collections.defaultdict(list), collections.defaultdict(list)
    for c in SETE:
        ex = [p for p in (perfil_real(k) for k in m72.corpus(c)) if p]
        ger = [perfil_gerado(r["roteiro"]) for r in piloto if r["criador"] == c]
        if not ex or not ger:
            continue
        linha = {}
        for nome, idx in [(x, 0) for x in rec_nomes] + [(x, 1) for x in funcs]:
            a = sum(p[idx][nome] for p in ex) / len(ex)
            b = sum(p[idx][nome] for p in ger) / len(ger)
            linha[nome] = {"exemplos": round(a, 3), "gerado": round(b, 3)}
            todos_ex[nome].append(a)
            todos_ger[nome].append(b)
        out["por_criador"][c] = linha
    for nome in todos_ex:
        a, b = sum(todos_ex[nome]) / len(todos_ex[nome]), sum(todos_ger[nome]) / len(todos_ger[nome])
        out["geral"][nome] = {"exemplos": round(a, 3), "gerado": round(b, 3), "razao": round(b / a, 2) if a else None}
    SAIDA_TAGS.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("tag | exemplos (por 100 palavras ou % de vídeos) | gerado no C2 | razão")
    for nome, v in sorted(out["geral"].items(), key=lambda kv: -(kv[1]["razao"] or 0)):
        print(f"  {nome:22s} {v['exemplos']:7.3f} {v['gerado']:7.3f}  {v['razao']}")
    return 0


def _pearson(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    vx, vy = sum((x - mx) ** 2 for x in xs), sum((y - my) ** 2 for y in ys)
    return cov / (vx * vy) ** 0.5 if vx and vy else None


def _postos(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    for pos, i in enumerate(o):
        r[i] = float(pos)
    return r


def resumo() -> int:
    itens, est = _ler(TEXTOS, {}), _ler(SAIDA_JUIZ, {})
    res = {}
    # A
    g = collections.defaultdict(list)
    asp = collections.defaultdict(collections.Counter)
    for k, d in est.items():
        modo, kk = k.split("|", 1)
        it = itens.get(kk)
        if not it:
            continue
        grupo = f"{modo}:{it['grupo']}"
        g[grupo].append(float(d.get("nota_geral", 0)))
        for dv in d.get("divergencias") or []:
            asp[grupo][(dv.get("aspecto") or "outro").strip().lower()] += 1
    res["notas"] = {grp: {"n": len(v), "media": round(sum(v) / len(v), 2)} for grp, v in sorted(g.items())}
    pr, ou = g.get("A:real_proprio", []), g.get("A:real_outro", [])
    if pr and ou:
        res["auc_controle_sem_tag"] = round(sum((a > b) + 0.5 * (a == b) for a in pr for b in ou) / (len(pr) * len(ou)), 3)
    res["divergencias_por_aspecto"] = {grp: dict(c.most_common()) for grp, c in sorted(asp.items())}
    # B contra o C2 remarcado pelo luna (script 90)
    s90 = _ler(DADOS / "juiz_gerador_deepseek_pt.json", {})
    pares = [(float(s90[f"sonnet|com|{k[2:]}"]["nota_geral"]), float(d["nota_geral"])) for k, d in est.items()
             if k.startswith("B|") and f"sonnet|com|{k[2:]}" in s90]
    if pares:
        res["C2_tags_do_gerador_x_tags_do_luna"] = {"pares": len(pares), "nota_tags_luna": round(sum(a for a, _ in pares) / len(pares), 2),
                                                    "nota_tags_gerador": round(sum(b for _, b in pares) / len(pares), 2)}
    # C
    voz_est, reais = _ler(SAIDA_VOZ, {}), {r["chave"]: r for r in _reais()}
    ks = [k for k in voz_est if k in reais and isinstance(voz_est[k].get("palavras_por_segundo"), (int, float))]
    if ks:
        pps_r = [reais[k]["pps"] for k in ks]
        pps_e = [float(voz_est[k]["palavras_por_segundo"]) for k in ks]
        tom_r = [reais[k]["voz"]["f0_amplitude"] for k in ks]
        tom_e = [float(voz_est[k].get("variacao_de_tom", 0)) for k in ks]
        enf_r = [reais[k]["voz"]["enfase_prop"] for k in ks]
        enf_e = [float(voz_est[k].get("enfase", 0)) for k in ks]
        res["voz_por_video"] = {"n": len(ks),
                                "velocidade": {"correlacao": round(_pearson(pps_r, pps_e), 3), "correlacao_de_postos": round(_pearson(_postos(pps_r), _postos(pps_e)), 3),
                                               "media_real": round(sum(pps_r) / len(ks), 2), "media_estimada": round(sum(pps_e) / len(ks), 2)},
                                "tom": {"correlacao_de_postos": round(_pearson(_postos(tom_r), _postos(tom_e)), 3)},
                                "enfase": {"correlacao_de_postos": round(_pearson(_postos(enf_r), _postos(enf_e)), 3)}}
        porc = {}
        for c in SETE:
            kc = [k for k in ks if reais[k]["criador"] == c]
            if kc:
                porc[c] = {"pps_real": round(sum(reais[k]["pps"] for k in kc) / len(kc), 2),
                           "pps_estimado": round(sum(float(voz_est[k]["palavras_por_segundo"]) for k in kc) / len(kc), 2),
                           "tom_real_semitons": round(sum(reais[k]["voz"]["f0_amplitude"] for k in kc) / len(kc), 1),
                           "tom_estimado_1a5": round(sum(float(voz_est[k].get("variacao_de_tom", 0)) for k in kc) / len(kc), 2)}
        res["voz_por_criador"] = porc
        ordem_r = sorted(porc, key=lambda c: porc[c]["pps_real"])
        ordem_e = sorted(porc, key=lambda c: porc[c]["pps_estimado"])
        res["voz_ordem_de_velocidade"] = {"real": ordem_r, "estimada": ordem_e}
    res["gasto"] = _ler(GASTO, {})
    RESULTADO.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    for f in ("juiz", "voz", "tags", "resumo"):
        ap.add_argument(f"--{f}", action="store_true")
    a = ap.parse_args()
    if a.juiz:
        juiz()
    if a.voz:
        voz()
    if a.tags:
        tags()
    if a.resumo:
        resumo()
    return 0


if __name__ == "__main__":
    sys.exit(main())
