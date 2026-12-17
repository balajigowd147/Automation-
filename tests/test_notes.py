from unittest.mock import MagicMock, patch

from config.settings import settings
from plugins.classroom.agent.nodes.notes import notes_node
from plugins.classroom.qwen_summarizer import clean_markdown_output, summarize_document


def test_clean_markdown_output_removes_blank_numbered_lines():
    raw = (
        "# Study Notes: Lecture 1\n\n"
        "## Overview\n\n\n"
        "## Summary\n"
        "1.\n"
        "### Main Topic\n"
        "Transport protocols\n\n"
        "2.   \n\n"
        "- TCP\n"
        "3.\t\n"
        "4)\n"
        "1. Kept numbered item\n"
    )

    cleaned = clean_markdown_output(raw)

    assert cleaned == (
        "# Study Notes: Lecture 1\n\n"
        "## Overview\n\n"
        "## Summary\n"
        "### Main Topic\n"
        "Transport protocols\n\n"
        "- TCP\n"
        "1. Kept numbered item"
    )


def test_summarize_document_direct_for_leq_80000():
    calls = []

    def fake_ask_qwen(prompt: str) -> str:
        calls.append(prompt)
        return "### Main Topic\nDirect Summary"

    with patch("plugins.classroom.qwen_summarizer.ask_qwen", side_effect=fake_ask_qwen):
        doc = "A" * 50_000  # <= 80,000
        result = summarize_document(doc)

    assert len(calls) == 1
    assert "### Main Topic" in calls[0]
    assert "### Important Concepts" in calls[0]
    assert result == "### Main Topic\nDirect Summary"


def test_summarize_document_chunking_fallback_for_gt_80000():
    calls = []

    def fake_ask_qwen(prompt: str) -> str:
        calls.append(prompt)
        if "Create one coherent final study summary" in prompt:
            return "### Main Topic\nFinal Summary"
        if "Combine them into one concise and accurate" in prompt:
            return "Group Summary"
        return "Chunk Summary"

    with patch("plugins.classroom.qwen_summarizer.ask_qwen", side_effect=fake_ask_qwen):
        doc = "Transport layer protocol mechanisms. " * 3000  # > 80,000 characters
        assert len(doc) > 80_000
        result = summarize_document(doc)

    assert len(calls) > 1
    assert any("Combine them into one concise" in c or "Create one coherent final study summary" in c for c in calls)


def test_notes_node_summarizes_full_document_beyond_80000_chars(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "outputs_dir", tmp_path)

    long_doc = tmp_path / "full_lecture.txt"
    chunk_block = ("Transport layer congestion control mechanisms. " * 300) + "\n"
    full_text = chunk_block * 6  # > 84,000 characters
    assert len(full_text) > 80000
    long_doc.write_text(full_text, encoding="utf-8")

    mock_registry = MagicMock()
    prompts_seen = []

    def fake_ask_qwen(prompt: str) -> str:
        prompts_seen.append(prompt)
        if "Create one coherent final study summary" in prompt:
            return "1.\n### Main Topic\nFull PDF summary.\n2. \n- Key point\n"
        return "Chunk summary."

    with (
        patch("plugins.classroom.agent.nodes.notes.get_drive_service", return_value=MagicMock()),
        patch("plugins.classroom.agent.nodes.notes.download_drive_file", return_value=long_doc),
        patch("plugins.classroom.agent.nodes.notes.ArtifactRegistry", return_value=mock_registry),
        patch("plugins.classroom.qwen_summarizer.ask_qwen", side_effect=fake_ask_qwen),
    ):
        result = notes_node(
            {
                "item_type": "study_material",
                "course_id": "c1",
                "item_id": "m_long",
                "title": "Long Lecture",
                "description": "",
                "file_name": "full_lecture.txt",
                "alternate_link": "",
            }
        )

    assert result["status"] == "completed"
    chunk_prompts = [p for p in prompts_seen if "Study material:" in p]
    assert len(chunk_prompts) >= 3

    saved_md = (tmp_path / "notes" / "Long_Lecture.md").read_text(encoding="utf-8")
    assert "1.\n" not in saved_md
    assert "2. \n" not in saved_md
    assert "### Main Topic\nFull PDF summary." in saved_md
    assert "- Key point" in saved_md


def test_summarize_document_strips_blank_numbered_lines_on_single_chunk():
    with patch("plugins.classroom.qwen_summarizer.ask_qwen", return_value="1.\n### Main Topic\nAI\n2.  "):
        summary = summarize_document("Short study text.")

    assert summary == "### Main Topic\nAI"
