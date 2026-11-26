from typing import Protocol

from app.config import Settings


class StorageProvider(Protocol):
    """Provider-agnostic object storage (local disk in dev; Supabase in production)."""

    def save_bytes(
        self,
        settings: Settings,
        data: bytes,
        original_filename: str,
        *,
        owner_user_id: str,
        object_id: str,
    ) -> str | None: ...

    def read_bytes(self, settings: Settings, stored_path: str, *, owner_user_id: str) -> bytes | None: ...

    def delete(
        self,
        settings: Settings,
        stored_path: str | None,
        *,
        owner_user_id: str | None = None,
    ) -> bool: ...


def get_storage_provider(settings: Settings) -> StorageProvider:
    backend = (settings.storage_backend or "local").strip().lower()
    if backend == "local":
        from app.services.file_storage import LocalFileStorage

        return LocalFileStorage()
    if backend == "supabase":
        from app.services.supabase_storage import SupabaseStorage, validate_supabase_settings

        validate_supabase_settings(settings)
        return SupabaseStorage()
    raise RuntimeError(
        f"Unsupported STORAGE_BACKEND={backend!r}. Use 'local' for development or 'supabase' for durable storage."
    )