"""Качество поиска: hit@1, hit@3 и MRR для трёх режимов."""
import json
from pathlib import Path

from search import search


def main():
    questions = json.loads(Path("/eval/questions.json").read_text(encoding="utf-8"))
    print(f"Вопросов: {len(questions)}\n")
    print(f"{'режим':<8} {'hit@1':>6} {'hit@3':>6} {'MRR@5':>6}")
    for mode in ("vector", "text", "hybrid"):
        ranks = []
        for item in questions:
            found = search(item["question"], mode, top_k=5)
            # верный чанк: из нужного файла и содержит эталонную фразу
            rank = next((i for i, f in enumerate(found, 1)
                         if f["file_name"] == item["file"]
                         and item["phrase"].lower() in f["content"].lower()), None)
            ranks.append(rank)
        n = len(ranks)
        hit1 = sum(r == 1 for r in ranks) / n
        hit3 = sum(r is not None and r <= 3 for r in ranks) / n
        mrr = sum(1 / r for r in ranks if r) / n
        print(f"{mode:<8} {hit1:>6.2f} {hit3:>6.2f} {mrr:>6.2f}")


if __name__ == "__main__":
    main()
