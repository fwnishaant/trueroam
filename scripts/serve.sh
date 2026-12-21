#!/usr/bin/env bash
# Starts the local site on http://127.0.0.1:8765 with everything kept on drive D.
cd "$(dirname "$0")/.." && source scripts/env.sh && export PYTHONIOENCODING=utf-8 && exec uv run --no-sync tra serve
