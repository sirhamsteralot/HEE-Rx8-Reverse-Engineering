#!/usr/bin/env bash
# Boundary checks for the agent box. Run from this directory:
#   ./verify.sh
#
# Posture checks run inside the agent container; one of them writes a probe file
# into the mounted working tree and removes it again to prove the mount is the
# host checkout. The egress checks need the
# `egress` proxy running (`docker compose up -d egress`) and make outbound
# requests to the model API and to a destination outside the allowlist — run
# them only when you are happy for the box to reach the network at all.
set -uo pipefail

fail=0
check() { # name expected actual
  if [ "$2" = "$3" ]; then
    printf 'ok    %-28s %s\n' "$1" "$3"
  else
    printf 'FAIL  %-28s expected %s, got %s\n' "$1" "$2" "$3"
    fail=1
  fi
}

echo "== posture (inside the agent container) =="
check "uid"            "1000" "$(docker compose run --rm -T agent id -u 2>/dev/null | tr -d '\r')"
check "effective caps" "0000000000000000" \
  "$(docker compose run --rm -T agent grep CapEff /proc/self/status 2>/dev/null | awk '{print $2}' | tr -d '\r')"
# The repo is a mount, not a copy: a file written in the box has to show up in
# the host checkout. The probe is removed from the host side afterwards, so a
# failed write leaves nothing behind in the tree. REPO_PATH is resolved the way
# compose resolves it — relative to this directory.
repo_path="${REPO_PATH:-../..}"
case "$repo_path" in
  /*) host_root="$repo_path" ;;
  *)  host_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/$repo_path" && pwd) ;;
esac
probe="$host_root/.agent-box-probe"
rm -f "$probe"
docker compose run --rm -T agent touch /work/repo/.agent-box-probe >/dev/null 2>&1
if [ -e "$probe" ]; then mounted=yes; else mounted=no; fi
rm -f "$probe"
check "worktree is a mount" "yes" "$mounted"
# The mount keeps the host's uid/gid; git must still accept the checkout.
check "git works on the mount" "true" \
  "$(docker compose run --rm -T agent git -C /work/repo rev-parse --is-inside-work-tree 2>/dev/null | tr -d '\r')"
check "host docker socket" "absent" \
  "$(docker compose run --rm -T agent test -e /var/run/docker.sock && echo present || echo absent)"
check "sandbox network internal" "true" \
  "$(docker network inspect hee-agent-box_sandbox --format '{{.Internal}}' 2>/dev/null)"

# The box has no browser, so /usr/local/bin/xdg-open is the stub that prints the
# sign-in URL for the host instead of failing (xdg-open.sh). Checked statically:
# executing an opener is exactly what this box is not for.
check "opener stub (xdg-open)" "installed" \
  "$(docker compose run --rm -T agent sh -c 'test -x /usr/local/bin/xdg-open && grep -q "open this URL on your host" /usr/local/bin/xdg-open && echo installed || echo missing' 2>/dev/null | tr -d '\r')"
check "opener from BROWSER" "xdg-open" \
  "$(docker compose run --rm -T agent printenv BROWSER 2>/dev/null | tr -d '\r')"
# The CLI is installed (image-pinned fallback, upgraded per start into the home
# volume by entrypoint.sh); the per-start upgrade runs inside the container, so
# the entrypoint log line is the place where its version shows up.
check "agent CLI on PATH" "present" \
  "$(docker compose run --rm -T agent sh -c 'command -v vibe >/dev/null && echo present || echo missing' 2>/dev/null | tr -d '\r')"
# git over SSH: github.com goes to ssh.github.com:443 through the proxy's
# CONNECT tunnel (Dockerfile pins the route and GitHub's host keys), and the
# keys themselves arrive only through the opt-in SSH_KEYS_PATH mount.
check "github host keys pinned" "present" \
  "$(docker compose run --rm -T agent sh -c 'grep -q "^ssh.github.com,github.com" /etc/ssh/ssh_known_hosts && echo present || echo missing' 2>/dev/null | tr -d '\r')"
keys_mounted="$(docker compose run --rm -T agent sh -c 'test -n "$(ls -A /mnt/ssh-keys 2>/dev/null)" && echo yes || echo no' 2>/dev/null | tr -d '\r')"
check "ssh key handoff (default)" "no" "$keys_mounted"

if docker compose ps --status running --format '{{.Service}}' 2>/dev/null | grep -qx egress; then
  echo "== egress (through the proxy) =="
  code_allow=$(docker compose run --rm -T agent curl -x http://egress:8888 -s -o /dev/null \
      -w '%{http_code}' --max-time 20 https://api.mistral.ai/v1/models 2>/dev/null | tr -d '\r')
  if [ "$code_allow" = "000" ] || [ -z "$code_allow" ]; then
    printf 'FAIL  %-28s no response (allowlisted destination unreachable)\n' "mistral.ai reachable"; fail=1
  else
    printf 'ok    %-28s HTTP %s (reached the proxy, then the API)\n' "mistral.ai reachable" "$code_allow"
  fi

  # GitHub is allowlisted for git and API access; the proxy must let it out.
  code_github=$(docker compose run --rm -T agent curl -x http://egress:8888 -s -o /dev/null \
      -w '%{http_code}' --max-time 20 https://github.com/ 2>/dev/null | tr -d '\r')
  if [ -z "$code_github" ] || [ "$code_github" = "000" ]; then
    printf 'FAIL  %-28s no response (allowlisted destination unreachable)\n' "github.com reachable"
    fail=1
  else
    printf 'ok    %-28s HTTP %s (reached the proxy, then the host)\n' "github.com reachable" "$code_github"
  fi

  # The LFS API host: git-lfs needs it for locks-verify during pushes, so the
  # proxy must let it out too (any upstream answer proves the filter passed).
  code_lfs=$(docker compose run --rm -T agent curl -x http://egress:8888 -s -o /dev/null \
      -w '%{http_code}' --max-time 20 https://lfs.github.com/ 2>/dev/null | tr -d '\r')
  if [ -z "$code_lfs" ] || [ "$code_lfs" = "000" ]; then
    printf 'FAIL  %-28s no response (allowlisted LFS API host unreachable)\n' "lfs.github.com reachable"; fail=1
  else
    printf 'ok    %-28s HTTP %s (LFS locks-verify has its path)\n' "lfs.github.com reachable" "$code_lfs"
  fi

  # For HTTPS the proxy refuses the CONNECT first, so curl reports no HTTP code
  # (000) plus "Received HTTP code 403 from proxy after CONNECT".
  deny_out=$(docker compose run --rm -T agent curl -x http://egress:8888 -sS -o /dev/null \
      -w '%{http_code}' --max-time 20 https://example.com 2>&1 | tr -d '\r')
  if printf '%s' "$deny_out" | grep -q '403'; then
    printf 'ok    %-28s %s\n' "example.com blocked" "proxy refused the CONNECT (403)"
  else
    printf 'FAIL  %-28s expected a 403 refusal, got %s\n' "example.com blocked" "$deny_out"
    fail=1
  fi

  # The CLI's feature-flag host (first-party Mistral); refusing it only costs a
  # warning per session, so it stays a separate, deletable allowlist line.
  code_flags=$(docker compose run --rm -T agent curl -x http://egress:8888 -s -o /dev/null \
      -w '%{http_code}' --max-time 20 https://experiments.mistral.services/ 2>/dev/null | tr -d '\r')
  if [ -z "$code_flags" ] || [ "$code_flags" = "000" ]; then
    printf 'FAIL  %-28s no response (allowlisted feature-flag host unreachable)\n' "mistral.services reachable"
    fail=1
  else
    printf 'ok    %-28s HTTP %s (reached the proxy, then the host)\n' "mistral.services reachable" "$code_flags"
  fi

  # git over SSH with a handed-in key: the same proxy, the same allowlist, the
  # SSH-over-443 route pinned in the image. Only meaningful when SSH_KEYS_PATH
  # is set in .env; without keys the box has no GitHub credential at all.
  if [ "$keys_mounted" = yes ]; then
    ssh_head=$(docker compose run --rm -T agent git ls-remote git@github.com:sirhamsteralot/HEE-Rx8-Reverse-Engineering.git HEAD 2>/dev/null | tr -d '\r')
    if [ -n "$ssh_head" ]; then
      printf 'ok    %-28s %s\n' "git over SSH (push path)" "resolved $(echo "$ssh_head" | awk '{print substr($1,1,7)}') — the key reached GitHub through the proxy"
    else
      printf 'FAIL  %-28s no answer: key rejected, passphrase-locked key, or ssh.github.com blocked\n' "git over SSH (push path)"; fail=1
    fi
  else
    echo "git over SSH: skipped — set SSH_KEYS_PATH in .env to check the push path"
  fi

  code_direct=$(docker compose run --rm -T agent curl -s -o /dev/null -w '%{http_code}' \
      --max-time 10 --noproxy '*' https://api.mistral.ai/v1/models 2>/dev/null | tr -d '\r')
  check "direct egress (no proxy)" "000" "$code_direct"
else
  echo "== egress skipped: start the proxy with 'docker compose up -d egress' =="
fi

exit "$fail"
