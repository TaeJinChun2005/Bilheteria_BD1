#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."

if [[ ! -x .venv/bin/python || ! -f .env ]]; then
    echo 'Primeiro execute: bash scripts/configurar.sh'
    exit 1
fi

.venv/bin/python - <<'PY'
import socket
from pathlib import Path
import sys
sys.path.insert(0, 'backend')
from servicos.database.conector import conectar
try:
    with conectar() as db:
        db.fetch_one('SELECT count(*) FROM usuario')
        if not db.fetch_one("SELECT to_regclass('schema_migration') AS tabela")['tabela']:
            raise RuntimeError('Execute .venv/bin/python banco/migrar.py para atualizar o banco.')
        aplicadas = {r['versao'] for r in db.fetch_all('SELECT versao FROM schema_migration')}
        if any(p.name not in aplicadas for p in Path('banco/migracoes').glob('*.sql')):
            raise RuntimeError('Há migrações pendentes. Execute .venv/bin/python banco/migrar.py.')
    for port in (8000, 8080):
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind(('127.0.0.1', port))
except Exception as exc:
    print(f'Não foi possível iniciar: {exc}', file=sys.stderr)
    print('Verifique o banco e se o sistema já está aberto em outro terminal.', file=sys.stderr)
    sys.exit(1)
PY

pids=()
encerrar() {
    trap - EXIT INT TERM
    for pid in "${pids[@]}"; do kill "$pid" 2>/dev/null || true; done
    for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
}
trap encerrar EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

.venv/bin/python backend/main.py &
pids+=("$!")
.venv/bin/python -m http.server 8080 --bind 127.0.0.1 --directory frontend &
pids+=("$!")
echo 'Sistema: http://127.0.0.1:8080 | API: http://127.0.0.1:8000'
echo 'Mantenha este terminal aberto. Para encerrar os dois servidores: Ctrl+C.'
wait -n "${pids[@]}"
