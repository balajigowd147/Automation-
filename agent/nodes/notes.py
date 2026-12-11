from pathlib import Path

from googleapiclient.http import MediaFileUpload

from agent.state import ClassroomState
from artifacts.file_reader import read_file
from classroom.api import get_classroom_service, get_drive_service
from classroom.downloader import download_drive_file
from config.settings import settings
from qwen_summarizer import summarize_document


def notes_node(state: ClassroomState) -> ClassroomState:
    title = state.get("title", "study_material")
    description = state.get("description", "")
    alternate_link = state.get("alternate_link", "")
    
    print(f"[notes] Processing study material: {title}")

    # Try downloading if there's a drive file id or item id
    downloaded_path = None
    try:
        service = get_classroom_service()
        # If file_id is provided in state or description
        file_id = state.get("item_id")
        if file_id:
            downloaded_path = download_drive_file(service, file_id, f"{title}.pdf")
    except Exception as err:  # noqa: BLE001
        print(f"[notes] Classroom download failed or skipped: {err}")

    text_content = description
    if downloaded_path and Path(downloaded_path).exists():
        try:
            text_content = read_file(downloaded_path, max_chars=10000)
        except Exception as e:  # noqa: BLE001
            print(f"[notes] Failed to extract text from downloaded file: {e}")

    # Summarize document
    summary = summarize_document(text_content)

    # Save Markdown notes to outputs/notes/
    notes_dir = settings.outputs_dir / "notes"
    notes_dir.mkdir(parents=True, exist_ok=True)
    safe_title = "".join(c if c.isalnum() else "_" for c in title).strip("_") or "notes"
    notes_path = notes_dir / f"{safe_title}.md"
    
    markdown_content = f"# Study Notes: {title}\n\n## Overview\n{alternate_link}\n\n## Summary\n{summary}\n"
    notes_path.write_text(markdown_content, encoding="utf-8")
    state["summary_path"] = str(notes_path)
    print(f"[notes] Saved Markdown notes to {notes_path}")

    # Upload to dedicated Google Drive folder "Classroom Study Notes"
    try:
        drive_service = get_drive_service()
        # Find or create folder "Classroom Study Notes"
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

        # Upload markdown file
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

    state["status"] = "completed"
    return state
