# Reconstructing memecoin-data-2026-11-29

7 parts of one tar archive (2.54 GB in total), made 30 Nov 2026 from Claude's staged dataset after every file was checked against `MANIFEST.json`. A test rebuild from these parts reproduced all 27 files with matching sha256.

Contents: `raw/pumpdatafun_2026-10-15/` (6 files, upstream CC-BY-4.0 copy, revision at download not recorded), `raw/slinky21_2026-06-05_07-14_subset/` (19 files, upstream MIT copy, column subset), `derived/oct15/` (`paths.parquet`, `completions.parquet`), plus `MANIFEST.json`, `MANIFEST_v1_2026-11-29.json` and `README.md`.
Not included because already delivered separately: `prospective/` and `results/` (`irreplaceable_prospective_2026-11-29.tar`, 86 MB).

## 1. Check the parts
```
shasum -a 256 -c SHA256SUMS
```
Every line must say OK.

## 2a. Preserve as-is (no extra disk needed): upload the parts
```
hf upload Subtl3/memecoin-research-data . archive/2026-11-29 --repo-type dataset --commit-message "staged dataset 2026-11-29, 7-part tar + checksums"
```

## 2b. Or rebuild the files (needs another 2.6 GB free)
```
cat memecoin-data-2026-11-29.tar.part* | tar xf -
python3 -c "import json,hashlib;M=json.load(open('MANIFEST.json'));b=[e['path'] for e in M if e['path'].startswith(('raw/','derived/')) and hashlib.sha256(open(e['path'],'rb').read()).hexdigest()!=e['sha256']];print('mismatches',b)"
```
`mismatches []` means the files are exact.
