"""Report lexical retrieval coverage for eval/questions.yaml."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from ingest import load_index
from retriever import Retriever


def load_questions(path: Path) -> list[dict]:
    try:
        import yaml
    except ModuleNotFoundError as exc:
        raise SystemExit("PyYAML is required to run the evaluation.") from exc
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data["questions"]


def evaluate(index_dir: Path, questions_path: Path) -> dict:
    retriever = Retriever(load_index(index_dir))
    rows = []
    for question in load_questions(questions_path):
        results = retriever.retrieve(question["question"], top_k=5)
        expected = question["required_source"]
        hit = any(expected in result.chunk.source_label for result in results)
        rows.append({"id": question["id"], "hit": hit, "sources": [r.chunk.source_label for r in results]})
    hits = sum(row["hit"] for row in rows)
    return {"hits": hits, "total": len(rows), "coverage": hits / len(rows) if rows else 0, "rows": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", default="data/index")
    parser.add_argument("--questions", default="eval/questions.yaml")
    args = parser.parse_args()
    print(json.dumps(evaluate(Path(args.index_dir), Path(args.questions)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
