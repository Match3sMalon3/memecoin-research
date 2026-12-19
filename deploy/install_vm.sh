#!/usr/bin/env bash
# Run from a reviewed checkout or git archive on the Ubuntu recorder host.
# No moving-branch pulls, secrets, state pruning, package upgrades or uploads.
set -euo pipefail
umask 077
if [[ "$(id -un)" != ubuntu || ! -f deploy/units/pump-recorder.service ]]; then
  echo "Run as ubuntu from the reviewed repository root: bash deploy/install_vm.sh" >&2
  exit 2
fi
root=/opt/pump
data=/var/lib/pump/rec3
exec 9>"$HOME/.pump-install.lock"
flock -n 9 || { echo "Another installation is running" >&2; exit 2; }
if [[ -d "$data" && ! -f "$data/layout.json" ]] && compgen -G "$data/rec3_*" >/dev/null; then
  echo "Existing v3 data lacks minute indexes. Preserve it and use a fresh directory." >&2
  exit 2
fi
python3 -c 'import sys; assert sys.version_info >= (3, 12), "requires Python 3.12+"'
files=(recorder/{blocks,events,pump_recorder,tests_v3,test_q000,test_cost_probe,test_q000_pools,canonical,public_rpc,q000_store,recover_minutes,venue}.py
       recorder/idl/{pump,pump_amm}.json recorder/fixtures/log_samples.json
       validation/{validate_blocks,q000_summary,q000_daily,q000_health,q000_cost_probe,q000_pools,q000_window_audit,q000_transport}.py
       cycles/Q000-C1/cycle.json docs/Q000-C1-spec.md deploy/requirements.txt deploy/units/pump-*)
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
sha256sum "${files[@]}" > "$stage/FILES.sha256"
release=$(sha256sum "$stage/FILES.sha256" | cut -c1-20)
dest="$root/releases/$release"
if [[ ! -d "$dest" ]]; then
  cp --parents "${files[@]}" "$stage/"
  python3 -m venv "$stage/venv"
  "$stage/venv/bin/python" -m pip install --disable-pip-version-check --no-compile \
    --only-binary=:all: -q -r "$stage/deploy/requirements.txt"
  (cd "$stage"; sha256sum --quiet -c FILES.sha256
    venv/bin/python recorder/tests_v3.py
    venv/bin/python -m unittest discover -s recorder -p 'test_*.py'
    venv/bin/python -c 'from validation.q000_daily import verify_code; verify_code()')
  sudo -n install -d -o root -g root -m 755 "$root/releases"
  pending=$(sudo -n mktemp -d "$root/releases/.staging.XXXXXXXX")
  sudo -n cp -a "$stage/." "$pending/"
  sudo -n chown -R root:root "$pending"
  sudo -n chmod -R u=rwX,go=rX "$pending"
  sudo -n mv -T "$pending" "$dest"
fi
(cd "$dest"; sha256sum --quiet -c FILES.sha256
  venv/bin/python -c 'from validation.q000_daily import verify_code; verify_code()')
sudo -n install -d -m 0700 -o ubuntu -g ubuntu "$data"
"$dest/venv/bin/python" -c "import sys; sys.path.insert(0, '$dest/recorder'); from q000_store import check_space; check_space('$data')"
previous=$(readlink "$root/current" || true)
# Validate against the actual staged binaries before exposing a new release.
mkdir -p "$stage/verify"
for unit in "$dest"/deploy/units/pump-*; do
  sed "s|$root/current|$dest|g" "$unit" > "$stage/verify/${unit##*/}"
done
sudo -n systemd-analyze verify "$stage"/verify/pump-*
# Do not interrupt four subscriptions when only recovery, tests or audits changed.
capture_action=start
for f in recorder/{pump_recorder,events,q000_store,venue}.py recorder/idl/{pump,pump_amm}.json \
         deploy/requirements.txt deploy/units/pump-recorder.service; do
  if [[ -z "$previous" ]] || ! cmp -s "$previous/$f" "$dest/$f"; then
    capture_action=restart
    break
  fi
done
sudo -n ln -sfn "$dest" "$root/current.new"
sudo -n mv -Tf "$root/current.new" "$root/current"
sudo -n install -m 0644 "$dest"/deploy/units/pump-* /etc/systemd/system/
sudo -n systemctl daemon-reload
sudo -n systemctl enable pump-recorder.service pump-backfill.timer pump-daily.timer
sudo -n systemctl "$capture_action" pump-recorder.service
if [[ "$previous" != "$dest" ]]; then
  sudo -n systemctl restart pump-backfill.timer pump-daily.timer
else
  sudo -n systemctl start pump-backfill.timer pump-daily.timer
fi
printf 'Installed %s (previous %s)\n' "$dest" "$previous"
systemctl is-active pump-recorder.service pump-backfill.timer pump-daily.timer
systemctl list-timers pump-backfill.timer pump-daily.timer --no-pager
df -h "$data"
