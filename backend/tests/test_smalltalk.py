"""Small talk gets a fixed reply without any API call; real questions are never caught."""
import pytest

from app import smalltalk
from tests.conftest import run


@pytest.mark.parametrize("message, reply", [
    ("hi", smalltalk.GREETING), ("Hello!", smalltalk.GREETING), ("hiii", smalltalk.GREETING),
    ("Hey there", smalltalk.GREETING), ("Good morning", smalltalk.GREETING), ("hello :)", smalltalk.GREETING),
    ("how are you?", smalltalk.HOW_ARE_YOU), ("Hi, how are you doing today?", smalltalk.HOW_ARE_YOU),
    ("thanks", smalltalk.THANKS), ("Thank you so much!", smalltalk.THANKS), ("thx", smalltalk.THANKS),
    ("ok thanks", smalltalk.THANKS), ("thanks for your help", smalltalk.THANKS),
    ("thanks, bye", smalltalk.THANKS_BYE), ("Bye", smalltalk.BYE), ("see you later", smalltalk.BYE),
    ("have a nice day", smalltalk.BYE), ("Who are you?", smalltalk.ABOUT), ("what can you do", smalltalk.ABOUT),
    ("help", smalltalk.ABOUT), ("ok", smalltalk.ACK), ("Got it", smalltalk.ACK), ("cool", smalltalk.ACK),
    ("good job", smalltalk.PRAISE), ("That was helpful", smalltalk.PRAISE),
])
def test_small_talk_replies(message, reply):
    assert smalltalk.reply_for(message) == reply


@pytest.mark.parametrize("message", [
    "hi, what is the hotel limit per night?", "thanks, and what about domestic trips?",
    "How many days of paid time off do full-time employees get?", "help me with my expense report deadline",
    "what is the policy on gifts", "ok so how many sick days do I get", "bye bye policy for travel bookings",
    "", "   ", "2027",
])
def test_real_questions_are_not_small_talk(message):
    assert smalltalk.reply_for(message) is None


def test_small_talk_never_calls_the_api_or_the_cache(api, store):
    text, done = run("Hello!")
    assert text == done["answer"] == smalltalk.GREETING
    assert api.calls == 0 and done["api_calls"] == 0 and done["sources"] == [] and done["smalltalk"]
    assert store[2].stats()["saved_answers"] == 0


def test_greeting_does_not_leak_into_the_next_question(api, store):
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": smalltalk.GREETING}]
    run("How many days of paid time off do full-time employees get?", history)
    _, again = run("How many days of paid time off do full-time employees get?")
    assert api.calls == 1 and again["cached"]["match"] == "exact"     # same cache key with or without "hi"
    assert all(m["content"] != "hi" for m in api.last_messages)


def test_without_smalltalk_keeps_real_conversation():
    history = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "Hello!"},
               {"role": "user", "content": "What is the per diem?"}, {"role": "assistant", "content": "$90 [1]."},
               {"role": "user", "content": "thanks"}, {"role": "assistant", "content": "You're welcome!"}]
    assert [m["content"] for m in smalltalk.without_smalltalk(history)] == ["What is the per diem?", "$90 [1]."]
