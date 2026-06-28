"""In-memory record store (v1).

Holds the parsed profiles for the current session. Persistence to disk is
out of scope for v1 — records are transient by design (PII never written).
"""
from __future__ import annotations

from typing import Optional

from backend.services.datasnap.field_parser import DataProfile

_profiles: dict[str, DataProfile] = {}
_current_id: Optional[str] = None


def put_profile(profile: DataProfile, make_current: bool = True) -> None:
    global _current_id
    _profiles[profile.profile_id] = profile
    if make_current:
        _current_id = profile.profile_id


def get_profile(profile_id: str) -> Optional[DataProfile]:
    return _profiles.get(profile_id)


def get_current() -> Optional[DataProfile]:
    if _current_id is None:
        return None
    return _profiles.get(_current_id)


def list_profiles() -> list[DataProfile]:
    return list(_profiles.values())


def clear() -> None:
    global _current_id
    _profiles.clear()
    _current_id = None
