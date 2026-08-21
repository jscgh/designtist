"""Streamlit UI for the Designtist documentation assistant."""

from __future__ import annotations

import json
import os
import re
import tempfile
import uuid
from dataclasses import asdict
from pathlib import Path

from ingest import Chunk, PROJECT_ROOT, build_default_index, load_index
from llm import Answer, answer_question
from retriever import RetrievalResult, Retriever, format_citations


INDEX_DIR = Path(os.environ.get("DESIGNTIST_INDEX_DIR", str(PROJECT_ROOT / "data" / "index")))
CHAT_STORAGE_DIR = Path(
    os.environ.get("DESIGNTIST_CHAT_STORAGE_DIR", str(PROJECT_ROOT / "data" / "chats"))
)
CHAT_ID_PATTERN = re.compile(r"^[a-f0-9]{32}$")
MAX_HISTORY_MESSAGES = 100
SUGGESTED_QUESTIONS = [
    "What is the difference between RFdiffusion and BindCraft?",
    "Which stages are in the general RFdiffusion binder-design workflow?",
    "What should I consider when running a binder-design workflow on an HPC cluster?",
    "What filtering stages does upstream ProteinDJ document?",
    "What hotspot syntax does the app accept?",
    "Where are ranked designs written?",
    "Why might every design fail filtering?",
    "Which ProteinDJ3 modes are not exposed by this app?",
]


def load_retriever() -> Retriever:
    try:
        chunks = load_index(INDEX_DIR)
    except FileNotFoundError:
        build_default_index(INDEX_DIR)
        chunks = load_index(INDEX_DIR)
    return Retriever(chunks)


def _chat_path(chat_id: str, storage_dir: Path = CHAT_STORAGE_DIR) -> Path:
    if not CHAT_ID_PATTERN.fullmatch(chat_id):
        raise ValueError("Invalid chat ID")
    return storage_dir / f"{chat_id}.json"


def _serialize_message(message: dict) -> dict:
    if message["role"] == "user":
        return {"role": "user", "content": message["content"]}
    answer: Answer = message["answer"]
    return {
        "role": "assistant",
        "answer": {
            "text": answer.text,
            "mode": answer.mode,
            "provider_error": answer.provider_error,
            "results": [
                {
                    "chunk": asdict(result.chunk),
                    "score": result.score,
                    "matched_terms": list(result.matched_terms),
                }
                for result in answer.results
            ],
        },
    }


def _deserialize_message(message: dict) -> dict:
    if message.get("role") == "user" and isinstance(message.get("content"), str):
        return {"role": "user", "content": message["content"]}
    if message.get("role") != "assistant" or not isinstance(message.get("answer"), dict):
        raise ValueError("Invalid stored chat message")
    stored_answer = message["answer"]
    results = tuple(
        RetrievalResult(
            chunk=Chunk(**stored_result["chunk"]),
            score=float(stored_result["score"]),
            matched_terms=tuple(stored_result.get("matched_terms", [])),
        )
        for stored_result in stored_answer.get("results", [])
    )
    return {
        "role": "assistant",
        "answer": Answer(
            text=str(stored_answer["text"]),
            results=results,
            mode=str(stored_answer["mode"]),
            provider_error=stored_answer.get("provider_error"),
        ),
    }


def load_chat_history(chat_id: str, storage_dir: Path = CHAT_STORAGE_DIR) -> list[dict]:
    path = _chat_path(chat_id, storage_dir)
    if not path.is_file():
        return []
    try:
        stored_messages = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(stored_messages, list):
            return []
        return [_deserialize_message(message) for message in stored_messages][-MAX_HISTORY_MESSAGES:]
    except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
        return []


