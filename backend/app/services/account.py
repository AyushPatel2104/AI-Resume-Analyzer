from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import Analysis, Resume, User
from app.services.auth import hash_password, validate_password_strength, verify_password
from app.services.storage_provider import get_storage_provider


def update_user_profile(db: Session, user: User, full_name: str | None) -> User:
    user.full_name = full_name.strip() if full_name and full_name.strip() else None
    db.add(user)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not update profile.") from exc
    db.refresh(user)
    return user


def change_user_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    if not user.password_hash or not verify_password(current_password, user.password_hash):
        raise HTTPException(status_code=401, detail="Current password is incorrect.")
    if current_password == new_password:
        raise HTTPException(status_code=422, detail="New password must be different from the current password.")
    validate_password_strength(new_password)
    user.password_hash = hash_password(new_password)
    db.add(user)
    try:
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not change password.") from exc


def delete_user_account(db: Session, settings: Settings, user: User, password: str) -> None:
    """Remove account after password confirmation.

    Not atomic across storage and the database: resume blobs are deleted first.
    If a storage delete fails, the user row is left intact (503), but files for
    resumes already processed may already be removed. If storage succeeds and
    the database commit fails, rows can remain while stored files are gone.
    A later retry often completes cleanup but is not guaranteed without a
    dedicated recovery mechanism.

    Analyses are removed in a separate step before deleting the user because the
    ORM ``User.analyses`` relationship has no delete cascade; otherwise SQLite
    would attempt invalid NULL updates on required ``analyses.resume_id`` /
    ``analyses.job_id`` columns.
    """
    if not user.password_hash or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Password confirmation is incorrect.")
    storage = get_storage_provider(settings)
    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    for resume in resumes:
        if resume.stored_path:
            removed = storage.delete(settings, resume.stored_path, owner_user_id=user.id)
            if not removed:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Could not delete stored resume files. Account was not removed.",
                )
    db.query(Analysis).filter(Analysis.user_id == user.id).delete(synchronize_session=False)
    try:
        db.delete(user)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail="Could not remove account.") from exc