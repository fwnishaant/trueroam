# Keeps uv, Python, caches and temporary files on drive D. Run: source scripts/env.sh
d='D:\travel-agent-data'
export UV_CACHE_DIR="$d\\uv-cache" UV_PYTHON_INSTALL_DIR="$d\\uv-python" UV_PYTHON_PREFERENCE=only-managed
export UV_PROJECT_ENVIRONMENT="$d\\venv" UV_HTTP_TIMEOUT=600 HF_HOME="$d\\hf-cache"
export TEMP="$d\\tmp" TMP="$d\\tmp" PATH="/d/travel-agent-data/tools/uv/Scripts:$PATH"
