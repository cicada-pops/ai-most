# Codex CLI for the #101 stand: the harness, python for the bridge, nothing of the owner's machine.
FROM node:22-bookworm-slim
ARG CODEX_VERSION=0.174.0
RUN apt-get update && apt-get install -y --no-install-recommends python3 git ca-certificates curl procps tmux \
    && rm -rf /var/lib/apt/lists/* \
    && npm install -g @openai/codex@${CODEX_VERSION}
ENV CODEX_HOME=/stand/codex XDG_CONFIG_HOME=/stand/config XDG_STATE_HOME=/stand/state PYTHONPATH=/ai-most/src
WORKDIR /work
