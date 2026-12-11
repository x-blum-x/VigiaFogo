#!/bin/sh
# Prepara o banco e executa o comando recebido (API por padrão, pytest nos testes).
set -e

echo "[entrypoint] aplicando migrações..."
alembic upgrade head

echo "[entrypoint] carregando planos padrão..."
python -m vigiafogo.cli seed-plans

exec "$@"
