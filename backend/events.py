import time
import uuid
from typing import List, Optional
from sqlalchemy.orm import Session

try:
    from backend.models import Event
    from backend.db_models import EventModel
    from backend.logger import logger
except ImportError:
    from models import Event
    from db_models import EventModel
    from logger import logger

def record_event(db: Session, type: str, message: str, service: Optional[str] = None) -> Event:
    """Creates a new event, stores it in SQLite, logs it, and returns it."""
    evt_id = f"evt-{uuid.uuid4().hex[:8]}"
    db_event = EventModel(
        id=evt_id,
        type=type,
        message=message,
        timestamp=time.time(),
        service=service
    )
    db.add(db_event)
    db.commit()
    db.refresh(db_event)
    
    logger.info("Event recorded [event_id=%s, type=%s, service=%s]: %s", evt_id, type, service or "system", message)
    return Event.model_validate(db_event)

def get_all_events(db: Session, limit: int = 50) -> List[Event]:
    """Returns the most recent events in reverse chronological order (newest first)."""
    db_events = db.query(EventModel).order_by(EventModel.timestamp.desc()).limit(limit).all()
    return [Event.model_validate(e) for e in db_events]

def clear_events(db: Session) -> None:
    """Clears all stored events (useful for resetting/testing)."""
    db.query(EventModel).delete()
    db.commit()
    logger.debug("All events cleared from database")
