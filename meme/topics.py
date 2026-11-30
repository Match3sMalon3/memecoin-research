"""Online semantic topic discovery: no keyword list. Items are processed in observation order; each text
joins the most similar existing topic if cosine >= threshold, otherwise it founds a new topic.
Centroids are running means (re-normalised). Assignments are never revised (information-preserving)."""
from __future__ import annotations
import hashlib
import numpy as np


def hashed_ngram_embedder(dim=512, n=3):
    """Deterministic, dependency-free embedder for tests: hashed character n-grams, L2-normalised."""
    def emb(texts):
        out = np.zeros((len(texts), dim))
        for i, t in enumerate(texts):
            s = f"  {t.lower()}  "
            for j in range(len(s) - n + 1):
                h = int(hashlib.md5(s[j:j + n].encode()).hexdigest()[:8], 16)
                out[i, h % dim] += 1.0
        nrm = np.linalg.norm(out, axis=1, keepdims=True); nrm[nrm == 0] = 1
        return out / nrm
    return emb


def minilm_embedder(device="cpu"):
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer("sentence-transformers/all-MiniLM-L6-v2", device=device)
    return lambda texts: m.encode(list(texts), normalize_embeddings=True, batch_size=256, show_progress_bar=False)


class OnlineTopics:
    def __init__(self, embed, threshold=0.6):
        self.embed, self.th = embed, threshold
        self.C = []            # centroid sums
        self.n = []
        self.birth_ts, self.birth_text, self.novelty = [], [], []
        self.cache = {}
        self.last_ts = None

    def _vec(self, text):
        if text not in self.cache:
            self.cache[text] = self.embed([text])[0]
        return self.cache[text]

    def precompute(self, texts):
        new = sorted({t for t in texts if t not in self.cache})
        for i in range(0, len(new), 2048):
            for t, v in zip(new[i:i + 2048], self.embed(new[i:i + 2048])):
                self.cache[t] = v

    def centroids(self):
        if not self.C:
            return np.zeros((0, 1))
        M = np.array(self.C); return M / np.linalg.norm(M, axis=1, keepdims=True)

    def assign(self, text, ts):
        if self.last_ts is not None and ts < self.last_ts:
            raise ValueError("items must be assigned in observation order")
        self.last_ts = ts
        v = self._vec(text)
        if self.C:
            sims = self.centroids() @ v
            k = int(np.argmax(sims))
            if sims[k] >= self.th:
                self.C[k] = self.C[k] + v; self.n[k] += 1
                return k, float(sims[k])
            nov = 1.0 - float(sims.max())
        else:
            nov = 1.0
        self.C.append(v.copy()); self.n.append(1)
        self.birth_ts.append(ts); self.birth_text.append(text); self.novelty.append(nov)
        return len(self.C) - 1, 1.0
