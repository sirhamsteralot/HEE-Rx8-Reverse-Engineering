#!/usr/bin/env bash
# Run Vibe inside the agent box instead of on the host.
#
#   ./vibe.sh                       interactive session in /work/repo
#   ./vibe.sh "add a test for X"    session with an initial prompt
#   ./vibe.sh -p "list the files"   headless, one answer, exit
#   ./vibe.sh -- "anything"         everything after -- is passed to vibe
#
# The box has no host home, no docker socket and no network route
# except the allowlisting proxy (see README.md), so a session started this way
# cannot touch the host beyond the working tree it mounts at /work/repo. SSH
# keys arrive only through the opt-in SSH_KEYS_PATH mount (see README.md).
set -euo pipefail

here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
cd "$here"

# Keep the egress proxy (the only route out) up for the session.
docker compose up -d egress >/dev/null

exec docker compose run --rm agent vibe "$@"
