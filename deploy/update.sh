#!/usr/bin/env bash
# Govee Lights — update/deploy script. Runs as root on the Raspberry Pi or inside the LXC.
#
#   govee-lights-update            pull latest from GitHub, restart
#   govee-lights-update --auto     the nightly run, and the app's "Check for updates now": only when there is something new
#   govee-lights-update --local    redeploy the current checkout without pulling
#                                  (use after editing /etc/govee-lights.env)
#
# A version that doesn't start is taken back out, and the daily run won't try it again.
# Settings, house and saved looks are in /var/lib/govee-lights, which this never touches.
#
# Installed as /usr/bin/govee-lights-update (symlink into the repo checkout).
# Everything lives inside main() so bash parses the whole script before running
# it — `git reset` below may replace this very file mid-run.

# What the app shows about the last check: a time and one line. In a folder only root can write.
says() { mkdir -p "$SAYS_DIR" && printf '%s\n%s\n' "$(date +%s)" "$*" > "$SAYS_DIR/says"; echo "==> $*"; }

main() {
    set -euo pipefail

    local ENV_FILE="${GL_ENV_FILE:-/etc/govee-lights.env}" UNITS="${GL_UNIT_DIR:-/etc/systemd/system}"
    [[ -f $ENV_FILE ]] && source "$ENV_FILE"
    local REPO_DIR="${REPO_DIR:-/opt/govee-lights-repo}"
    local BRANCH="${BRANCH:-main}"
    local PORT="${GL_PORT:-8080}"
    local SRC="$REPO_DIR/govee-lights"
    local SERVICE=govee-lights
    local BAD="$REPO_DIR/.git/govee-lights-bad"
    local STATE="${GL_STATE_DIR:-/var/lib/govee-lights}"
    SAYS_DIR="${GL_SAYS_DIR:-/run/govee-lights-update}"

    [[ $EUID -eq 0 ]] || { echo "Run as root." >&2; exit 1; }

    if [[ "${1:-}" == "--auto" ]]; then
        if [[ -e $STATE/update-now ]]; then
            rm -f "$STATE/update-now"                  # asked for in the app: goes ahead whatever the switch says
        elif [[ -e $STATE/no-auto-update ]]; then
            echo "==> Nightly updates are switched off in the app"; return 0
        fi
        says "Checking…"
        trap 'says "The update did not finish. See: journalctl -u govee-lights-update"' ERR
    fi

    if [[ "${1:-}" != "--local" ]]; then
        echo "==> Fetching $BRANCH from GitHub"
        # Explicit refspec: works even if the checkout was cloned from another branch.
        git -C "$REPO_DIR" config remote.origin.fetch "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
        git -C "$REPO_DIR" fetch --depth 1 origin "+refs/heads/$BRANCH:refs/remotes/origin/$BRANCH"
        local old new
        old=$(git -C "$REPO_DIR" rev-parse HEAD)
        new=$(git -C "$REPO_DIR" rev-parse "origin/$BRANCH")
        if [[ "${1:-}" == "--auto" ]]; then
            [[ $old == "$new" ]] && { says "Up to date"; return 0; }
            [[ -f $BAD && $(cat "$BAD") == "$new" ]] && { says "The newest version did not start here, so this one stays until there is a newer one"; return 0; }
        fi
        git -C "$REPO_DIR" reset -q --hard "$new"
        # The pull may have brought a newer version of this script: run that one for the rest.
        if "$SRC/deploy/update.sh" --local; then
            rm -f "$BAD"
            says "Updated: $(git -C "$REPO_DIR" log -1 --format=%s)"
            return 0
        fi
        [[ $old == "$new" ]] && exit 1
        says "The new version did not start, so the one before is back"
        echo "$new" > "$BAD"
        git -C "$REPO_DIR" reset -q --hard "$old"
        "$SRC/deploy/update.sh" --local || true
        exit 1
    fi

    echo "==> Checking the code imports cleanly"
    (cd "$SRC" && PYTHONDONTWRITEBYTECODE=1 python3 -c "import goveelights.app_server") \
        || { echo "Import failed — aborting, running service untouched." >&2; exit 1; }

    echo "==> Updating systemd service"
    local unit
    for unit in "$SERVICE.service" "$SERVICE-update.service" "$SERVICE-update.timer" "$SERVICE-update.path"; do
        sed -e "s#__SRC__#$SRC#g" -e "s#__VERSION__#$(git -C "$REPO_DIR" log -1 --format='%h, %cd' --date=format:'%b %-d %H:%M')#" "$SRC/deploy/$unit" > "$UNITS/$unit"
    done
    systemctl daemon-reload
    systemctl enable -q --now "$SERVICE-update.timer" "$SERVICE-update.path"
    systemctl enable -q "$SERVICE"
    systemctl restart "$SERVICE"

    echo "==> Waiting for the web page on port $PORT"
    local i
    for i in $(seq 1 "${GL_WAIT:-60}"); do
        if curl -fs --noproxy 127.0.0.1 -o /dev/null "http://127.0.0.1:$PORT/"; then
            echo "==> Deployed $(git -C "$REPO_DIR" log -1 --format='%h %s (%cr)')"
            echo "    Open http://$(hostname -I | awk '{print $1}'):$PORT/"
            return 0
        fi
        sleep 1
    done
    echo "Service did not answer on port $PORT. Recent log:" >&2
    journalctl -u "$SERVICE" -n 30 --no-pager >&2 || true
    exit 1
}

main "$@"
