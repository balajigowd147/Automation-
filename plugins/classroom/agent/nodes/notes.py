from pathlib import Path

from googleapiclient.http import MediaFileUpload

from artifacts.file_reader import read_file
from artifacts.registry import ArtifactRegistry
from config.settings import settings
from plugins.classroom.agent.state import ClassroomState
from plugins.classroom.api import get_drive_service
from plugins.classroom.downloader import download_drive_file
from plugins.classroom.qwen_summarizer import clean_markdown_output, summarize_document


def notes_node(state: ClassroomState) -> ClassroomState:
    title = state.get("title", "study_material")
    description = state.get("description", "")
    file_name = state.get("file_name", "")
    alternate_link = state.get("alternate_link", "")
    file_id = state.get("item_id", "")
    course_id = state.get("course_id", "")

    print(f"[notes] Processing study material: {title} (file_name: {file_name}, file_id: {file_id})")

    # Check if target markdown summary already exists in outputs/notes/
    notes_dir = settings.outputs_dir / "notes"
    notes_dir.mkdir(parents=True, exist_ok=True)
    safe_title = "".join(c if c.isalnum() else "_" for c in title).strip("_") or "notes"
    notes_path = notes_dir / f"{safe_title}.md"

    if notes_path.exists():
        print(f"[notes] Markdown summary already exists at {notes_path}. Skipping summarizing.")
        state["summary_path"] = str(notes_path)
        state["status"] = "completed"
        if file_id:
            registry = ArtifactRegistry()
            registry.mark_material_seen(file_id, course_id, title)
            registry.close()
        return state

    # If file_name has no extension or is missing, inspect Drive metadata
    if not file_name or Path(file_name).suffix == "":
        if file_id:
            try:
                drive_service = get_drive_service()
                meta = drive_service.files().get(fileId=file_id, fields='name,mimeType').execute()
                remote_name = meta.get('name', '')
                mime_type = meta.get('mimeType', '')
                if remote_name and Path(remote_name).suffix:
                    file_name = remote_name
                elif mime_type:
                    if 'presentation' in mime_type or 'slides' in mime_type:
                        file_name = f"{safe_title}.pptx"
                    elif 'wordprocessing' in mime_type or 'document' in mime_type:
                        file_name = f"{safe_title}.docx"
                    elif 'pdf' in mime_type:
                        file_name = f"{safe_title}.pdf"
            except Exception as err:  # noqa: BLE001
                print(f"[notes] Could not fetch Drive metadata: {err}")
        
        if not file_name or Path(file_name).suffix == "":
            file_name = f"{safe_title}.pdf"

    # Try downloading
    downloaded_path = None
    try:
        drive_service = get_drive_service()
        if file_id:
            downloaded_path = download_drive_file(drive_service, file_id, file_name)
    except Exception as err:  # noqa: BLE001
        print(f"[notes] Drive download failed or skipped: {err}")

    # Inspect magic bytes if file has no extension
    if downloaded_path and Path(downloaded_path).exists() and Path(downloaded_path).suffix == "":
        try:
            with open(downloaded_path, "rb") as f:
                header = f.read(10)
            if header.startswith(b"%PDF"):
                new_path = downloaded_path.with_suffix(".pdf")
                downloaded_path.rename(new_path)
                downloaded_path = new_path
            elif header.startswith(b"PK\x03\x04"):
                ext = ".docx" if "docx" in file_name.lower() or "doc" in file_name.lower() else ".pptx"
                new_path = downloaded_path.with_suffix(ext)
                downloaded_path.rename(new_path)
                downloaded_path = new_path
        except Exception as e:  # noqa: BLE001
            print(f"[notes] Magic byte inspection failed: {e}")

    text_content = description
    if downloaded_path and Path(downloaded_path).exists():
        try:
            extracted_text = read_file(downloaded_path, max_chars=None)
            if extracted_text and extracted_text.strip():
                text_content = extracted_text
        except Exception as e:  # noqa: BLE001
            print(f"[notes] Failed to extract text from downloaded file: {e}")

    # Summarize document
    summary = summarize_document(text_content)

    # Save Markdown notes to outputs/notes/
    raw_markdown = f"# Study Notes: {title}\n\n## Overview\n{alternate_link}\n\n## Summary\n{summary}"
    markdown_content = clean_markdown_output(raw_markdown) + "\n"
    notes_path.write_text(markdown_content, encoding="utf-8")
    state["summary_path"] = str(notes_path)
    print(f"[notes] Saved Markdown notes to {notes_path}")

    # Upload to dedicated Google Drive folder "Classroom Study Notes"
    try:
        drive_service = get_drive_service()
        folder_query = "mimeType = 'application/vnd.google-apps.folder' and name = 'Classroom Study Notes' and trashed = false"
        folders_result = drive_service.files().list(q=folder_query, spaces='drive', fields='files(id, name)').execute()
        folders = folders_result.get('files', [])
        
        if folders:
            folder_id = folders[0]['id']
        else:
            folder_metadata = {
                'name': 'Classroom Study Notes',
                'mimeType': 'application/vnd.google-apps.folder'
            }
            folder = drive_service.files().create(body=folder_metadata, fields='id').execute()
            folder_id = folder.get('id')

        file_metadata = {
            'name': f"{safe_title}.md",
            'parents': [folder_id]
        }
        media = MediaFileUpload(str(notes_path), mimetype='text/markdown')
        drive_file = drive_service.files().create(body=file_metadata, media_body=media, fields='id').execute()
        state["drive_file_id"] = drive_file.get('id')
        print(f"[notes] Uploaded notes to Google Drive folder ID: {folder_id}, File ID: {state['drive_file_id']}")
    except Exception as err:  # noqa: BLE001
        print(f"[notes] Google Drive upload failed or skipped: {err}")

    if file_id:
        registry = ArtifactRegistry()
        registry.mark_material_seen(file_id, course_id, title)
        registry.close()

    state["status"] = "completed"
    return state
