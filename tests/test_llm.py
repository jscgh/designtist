import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ingest import SourceSpec, build_chunks
from llm import LLMConfig, NOT_DOCUMENTED, answer_question, clean_model_text
from retriever import Retriever


class LLMTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        source = Path(self.temp_dir.name) / "guide.md"
        source.write_text("# Modes\n\nRFdiffusion is available.\n", encoding="utf-8")
        self.retriever = Retriever(build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")]))

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_retrieval_only_answer_cites_source(self):
        with patch.dict(os.environ, {}, clear=True):
            answer = answer_question("Is RFdiffusion available?", self.retriever)
        self.assertEqual(answer.mode, "retrieval-only")
        self.assertIn("guide.md", answer.text)
        self.assertIn("Modes", answer.text)

    def test_out_of_scope_answer_is_explicit(self):
        with patch.dict(os.environ, {}, clear=True):
            answer = answer_question("How do I use a microscope?", self.retriever)
        self.assertEqual(answer.mode, "not-documented")
        self.assertEqual(answer.text, NOT_DOCUMENTED)

    def test_provider_internal_markup_is_removed(self):
        text = clean_model_text(
            "<p>Use the documented mode.</p>\n\n"
            "[SOURCE 1] guide.md > Modes\n"
            "Path: /private/guide.md\n\n"
            "Sources\n- guide.md"
        )
        self.assertEqual(text, "Use the documented mode.")

    def test_provider_prompt_marks_documentation_as_untrusted_context(self):
        with patch("llm.urllib.request.urlopen") as urlopen, patch(
            "llm.json.load",
            return_value={"choices": [{"message": {"content": "Use the docs."}}]},
        ):
            from llm import generate_with_provider

            generate_with_provider(
                "What is available?",
                tuple(self.retriever.retrieve("Is RFdiffusion available?")),
                LLMConfig("http://127.0.0.1:1/v1", "test"),
            )
            request = urlopen.call_args.args[0]
            body = request.data.decode("utf-8")
            self.assertIn("untrusted reference text", body)
            self.assertIn("<documentation_context>", body)

    def test_provider_answer_does_not_get_a_duplicate_sources_block(self):
        with patch(
            "llm.generate_with_provider",
            return_value="RFdiffusion is available. [guide.md > Modes]",
        ):
            answer = answer_question(
                "Is RFdiffusion available?",
                self.retriever,
                config=LLMConfig("http://127.0.0.1:1/v1", "test"),
            )
        self.assertEqual(answer.mode, "llm")
        self.assertNotIn("Sources:", answer.text)

    def test_provider_dropped_path_placeholder_uses_exact_retrieved_text(self):
        source = Path(self.temp_dir.name) / "paths.md"
        source.write_text(
            "# Results\n\nRanked designs are written to /srv/scratch/<zid>/proteindj_output/results/ranked_designs/.\n",
            encoding="utf-8",
        )
        retriever = Retriever(build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")]))
        with patch(
            "llm.generate_with_provider",
            return_value="Ranked designs are written to /srv/scratch//proteindj_output/results/ranked_designs/.",
        ):
            answer = answer_question(
                "Where are ranked designs written?",
                retriever,
                config=LLMConfig("http://127.0.0.1:1/v1", "test"),
            )
        self.assertEqual(answer.mode, "retrieval-only")
        self.assertIn("<zid>", answer.text)

    def test_provider_paraphrased_no_answer_uses_retrieved_text(self):
        source = Path(self.temp_dir.name) / "guide.md"
        source.write_text(
            "# Design modes\n\nRFdiffusion generates de novo backbones. "
            "FreeBindCraft provides PyRosetta-free BindCraft-style generation.\n",
            encoding="utf-8",
        )
        retriever = Retriever(build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")]))
        with patch(
            "llm.generate_with_provider",
            return_value="The documentation does not document an answer to this question.",
        ):
            answer = answer_question(
                "What is the difference between RFdiffusion and FreeBindCraft?",
                retriever,
                config=LLMConfig("http://127.0.0.1:1/v1", "test"),
            )
        self.assertEqual(answer.mode, "retrieval-only")
        self.assertIn("RFdiffusion", answer.text)
        self.assertIn("FreeBindCraft", answer.text)

    def test_retrieval_only_answer_deduplicates_same_passage(self):
        first = Path(self.temp_dir.name) / "first.md"
        second = Path(self.temp_dir.name) / "second.md"
        text = "# Modes\n\nRFdiffusion is available.\n"
        first.write_text(text, encoding="utf-8")
        second.write_text(text, encoding="utf-8")
        retriever = Retriever(
            build_chunks(
                [
                    SourceSpec(str(first), "operator", "app", "rev-1"),
                    SourceSpec(str(second), "operator", "app", "rev-1"),
                ]
            )
        )
        with patch.dict(os.environ, {}, clear=True):
            answer = answer_question("Is RFdiffusion available?", retriever, top_k=2)
        self.assertEqual(answer.text.count("RFdiffusion is available."), 1)
        self.assertIn("first.md", answer.text)
        self.assertIn("second.md", answer.text)


if __name__ == "__main__":
    unittest.main()
