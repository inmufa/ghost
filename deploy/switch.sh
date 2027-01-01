#!/usr/bin/env bash
# Move Ghost from this Mac to the server. Run it in a terminal, not from a task.
exec "$HOME/.local/share/ghost/venv/bin/python" -m ghost.move switch "$@"
