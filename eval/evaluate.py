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
    chunks = load_index(index_dir)
    retriever = Retriever(chunks)
    available_sources = {chunk.source_label for chunk in chunks}
    rows = []
    for question in load_questions(questions_path):
        expected_source = question["required_source"]
        if not any(expected_source in source for source in available_sources):
            rows.append(
                {
                    "id": question["id"],
                    "status": "skipped",
                    "reason": f"source unavailable: {expected_source}",
                    "sources": sorted(available_sources),
                }
            )
            continue
        results = retriever.retrieve(question["question"], top_k=5)
        source_hit = any(expected_source in result.chunk.source_label for result in results)
        retrieved_text = " ".join(result.chunk.text.lower() for result in results)
        expected_terms = [term.lower() for term in question.get("expected_terms", [])]
        term_hit = all(term in retrieved_text for term in expected_terms)
        passed = source_hit and term_hit
        rows.append(
            {
                "id": question["id"],
                "status": "passed" if passed else "failed",
                "hit": passed,
                "source_hit": source_hit,
                "term_hit": term_hit,
                "sources": [result.chunk.source_label for result in results],
            }
        )
    evaluated = [row for row in rows if row["status"] != "skipped"]
    hits = sum(row["status"] == "passed" for row in evaluated)
    skipped = len(rows) - len(evaluated)
    return {
        "hits": hits,
        "total": len(rows),
        "evaluated": len(evaluated),
        "skipped": skipped,
        "failures": len(evaluated) - hits,
        "coverage": hits / len(evaluated) if evaluated else 0,
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--index-dir", default="data/index")
    parser.add_argument("--questions", default="eval/questions.yaml")
    args = parser.parse_args()
    report = evaluate(Path(args.index_dir), Path(args.questions))
    print(json.dumps(report, indent=2))
    return 1 if report["failures"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
