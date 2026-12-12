"""On-device bilingual & Roman-Urdu place search (§8.5)."""

from __future__ import annotations

from .qa_matcher import ROMAN_URDU_SYNONYMS, normalize_query


def search_places(
    places: list[dict],
    query: str = "",
    category: str = "all",
    province: str = "all",
) -> list[dict]:
    q_norm = normalize_query(query)
    q_tokens = [ROMAN_URDU_SYNONYMS.get(tok, tok) for tok in q_norm.split() if tok]

    results: list[tuple[int, dict]] = []
    for p in places:
        cats = p.get("categories", [])
        if category and category != "all":
            if category == "unesco":
                if not p.get("unesco"):
                    continue
            elif category not in cats:
                continue

        if province and province != "all" and p.get("province", "").lower() != province.lower():
            continue

        if not q_tokens:
            results.append((1 if p.get("unesco") else 0, p))
            continue

        name_norm = normalize_query(f"{p.get('name_en', '')} {p.get('name_ur', '')}")
        alias_norm = normalize_query(" ".join(p.get("aliases", [])))
        meta_norm = normalize_query(
            f"{p.get('city_en', '')} {p.get('city_ur', '')} {p.get('province', '')} "
            f"{' '.join(cats)} {p.get('era_en', '')} {p.get('summary_en', '')}"
        )
        combined = f"{name_norm} {alias_norm} {meta_norm}"

        if all(tok in combined for tok in q_tokens):
            score = 0
            if q_norm in name_norm:
                score += 10
            if q_norm in alias_norm:
                score += 6
            score += sum(3 for tok in q_tokens if tok in name_norm)
            score += sum(1 for tok in q_tokens if tok in meta_norm)
            results.append((score, p))

    results.sort(key=lambda item: (-item[0], item[1].get("name_en", "")))
    return [item[1] for item in results]
