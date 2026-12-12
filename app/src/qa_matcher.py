"""On-device Q&A matcher (exact -> alias -> fuzzy token overlap, offline-first)."""

from __future__ import annotations

import re
import unicodedata

ROMAN_URDU_SYNONYMS: dict[str, str] = {
    "tareekh": "history",
    "tarikh": "history",
    "banaya": "built",
    "banwaya": "built",
    "tameer": "built",
    "kab": "when",
    "kisne": "who",
    "kis": "who",
    "kahan": "where",
    "kaise": "how",
    "jayen": "reach",
    "jaen": "reach",
    "mashhoor": "famous",
    "mashoor": "famous",
    "mashhur": "famous",
    "kyun": "why",
    "qila": "fort",
    "masjid": "mosque",
    "maqbara": "tomb",
    "mazar": "shrine",
    "waqt": "timings",
    "auqat": "timings",
    "khulta": "open",
    "fees": "ticket",
    "daakhla": "entry",
    "dakhla": "entry",
    "tikat": "ticket",
    "tikkut": "ticket",
}

STOPWORDS = {
    "the",
    "a",
    "an",
    "is",
    "are",
    "was",
    "were",
    "of",
    "in",
    "on",
    "at",
    "to",
    "for",
    "and",
    "or",
    "what",
    "can",
    "you",
    "tell",
    "me",
    "please",
    "hai",
    "hain",
    "ka",
    "ki",
    "ke",
    "ko",
    "se",
    "mein",
    "kya",
    "batao",
    "bataye",
    "bataen",
}


def normalize_query(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text)
    cleaned = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = cleaned.lower()
    cleaned = re.sub(r"[^\w\s\u0600-\u06FF]", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _tokenize(text: str) -> set[str]:
    tokens: set[str] = set()
    for tok in normalize_query(text).split():
        mapped = ROMAN_URDU_SYNONYMS.get(tok, tok)
        if mapped not in STOPWORDS and len(mapped) > 1:
            tokens.add(mapped)
    return tokens


def _token_overlap(question: str, qa_item: dict) -> float:
    q_tokens = _tokenize(question)
    if not q_tokens:
        return 0.0
    candidates = [
        qa_item.get("question_en", ""),
        qa_item.get("question_ur", ""),
        *(qa_item.get("aliases", [])),
    ]
    best = 0.0
    for cand in candidates:
        c_tokens = _tokenize(cand)
        if not c_tokens:
            continue
        inter = len(q_tokens & c_tokens)
        if inter == 0:
            continue
        recall = inter / len(q_tokens)
        jaccard = inter / len(q_tokens | c_tokens)
        best = max(best, 0.65 * recall + 0.35 * jaccard)
    return best


def match_local_qa(question: str, qa_items: list[dict], threshold: float = 0.55) -> dict | None:
    q_norm = normalize_query(question)
    if not q_norm:
        return None
    for item in qa_items:
        exact_pool = {
            normalize_query(item.get("question_en", "")),
            normalize_query(item.get("question_ur", "")),
            *(normalize_query(a) for a in item.get("aliases", [])),
        }
        exact_pool.discard("")
        if q_norm in exact_pool:
            return {"tier": "exact_local", "score": 1.0, "qa": item}

    best_item: dict | None = None
    best_score = 0.0
    for item in qa_items:
        score = _token_overlap(question, item)
        if score > best_score:
            best_score = score
            best_item = item

    if best_item is not None and best_score >= threshold:
        return {"tier": "fuzzy_local", "score": round(best_score, 3), "qa": best_item}
    return None
