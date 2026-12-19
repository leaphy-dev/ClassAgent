# ClassAgent 生产环境配置示例
# 请复制到仓库外部并限制权限：
#   sudo mkdir -p /etc/classagent
#   sudo cp scripts/env.production.example.sh /etc/classagent/env.sh
#   sudo chmod 600 /etc/classagent/env.sh
# 然后修改以下真实值。不要把真实密钥提交到 Git。

# ---------- Django ----------
export DJANGO_DEBUG=0
export DJANGO_SETTINGS_MODULE=ClassAgent.settings
export DJANGO_SECRET_KEY=CHANGE_ME_TO_A_LONG_RANDOM_SECRET_KEY
export DJANGO_ALLOWED_HOSTS=classagent.example.com,127.0.0.1,localhost
export DJANGO_CSRF_TRUSTED_ORIGINS=https://classagent.example.com

# 后端代码目录（默认自动取脚本上级目录，一般不需要改）
# export APP_DIR=/srv/classagent
# export VENV_DIR=/srv/classagent/.venv

# ---------- 反向代理 / HTTPS ----------
export DJANGO_USE_X_FORWARDED_HOST=0
export DJANGO_SESSION_COOKIE_SECURE=1
export DJANGO_CSRF_COOKIE_SECURE=1
export DJANGO_SECURE_SSL_REDIRECT=1
export DJANGO_SECURE_HSTS_SECONDS=31536000
export DJANGO_SECURE_HSTS_INCLUDE_SUBDOMAINS=1
export DJANGO_SECURE_HSTS_PRELOAD=0

# ---------- 静态文件 / 时区 / 日志 ----------
export DJANGO_STATIC_ROOT=/srv/classagent/staticfiles
export DJANGO_TIME_ZONE=UTC
export DJANGO_LOG_LEVEL=INFO
export DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend

# ---------- 数据库：SQLite 默认 ----------
export DJANGO_DB_ENGINE=sqlite3
export DJANGO_SQLITE_PATH=/srv/classagent/db.sqlite3
export DJANGO_SQLITE_TIMEOUT=20

# ---------- 数据库：PostgreSQL 时取消注释并填写 ----------
# export DJANGO_DB_ENGINE=postgresql
# export DJANGO_DB_NAME=classagent
# export DJANGO_DB_USER=classagent
# export DJANGO_DB_PASSWORD=CHANGE_ME_DB_PASSWORD
# export DJANGO_DB_HOST=127.0.0.1
# export DJANGO_DB_PORT=5432
# export DJANGO_DB_CONN_MAX_AGE=60

# ---------- Gunicorn ----------
export BIND=127.0.0.1:8000
export WORKERS=3
export THREADS=4
export TIMEOUT=180
export GRACEFUL_TIMEOUT=30

# 首次部署可设为 1
export RUN_MIGRATIONS=0
export RUN_COLLECTSTATIC=0

# ---------- Dify 环境变量兜底（可选） ----------
# export DIFY_API_BASE=https://dify.example.com/v1
# export DIFY_API_KEY=
