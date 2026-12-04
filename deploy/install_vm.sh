#!/usr/bin/env bash
# install_vm.sh: set up the Q000 recorder on the Oracle Always Free VM (Ubuntu 24.04, user ubuntu).
# Run on the VM:  curl -fsSL https://raw.githubusercontent.com/Match3sMalon3/memecoin-research/main/deploy/install_vm.sh | bash
# Safe to run again (updates code and units, keeps data).
#
# What it installs (all as user ubuntu, data in /var/lib/pump):
#   pump-recorder.service        live recorder v3, restarts on failure, memory capped at 450 MB
#   pump-backfill.timer          every 15 min: recover missed blocks from canonical data
#   pump-daily.timer             02:30 UTC: validate yesterday, summarise the gate, check disk, upload reports
# Daily reports go to the Hugging Face dataset in HF_REPO (folder q000/) if /etc/pump/hf_token exists.
set -euo pipefail
REPO_URL=https://github.com/Match3sMalon3/memecoin-research.git
HF_REPO=Subtl3/memecoin-research-data
CODE=/opt/pump/repo; VENV=/opt/pump/venv; DATA=/var/lib/pump/rec3

echo "== packages"; sudo apt-get -qq update && sudo apt-get -qq install -y git python3-venv >/dev/null
sudo mkdir -p /opt/pump /var/lib/pump /etc/pump && sudo chown -R ubuntu:ubuntu /opt/pump /var/lib/pump
if [ -d "$CODE/.git" ]; then git -C "$CODE" pull -q --ff-only; else git clone -q "$REPO_URL" "$CODE"; fi
[ -d "$VENV" ] || python3 -m venv "$VENV"
"$VENV/bin/pip" install -q --upgrade pip websockets huggingface_hub
mkdir -p "$DATA"
echo "== self-test"; "$VENV/bin/python" "$CODE/recorder/tests_v3.py" | tail -1

sudo tee /opt/pump/daily.sh >/dev/null <<EOF
#!/usr/bin/env bash
# validate yesterday, summarise, check disk, upload the small reports (raw data stays on this machine)
set -u
cd $CODE
flock /var/lib/pump/backfill.lock $VENV/bin/python recorder/backfill_blocks.py $DATA --settle 1200
$VENV/bin/python validation/validate_blocks.py $DATA
$VENV/bin/python validation/q000_summary.py $DATA $DATA/q000_results.json
USE=\$(df --output=pcent $DATA | tail -1 | tr -dc 0-9)
echo "\$(date -u +%FT%TZ) disk \${USE}% used" >> $DATA/disk_log.txt
[ "\$USE" -ge 85 ] && echo "\$(date -u +%FT%TZ) WARNING disk \${USE}% used" >> $DATA/recorder_log.txt
if [ -s /etc/pump/hf_token ]; then
  HF_TOKEN=\$(cat /etc/pump/hf_token) $VENV/bin/hf upload $HF_REPO $DATA/validation q000/validation --repo-type dataset >/dev/null || true
  for f in q000_results.json recorder_log.txt disk_log.txt status.json; do
    HF_TOKEN=\$(cat /etc/pump/hf_token) $VENV/bin/hf upload $HF_REPO $DATA/\$f q000/\$f --repo-type dataset >/dev/null || true
  done
fi
EOF
sudo chmod 755 /opt/pump/daily.sh

unit() { sudo tee "/etc/systemd/system/$1" >/dev/null; }
unit pump-recorder.service <<EOF
[Unit]
Description=pump.fun + PumpSwap recorder v3 (Q000)
After=network-online.target
Wants=network-online.target
[Service]
User=ubuntu
WorkingDirectory=$CODE/recorder
ExecStart=$VENV/bin/python pump_recorder.py --out $DATA
Restart=always
RestartSec=5
MemoryMax=450M
[Install]
WantedBy=multi-user.target
EOF
unit pump-backfill.service <<EOF
[Unit]
Description=Q000 backfill of missed blocks
[Service]
Type=oneshot
User=ubuntu
WorkingDirectory=$CODE
ExecStart=/usr/bin/flock /var/lib/pump/backfill.lock $VENV/bin/python recorder/backfill_blocks.py $DATA --settle 1200
MemoryMax=350M
Nice=10
EOF
unit pump-backfill.timer <<EOF
[Unit]
Description=Run the Q000 backfill every 15 minutes
[Timer]
OnBootSec=10min
OnUnitActiveSec=15min
[Install]
WantedBy=timers.target
EOF
unit pump-daily.service <<EOF
[Unit]
Description=Q000 daily validation, gate summary and report upload
[Service]
Type=oneshot
User=ubuntu
ExecStart=/opt/pump/daily.sh
MemoryMax=450M
Nice=10
EOF
unit pump-daily.timer <<EOF
[Unit]
Description=Q000 daily validation at 02:30 UTC
[Timer]
OnCalendar=*-*-* 02:30:00 UTC
Persistent=true
[Install]
WantedBy=timers.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now pump-recorder.service pump-backfill.timer pump-daily.timer
sudo systemctl restart pump-recorder.service
sleep 75
echo "== status"; systemctl is-active pump-recorder.service; tail -2 "$DATA/recorder_log.txt"
df -h "$DATA" | tail -1
[ -s /etc/pump/hf_token ] && echo "HF token present: reports will upload daily" || \
  echo "No HF token yet. Create a write token at huggingface.co/settings/tokens, then run this and paste it (input is hidden):"; \
  echo "  read -rsp 'HF token: ' T && echo \"\$T\" | sudo tee /etc/pump/hf_token >/dev/null && sudo chown ubuntu:ubuntu /etc/pump/hf_token && sudo chmod 600 /etc/pump/hf_token && unset T && echo saved"
