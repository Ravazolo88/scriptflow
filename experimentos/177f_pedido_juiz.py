"""177f (C17/C84): reconstrói do código o pedido completo do juiz da rodada final (101_rodada_final.juiz + 98_divergencias_tags_voz).
Não importa o 98 (que carrega o ambiente do projeto): extrai SIS_SIM e _prompt do código-fonte pela árvore sintática. SEM API.
Exemplo preenchido: criador Nerdologia (cego: 'Criador X'), 12 primeiras referências (holdout + reserva2 + reserva3), e o primeiro
roteiro da A1 do Nerdologia na amostra 1 da condição padrão. Saída: dados/177_pedido_juiz.txt"""
import ast, json, pathlib, re
EXP = pathlib.Path(__file__).resolve().parent; RAIZ = EXP.parent
src = (EXP / "98_divergencias_tags_voz.py").read_text(encoding="utf-8"); tree = ast.parse(src)
ns = {}
for n in tree.body:
    if (isinstance(n, ast.Assign) and any(getattr(t, "id", "") == "SIS_SIM" for t in n.targets)) or (isinstance(n, ast.FunctionDef) and n.name == "_prompt"):
        exec(compile(ast.Module([n], []), "98", "exec"), ns)
sis = ns["SIS_SIM"] + ' Responda só em JSON, nesta ordem: {"nota_geral": 1-10, "justificativa": "uma frase"}.'  # 101_rodada_final.py, juiz()
refs = []
for arq in ("holdout.json", "reserva2.json", "reserva3.json"):
    for v in json.loads((RAIZ / "corpus" / "pt" / arq).read_text(encoding="utf-8")).get("Nerdologia", []):
        if v["transcription"].strip(): refs.append({"sem": v["transcription"].strip()})
rot = next(r for r in json.loads((EXP / "dados" / "rodada_final_roteiros_padrao_a1_pt.json").read_text(encoding="utf-8"))["roteiros"]
           if r["arq"] == "A1" and r["criador"] == "Nerdologia" and r["stage"] == "done")
usr = ns["_prompt"]("Criador X", refs[:12], "sem", rot["roteiro"])
out = f"""PEDIDO DO JUIZ DA RODADA FINAL (reconstruído do código em 23/11/2026; exemplo preenchido: A1, Nerdologia, tema {rot['tema_id']}, amostra 1, condição padrão)
Fonte: experimentos/101_rodada_final.py (juiz) e experimentos/98_divergencias_tags_voz.py (SIS_SIM, _prompt, sonnet).

== COMO O JUIZ É CHAMADO (claude -p) (98_divergencias_tags_voz.sonnet) ==
claude -p --model claude-sonnet-5-5 --tools "" --setting-sources "" --strict-mcp-config --no-session-persistence --output-format json --system-prompt-file <arquivo com o texto de sistema abaixo>
Execução em pasta vazia (cwd = pasta temporária 'juiz_claude_vazio'), pedido do usuário pela entrada padrão, tempo limite 300 s, até 3 tentativas,
6 chamadas em paralelo. Temperatura e outros parâmetros de amostragem: não ajustáveis pelo claude -p (valores padrão da ferramenta; não registrados).
Referências: os 12 primeiros vídeos reservados (holdout + reserva2 + reserva3, nessa ordem) do criador do roteiro, sem etiquetas. O nome do criador é trocado por 'Criador X' (juiz cego).

== MENSAGEM DE SISTEMA ==
{sis}

== MENSAGEM DO USUÁRIO (exemplo completo) ==
{usr}
"""
(EXP / "dados" / "177_pedido_juiz.txt").write_text(out, encoding="utf-8")
print(len(out), "caracteres;", len(usr.split()), "palavras no pedido do usuário")
print(sis)
