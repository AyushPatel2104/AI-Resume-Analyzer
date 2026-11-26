import uuid
from pathlib import Path

from app.config import Settings


class LocalFileStorage:
    """Local filesystem storage — default for development and tests."""

    def save_bytes(
        self,
        settings: Settings,
        data: bytes,
        original_filename: str,
        *,
        owner_user_id: str,
        object_id: str,
    ) -> str | None:
        del owner_user_id, object_id  # not used for legacy flat local layout
        if ".." in original_filename or "/" in original_filename or "\\" in original_filename:
            return None
        safe_filename = Path(original_filename).name
        if not safe_filename or safe_filename in {".", ".."}:
            return None

        upload_dir = Path(settings.upload_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        upload_root = upload_dir.resolve()
        file_id = str(uuid.uuid4())
        dest_path = (upload_root / f"{file_id}_{safe_filename}").resolve()
        try:
            dest_path.relative_to(upload_root)
        except ValueError:
            return None
        try:
            dest_path.write_bytes(data)
        except OSError:
            return None
        return str(dest_path)

    def read_bytes(self, settings: Settings, stored_path: str, *, owner_user_id: str) -> bytes | None:
        del owner_user_id
        if not stored_path:
            return None
        if stored_path.startswith("supabase:"):
            return None
        try:
            path = Path(stored_path).resolve()
        except OSError:
            return None
        upload_root = Path(settings.upload_dir).resolve()
        try:
            path.relative_to(upload_root)
        except ValueError:
            return None
        if not path.is_file():
            return None
        try:
            return path.read_bytes()
        except OSError:
            return None

    def delete(
        self,
        settings: Settings,
        stored_path: str | None,
        *,
        owner_user_id: str | None = None,
    ) -> bool:
        del settings, owner_user_id
        if not stored_path:
            return True
        if stored_path.startswith("supabase:"):
            return False
        try:
            path = Path(stored_path)
            if path.is_file():
                path.unlink()
            return True
        except OSError:
            return False


local_file_storage = LocalFileStorage()