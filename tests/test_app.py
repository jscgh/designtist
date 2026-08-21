import tempfile
import unittest
from pathlib import Path

from app import clear_chat_history, load_chat_history, save_chat_history
from ingest import Chunk
from llm import Answer
from retriever import RetrievalResult


class ChatHistoryTests(unittest.TestCase):
    def test_chat_history_round_trips_and_can_be_cleared(self):
        with tempfile.TemporaryDirectory() as directory:
            storage_dir = Path(directory)
            chunk = Chunk(
                chunk_id="chunk-1",
                text="RFdiffusion is available.",
                source="/docs/guide.md",
                source_label="guide.md",
                source_link="/docs/guide.md",
                section="Guide > Modes",
                audience="end-user",
                component="app",
                revision="rev-1",
            )
            messages = [
                {"role": "user", "content": "Is RFdiffusion available?"},
                {
                    "role": "assistant",
                    "answer": Answer(
                        text="Yes.",
                        results=(RetrievalResult(chunk, 0.9, ("rf",)),),
                        mode="retrieval-only",
                    ),
                },
            ]
            save_chat_history("a" * 32, messages, storage_dir)
            loaded = load_chat_history("a" * 32, storage_dir)
            self.assertEqual(loaded[0], messages[0])
            self.assertEqual(loaded[1]["answer"].text, "Yes.")
            self.assertEqual(loaded[1]["answer"].results[0].chunk.section, "Guide > Modes")

            clear_chat_history("a" * 32, storage_dir)
            self.assertEqual(load_chat_history("a" * 32, storage_dir), [])

    def test_invalid_chat_id_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ValueError):
                load_chat_history("../chat", Path(directory))


if __name__ == "__main__":
    unittest.main()
