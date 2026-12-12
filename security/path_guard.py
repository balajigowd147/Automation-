from pathlib import Path

from config.settings import settings


class PathSecurityError(ValueError):
    """Raised when a file path violates security policies."""



BLOCKED_FILENAMES = {
    "credentials.json",
    "token.json",
    ".env",
    "settings.py",
}


def validate_safe_path(file_path: str | Path) -> Path:
    """
    Validate that a file path is safe:
    1. Resolves and canonicalizes path.
    2. Checks that it is not a symlink.
    3. Checks that it is not in BLOCKED_FILENAMES.
    4. Ensures it is within approved ARTIFACT_ROOTS or outputs/.
    """
    path = Path(file_path).resolve()

    # Check symlink
    if path.is_symlink():
        raise PathSecurityError(f"Symlinks are strictly prohibited: {path}")

    # Check blocked filenames
    if path.name.lower() in BLOCKED_FILENAMES or path.name.startswith(".env"):
        raise PathSecurityError(f"Access to sensitive file is blocked: {path.name}")

    # Check allowed roots (artifact_roots or outputs_dir)
    roots = settings.artifact_roots
    if isinstance(roots, str):
        roots = [Path(p.strip()) for p in roots.split(",") if p.strip()]
    allowed_roots = list(roots) + [
        settings.outputs_dir,
        settings.project_root / "data",
    ]

    is_allowed = False
    for root in allowed_roots:
        resolved_root = Path(root).resolve()
        try:
            path.relative_to(resolved_root)
            is_allowed = True
            break
        except ValueError:
            continue

    if not is_allowed:
        try:
            path.relative_to(settings.project_root.resolve())
            relative = path.relative_to(settings.project_root.resolve())
            parts = relative.parts
            safe_top_dirs = {"data", "outputs", "downloads", "classroom_materials"}
            if parts and parts[0] in safe_top_dirs:
                is_allowed = True
        except ValueError:
            pass

    if not is_allowed:
        raise PathSecurityError(
            f"Path is outside approved ARTIFACT_ROOTS or outputs/: {path}"
        )

    return path
