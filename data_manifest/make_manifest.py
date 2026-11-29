"""Write MANIFEST.json (path, bytes, sha256, rows) for every file under a dataset folder. Usage: python3 make_manifest.py <folder>"""
import hashlib, json, os, sys
root = sys.argv[1]; out = []
for d, _, fs in os.walk(root):
    for f in sorted(fs):
        p = os.path.join(d, f); rel = os.path.relpath(p, root)
        if rel == 'MANIFEST.json': continue
        h = hashlib.sha256()
        with open(p, 'rb') as fh:
            for b in iter(lambda: fh.read(1 << 22), b''): h.update(b)
        e = dict(path=rel, bytes=os.path.getsize(p), sha256=h.hexdigest())
        if f.endswith('.parquet'):
            import pyarrow.parquet as pq; e['rows'] = pq.ParquetFile(p).metadata.num_rows
        out.append(e)
json.dump(sorted(out, key=lambda e: e['path']), open(os.path.join(root, 'MANIFEST.json'), 'w'), indent=1)
print(len(out), 'files', sum(e['bytes'] for e in out) / 1e9, 'GB')
