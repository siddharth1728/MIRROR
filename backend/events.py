from typing import List, Optional

try:
    from backend.models import Event
except ImportError:
    from models import Event

# In-memory list of recorded events
_events: List[Event] = []


def record_event(type: str, message: str, service: Optional[str] = None) -> Event:
    """Creates a new event, stores it in-memory, and returns it."""
    event = Event(type=type, message=message, service=service)
    _events.append(event)
    return event


def get_all_events(limit: int = 50) -> List[Event]:
    """Returns the most recent events in reverse chronological order (newest first)."""
    return list(reversed(_events[-limit:]))


def clear_events() -> None:
    """Clears all stored events (useful for resetting/testing)."""
    _events.clear()
