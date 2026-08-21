"""Build a small, source-preserving documentation index.

The index deliberately uses JSONL and the Python standard library so it can be
rebuilt on a cluster login or compute node without a database dependency.
"""

from __future__ import annotations

import argparse
import html
import hashlib
import json
import os
import re
import subprocess
import tempfile
import urllib.error
import urllib.request
from urllib.parse import urlparse
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Sequence

from config import PROJECT_ROOT


def configured_path(name: str, default: Path | None = None) -> Path | None:
    """Read a source location from the environment without embedding site paths."""

    value = os.environ.get(name, "").strip()
    return Path(value).expanduser() if value else default


user_name = os.environ.get("USER", "user")
scratch_home = Path("/srv/scratch") / user_name
LOCAL_PROTEINDJ = configured_path(
    "DESIGNTIST_PROTEINDJ_ROOT",
    scratch_home / "dev" / "git" / "proteindj3",
)
DEPLOYED_PROTEINDJ = configured_path("DESIGNTIST_DEPLOYED_PROTEINDJ_ROOT")
APP_ROOT = configured_path(
    "DESIGNTIST_APP_ROOT",
    Path.home() / "ondemand" / "dev" / "ood-proteindesign",
)
USER_GUIDE = configured_path(
    "DESIGNTIST_USER_GUIDE",
    Path.home() / "ondemand" / "dev" / "USER_GUIDE_SHAREPOINT.md",
)
NF_BINDER_DESIGN_ROOT = configured_path(
    "DESIGNTIST_NF_BINDER_DESIGN_ROOT",
    scratch_home / "dev" / "git" / "nf-binder-design",
)
PROTEIN_DESIGN_CONTEXT = PROJECT_ROOT / "sources" / "proteindj_article_context.md"
PUBLIC_SOURCE_MANIFEST = PROJECT_ROOT / "sources" / "public_sources.json"
SOURCE_CACHE_DIR = PROJECT_ROOT / "data" / "sources"
MAX_REMOTE_SOURCE_BYTES = 8 * 1024 * 1024
REMOTE_SOURCE_TIMEOUT_SECONDS = 20

EXCLUDED_SUFFIXES = {
    ".a3m",
    ".ckpt",
    ".log",
    ".model",
    ".pdb",
    ".pt",
    ".pth",
    ".safetensors",
}
EXCLUDED_DIRECTORY_NAMES = {".git", "logs", "output", "outputs", "results", "work"}
HTML_TAG_NAMES = {
    "a",
    "area",
    "article",
    "aside",
    "b",
    "blockquote",
    "br",
    "code",
    "col",
    "dd",
    "div",
    "dl",
    "dt",
    "em",
    "figcaption",
    "figure",
    "footer",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "head",
    "header",
    "hr",
    "html",
    "i",
    "img",
    "li",
    "link",
    "main",
    "meta",
    "nav",
    "ol",
    "p",
    "pre",
    "section",
    "small",
    "span",
    "strong",
    "style",
    "table",
    "tbody",
    "td",
    "tfoot",
    "th",
    "thead",
    "tr",
    "u",
    "ul",
    "video",
}
HTML_TAG_PATTERN = re.compile(r"</?([A-Za-z][A-Za-z0-9:-]*)(?:\s+[^<>]*)?/?>")


def clean_markup(value: str) -> str:
    """Remove presentational HTML while preserving the surrounding text."""

    value = html.unescape(value)
    value = re.sub(r"<!--.*?-->", "", value, flags=re.DOTALL)

    def remove_known_tag(match: re.Match[str]) -> str:
        return "" if match.group(1).lower() in HTML_TAG_NAMES else match.group(0)

    return HTML_TAG_PATTERN.sub(remove_known_tag, value)


@dataclass(frozen=True)
class SourceSpec:
    path: str
    audience: str
    component: str
    revision: str
    source_link: str = ""


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    text: str
    source: str
    source_label: str
    source_link: str
    section: str
    audience: str
    component: str
    revision: str


def is_excluded_path(path: Path) -> bool:
    """Return whether a path belongs to a class that must never be indexed."""

    lowered_parts = {part.lower() for part in path.parts}
    name = path.name.lower()
    return (
        name == ".env"
        or name.startswith(".env.")
        or path.suffix.lower() in EXCLUDED_SUFFIXES
        or bool(lowered_parts.intersection(EXCLUDED_DIRECTORY_NAMES))
    )


def _is_remote_source(value: str) -> bool:
    return urlparse(value).scheme in {"http", "https"}


def _source_path(value: str) -> Path:
    """Return a filesystem-like path for local and remote source validation."""

    return Path(urlparse(value).path if _is_remote_source(value) else value)


