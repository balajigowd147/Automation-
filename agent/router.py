from artifacts.discovery import register_agent_file
from artifacts.file_reader import read_file
from artifacts.matcher import match_artifact
from artifacts.registry import ArtifactRegistry
from classroom.api import (
    get_classroom_service,
    get_drive_service,
    get_submission_status,
)
from classroom.downloader import download_drive_file
from qwen_summarizer import summarize_document


class ClassroomRouter:

    def __init__(self):

        self.drive_service = get_drive_service()
        self.classroom_service = get_classroom_service()
        self.registry = ArtifactRegistry()


    def route(self, item):
        item_type = item.get("type")

        print("Type:", item_type)

        if item_type == "study_material":
            return self.process_study_material(item)

        elif item_type == "assignment":
            return self.process_assignment(item)

        else:
            print(f"Unknown Classroom item type: {item_type}")
            return None


    def process_study_material(self, item):


        file_id = item.get("file_id")
        file_name = item.get("file_name")
        course_name = item.get(
            "_course_name",
            "Unknown Course",
        )

        print("Course:", course_name)
        print("File:", file_name)
        print("Drive File ID:", file_id)

        if not file_id or not file_name:
            print("[router] Missing file information.")
            return None

        print("\n[router] Downloading study material...")

        downloaded_path = download_drive_file(
            self.drive_service,
            file_id,
            file_name,
        )

        if not downloaded_path:
            print("[router] Download failed.")
            return None

        print(
            "[router] Downloaded:",
            downloaded_path,
        )

        print("\n[router] Registering downloaded artifact...")

        artifact_id = register_agent_file(
            self.registry,
            downloaded_path,
            artifact_type="study_material",
            downloaded=True,
        )

        print(
            "[router] Artifact ID:",
            artifact_id,
        )

        print("\n[router] Extracting document text...")

        text = read_file(
            downloaded_path,
            max_chars=None,
        )

        if not text:
            print("[router] No text extracted.")
            return None

        print(
            "[router] Extracted characters:",
            len(text),
        )

        print("\n[router] Sending material to Qwen...")

        summary = summarize_document(text)

        print("\n[router] Summary generated successfully.")

        return {
            "type": "study_material",
            "file_name": file_name,
            "file_id": file_id,
            "path": str(downloaded_path),
            "artifact_id": artifact_id,
            "summary": summary,
        }

    def process_assignment(self, item):

        course_name = item.get(
            "_course_name",
            "Unknown Course",
        )

        course_id = item.get("_course_id")

        title = item.get("title")
        assignment_id = item.get("id")
        description = item.get(
            "description",
            "",
        )

        print("Course:", course_name)
        print("Course ID:", course_id)
        print("Title:", title)
        print("Assignment ID:", assignment_id)


        print("\n[router] Checking submission status...")

        if not course_id or not assignment_id:
            print(
                "[router] Missing course ID or assignment ID."
            )

            return {
                "type": "assignment",
                "assignment_id": assignment_id,
                "title": title,
                "status": "missing_assignment_information",
                "artifact": None,
            }

        submission_status = get_submission_status(
            self.classroom_service,
            course_id,
            assignment_id,
        )

        print(
            "[router] Submission status:",
            submission_status,
        )

        if submission_status == "TURNED_IN":

            print(
                "[router] This assignment has already been "
                "turned in."
            )

            print(
                "[router] Skipping artifact matching."
            )

            print(
                "[router] Skipping Playwright."
            )

            return {
                "type": "assignment",
                "assignment_id": assignment_id,
                "title": title,
                "status": "already_submitted",
                "submission_status": submission_status,
                "artifact": None,
            }

        print("\n[router] Assignment is not turned in.")

        requirement = {
            "name": title,
            "evidence": description,
            "artifact_type": "unknown",
        }

        print("\n[router] Artifact requirement:")
        print("    Name:", requirement["name"])
        print("    Evidence:", requirement["evidence"])
        print("    Artifact type:", requirement["artifact_type"])

        print("\n[router] Searching for matching artifact...")

        match = match_artifact(
            requirement,
            self.registry,
        )

        if not match:

            print("\n[router] No suitable artifact found.")

            return {
                "type": "assignment",
                "assignment_id": assignment_id,
                "title": title,
                "status": "no_artifact_match",
                "submission_status": submission_status,
                "artifact": None,
            }

        artifact = match["artifact"]

        print("Artifact ID:", artifact["id"])
        print("File:", artifact["name"])
        print("Type:", artifact["artifact_type"])
        print("Path:", artifact["path"])
        print("Confidence:", match["confidence"])
        print("Reason:", match["reason"])

        return {
            "type": "assignment",
            "assignment_id": assignment_id,
            "title": title,
            "status": "ready_for_submission",
            "submission_status": submission_status,
            "artifact": {
                "id": artifact["id"],
                "name": artifact["name"],
                "path": artifact["path"],
                "artifact_type": artifact["artifact_type"],
            },
            "confidence": match["confidence"],
            "reason": match["reason"],
        }