def save_chat_history(chat_id: str, messages: list[dict], storage_dir: Path = CHAT_STORAGE_DIR) -> None:
    storage_dir.mkdir(parents=True, exist_ok=True)
    try:
        storage_dir.chmod(0o700)
    except OSError:
        pass
    path = _chat_path(chat_id, storage_dir)
    payload = [_serialize_message(message) for message in messages[-MAX_HISTORY_MESSAGES:]]
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=storage_dir, prefix=f"{chat_id}.", suffix=".tmp", delete=False
    ) as handle:
        temp_path = Path(handle.name)
        json.dump(payload, handle, ensure_ascii=True)
        handle.write("\n")
    temp_path.chmod(0o600)
    temp_path.replace(path)


def clear_chat_history(chat_id: str, storage_dir: Path = CHAT_STORAGE_DIR) -> None:
    try:
        _chat_path(chat_id, storage_dir).unlink()
    except FileNotFoundError:
        pass


def _get_chat_id(st) -> str:
    chat_id = st.query_params.get("chat_id", "")
    if not CHAT_ID_PATTERN.fullmatch(chat_id):
        chat_id = uuid.uuid4().hex
        st.query_params["chat_id"] = chat_id
    return chat_id


def _render_answer(st, answer: Answer, debug: bool) -> None:
    st.markdown(answer.text)
    if answer.provider_error:
        st.warning("The configured LLM was unavailable; showing retrieval-only passages.")
    citations = format_citations(answer.results, markdown=True)
    if citations:
        with st.expander("Sources", expanded=False):
            for citation, result in zip(citations, answer.results):
                st.markdown(f"- {citation} (score {result.score:.2f})")
                if debug:
                    st.caption(f"Matched: {', '.join(result.matched_terms)}")
                    st.code(result.chunk.text, language="text")
    elif answer.mode == "not-documented":
        st.info("No source citation is available because retrieval confidence was low.")


def main() -> None:
    try:
        import streamlit as st
    except ModuleNotFoundError as exc:
        raise SystemExit("Streamlit is required. Install requirements.txt first.") from exc

    st.set_page_config(page_title="Designtist Assistant", page_icon="D", layout="wide")
    st.title("Designtist Documentation Assistant")
    st.caption("Answers are grounded in the approved local kod-proteindesign and ProteinDJ3 documentation corpus.")

    with st.sidebar:
        st.subheader("Controls")
        debug = st.checkbox("Show retrieved passages", value=False)
        st.caption(f"Index: {INDEX_DIR}")
        if st.button("Clear chat history"):
            clear_chat_history(st.session_state.chat_id)
            st.session_state.messages = []
            st.rerun()
        if st.button("Rebuild documentation index"):
            build_default_index(INDEX_DIR)
            st.session_state.pop("retriever", None)
            st.rerun()
        if os.environ.get("DESIGNTIST_LLM_BASE_URL") and os.environ.get("DESIGNTIST_LLM_MODEL"):
            st.success("Optional LLM provider configured")
        else:
            st.info("Retrieval-only mode: no LLM provider configured")

        st.subheader("Suggested questions")
        for number, question in enumerate(SUGGESTED_QUESTIONS):
            if st.button(question, key=f"suggested-{number}", use_container_width=True):
                st.session_state["pending_question"] = question

    if "retriever" not in st.session_state:
        st.session_state.retriever = load_retriever()
    retriever = st.session_state.retriever
    if "chat_id" not in st.session_state:
        st.session_state.chat_id = _get_chat_id(st)
    if "messages" not in st.session_state:
        st.session_state.messages = load_chat_history(st.session_state.chat_id)
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            if message["role"] == "assistant":
                _render_answer(st, message["answer"], debug)
            else:
                st.markdown(message["content"])

    question = st.chat_input("Ask about the app or ProteinDJ3 documentation")
    question = question or st.session_state.pop("pending_question", None)
    if question:
        st.session_state.messages.append({"role": "user", "content": question})
        save_chat_history(st.session_state.chat_id, st.session_state.messages)
        with st.chat_message("user"):
            st.markdown(question)
        answer = answer_question(question, retriever)
        st.session_state.messages.append({"role": "assistant", "answer": answer})
        save_chat_history(st.session_state.chat_id, st.session_state.messages)
        with st.chat_message("assistant"):
            _render_answer(st, answer, debug)


if __name__ == "__main__":
    main()
