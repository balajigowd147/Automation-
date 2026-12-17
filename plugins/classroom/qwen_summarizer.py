import re

from llm.client import ask_llm

CHUNK_SIZE = 5000
DIRECT_SUMMARY_LIMIT = 80_000

ask_qwen = ask_llm

_BLANK_NUMBERED_LINE_RE = re.compile(r"^\s*\d+[.)]\s*$")


def clean_markdown_output(text: str) -> str:
    """Remove blank numbered lines and collapse excessive blank lines in Markdown."""
    if not text:
        return ""

    cleaned_lines = [
        line for line in text.splitlines()
        if not _BLANK_NUMBERED_LINE_RE.match(line)
    ]
    cleaned = "\n".join(cleaned_lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def summarize_text(text: str) -> str:
    """
    Summarize a relatively small piece of study material.
    """

    prompt = f"""
You are a helpful study assistant.

Summarize the following study material clearly in clean Markdown.

Include these sections using `###` headings and bullet points (do not output empty numbered or bullet lines):
### Main Topic
### Important Concepts
### Key Points
### Short Overall Summary

Study material:

{text}
"""

    return clean_markdown_output(ask_qwen(prompt))


def split_text(text: str, chunk_size: int = CHUNK_SIZE) -> list[str]:
    """
    Split a large document into manageable chunks.

    Tries to split at paragraph boundaries where possible.
    """

    chunks = []

    start = 0
    text_length = len(text)

    while start < text_length:

        end = min(
            start + chunk_size,
            text_length,
        )

        if end < text_length:

            paragraph_break = text.rfind(
                "\n",
                start,
                end,
            )

            if paragraph_break > start:
                end = paragraph_break

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        start = end

    return chunks


def summarize_document(text: str) -> str:
    """
    Summarize a document using direct summarization (if <= DIRECT_SUMMARY_LIMIT)
    or hierarchical chunking (if > DIRECT_SUMMARY_LIMIT).
    """
    if not text or not text.strip():
        return ""

    if len(text) <= DIRECT_SUMMARY_LIMIT:
        print(f"\nDocument length: {len(text)} characters (<= {DIRECT_SUMMARY_LIMIT}) -> direct Qwen summary")
        prompt = f"""
You are a helpful study assistant.

Summarize the following document clearly in clean Markdown.

Include these sections using `###` headings and bullet points:

### Main Topic
### Important Concepts
### Key Definitions and Explanations
### Important Examples or Applications
### Key Points to Remember
### Short Overall Summary

Requirements:

- Keep the information accurate.
- Preserve the terminology from the material.
- Do not invent information.
- Remove unnecessary repetition.
- Do not output empty numbered or bullet lines.

Study material:

{text}
"""
        return clean_markdown_output(ask_qwen(prompt))

    chunks = split_text(text)

    print(f"\nDocument length: {len(text)} characters")
    print(f"Created {len(chunks)} chunks")

    # ---------------------------------------------------------
    # STEP 1: Summarize each document chunk
    # ---------------------------------------------------------

    if len(chunks) == 1:
        print("\nSmall document → direct Qwen summary")
        return summarize_text(chunks[0])

    chunk_summaries = []

    for index, chunk in enumerate(chunks, start=1):
        print(
            f"\nSummarizing chunk "
            f"{index}/{len(chunks)} "
            f"({len(chunk)} characters)..."
        )

        summary = summarize_text(chunk)
        chunk_summaries.append(summary)

    print("\nAll chunks summarized.")
    print(
        f"Number of chunk summaries: "
        f"{len(chunk_summaries)}"
    )

    # ---------------------------------------------------------
    # STEP 2: Combine chunk summaries in small groups
    # ---------------------------------------------------------

    GROUP_SIZE = 3
    group_summaries = []

    for start in range(0, len(chunk_summaries), GROUP_SIZE):

        group = chunk_summaries[
            start:start + GROUP_SIZE
        ]

        group_text = "\n\n".join(group)

        group_number = (
            start // GROUP_SIZE
        ) + 1

        total_groups = (
            len(chunk_summaries) + GROUP_SIZE - 1
        ) // GROUP_SIZE

        print(
            f"\nCombining summary group "
            f"{group_number}/{total_groups}..."
        )

        group_prompt = f"""
You are a helpful study assistant.

The following are summaries of nearby sections
of the same study material.

Combine them into one concise and accurate
section summary.

Preserve important:
- concepts
- definitions
- explanations
- examples
- terminology

Do not add information that is not supported
by the provided summaries.

Section summaries:

{group_text}
"""

        group_summary = ask_qwen(group_prompt)

        group_summaries.append(group_summary)

    print("\nAll summary groups combined.")

    # ---------------------------------------------------------
    # STEP 3: Create the final overall summary
    # ---------------------------------------------------------

    final_text = "\n\n".join(group_summaries)

    print(
        f"Final synthesis input length: "
        f"{len(final_text)} characters"
    )

    final_prompt = f"""
You are a helpful study assistant.

Create one coherent final study summary from
the section summaries below in clean Markdown.

Include these sections using `###` headings and bullet points:

### Main Topic
### Important Concepts
### Key Definitions and Explanations
### Important Examples or Applications
### Key Points to Remember
### Short Overall Summary

Requirements:

- Keep the information accurate.
- Preserve the terminology from the material.
- Do not invent information.
- Do not mention chunking, groups, or this
  summarization process.
- Remove unnecessary repetition.
- Do not output empty numbered or bullet lines.

Section summaries:

{final_text}
"""

    print("\nCreating final overall summary...")

    return clean_markdown_output(ask_qwen(final_prompt))