def _source_label(value: str) -> str:
    path = _source_path(value)
    return path.name or value


def _read_source(spec: SourceSpec) -> str:
    """Read a local source or cache a pinned public source URL."""

    if not _is_remote_source(spec.path):
        path = Path(spec.path)
        if is_excluded_path(path):
            raise ValueError(f"Refusing to index excluded path: {path}")
        if not path.is_file():
            raise FileNotFoundError(path)
        return path.read_text(encoding="utf-8")

    SOURCE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_name = hashlib.sha256(spec.path.encode("utf-8")).hexdigest() + ".txt"
    cache_path = SOURCE_CACHE_DIR / cache_name
    if cache_path.is_file():
        return cache_path.read_text(encoding="utf-8")

    request = urllib.request.Request(
        spec.path,
        headers={"User-Agent": "designtist-documentation-assistant/0.1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=REMOTE_SOURCE_TIMEOUT_SECONDS) as response:
            content = response.read(MAX_REMOTE_SOURCE_BYTES + 1)
    except (OSError, urllib.error.HTTPError, urllib.error.URLError) as exc:
        raise RuntimeError(f"Unable to fetch public documentation: {spec.path}") from exc
    if len(content) > MAX_REMOTE_SOURCE_BYTES:
        raise ValueError(f"Public documentation source is too large: {spec.path}")
    text = content.decode("utf-8")
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=SOURCE_CACHE_DIR, prefix="source.", suffix=".tmp", delete=False
    ) as handle:
        handle.write(text)
        temp_path = Path(handle.name)
    temp_path.replace(cache_path)
    return text


def public_source_specs() -> list[SourceSpec]:
    """Load pinned public documentation sources without downloading them yet."""

    entries = json.loads(PUBLIC_SOURCE_MANIFEST.read_text(encoding="utf-8"))
    return [
        SourceSpec(
            path=entry["url"],
            audience=entry["audience"],
            component=entry["component"],
            revision=entry["revision"],
            source_link=entry["url"],
        )
        for entry in entries
    ]


def git_revision(path: Path) -> str:
    """Read the containing checkout revision without requiring Git Python APIs."""

    git_path = path if path.is_dir() else path.parent
    try:
        result = subprocess.run(
            ["git", "-C", str(git_path), "rev-parse", "HEAD"],
            check=True,
            capture_output=True,
            text=True,
            timeout=3,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    return result.stdout.strip() or "unavailable"


def default_source_specs() -> list[SourceSpec]:
    """Return public documentation plus optional local app-specific sources."""

    specs: list[SourceSpec] = public_source_specs()
    app_revision = git_revision(APP_ROOT) if APP_ROOT and APP_ROOT.exists() else "unavailable"
    for path, audience, component in (
        (USER_GUIDE, "end-user", "kod-proteindesign"),
        (APP_ROOT / "README.md" if APP_ROOT else None, "operator", "kod-proteindesign"),
        (APP_ROOT / "form.yml.erb" if APP_ROOT else None, "operator", "kod-proteindesign"),
        (
            APP_ROOT / "template" / "script.sh.erb" if APP_ROOT else None,
            "operator",
            "kod-proteindesign",
        ),
    ):
        if path and path.is_file():
            specs.append(SourceSpec(str(path), audience, component, app_revision))

    proteindj_root = next(
        (root for root in (LOCAL_PROTEINDJ, DEPLOYED_PROTEINDJ) if root and root.is_dir()),
        None,
    )
    if proteindj_root:
        proteindj_revision = git_revision(proteindj_root / "README.md")
        component = (
            "ProteinDJ3 local checkout"
            if proteindj_root == LOCAL_PROTEINDJ
            else "ProteinDJ3 deployed checkout"
        )
        for relative in (
            "README.md",
            "docs/modes.md",
            "docs/parameters.md",
            "docs/metrics.md",
            "docs/tutorial-binderdesign.md",
        ):
            path = proteindj_root / relative
            if path.is_file():
                specs.append(SourceSpec(str(path), "operator", component, proteindj_revision))

    if NF_BINDER_DESIGN_ROOT and NF_BINDER_DESIGN_ROOT.is_dir():
        nf_revision = git_revision(NF_BINDER_DESIGN_ROOT)
        for relative in (
            "README.md",
            "docs/docs/index.md",
            "docs/docs/setup.md",
            "docs/docs/workflows/rfdiffusion.md",
            "docs/docs/workflows/bindcraft.md",
            "docs/docs/workflows/boltzgen.md",
            "docs/docs/workflows/rfd3.md",
        ):
            path = NF_BINDER_DESIGN_ROOT / relative
            if path.is_file():
                specs.append(SourceSpec(str(path), "operator", "nf-binder-design", nf_revision))

    if PROTEIN_DESIGN_CONTEXT.is_file():
        specs.append(
            SourceSpec(
                str(PROTEIN_DESIGN_CONTEXT),
                "research-context",
                "ProteinDJ research article",
                "PMID-41562285",
                "https://doi.org/10.1002/pro.70464",
            )
        )
    return specs


def _section_blocks(text: str, default_section: str) -> Iterable[tuple[str, str]]:
    """Yield heading context and body blocks from Markdown or source text."""

    heading_pattern = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
    has_heading = any(heading_pattern.match(line) for line in text.splitlines())
    if not has_heading:
        yield default_section, text
        return

    heading_stack: list[tuple[int, str]] = []
    body: list[str] = []
    current = default_section

    def flush() -> tuple[str, str] | None:
        value = "\n".join(body).strip()
        return (current, value) if value else None

    for line in text.splitlines():
        match = heading_pattern.match(line)
        if match:
            item = flush()
            if item:
                yield item
            level = len(match.group(1))
            heading_stack[:] = [entry for entry in heading_stack if entry[0] < level]
            heading_stack.append((level, clean_markup(match.group(2))))
            current = " > ".join(entry[1] for entry in heading_stack)
            body = []
        else:
            body.append(line)
    item = flush()
    if item:
        yield item


def _split_body(body: str, max_chars: int) -> Iterable[str]:
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", body) if part.strip()]
    current = ""
    for paragraph in paragraphs:
        if len(paragraph) <= max_chars and len(current) + len(paragraph) + 2 <= max_chars:
            current = f"{current}\n\n{paragraph}".strip()
            continue
        if current:
            yield current
            current = ""
        if len(paragraph) <= max_chars:
            current = paragraph
            continue
        for start in range(0, len(paragraph), max_chars):
            yield paragraph[start : start + max_chars].strip()
    if current:
        yield current


def read_chunks(spec: SourceSpec, max_chars: int = 4500) -> list[Chunk]:
    path = _source_path(spec.path)
    text = clean_markup(_read_source(spec))
    chunks: list[Chunk] = []
    for section, body in _section_blocks(text, path.stem.replace("_", " ").title()):
        for part in _split_body(body, max_chars):
            chunk_id = hashlib.sha256(
                f"{spec.path}\0{section}\0{part}".encode("utf-8")
            ).hexdigest()[:20]
            chunks.append(
                Chunk(
                    chunk_id=chunk_id,
                    text=part,
                    source=spec.path,
                    source_label=_source_label(spec.path),
                    source_link=spec.source_link or spec.path,
                    section=section,
                    audience=spec.audience,
                    component=spec.component,
                    revision=spec.revision,
                )
            )
    return chunks


def build_chunks(specs: Sequence[SourceSpec]) -> list[Chunk]:
    chunks: list[Chunk] = []
    for spec in specs:
        chunks.extend(read_chunks(spec))
    return chunks


def write_index(chunks: Sequence[Chunk], index_dir: Path, specs: Sequence[SourceSpec]) -> Path:
    index_dir.mkdir(parents=True, exist_ok=True)
    index_path = index_dir / "chunks.jsonl"
    manifest_path = index_dir / "manifest.json"
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=index_dir, delete=False, prefix="chunks.", suffix=".tmp"
    ) as handle:
        temp_path = Path(handle.name)
        for chunk in chunks:
            handle.write(json.dumps(asdict(chunk), ensure_ascii=True) + "\n")
    temp_path.replace(index_path)
    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "chunk_count": len(chunks),
        "sources": [asdict(spec) for spec in specs],
        "index_format": 1,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return index_path


def load_index(index_dir: Path) -> list[Chunk]:
    index_path = index_dir / "chunks.jsonl"
    if not index_path.is_file():
        raise FileNotFoundError(index_path)
    chunks: list[Chunk] = []
    for line in index_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            chunks.append(Chunk(**json.loads(line)))
    return chunks


def build_default_index(index_dir: Path) -> Path:
    specs = default_source_specs()
    if not specs:
        raise RuntimeError("No approved documentation sources are available")
    return write_index(build_chunks(specs), index_dir, specs)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--index-dir",
        default=os.environ.get("DESIGNTIST_INDEX_DIR", str(PROJECT_ROOT / "data" / "index")),
    )
    args = parser.parse_args()
    index_path = build_default_index(Path(args.index_dir))
    print(f"Wrote {index_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
