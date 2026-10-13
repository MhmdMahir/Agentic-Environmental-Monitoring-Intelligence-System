"""Retry Gemini calls that fail for reasons that go away: overload (500/503/504) and per-minute limits (429)."""

import re
import time

# ponytail: matches the status code in the error text, because the Google SDK raises different exception
# classes per layer. A stray "500" in an unrelated message would be retried too; harmless, just slower.
_TRANSIENT = re.compile(r"\b(429|500|503|504)\b")
_HINT = re.compile(r"retry in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", re.I)  # "Please retry in 7h36m37.3s"


def wait_for(error: Exception, attempt: int) -> float | None:
    """Seconds to wait before retrying after `error` (attempt counts from 0), or None if retrying is pointless."""
    msg = str(error)
    if not _TRANSIENT.search(msg):
        return None
    hint = _HINT.search(msg)
    if hint and any(hint.groups()):
        hours, minutes, seconds = (float(g or 0) for g in hint.groups())
        wait = hours * 3600 + minutes * 60 + seconds
        return wait + 1 if wait <= 60 else None  # a long hint means a daily quota: waiting won't help
    return min(2 ** (attempt + 1), 30)  # 2, 4, 8, 16, 30, 30...


def with_retry(fn, tries: int = 5, sleep=time.sleep):
    for attempt in range(tries):
        try:
            return fn()
        except Exception as e:
            wait = wait_for(e, attempt)
            if wait is None or attempt == tries - 1:
                raise
            sleep(wait)
