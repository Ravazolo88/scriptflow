#!/bin/bash
# Sobe a interface local. Rodar no WSL/Linux, de qualquer pasta:
#   bash implementacao/interface/rodar.sh
# e abrir http://localhost:8000 no navegador. Ctrl+C para parar.
# A tela (TypeScript, interface/web/) é compilada aqui na primeira vez, se o Node estiver instalado;
# depois de mudar a tela, rode de novo com RECOMPILAR=1.
# O teto de gasto da interface vem de TETO_INTERFACE_USD (padrão 0.85); o banco JSON fica em
# results/banco_interface.json (ou em BANCO_INTERFACE).
cd "$(dirname "$0")/.." || exit 1
if [ -f .env ]; then set -a; . ./.env; set +a; else echo "aviso: sem implementacao/.env, a geração vai falhar sem as chaves de API"; fi
# 22/10: a tela gera com o mesmo gerador e a mesma temperatura do estudo (antes caía no gpt-4.1-mini, o padrão
# de core/config.py); o .env ainda pode trocar o gerador
export GERADOR="${GERADOR:-deepseek/deepseek-v4.1-flash}"
export GEN_TEMPERATURE=0.7  # fixa: a tela gera com a temperatura da rodada (o servidor também a fixa em interface/servidor.py)
if [ ! -f interface/web/dist/index.html ] || [ -n "$RECOMPILAR" ]; then
  if command -v npm >/dev/null; then
    (cd interface/web && { [ -d node_modules ] || npm install --no-audit --no-fund; } && npm run build) || exit 1
  else
    echo "aviso: a tela não está compilada e o npm não foi encontrado (instale o Node 18+ e rode de novo)"
  fi
fi
exec .venv/bin/python -m uvicorn interface.servidor:app --host 127.0.0.1 --port "${PORTA:-8000}"
