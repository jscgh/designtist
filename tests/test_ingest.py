import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ingest import (
    SourceSpec,
    build_chunks,
    clean_markup,
    configured_path,
    default_source_specs,
    is_excluded_path,
    load_index,
    write_index,
)


class IngestTests(unittest.TestCase):
    def test_configured_path_expands_environment_value(self):
        with patch.dict(os.environ, {"DESIGNTIST_TEST_PATH": "~/docs"}):
            self.assertEqual(configured_path("DESIGNTIST_TEST_PATH"), Path.home() / "docs")
        with patch.dict(os.environ, {"DESIGNTIST_TEST_PATH": ""}):
            self.assertEqual(
                configured_path("DESIGNTIST_TEST_PATH", Path("default")),
                Path("default"),
            )

    def test_excluded_paths_are_rejected(self):
        self.assertTrue(is_excluded_path(Path("project/.env")))
        self.assertTrue(is_excluded_path(Path("project/target.pdb")))
        self.assertTrue(is_excluded_path(Path("project/results/all_designs.csv")))
        self.assertTrue(is_excluded_path(Path("project/work/nextflow.log")))
        self.assertFalse(is_excluded_path(Path("project/docs/modes.md")))

    def test_metadata_and_heading_context_are_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "guide.md"
            source.write_text("# Guide\n\n## Hotspots\n\nUse A231.\n", encoding="utf-8")
            specs = [SourceSpec(str(source), "end-user", "app", "rev-1")]
            chunks = build_chunks(specs)
            self.assertEqual(len(chunks), 1)
            self.assertEqual(chunks[0].section, "Guide > Hotspots")
            self.assertEqual(chunks[0].audience, "end-user")
            self.assertEqual(chunks[0].component, "app")
            self.assertEqual(chunks[0].revision, "rev-1")
            self.assertIn("A231", chunks[0].text)

    def test_html_markup_is_removed_from_headings_and_text(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "guide.md"
            source.write_text(
                "# Guide <a name=\"guide\"></a>\n\n"
                "## Hotspots <a name=\"hotspots\"></a>\n\n"
                "Use <code>A231</code> &amp; B12.\n",
                encoding="utf-8",
            )
            chunks = build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")])
            self.assertEqual(chunks[0].section, "Guide > Hotspots")
            self.assertEqual(chunks[0].text, "Use A231 & B12.")
            self.assertEqual(clean_markup("<a>text</a>"), "text")

    def test_documentation_placeholders_are_not_treated_as_html(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "guide.md"
            source.write_text(
                "# Results\n\n/srv/scratch/<zid>/proteindj_output/<sanitized_run_name>\n",
                encoding="utf-8",
            )
            chunks = build_chunks([SourceSpec(str(source), "end-user", "app", "rev-1")])
            self.assertIn("<zid>", chunks[0].text)
            self.assertIn("<sanitized_run_name>", chunks[0].text)

    def test_public_and_local_sources_are_present_when_available(self):
        specs = default_source_specs()
        components = {spec.component for spec in specs}
        self.assertIn("ProteinDJ research article", components)
        self.assertTrue(any(component.startswith("nf-binder-design") for component in components))

    def test_public_sources_are_pinned_and_linked(self):
        specs = default_source_specs()
        public = [spec for spec in specs if spec.path.startswith("https://")]
        self.assertGreaterEqual(len(public), 10)
        self.assertTrue(all(len(spec.revision) == 40 for spec in public))
        self.assertTrue(all(spec.source_link == spec.path for spec in public))

    def test_index_round_trip(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "guide.md"
            source.write_text("# Guide\n\nA short section.\n", encoding="utf-8")
            specs = [SourceSpec(str(source), "end-user", "app", "rev-1")]
            chunks = build_chunks(specs)
            index_path = write_index(chunks, root / "index", specs)
            self.assertTrue(index_path.is_file())
            self.assertEqual(load_index(root / "index"), chunks)
            manifest = json.loads((root / "index" / "manifest.json").read_text())
            self.assertEqual(manifest["chunk_count"], 1)
            self.assertEqual(manifest["sources"][0]["revision"], "rev-1")


if __name__ == "__main__":
    unittest.main()
