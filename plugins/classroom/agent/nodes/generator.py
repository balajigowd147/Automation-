from config.settings import settings
from llm.client import ask_llm
from plugins.classroom.agent.state import ClassroomState


def generator_node(state: ClassroomState) -> ClassroomState:
    matched_path = state.get("matched_artifact_path")
    confidence = state.get("confidence", 0.0)

    if matched_path and confidence >= settings.confidence_threshold:
        print("[generator] Artifact already matched with sufficient confidence. Skipping generation.")
        return state

    analysis = state.get("analysis") or {}
    requirements = analysis.get("requirements", [])
    title = state.get("title", "assignment_draft")
    description = state.get("description", "")

    # Check if format/type requires manual work (only external platforms like LeetCode, HackerRank, Kaggle, or .ipynb / code-execution tasks)
    manual_indicators = ["ipynb", "leetcode", "hackerrank", "kaggle", "colab", "github", "repo"]
    desc_words = set((title + " " + description).lower().split())
    for req in requirements:
        req_name = req.get("name", "") if isinstance(req, dict) else str(req)
        req_fmt = req.get("format", "") if isinstance(req, dict) else ""
        req_type = req.get("artifact_type", "") if isinstance(req, dict) else ""
        req_text = f"{req_name} {req_fmt} {req_type}".lower()
        req_words = set(req_text.split())
        if any(ind in req_words for ind in manual_indicators) or any(ind in desc_words for ind in manual_indicators):
            print(f"[generator] Assignment requires manual work or external platform: {req_text}")
            state["status"] = "manual_required"
            return state

    # Determine requested format (treat report, essay, document, summary, docx, pdf -> docx/pdf, and presentation, slides, ppt, pptx -> pptx)
    target_format = "docx"
    desc_lower = (title + " " + description).lower()
    for req in requirements:
        req_name = req.get("name", "") if isinstance(req, dict) else str(req)
        req_fmt = req.get("format", "") if isinstance(req, dict) else ""
        req_type = req.get("artifact_type", "") if isinstance(req, dict) else ""
        req_text = f"{req_name} {req_fmt} {req_type}".lower()
        if "pptx" in req_text or "presentation" in req_text or "slides" in req_text or "ppt" in req_text:
            target_format = "pptx"
            break
        elif "pdf" in req_text:
            target_format = "pdf"
            break
        elif "docx" in req_text or "document" in req_text or "report" in req_text or "summary" in req_text or "essay" in req_text:
            target_format = "docx"
            break

    if target_format == "docx":
        if any(term in desc_lower for term in ["presentation", "slides", "ppt", "pptx"]):
            target_format = "pptx"
        elif any(term in desc_lower for term in ["pdf"]):
            target_format = "pdf"
        elif any(term in desc_lower for term in ["report", "essay", "document", "summary", "docx"]):
            target_format = "docx"

    outputs_dir = settings.outputs_dir
    outputs_dir.mkdir(parents=True, exist_ok=True)
    safe_title = "".join(c if c.isalnum() else "_" for c in title).strip("_") or "draft"

    # Generate content using LLM
    prompt = f"""
Write a comprehensive professional draft for the following assignment:
Title: {title}
Description: {description}
Requirements: {requirements}

Provide clean, well-structured content suitable for a professional submission document.
"""
    try:
        content = ask_llm(prompt, system="You are an expert academic writer and assignment author.")
    except Exception as e:  # noqa: BLE001
        print(f"[generator] LLM generation failed: {e}")
        state["status"] = "error"
        state["error"] = str(e)
        return state

    if target_format == "docx":
        from docx import Document
        doc = Document()
        doc.add_heading(title, 0)
        for paragraph in content.split("\n\n"):
            if paragraph.strip():
                doc.add_paragraph(paragraph.strip())
        file_path = outputs_dir / f"{safe_title}.docx"
        doc.save(str(file_path))
        state["generated_file_path"] = str(file_path)
        print(f"[generator] Generated DOCX draft at {file_path}")

    elif target_format == "pptx":
        from pptx import Presentation
        prs = Presentation()
        slide_layout = prs.slide_layouts[1] # Title and Content
        slide = prs.slides.add_slide(slide_layout)
        slide.shapes.title.text = title
        slide.placeholders[1].text = content[:1000]
        file_path = outputs_dir / f"{safe_title}.pptx"
        prs.save(str(file_path))
        state["generated_file_path"] = str(file_path)
        print(f"[generator] Generated PPTX draft at {file_path}")

    else: # PDF via reportlab
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
        file_path = outputs_dir / f"{safe_title}.pdf"
        c = canvas.Canvas(str(file_path), pagesize=letter)
        text_object = c.beginText(40, 750)
        text_object.setFont("Helvetica", 12)
        for line in content.split("\n"):
            if text_object.getY() < 50:
                c.drawText(text_object)
                c.showPage()
                text_object = c.beginText(40, 750)
                text_object.setFont("Helvetica", 12)
            text_object.textLine(line[:90])
        c.drawText(text_object)
        c.save()
        state["generated_file_path"] = str(file_path)
        print(f"[generator] Generated PDF draft at {file_path}")

    state["status"] = "pending"
    return state
