import tempfile
import unittest
from pathlib import Path

from ingest import SourceSpec, build_chunks
from retriever import Retriever, format_citation


class RetrieverTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        source = Path(self.temp_dir.name) / "guide.md"
        source.write_text(
            "# Guide\n\n## Modes\n\nRFdiffusion and FreeBindCraft are available.\n\n"
            "## Results\n\nRanked designs are written to results/ranked_designs.\n",
            encoding="utf-8",
        )
        chunks = build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")])
        self.retriever = Retriever(chunks)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_retrieves_expected_section(self):
        results = self.retriever.retrieve("Which backbone modes are available?")
        self.assertTrue(results)
        self.assertEqual(results[0].chunk.section, "Guide > Modes")
        self.assertIn("modes", results[0].matched_terms)

    def test_out_of_scope_query_is_low_confidence(self):
        results = self.retriever.retrieve("What is the weather forecast tomorrow?")
        self.assertEqual(results, [])

    def test_local_citation_contains_filename_and_section_without_file_uri(self):
        result = self.retriever.retrieve("Where are ranked designs written?")[0]
        citation = format_citation(result.chunk)
        self.assertIn("guide.md", citation)
        self.assertIn("Guide > Results", citation)
        self.assertNotIn("file://", citation)
        self.assertNotIn(str(result.chunk.source), citation)

    def test_hotspot_query_prefers_residue_syntax_over_incidental_match(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            incidental = root / "launcher.md"
            incidental.write_text(
                "# Operator\n\n"
                "The hotspot syntax parser is selected by the launcher.\n\n"
            )
            guide = root / "guide.md"
            guide.write_text(
                "# Choosing hotspots\n\n"
                "Specify hotspot residues using chain and residue ranges.\n",
                encoding="utf-8",
            )
            retriever = Retriever(
                build_chunks(
                    [
                        SourceSpec(str(incidental), "operator", "app", "rev-1"),
                        SourceSpec(str(guide), "end-user", "app", "rev-1"),
                    ]
                )
            )
            results = retriever.retrieve("What hotspot syntax does the app accept?", top_k=2)
            self.assertEqual(results[0].chunk.source_label, "guide.md")


if __name__ == "__main__":
    unittest.main()
