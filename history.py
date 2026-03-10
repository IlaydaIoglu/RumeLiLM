"""
Event logging for RumeLiLM - Local JSON storage
"""
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Local history file
HISTORY_FILE = Path(__file__).parent / "data" / "history.json"
HISTORY_FILE.parent.mkdir(parents=True, exist_ok=True)

# Initialize history file if it doesn't exist
if not HISTORY_FILE.exists():
    HISTORY_FILE.write_text("[]")

print(f"[History Module] Loaded with local file: {HISTORY_FILE}")


def _load_history() -> list:
    """Load history from JSON file"""
    try:
        return json.loads(HISTORY_FILE.read_text())
    except Exception as e:
        print(f"[History] Failed to load history: {e}")
        return []


def _save_history(events: list) -> None:
    """Save history to JSON file"""
    try:
        HISTORY_FILE.write_text(json.dumps(events, indent=2))
    except Exception as e:
        print(f"[History] Failed to save history: {e}")


def log_event(
    user_id: str,
    action: str,
    command: str,
    file_id: Optional[str] = None,
    status: str = "ok",
    summary: str = "",
    meta: Optional[dict] = None,
    error_message: Optional[str] = None,
    latency_ms: Optional[int] = None,
):
    """
    Log event to local JSON file.
    
    Args:
        user_id: User ID
        action: Action type (e.g., "upload", "chat", "confirm", "undo")
        command: User command or action detail
        file_id: Excel file ID (optional)
        status: Action status ("ok", "error", "pending")
        summary: Action summary
        meta: Additional metadata (dict)
        error_message: Error message (if any)
        latency_ms: Action duration (milliseconds)
    """
    # user_id check - skip if None
    if not user_id:
        print(f"[History] ERROR: log_event called with user_id=None, skipping (action={action})")
        return
    
    print("=" * 80)
    print(f"HISTORY CALLED: action={action}, user_id={user_id}, status={status}")
    print("=" * 80)
    
    try:
        # UTC timestamp with milliseconds and Z suffix
        ts = datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
        
        # Unique job ID
        job_id = str(uuid.uuid4())
        
        # Item builder
        item = {
            "user_id": user_id,
            "ts": ts,
            "job_id": job_id,
            "action": action,
            "command": command,
            "status": status,
            "summary": summary,
        }
        
        # Optional fields
        if file_id:
            item["file_id"] = file_id
        
        if meta:
            item["meta"] = meta
        
        if error_message:
            item["error_message"] = error_message
        
        if latency_ms is not None:
            item["latency_ms"] = latency_ms
        
        print(f"HISTORY WRITE: {item}")
        
        # Load existing history and append new event
        events = _load_history()
        events.append(item)
        
        # Keep only last 1000 events (to prevent file from growing too large)
        if len(events) > 1000:
            events = events[-1000:]
        
        _save_history(events)
        
        print(f"[History] ✅ Successfully logged event: action={action}, user_id={user_id}, status={status}")
        
    except Exception as e:
        # Logging error should be swallowed
        print(f"HISTORY ERROR: {str(e)}")
        print(f"[History] Failed to log event: {e}")
        import traceback
        traceback.print_exc()


def get_user_history(user_id: str, limit: int = 50):
    """
    Get user's event history from local JSON file.
    
    Args:
        user_id: User ID
        limit: Maximum number of records (default: 50)
    
    Returns:
        List of events (most recent first)
    """
    try:
        events = _load_history()
        
        # Filter by user_id
        user_events = [e for e in events if e.get("user_id") == user_id]
        
        # Sort by timestamp (descending - most recent first)
        user_events.sort(key=lambda x: x.get("ts", ""), reverse=True)
        
        # Return limited results
        return user_events[:limit]
        
    except Exception as e:
        print(f"[History] Failed to query events: {e}")
        return []

