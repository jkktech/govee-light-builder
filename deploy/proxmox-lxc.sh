#!/usr/bin/env bash
# Govee Lights — create a Debian LXC on Proxmox VE and deploy the app from GitHub.
# Run on the Proxmox HOST as root.
#
# All settings can be overridden with environment variables, e.g.:
#   CTID=150 IP=192.168.8.80/24 GATEWAY=192.168.8.1 bash proxmox-lxc.sh
#
# GITHUB_TOKEN: only needed if you point this at a PRIVATE repo. The default repo is
# public, so no token is required. For a private fork, use a fine-grained token with
# "Contents: Read-only" on it: set TOKEN="..." below, pass it as the first argument,
# or GITHUB_TOKEN=... . It is stored inside the container only (/root/.git-credentials, mode 600).
#
# Rerunning is safe: it finds the existing container (tag "govee-lights"),
# refreshes the token and pulls the latest code instead of creating a new one.

set -euo pipefail

# ── Paste your GitHub token here (on the Proxmox host copy only — never commit it) ──
TOKEN=""

GITHUB_REPO="${GITHUB_REPO:-jkktech/govee-light-builder}"
BRANCH="${BRANCH:-main}"
GITHUB_TOKEN="${1:-${GITHUB_TOKEN:-$TOKEN}}"

CTID="${CTID:-$(pvesh get /cluster/nextid)}"
CT_HOSTNAME="${CT_HOSTNAME:-govee-lights}"
STORAGE="${STORAGE:-}"                     # rootfs storage; the one with the most free space if empty
TEMPLATE_STORAGE="${TEMPLATE_STORAGE:-local}"
TEMPLATE="${TEMPLATE:-}"                   # e.g. debian-13-standard_13.1-2_amd64.tar.zst; latest Debian if empty
BRIDGE="${BRIDGE:-vmbr0}"                  # must be on the same network/VLAN as the lights
IP="${IP:-dhcp}"                           # "dhcp" or CIDR like 192.168.8.60/24
GATEWAY="${GATEWAY:-}"                     # required with a static IP
VLAN="${VLAN:-}"
CORES="${CORES:-2}"
MEMORY="${MEMORY:-1024}"
SWAP="${SWAP:-512}"
DISK_GB="${DISK_GB:-4}"
ROOT_PASSWORD="${ROOT_PASSWORD:-}"         # random if empty (printed at the end)

# App settings (written to /etc/govee-lights.env on first install only;
# edit that file later and run `govee-lights-update --local` to apply).
GL_PORT="${GL_PORT:-8080}"

TAG=govee-lights
HOST_ARCH=$(dpkg --print-architecture)   # amd64 on normal PVE hosts

msg()  { echo -e "\e[1;32m==>\e[0m $*"; }
die()  { echo -e "\e[1;31mERROR:\e[0m $*" >&2; exit 1; }
trap 'echo -e "\e[1;31mERROR:\e[0m command failed (exit $?) at line $LINENO: $BASH_COMMAND" >&2' ERR

[[ $EUID -eq 0 ]] || die "Run as root on the Proxmox host."
command -v pct >/dev/null || die "pct not found — this must run on a Proxmox VE host."
[[ $GL_PORT =~ ^[0-9]+$ ]] || die "GL_PORT must be a number."

# ── Look for an existing install ──
EXISTING=()
for id in $(pct list | awk 'NR>1 {print $1}'); do
    if pct config "$id" | grep -E "^tags:.*$TAG" >/dev/null; then
        EXISTING+=("$id")
    fi
