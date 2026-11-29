# Uploading data to the private HF dataset

Credentials are never written into this repository, the dataset, a chat or a script. Log in once on your own machine; the token stays in your local keychain/cache.

## One-time setup (Don's Mac)
```
pip3 install -U huggingface_hub
hf auth login          # paste a write token from huggingface.co/settings/tokens when prompted
```

## Snapshot the recorder without disturbing it
Only finished hours are uploaded; the hour being written stays on the Mac until it closes.
```
cd ~/pump
SNAP=prospective_$(date -u +%Y%m%d_%H%M); mkdir -p ~/pump_upload/$SNAP
NOW=$(date -u +%Y%m%d_%H)
for f in pump_data/pump_*.jsonl.gz; do case "$f" in *"$NOW"*) ;; *) cp -n "$f" ~/pump_upload/$SNAP/ ;; esac; done
cp pump_data/recorder_log.txt ~/pump_upload/$SNAP/
cp pump_data/validation_report.json ~/pump_upload/$SNAP/ 2>/dev/null
(cd ~/pump_upload/$SNAP && shasum -a 256 * > SHA256SUMS)
hf upload Subtl3/memecoin-research-data ~/pump_upload/$SNAP prospective/don_mac/$SNAP --repo-type dataset --commit-message "recorder snapshot $SNAP"
```
Each snapshot is a new folder, so earlier uploads are never overwritten.

## Claude-workspace data
The staged folder (raw, derived, results, Claude test recordings; 2.6 GB, `MANIFEST.json`) is uploaded with the same `hf upload` command from wherever a logged-in `hf` runs. Claude's workspace holds no Hugging Face token, so it cannot upload by itself.
