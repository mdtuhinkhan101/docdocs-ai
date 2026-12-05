"""Shared helpers for the semantic evaluation: dataset loading + validation, a BM25 keyword baseline and the ranking metrics."""
import hashlib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATASET = HERE / "paraphrase_set.json"
STOP = set("a an the of for and or to in on at by with from is are be as it its this that these those their our your into per via than then so up down out over under between".split())


def stem(w: str) -> str:
    for suf in ("ing", "ers", "er", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def content_words(text: str) -> set[str]:
    return {stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 2}


def doc_text(d: dict) -> str:
    return f"{d['supplier']} " + " ".join(d["items"])


def load_dataset(check: bool = True) -> dict:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    data["sha256"] = hashlib.sha256(DATASET.read_bytes()).hexdigest()
    if check:
        by_id = {d["id"]: d for d in data["docs"]}
        bad = []
        for q in data["queries"]:
            if q["type"] != "paraphrase":
                continue
            shared = content_words(q["text"]) & set().union(*(content_words(doc_text(by_id[i])) for i in q["relevant"]))
            if shared:
                bad.append((q["id"], q["text"], sorted(shared)))
        if bad:
            raise ValueError("paraphrase queries share words with their relevant invoices: " + "; ".join(map(str, bad)))
    return data


class BM25:
    """Plain BM25 over the invoice texts, any-word matching: the strongest simple keyword baseline (the app's own keyword search is stricter)."""

    def __init__(self, texts: list[str], k1: float = 1.5, b: float = 0.75):
        self.docs = [[stem(w) for w in re.findall(r"[a-z0-9]+", t.lower())] for t in texts]
        self.k1, self.b = k1, b
        self.avg = sum(map(len, self.docs)) / len(self.docs)
        df: dict[str, int] = {}
        for d in self.docs:
            for w in set(d):
                df[w] = df.get(w, 0) + 1
        self.idf = {w: math.log(1 + (len(self.docs) - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def scores(self, query: str) -> list[float]:
        terms = [stem(w) for w in re.findall(r"[a-z0-9]+", query.lower()) if w not in STOP]
        out = []
        for d in self.docs:
            s = 0.0
            for t in terms:
                f = d.count(t)
                if f:
                    s += self.idf.get(t, 0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg))
            out.append(s)
        return out


def ranking(scores: list[float], ids: list[str], drop_zero: bool = False) -> list[str]:
    order = sorted(range(len(ids)), key=lambda i: (-scores[i], ids[i]))
    return [ids[i] for i in order if not (drop_zero and scores[i] <= 0)]


def rrf(rankings: list[list[str]], k: int = 60) -> list[str]:
    fused: dict[str, float] = {}
    for r in rankings:
        for pos, d in enumerate(r, start=1):
            fused[d] = fused.get(d, 0.0) + 1.0 / (k + pos)
    return [d for d, _ in sorted(fused.items(), key=lambda x: (-x[1], x[0]))]


def metrics(ranked: list[str], relevant: set[str]) -> dict:
    def at(k):
        return len(set(ranked[:k]) & relevant)

    first = next((i for i, d in enumerate(ranked, start=1) if d in relevant), None)
    dcg = sum(1 / math.log2(i + 1) for i, d in enumerate(ranked[:10], start=1) if d in relevant)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(relevant), 10) + 1))
    return {"hit@1": float(at(1) > 0), "precision@3": at(3) / 3, "recall@5": at(5) / len(relevant), "mrr": 1 / first if first else 0.0, "ndcg@10": dcg / ideal if ideal else 0.0}


def average(rows: list[dict]) -> dict:
    keys = rows[0].keys() if rows else []
    return {k: round(sum(r[k] for r in rows) / len(rows), 3) for k in keys}
