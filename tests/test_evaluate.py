import tempfile
import unittest
from pathlib import Path

from eval.evaluate import evaluate
from ingest import SourceSpec, build_chunks, write_index


class EvaluationTests(unittest.TestCase):
    def test_evaluation_checks_terms_and_skips_unavailable_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "guide.md"
            source.write_text("# Workflow\n\nRFdiffusion uses ProteinMPNN.\n", encoding="utf-8")
            index_dir = root / "index"
            write_index(
                build_chunks([SourceSpec(str(source), "operator", "app", "rev-1")]),
                index_dir,
                [SourceSpec(str(source), "operator", "app", "rev-1")],
            )
            questions = root / "questions.yaml"
            questions.write_text(
                "questions:\n"
                "  - id: present\n"
                "    question: 'What uses ProteinMPNN?'\n"
                "    required_source: 'guide.md'\n"
                "    expected_terms: ['RFdiffusion', 'ProteinMPNN']\n"
                "  - id: absent\n"
                "    question: 'What is unavailable?'\n"
                "    required_source: 'missing.md'\n",
                encoding="utf-8",
            )
            report = evaluate(index_dir, questions)

        self.assertEqual(report["hits"], 1)
        self.assertEqual(report["evaluated"], 1)
        self.assertEqual(report["skipped"], 1)
        self.assertEqual(report["failures"], 0)


if __name__ == "__main__":
    unittest.main()
