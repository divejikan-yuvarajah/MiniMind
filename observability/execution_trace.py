"""Bounded public events, without provider content or hidden reasoning."""

import json
import math
import re
from datetime import datetime, timezone
from uuid import uuid4
from pydantic import BaseModel, Field


def sanitize(value, secret="", depth=0):
    if depth > 8:
        return "[nested details omitted]"
    if isinstance(value, dict):
        return {sanitize(str(key), secret)[:100]:
                ("[redacted]" if any(word in str(key).lower() for word in
                 ("secret", "token", "password", "api_key", "signature")) else sanitize(item, secret, depth + 1))
                for key, item in list(value.items())[:30]}
    if isinstance(value, (list, tuple)):
        return [sanitize(item, secret, depth + 1) for item in value[:100]]
    if isinstance(value, float) and not math.isfinite(value):
        return "[non-finite]"
    if isinstance(value, str):
        text = value.replace(secret, "[redacted]") if secret else value
        return re.sub(r"AIza[\w-]+", "[redacted]", text)[:1000]
    return value


class ExecutionEvent(BaseModel):
    event_id: str = Field(default_factory=lambda: str(uuid4()))
    run_id: str
    sequence: int
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    elapsed_ms: float
    event_type: str
    iteration: int
    status: str
    tool_name: str | None = None
    call_id: str | None = None
    data: dict | None = None


def bounded_data(data, secret):
    cleaned = sanitize(data, secret)
    if len(json.dumps(cleaned, ensure_ascii=False)) > 8000:
        return {"summary": "Details omitted because event data exceeds 8,000 characters."}
    return cleaned
