import os
from urllib.parse import urlsplit


def frontend_origin() -> str:
    """Accept an explicit loopback frontend origin, never a wildcard."""
    origin = os.getenv("ECOHOME_FRONTEND_ORIGIN", "http://localhost:5173").rstrip("/")
    parsed = urlsplit(origin)
    if (
        parsed.scheme != "http"
        or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parsed.port != 5173
        or parsed.path
        or parsed.query
        or parsed.fragment
        or parsed.username is not None
        or parsed.password is not None
    ):
        raise ValueError("ECOHOME_FRONTEND_ORIGIN must be an HTTP loopback origin on port 5173")
    return origin
