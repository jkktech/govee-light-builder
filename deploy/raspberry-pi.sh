#!/usr/bin/env bash
# Govee Lights — install on a Raspberry Pi (Raspberry Pi OS) or any Debian box. Run once with sudo:
#
#   sudo bash raspberry-pi.sh
#
# Settings, as environment variables (sudo GITHUB_REPO=... bash raspberry-pi.sh):
#   GITHUB_REPO   where the app comes from
#   BRANCH        which branch to follow
#   GITHUB_TOKEN  only for a private repo: a read-only token for that repo alone
#
# The house, the light counts, the schedule, the login and saved looks stay on this Pi in
# /var/lib/govee-lights. Updates never touch them. Rerunning this script is safe.
set -euo pipefail

GITHUB_REPO="${GITHUB_REPO:-jkktech/govee-light-builder}"
BRANCH="${BRANCH:-main}"
GL_PORT="${GL_PORT:-8080}"
GITHUB_TOKEN="$(printf '%s' "${GITHUB_TOKEN:-}" | tr -d '[:space:]')"
REPO=/opt/govee-lights-repo

die() { echo "ERROR: $*" >&2; exit 1; }
[[ $EUID -eq 0 ]] || die "Run it with sudo."
command -v systemctl >/dev/null || die "This needs a system with systemd, like Raspberry Pi OS."
[[ $GL_PORT =~ ^[0-9]+$ ]] || die "GL_PORT must be a number."

echo "==> Installing Python and git"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get install -y -q python3 git ca-certificates curl
python3 -c 'import sys; sys.exit(sys.version_info < (3, 10))' || die "Python 3.10 or newer is needed: use Raspberry Pi OS Bookworm or later."

id goveelights &>/dev/null || useradd --system --home-dir /opt/govee-lights --shell /usr/sbin/nologin goveelights

if [[ -n $GITHUB_TOKEN ]]; then
    git config --global credential.helper store
    touch /root/.git-credentials; chmod 600 /root/.git-credentials
    sed -i '/@github\.com$/d' /root/.git-credentials
    printf 'https://x-access-token:%s@github.com\n' "$GITHUB_TOKEN" >> /root/.git-credentials
fi

if [[ ! -d $REPO/.git ]]; then
    echo "==> Getting the app from $GITHUB_REPO"
    rm -rf "$REPO"
    GIT_TERMINAL_PROMPT=0 git clone --depth 1 --filter=blob:none --sparse -b "$BRANCH" "https://github.com/$GITHUB_REPO.git" "$REPO" \
        || die "Couldn't get $GITHUB_REPO. For a private repo, pass GITHUB_TOKEN=..."
    git -C "$REPO" sparse-checkout set govee-lights
fi
[[ -f /etc/govee-lights.env ]] || cat > /etc/govee-lights.env <<EOF
# Govee Lights settings. After editing run: sudo govee-lights-update --local
REPO_DIR=$REPO
BRANCH=$BRANCH
GL_PORT=$GL_PORT
EOF
ln -sf "$REPO/govee-lights/deploy/update.sh" /usr/bin/govee-lights-update
chmod +x "$REPO/govee-lights/deploy/update.sh"
/usr/bin/govee-lights-update

cat <<EOF

Next: turn on LAN Control for every light box in the Govee app, open the page above and tap Search.
Then House > Load your 3D house, if you have been given a house file.
The page has no login on your home network: never forward a router port to it.
EOF
