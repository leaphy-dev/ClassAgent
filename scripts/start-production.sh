#!/usr/bin/env bash
set -Eeuo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${CLASSAGENT_ENV_FILE:-/etc/classagent/env.sh}"

if [[ ! -r "$ENV_FILE" ]]; then
    echo "[错误] 找不到外部环境配置文件: $ENV_FILE" >&2
    echo "请参考 scripts/env.production.example.sh 创建外部配置文件，并设置权限 600" >&2
    exit 1
fi

# 加载外部环境配置；文件中的普通变量和 export 变量都会导出
set -a
# shellcheck disable=SC1090
source "$ENV_FILE"
set +a

VENV_DIR="${VENV_DIR:-$APP_DIR/.venv}"
PYTHON_BIN="${PYTHON_BIN:-$VENV_DIR/bin/python}"
GUNICORN_BIN="${GUNICORN_BIN:-$VENV_DIR/bin/gunicorn}"

# ============================================================
# 非敏感默认值（外部 env 文件可以覆盖）
# ============================================================
export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-ClassAgent.settings}"
export DJANGO_DEBUG="${DJANGO_DEBUG:-0}"
export DJANGO_STATIC_ROOT="${DJANGO_STATIC_ROOT:-$APP_DIR/staticfiles}"
export DJANGO_TIME_ZONE="${DJANGO_TIME_ZONE:-UTC}"
export DJANGO_LOG_LEVEL="${DJANGO_LOG_LEVEL:-INFO}"

export DJANGO_DB_ENGINE="${DJANGO_DB_ENGINE:-sqlite3}"
export DJANGO_SQLITE_PATH="${DJANGO_SQLITE_PATH:-$APP_DIR/db.sqlite3}"
export DJANGO_SQLITE_TIMEOUT="${DJANGO_SQLITE_TIMEOUT:-20}"
export DJANGO_DB_CONN_MAX_AGE="${DJANGO_DB_CONN_MAX_AGE:-60}"

export BIND="${BIND:-127.0.0.1:8000}"
export WORKERS="${WORKERS:-3}"
export THREADS="${THREADS:-4}"
export TIMEOUT="${TIMEOUT:-180}"
export GRACEFUL_TIMEOUT="${GRACEFUL_TIMEOUT:-30}"

export RUN_MIGRATIONS="${RUN_MIGRATIONS:-0}"
export RUN_COLLECTSTATIC="${RUN_COLLECTSTATIC:-0}"

# ============================================================
# 生产配置校验
# ============================================================
if [[ "${DJANGO_DEBUG}" =~ ^(1|true|yes|on)$ ]]; then
    echo "[错误] 生产启动脚本要求 DJANGO_DEBUG=0" >&2
    exit 1
fi

if [[ -z "${DJANGO_SECRET_KEY:-}" || "${DJANGO_SECRET_KEY}" == CHANGE_ME* || ${#DJANGO_SECRET_KEY} -lt 32 ]]; then
    echo "[错误] 请在 $ENV_FILE 中设置至少 32 位的 DJANGO_SECRET_KEY" >&2
    exit 1
fi

if [[ -z "${DJANGO_ALLOWED_HOSTS:-}" || "${DJANGO_ALLOWED_HOSTS}" == *"classagent.example.com"* ]]; then
    echo "[错误] 请在 $ENV_FILE 中设置实际的 DJANGO_ALLOWED_HOSTS" >&2
    exit 1
fi

if [[ -z "${DJANGO_CSRF_TRUSTED_ORIGINS:-}" || "${DJANGO_CSRF_TRUSTED_ORIGINS}" == *"classagent.example.com"* ]]; then
    echo "[错误] 请在 $ENV_FILE 中设置实际的 DJANGO_CSRF_TRUSTED_ORIGINS" >&2
    exit 1
fi

if [[ "$DJANGO_DB_ENGINE" == "postgres"* ]]; then
    if [[ -z "${DJANGO_DB_PASSWORD:-}" || "${DJANGO_DB_PASSWORD}" == CHANGE_ME* ]]; then
        echo "[错误] PostgreSQL 模式请在 $ENV_FILE 中设置 DJANGO_DB_PASSWORD" >&2
        exit 1
    fi
fi

if [[ ! -x "$PYTHON_BIN" ]]; then
    echo "[错误] 找不到 Python 虚拟环境: $PYTHON_BIN" >&2
    exit 1
fi

if [[ ! -x "$GUNICORN_BIN" ]]; then
    echo "[错误] 找不到 Gunicorn，请执行: $VENV_DIR/bin/pip install gunicorn" >&2
    exit 1
fi

cd "$APP_DIR"

# 可选：上线前迁移和收集静态文件
if [[ "$RUN_MIGRATIONS" == "1" ]]; then
    "$PYTHON_BIN" manage.py migrate --noinput
fi

if [[ "$RUN_COLLECTSTATIC" == "1" ]]; then
    "$PYTHON_BIN" manage.py collectstatic --noinput
fi

# 启动 Gunicorn（SSE 长连接使用 gthread）
exec "$GUNICORN_BIN" ClassAgent.wsgi:application \
    --chdir "$APP_DIR" \
    --bind "$BIND" \
    --workers "$WORKERS" \
    --worker-class gthread \
    --threads "$THREADS" \
    --timeout "$TIMEOUT" \
    --graceful-timeout "$GRACEFUL_TIMEOUT" \
    --access-logfile - \
    --error-logfile -
