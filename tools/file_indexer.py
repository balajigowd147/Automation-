import json
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path.cwd()

SEARCH_DIRECTORIES = [
    PROJECT_ROOT / "outputs",
]

INDEX_FILE = PROJECT_ROOT / "file_index.json"

ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".txt",
    ".py",
    ".ipynb",
    ".pptx",
    ".xlsx",
    ".csv",
    ".png",
    ".jpg",
    ".jpeg",
    ".zip"
}


def build_file_index():

    indexed_files = []

    file_counter = 1

    for directory in SEARCH_DIRECTORIES:

        directory = Path(directory)

        print(f"\nSearching: {directory}")

        if not directory.exists():

            print("Directory does not exist. Skipping.")

            continue

        for file_path in directory.rglob("*"):

            # Ignore directories
            if not file_path.is_file():
                continue

            # Check file extension
            if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
                continue

            try:

                file_info = {
                    "id": f"file_{file_counter:03d}",

                    "name": file_path.name,

                    "path": str(
                        file_path.resolve()
                    ),

                    "extension": file_path.suffix.lower(),

                    "size": file_path.stat().st_size,

                    "modified": datetime.fromtimestamp(
                        file_path.stat().st_mtime
                    ).isoformat()
                }

                indexed_files.append(file_info)

                print(
                    f"Found: {file_path.name}"
                )

                file_counter += 1

            except OSError as error:

                print(
                    f"Could not read {file_path}: {error}"
                )

    with open(
        INDEX_FILE,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(
            indexed_files,
            file,
            indent=4,
            ensure_ascii=False
        )


    print(
        f"Files indexed: {len(indexed_files)}"
    )

    print(
        f"Index saved to: {INDEX_FILE}"
    )

    return indexed_files
