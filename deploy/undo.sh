#!/usr/bin/env bash
# Bring Ghost back to this Mac, with what was said and done on the server.
exec "$HOME/.local/share/ghost/venv/bin/python" -m ghost.move back "$@"
