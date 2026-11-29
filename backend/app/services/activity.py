from sqlalchemy.orm import Session

from app.models import ActivityLog


def log_activity(db: Session, user_id: int, action: str, details: str | None = None) -> None:
    """Ajoute une ligne au journal d'activité (traçabilité de l'agent).
    Le commit est fait par l'appelant."""
    db.add(ActivityLog(user_id=user_id, action=action, details=details))
