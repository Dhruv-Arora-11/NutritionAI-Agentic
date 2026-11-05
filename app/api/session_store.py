from typing import Dict, Any
import threading

_store: Dict[str, Dict[str, Any]] = {}
_lock = threading.Lock()


def get_session(session_id: str) -> Dict[str, Any]:
    with _lock:
        return dict(_store.get(session_id, {}))


def update_session(session_id: str, updates: Dict[str, Any]):
    with _lock:
        if session_id not in _store:
            _store[session_id] = {}
        filtered = {k: v for k, v in updates.items() if v is not None}
        _store[session_id].update(filtered)


def clear_session(session_id: str):
    with _lock:
        _store.pop(session_id, None)
