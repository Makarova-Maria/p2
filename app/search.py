"""Векторный, полнотекстовый и гибридный поиск (объединение через RRF)."""
import psycopg
from psycopg.rows import dict_row

from common import PG_DSN, embed

CANDIDATES = 20  # сколько кандидатов берём из каждого поиска
RRF_K = 60       # стандартная константа Reciprocal Rank Fusion

VECTOR_SQL = """
SELECT chunk_id FROM chunks
ORDER BY embedding <=> %(vec)s::vector
LIMIT %(n)s
"""

# Слова вопроса объединяем через ИЛИ: при "И" длинный вопрос почти ничего не найдёт
TEXT_SQL = """
WITH q AS (
    SELECT replace(plainto_tsquery('russian', %(q)s)::text, '&', '|')::tsquery AS query
)
SELECT chunk_id FROM chunks, q
WHERE tsv @@ q.query
ORDER BY ts_rank_cd(tsv, q.query) DESC, chunk_id
LIMIT %(n)s
"""


def rrf(rankings, k=RRF_K):
    """score = сумма 1 / (k + место) по всем спискам, где встретился чанк."""
    scores = {}
    for ranking in rankings:
        for place, chunk_id in enumerate(ranking, start=1):
            scores[chunk_id] = scores.get(chunk_id, 0.0) + 1.0 / (k + place)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def search(question, mode="hybrid", top_k=4):
    if mode not in ("vector", "text", "hybrid"):
        raise ValueError("mode: vector, text или hybrid")
    params = {"q": question, "n": CANDIDATES}
    if mode != "text":
        params["vec"] = embed([question])[0]
    with psycopg.connect(PG_DSN, row_factory=dict_row) as db:
        rankings = []
        if mode in ("vector", "hybrid"):
            rankings.append([r["chunk_id"] for r in db.execute(VECTOR_SQL, params)])
        if mode in ("text", "hybrid"):
            rankings.append([r["chunk_id"] for r in db.execute(TEXT_SQL, params)])
        best = rrf(rankings)[:top_k]
        rows = db.execute(
            "SELECT c.chunk_id, d.file_name, c.section, c.content "
            "FROM chunks c JOIN documents d USING (doc_id) WHERE c.chunk_id = ANY(%s)",
            ([chunk_id for chunk_id, _ in best],)).fetchall()
    by_id = {r["chunk_id"]: r for r in rows}
    return [{**by_id[i], "score": round(s, 5)} for i, s in best]
