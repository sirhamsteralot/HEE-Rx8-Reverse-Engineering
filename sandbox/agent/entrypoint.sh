#!/usr/bin/env bash
# Entrypoint for the agent box.
#
# Starts as root once, makes the agent's home volume writable for the non-root
# agent user, then drops privileges for everything else. /work/repo is a bind
# mount of the host working tree, so it is deliberately left alone: chowning it
# would rewrite ownership on the host.
set -euo pipefail

if [ "$(id -u)" = 0 ]; then
  # Opt-in SSH key handoff: compose mounts SSH_KEYS_PATH at /mnt/ssh-keys
  # read-only (an empty directory by default, which keeps the box
  # credential-free). The copy lands in the home volume — never on the
  # read-only rootfs — private to the agent user: ssh refuses keys a group or
  # other could read, so every file is 600 regardless of host permissions.
  if [ -n "$(ls -A /mnt/ssh-keys 2>/dev/null)" ]; then
    install -d -m 700 /home/agent/.ssh
    ( cd /mnt/ssh-keys \
        && find . \( -type d -exec install -d -m 700 "/home/agent/.ssh/{}" \; \) \
               -o \( -type f -exec install -m 600 "{}" "/home/agent/.ssh/{}" \; \) \
    ) || true
  fi
  chown -R agent:agent /home/agent 2>/dev/null || true
  exec gosu agent /usr/local/bin/entrypoint.sh "$@"
fi

# The mounted tree keeps the host's user and group ids, which need not be the
# box's (1000:1000); git would otherwise refuse the checkout as "dubious
# ownership". Safe here because the only writable repository is the mount.
git config --global --add safe.directory '*' 2>/dev/null || true

# Best-effort: pull the latest CLI into the writable home volume on every
# container start. If it fails (e.g. egress down) the image-pinned
# /usr/local/bin/vibe remains on PATH as the fallback. Log the version the
# session will actually run: the per-start upgrade can move it off the
# image-pinned VIBE_VERSION, and that must be visible, not silent.
# /opt/uv-tools only exists on AGENT=vibe builds, so an AGENT=none box stays
# CLI-free at runtime too.
if [ -d /opt/uv-tools ]; then
  uv tool upgrade mistral-vibe 2>/dev/null || uv tool install mistral-vibe 2>/dev/null || true
fi
if command -v vibe >/dev/null 2>&1; then
  echo "agent-box: running $(vibe --version 2>/dev/null | head -1 || echo 'vibe (version unknown)')"
elif [ -d /opt/uv-tools ]; then
  echo "agent-box: mistral-vibe update failed; using the image-pinned vibe" >&2
fi

exec "$@"
