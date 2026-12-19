import asyncio
import pytest
from fastapi import HTTPException
from starlette.requests import Request

import main


def _req(headers):
    raw = [(k.lower().encode(), v.encode()) for k, v in headers.items()]
    return Request({"type": "http", "method": "GET", "path": "/", "headers": raw})


def _owner(headers):
    return asyncio.run(main.auth_user(_req(headers)))


GID = "123e4567-e89b-12d3-a456-426614174000"


def test_guest_header_yields_guest_owner():
    assert _owner({"X-Guest-Id": GID}) == f"guest:{GID}"


def test_missing_credentials_rejected():
    with pytest.raises(HTTPException) as e:
        _owner({})
    assert e.value.status_code == 401


def test_malformed_guest_id_rejected():
    for bad in ["not-a-uuid", "guest:abc", "123e4567-e89b-12d3-a456-42661417400Z", ""]:
        with pytest.raises(HTTPException):
            _owner({"X-Guest-Id": bad})


def test_invalid_bearer_never_falls_back_to_guest():
    with pytest.raises(HTTPException) as e:
        _owner({"Authorization": "Bearer abc.def.ghi", "X-Guest-Id": GID})
    assert e.value.status_code in (401, 503)
