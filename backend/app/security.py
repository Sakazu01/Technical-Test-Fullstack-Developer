from collections import OrderedDict, deque
from math import ceil
from threading import Lock
from time import monotonic

from app.errors import ApiError


class RequestLimit:
    """Sliding window for the single API process used by Docker Compose."""

    def __init__(self, per_minute: int):
        self.limit = per_minute
        self.history: OrderedDict[str, deque[float]] = OrderedDict()
        self.lock = Lock()

    def check(self, key: str) -> None:
        with self.lock:
            now = monotonic()
            attempts = self.history.setdefault(key, deque())
            self.history.move_to_end(key)
            if len(self.history) > 4096:
                self.history.popitem(last=False)
            while attempts and attempts[0] <= now - 60:
                attempts.popleft()
            if len(attempts) >= self.limit:
                retry = ceil(attempts[0] + 60 - now)
                raise ApiError(
                    429,
                    "rate_limited",
                    "Terlalu banyak permintaan. Coba lagi sebentar.",
                    headers={"Retry-After": str(retry)},
                )
            attempts.append(now)