done
if (( ${#EXISTING[@]} > 1 )); then
    die "Found several Govee Lights containers: ${EXISTING[*]}. Remove the extras (pct destroy <id> --purge) and rerun."
fi
if (( ${#EXISTING[@]} == 1 )); then
    CTID=${EXISTING[0]}
    ct_arch=$(pct config "$CTID" | awk '/^arch:/ {print $2}')
    if [[ -n $ct_arch && $ct_arch != "$HOST_ARCH" ]]; then
        die "CT $CTID is $ct_arch but this host is $HOST_ARCH, so it can never start.
  Remove it and rerun:
    pct destroy $CTID --purge && bash $0"
    fi
    msg "Found existing install: CT $CTID — will reuse it, not create a new one"
else
    pct status "$CTID" &>/dev/null && die "CT $CTID already exists. Set CTID=<free id>."
    [[ $IP == dhcp || -n $GATEWAY ]] || die "Static IP needs GATEWAY=..."
fi

GITHUB_TOKEN=$(printf '%s' "$GITHUB_TOKEN" | tr -d '[:space:]')  # strip stray CR/spaces from paste

# A public repo needs no token; a token is only for a private one.
msg "Checking GitHub access"
auth=(); [[ -n $GITHUB_TOKEN ]] && auth=(-H "Authorization: Bearer $GITHUB_TOKEN")
http=$(curl -s -o /dev/null -w '%{http_code}' "${auth[@]}" \
    "https://api.github.com/repos/$GITHUB_REPO") || true
[[ $http == 000 ]] && die "Could not reach api.github.com — check the host's DNS/internet."
[[ $http == 404 && -z $GITHUB_TOKEN ]] && die "$GITHUB_REPO not found. If it is private, pass GITHUB_TOKEN=..."
[[ $http == 200 ]] || die "Cannot access $GITHUB_REPO (HTTP $http).${GITHUB_TOKEN:+ Check the token.}"

if [[ ${#EXISTING[@]} -eq 0 ]]; then

if [[ -z $ROOT_PASSWORD ]]; then
    # (not `tr </dev/urandom | head`: head closing the pipe kills tr, and pipefail aborts)
    ROOT_PASSWORD=$(openssl rand -hex 10)
    GENERATED_PW=1
fi

# ── Storage ──────────────────────────────────────────────────
STORES=$(pvesm status --content rootdir | awk 'NR>1 && $3=="active" {print $6, $1}' | sort -nr | awk '{print $2}')
[[ -n $STORAGE ]] || STORAGE=$(awk 'NR==1' <<<"$STORES")
grep -qxF -- "$STORAGE" <<<"$STORES" || die "Storage '$STORAGE' can't hold containers here. Pick one with STORAGE=<name>: ${STORES//$'\n'/ }"
msg "Container storage: $STORAGE"

# ── Template ─────────────────────────────────────────────────
msg "Finding latest Debian template"
pveam update >/dev/null
# Must match the host CPU: the list has both amd64 and arm64, and sort -V would pick arm64.
[[ -n $TEMPLATE ]] || TEMPLATE=$(pveam available --section system | awk '{print $2}' \
    | grep -E "^debian-[0-9]+-standard_.*_${HOST_ARCH}\.tar" | sort -V | tail -1)
[[ -n $TEMPLATE ]] || die "No Debian template found in pveam."
if ! pveam list "$TEMPLATE_STORAGE" | grep -F "$TEMPLATE" >/dev/null; then
    msg "Downloading $TEMPLATE"
    pveam download "$TEMPLATE_STORAGE" "$TEMPLATE"
fi

# ── Container ────────────────────────────────────────────────
NET="name=eth0,bridge=$BRIDGE,ip=$IP"
[[ $IP != dhcp ]] && NET+=",gw=$GATEWAY"
[[ -n $VLAN ]] && NET+=",tag=$VLAN"

msg "Creating CT $CTID ($CT_HOSTNAME) from $TEMPLATE"
pct create "$CTID" "$TEMPLATE_STORAGE:vztmpl/$TEMPLATE" \
    --hostname "$CT_HOSTNAME" \
    --cores "$CORES" --memory "$MEMORY" --swap "$SWAP" \
    --rootfs "$STORAGE:$DISK_GB" \
    --net0 "$NET" \
    --unprivileged 1 --features nesting=1 \
    --onboot 1 --timezone host \
    --password "$ROOT_PASSWORD" \
    --tags "$TAG" \
    --description "Govee Lights — http://<ip>:$GL_PORT/  ·  update: pct exec $CTID -- govee-lights-update"

fi  # end: create new container

if [[ $(pct status "$CTID") != "status: running" ]]; then
    msg "Starting CT $CTID"
    if ! pct start "$CTID"; then
        trap - ERR
        die "CT $CTID exists but won't start. See why with:
    pct start $CTID --debug
  Or remove it and rerun to build a fresh one:
    pct destroy $CTID --purge"
    fi
fi

msg "Waiting for network"
for i in $(seq 1 30); do
    pct exec "$CTID" -- getent hosts github.com &>/dev/null && break
    [[ $i == 30 ]] && die "Container has no network/DNS after 60s."
    sleep 2
done

# ── Push secrets/settings into the container (never via command line args) ──
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
[[ -n $GITHUB_TOKEN ]] && printf 'https://x-access-token:%s@github.com\n' "$GITHUB_TOKEN" > "$tmp/git-credentials"
# Plain KEY=value lines: read by both bash (update script) and systemd (EnvironmentFile).
cat > "$tmp/gl.env" <<EOF
# Govee Lights settings. After editing run: govee-lights-update --local
REPO_DIR=/opt/govee-lights-repo
BRANCH=$BRANCH
GL_PORT=$GL_PORT
EOF
cat > "$tmp/provision.sh" <<EOF
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update -q
apt-get -y -q -o Dpkg::Options::=--force-confold dist-upgrade
apt-get install -y -q python3 git ca-certificates curl

id goveelights &>/dev/null || useradd --system --home-dir /opt/govee-lights \
    --shell /usr/sbin/nologin goveelights

git config --global credential.helper store
if [[ ! -d /opt/govee-lights-repo/.git ]]; then
    rm -rf /opt/govee-lights-repo
    git clone --depth 1 --filter=blob:none --sparse -b "$BRANCH" \
        "https://github.com/$GITHUB_REPO.git" /opt/govee-lights-repo
    git -C /opt/govee-lights-repo sparse-checkout set govee-lights
fi
chmod +x /opt/govee-lights-repo/govee-lights/deploy/update.sh
# /usr/bin: pct exec does not search /usr/local/bin
ln -sf /opt/govee-lights-repo/govee-lights/deploy/update.sh /usr/bin/govee-lights-update

/usr/bin/govee-lights-update
EOF

# Refresh the token every run (lets you rotate it by rerunning this script). Public repo: no token, nothing to push.
[[ -n $GITHUB_TOKEN ]] && pct push "$CTID" "$tmp/git-credentials" /root/.git-credentials --perms 600

if [[ ${#EXISTING[@]} -eq 1 ]] && pct exec "$CTID" -- test -x /usr/bin/govee-lights-update; then
    msg "Already installed — pulling latest from GitHub"
    pct exec "$CTID" -- /usr/bin/govee-lights-update
else
    # New container, or a previous run that stopped partway: (re)run the idempotent provisioning.
    pct exec "$CTID" -- test -f /etc/govee-lights.env \
        || pct push "$CTID" "$tmp/gl.env" /etc/govee-lights.env --perms 640
    pct push "$CTID" "$tmp/provision.sh" /root/provision.sh --perms 700
    msg "Installing Python and deploying the app (takes a few minutes)"
    pct exec "$CTID" -- bash /root/provision.sh
    pct exec "$CTID" -- rm -f /root/provision.sh
fi

CT_IP=$(pct exec "$CTID" -- hostname -I | awk '{print $1}')
PORT=$(pct exec "$CTID" -- awk -F= '/^GL_PORT=/ {print $2}' /etc/govee-lights.env)

cat <<EOF

$(msg "Done!")
  Container : $CTID ($CT_HOSTNAME)
  App       : http://$CT_IP:${PORT:-$GL_PORT}/
  Root pw   : $([[ -n ${GENERATED_PW:-} ]] && echo "$ROOT_PASSWORD" || echo "(unchanged / as provided)")

  Next: turn on LAN Control for every light box in the Govee app, open the page and tap Search.

  The page has no login on your home network: never forward a router port to it.

  Updates come by themselves overnight; More > Updates in the app has a button and a switch.

  Useful commands (from the Proxmox host):
    pct exec $CTID -- govee-lights-update                 # pull latest from GitHub and restart
    pct exec $CTID -- journalctl -u govee-lights -f       # live logs
    pct exec $CTID -- nano /etc/govee-lights.env          # settings, then: govee-lights-update --local
EOF
