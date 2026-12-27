#!/bin/bash
# Runs inside the cage: makes the gatekeeper answer where Pi looks for Ollama, then starts the program.
mkdir -p /tmp/agent && cp /opt/models.json /tmp/agent/models.json
socat TCP-LISTEN:11434,bind=127.0.0.1,fork,reuseaddr UNIX-CONNECT:/opt/gate.sock 2>/dev/null &
for _ in $(seq 50); do (exec 3<>/dev/tcp/127.0.0.1/11434) 2>/dev/null && break; sleep 0.05; done
exec "$@"
