# syntax=docker/dockerfile:1
# Two images for running an AI coding agent against this repo behind a
# least-privilege boundary:
#
#   target `agent`  - the box the agent runs in: toolchain + agent CLI, non-root,
#                     no capabilities, read-only root, no host Docker socket,
#                     no network route except the egress proxy.
#   target `egress` - tinyproxy with a default-deny domain allowlist; the only
#                     container with a route off the machine.
#
# The repo's working tree is bind-mounted read-write at /work/repo, so the agent
# works in the checkout itself; nothing of the repo is baked into the image.
# See README.md for the threat model and what this does not protect.

# ---------------------------------------------------------------- egress proxy
FROM debian:trixie-slim AS egress

RUN apt-get update \
 && apt-get install -y --no-install-recommends tinyproxy \
 && rm -rf /var/lib/apt/lists/*

COPY tinyproxy.conf /etc/tinyproxy/tinyproxy.conf
COPY allowlist.txt /etc/tinyproxy/allowlist.txt
# tinyproxy runs unprivileged, so both files must be world-readable.
# A Windows checkout with core.autocrlf hands the build context CRLF files, and
# tinyproxy refuses a config with CR at the end of a directive ("Syntax error on
# line 3"), so normalize the copies instead of depending on how the tree was
# checked out.
RUN sed -i 's/\r$//' /etc/tinyproxy/tinyproxy.conf /etc/tinyproxy/allowlist.txt \
 && chmod 0644 /etc/tinyproxy/tinyproxy.conf /etc/tinyproxy/allowlist.txt

USER tinyproxy
EXPOSE 8888
ENTRYPOINT ["tinyproxy", "-d", "-c", "/etc/tinyproxy/tinyproxy.conf"]

# ------------------------------------------------------------------ agent box
FROM python:3.13-slim-trixie AS agent

ARG DEBIAN_FRONTEND=noninteractive
# Which agent CLI to install. `none` builds the same hardened box without one.
ARG AGENT=vibe
ARG VIBE_VERSION=3.1.4

RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential \
      ca-certificates \
      curl \
      git \
      git-lfs \
      gosu \
      jq \
      less \
      netcat-openbsd \
      openssh-client \
      procps \
    && rm -rf /var/lib/apt/lists/*

# uv + the agent CLI in a build-scoped dir: the pinned copy in /opt/uv-tools
# (bin shim in /usr/local/bin) is the offline fallback. At runtime
# UV_TOOL_DIR/UV_TOOL_BIN_DIR (ENV below) point at the writable home volume,
# where entrypoint.sh upgrades the CLI on every container start.
RUN python -m pip install --no-cache-dir uv "pytest==9.2.0" \
 && if [ "$AGENT" = vibe ]; then \
      UV_TOOL_DIR=/opt/uv-tools UV_TOOL_BIN_DIR=/usr/local/bin \
        uv tool install "mistral-vibe==${VIBE_VERSION}"; \
    fi

RUN git lfs install --system \
 && git config --system --add safe.directory '*'

# git-over-SSH rides the same CONNECT-only proxy as HTTPS: `github.com` is
# rewritten to ssh.github.com:443 (the only permitted port) through an nc
# CONNECT tunnel to the egress proxy, so no new port and no raw-TCP path open.
# Host trust is pinned to GitHub's published keys (api.github.com/meta, the
# same keys serve ssh.github.com), so no first-connect prompt can trick a
# session into trusting a hostile host.
RUN mkdir -p /etc/ssh/ssh_config.d \
 && printf '%s\n' \
      'Host github.com' \
      '  HostName ssh.github.com' \
      '  Port 443' \
      '  User git' \
      '  ProxyCommand nc -X connect -x egress:8888 %h %p' \
      > /etc/ssh/ssh_config.d/github-proxy.conf \
 && printf '%s\n' \
      'ssh.github.com,github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl' \
      'ssh.github.com,github.com ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBEmKSENjQEezOmxkZMy7opKgwFB9nkt5YRrYMjNuG5N87uRgg6CLrbo5wAdT/y6v0mKV0U2w0WZ2YB/++Tpockg=' \
      'ssh.github.com,github.com ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQCj7ndNxQowgcQnjshcLrqPEiiphnt+VTTvDP6mHBL9j1aNUkY4Ue1gvwnGLVlOhGeYrnZaMgRK6+PKCUXaDbC7qtbW8gIkhL7aGCsOr/C56SJMy/BCZfxd1nWzAOxSDPgVsmerOBYfNqltV9/hWCqBywINIR+5dIg6JTJ72pcEpEjcYgXkE2YEFXV1JHnsKgbLWNlhScqb2UmyRkQyytRLtL+38TGxkxCflmO+5Z8CSSNY7GidjMIZ7Q4zMjA2n1nGrlTDkzwDCsw+wqFPGQA179cnfGWOWRVruj16z6XyvxvjJwbz0wQZ75XK5tKSb7FNyeIEs4TT4jk+S4dhPeAUC5y+bDYirYgM4GC7uEnztnZyaVWQ7B381AK4Qdrwt51ZqExKbQpTUNn+EjqoTwvqNj4kqx5QUCI0ThS/YkOxJCXmPUWZbhjpCg56i+2aB6CmK2JGhn57K5mj0MNdBXA4/WnwH6XoPWJzK5Nyu2zB3nAZp+S5hpQs+p1vN1/wsjk=' \
      > /etc/ssh/ssh_known_hosts

RUN groupadd --gid 1000 agent \
 && useradd --uid 1000 --gid 1000 --create-home --shell /bin/bash agent \
 && mkdir -p /work /home/agent/.cache \
 && chown -R agent:agent /work /home/agent

COPY entrypoint.sh /usr/local/bin/entrypoint.sh
# There is no browser in the box; this stub prints the URL for the human to open
# on the host instead of failing the opener, which is what makes the CLI's
# browser sign-in work here (see xdg-open.sh and README.md).
COPY xdg-open.sh /usr/local/bin/xdg-open
# Both scripts run from their shebang, so a CRLF checkout (Windows host with
# core.autocrlf) fails here with "env: 'bash\r': No such file or directory":
# normalize the copies instead of depending on the checkout's line endings.
RUN sed -i 's/\r$//' /usr/local/bin/entrypoint.sh /usr/local/bin/xdg-open \
 && chmod 0755 /usr/local/bin/entrypoint.sh /usr/local/bin/xdg-open

ENV HOME=/home/agent \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    UV_TOOL_DIR=/home/agent/.local/share/uv/tools \
    UV_TOOL_BIN_DIR=/home/agent/.local/bin \
    PATH=/home/agent/.local/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin

WORKDIR /work/repo
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["bash"]
