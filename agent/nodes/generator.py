
from agent.state import ClassroomState
from config.settings import settings
from llm.client import ask_llm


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

    # Check if format/type requires manual work (e.g. jupyter notebook ipynb, leetcode, coding repo, etc.)
    manual_indicators = ["ipynb", "leetcode", "github", "repo", "online", "quiz", "exam", "website"]
    desc_lower = (title + " " + description).lower()
    for req in requirements:
        req_name = req.get("name", "") if isinstance(req, dict) else str(req)
        req_fmt = req.get("format", "") if isinstance(req, dict) else ""
        req_type = req.get("artifact_type", "") if isinstance(req, dict) else ""
        req_text = f"{req_name} {req_fmt} {req_type}".lower()
        if any(ind in req_text or ind in desc_lower for ind in manual_indicators):
            print(f"[generator] Assignment requires manual work or external site: {req_text}")
            state["status"] = "manual_required"
            return state

    # Determine requested format
    target_format = "docx"
    for req in requirements:
        fmt = (req.get("format", "") if isinstance(req, dict) else "").lower()
        if "pptx" in fmt or "presentation" in fmt:
            target_format = "pptx"
            break
        elif "pdf" in fmt:
            target_format = "pdf"
            break
        elif "docx" in fmt or "document" in fmt or "report" in fmt:
            target_format = "docx"
            break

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
        content = f"Draft for {title}\n\n{description}"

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
