#!/bin/sh
# Прогон тестов Гороскопа. С хоста: sh tests/run.sh [test_x.py ...] [-v ...]
# 1) копия tests/ в контейнер, 2) pytest, 3) свежие fixtures обратно на хост
#    (эталон регрессии создаётся при первом прогоне внутри контейнера).
set -e
cd "$(dirname "$0")/.."
docker exec goroskop_api rm -rf /app/tests 2>/dev/null || true
docker cp tests goroskop_api:/app/tests >/dev/null

status=0
docker exec -w /app/tests goroskop_api python -m pytest "$@" -q || status=$?

# Возвращаем эталоны, созданные/обновлённые тестами
docker cp goroskop_api:/app/tests/fixtures/. tests/fixtures/ >/dev/null 2>&1 || true
exit $status
