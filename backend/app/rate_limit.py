"""Bounded single-process request throttling. Use an edge/shared limiter for multi-worker hosting."""
from collections import deque
from threading import Lock
from time import monotonic
from math import ceil

class LoginLimiter:
    def __init__(self, per_client=10, total=120, window=60):
        self.per_client = per_client
        self.total = total
        self.window = window
        self.events = deque()
        self.counts = {}
        self.lock = Lock()

    def retry_after(self, key):
        with self.lock:
            now = monotonic()
            while self.events and self.events[0][0] <= now - self.window:
                _, old = self.events.popleft()
                self.counts[old] -= 1
                if not self.counts[old]:
                    del self.counts[old]
            if len(self.events) >= self.total or self.counts.get(key, 0) >= self.per_client:
                return max(1, ceil(self.window - (now - self.events[0][0])))
            self.events.append((now, key))
            self.counts[key] = self.counts.get(key, 0) + 1
            return 0

login_limiter = LoginLimiter()
