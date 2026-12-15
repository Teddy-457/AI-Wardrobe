"""Защити: проверка на свободен текст и ограничаване на заявките."""

import re
import time
from collections import defaultdict, deque

MAX_TEXT_LENGTH = 300
MAX_REQUESTS = 10
WINDOW_SECONDS = 60

# Управляващи символи, без табулация и нов ред (тях ги обработва split() по-долу)
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class GuardrailError(ValueError):
    """Входният текст е невалиден (празен или твърде дълъг)."""


class RateLimitExceeded(RuntimeError):
    """Твърде много заявки за кратко време."""

    def __init__(self, retry_after):
        super().__init__(
            f"Too many requests. Try again in {retry_after:.0f} seconds."
        )
        self.retry_after = retry_after


def clean_user_text(text, max_length=MAX_TEXT_LENGTH):
    """Почиства свободния текст от потребителя и проверява дължината му."""
    if not isinstance(text, str):
        raise GuardrailError("Text must be a string.")

    text = CONTROL_CHARS.sub("", text)
    # Свива всички интервали, табулации и нови редове до единични интервали
    text = " ".join(text.split())

    if not text:
        raise GuardrailError("Text is empty.")

    if len(text) > max_length:
        raise GuardrailError(
            f"Text is too long (max {max_length} characters)."
        )

    return text


class RateLimiter:
    """Позволява най-много max_requests заявки на потребител за window_seconds."""

    def __init__(
        self,
        max_requests=MAX_REQUESTS,
        window_seconds=WINDOW_SECONDS,
        clock=time.monotonic,
    ):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._clock = clock
        self._requests = defaultdict(deque)

    def check(self, user_id):
        """Записва заявка или хвърля RateLimitExceeded, ако лимитът е изчерпан."""
        now = self._clock()
        requests = self._requests[user_id]

        # Махаме заявките, които са извън прозореца
        while requests and now - requests[0] >= self.window_seconds:
            requests.popleft()

        if len(requests) >= self.max_requests:
            retry_after = self.window_seconds - (now - requests[0])
            raise RateLimitExceeded(retry_after)

        requests.append(now)