import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.services.guardrails import (
    GuardrailError,
    RateLimiter,
    RateLimitExceeded,
    clean_user_text,
)


def expect_error(error_type, func, *args):
    try:
        func(*args)
    except error_type as error:
        return error
    raise AssertionError(f"{error_type.__name__} was not raised")


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


# --- Почистване на текст ---
assert clean_user_text("  Отивам   на\nработа  ") == "Отивам на работа"
assert clean_user_text("hello\x00world") == "helloworld"
assert len(clean_user_text("a" * 300)) == 300
print("Text cleaning: OK")

expect_error(GuardrailError, clean_user_text, "   ")
expect_error(GuardrailError, clean_user_text, "a" * 301)
expect_error(GuardrailError, clean_user_text, None)
print("Invalid text rejected: OK")

# --- Ограничаване на заявките (с фалшиво време) ---
clock = FakeClock()
limiter = RateLimiter(max_requests=3, window_seconds=60, clock=clock)

for _ in range(3):
    limiter.check("anna")

error = expect_error(RateLimitExceeded, limiter.check, "anna")
assert error.retry_after == 60.0
print("4th request blocked:", error)

clock.now = 30
error = expect_error(RateLimitExceeded, limiter.check, "anna")
assert error.retry_after == 30.0
print("Still blocked after 30 s:", error)

limiter.check("boris")
print("Other user is not affected: OK")

clock.now = 60
limiter.check("anna")
print("Allowed again after the window: OK")

print("Guardrails work!")