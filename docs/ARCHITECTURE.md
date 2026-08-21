# Architecture and PoC Boundaries

## Purpose

Designtist is a small, source-grounded documentation assistant. It answers
questions about ProteinDJ and an optional local `kod-proteindesign` deployment,
with retrieval evidence shown separately from any generated answer.

## Request flow

1. `ingest.py` loads pinned public Markdown URLs and optional local sources.
2. Sources are cleaned, split by Markdown heading and paragraph, and written
   to an ignored JSONL index with source metadata and revisions.
3. `retriever.py` performs deterministic TF-IDF-like lexical retrieval with
   source diversity and a low-confidence threshold.
4. `llm.py` either returns cited retrieval excerpts or sends the retrieved
   context to an OpenAI-compatible endpoint such as local Ollama.
5. `app.py` renders the Streamlit conversation, citations, debug passages, and
   browser-stable local chat history.

The online corpus is deliberately fetched at build time rather than copied
into this repository. URLs are pinned to source commits and the downloaded
cache is ignored. Local app-specific documents are additive and never required
for the public baseline.

## Design decisions

- Lexical retrieval keeps the PoC explainable, dependency-light, and usable on
  a cluster login or compute node without a vector database.
- Generation is optional. Retrieval-only answers remain available when no LLM
  is configured or when provider output fails grounding checks.
- The local-model launcher binds both Ollama and Streamlit to loopback and
  provides explicit readiness, warm-up, cleanup, and connection reporting.
- Source metadata includes audience, component, revision, and web link so
  answers can distinguish current app guidance from upstream documentation.

## Deliberate limits

This is not a multi-tenant production service. It has no authentication,
database, cloud deployment, user-file upload, learning-system integration,
agent tool execution, or production-grade observability. Chat history is local
filesystem state and the app should remain behind loopback or an authenticated
SSH/reverse-proxy boundary.

The natural next architecture step would be a small API service with a
database-backed index and conversation store, an authenticated frontend, a
provider policy layer, structured tracing, and background index refreshes.

## Accessibility and operation

The UI uses Streamlit's standard chat, button, checkbox, expander, and text
input controls. Accessibility is not claimed as a completed WCAG audit; the
next validation step is keyboard-only use, screen-reader labels, contrast, and
responsive checks on the deployed version. Katana operation avoids login-node
model execution, requests bounded GPU resources, and tells operators to
release jobs when finished.
