"""Fixed replies for small talk ("hi", "thanks", "bye", ...), answered without the API.

A message counts as small talk only when the WHOLE message is small talk. "hi, what is the
hotel limit?" is a real question and goes through the normal pipeline.
"""
import re

_GREET = r"(?:hi+|hello+|hey+|hii+|helo|hiya|howdy|yo|greetings|namaste|good (?:morning|afternoon|evening|day))"
_TO = r"(?: there| bot| docs ?chat ?bot| team| all| everyone| friend| buddy)?"
_HOWRU = r"(?:how are (?:you|u)(?: doing)?|how r u|how is it going|how's it going|hows it going|what's up|whats up|sup)(?: today)?"
_THANKS = (r"(?:(?:ok(?:ay)?|great|cool|perfect|nice|awesome) )?"
           r"(?:thanks+|thank (?:you|u)|thx|ty|tysm|many thanks|much appreciated|(?:i )?appreciate (?:it|that))"
           r"(?: (?:so|very) much| a lot| again| for (?:your|the) help| for helping(?: me)?)?")
_BYE = (r"(?:(?:ok(?:ay)?|alright) )?(?:bye+|goodbye|good bye|see (?:you|ya)(?: later| soon)?|cya|take care|"
        r"good night|have a (?:nice|good|great) day)")

GREETING = "Hello! How can I help you today? Ask me anything about the company's policies, such as leave, travel, benefits or IT security."
HOW_ARE_YOU = "I'm doing well, thank you for asking! What would you like to know about the company's policies?"
THANKS = "You're welcome! Let me know if you have any other questions."
THANKS_BYE = "You're welcome! Goodbye, and come back any time you have a question."
BYE = "Goodbye! Come back any time you have a question about the company's policies."
ABOUT = ("I'm Docs ChatBot. I answer questions about your company's policies using the organization's "
         "documents, such as the HR handbook, leave and holidays, travel and expenses, benefits and "
         "IT security. What would you like to know?")
ACK = "Great! Is there anything else you'd like to know?"
PRAISE = "Thank you! Is there anything else I can help you with?"

_RULES = [
    (rf"(?:{_GREET}{_TO} )?{_HOWRU}{_TO}", HOW_ARE_YOU),
    (rf"{_GREET}{_TO}", GREETING),
    (rf"{_THANKS}{_TO}(?: {_BYE})?", None),               # thanks, or thanks + bye
    (rf"{_BYE}{_TO}", BYE),
    (r"(?:(?:hi|hello|hey) )?(?:who are you|what are you|what can you do|what do you do|how can you help(?: me)?|"
     r"help|help me|what is this|introduce yourself|what can i ask(?: you)?)", ABOUT),
    (r"(?:ok+|okay|okk|alright|all right|cool|great|nice|awesome|perfect|got it|understood|fine|good|sure|noted)"
     r"(?: (?:ok+|okay|got it|thanks?))?", ACK),
    (r"(?:good job|well done|nice work|great answer|(?:that was |that is |very )?helpful|"
     r"you(?: are|'re) (?:great|awesome|helpful|the best))", PRAISE),
]
_COMPILED = [(re.compile(pattern), reply) for pattern, reply in _RULES]


def _normalize(text: str) -> str:
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z' ]+", " ", text)                 # drop punctuation, digits and emoji
    return " ".join(text.split())


def reply_for(message: str) -> str | None:
    """The fixed reply if the whole message is small talk, otherwise None."""
    text = _normalize(message)
    if not text or len(text.split()) > 8:
        return None
    for pattern, reply in _COMPILED:
        if pattern.fullmatch(text):
            if reply is None:                               # thanks, maybe followed by bye
                return THANKS_BYE if re.search(_BYE + "$", text) else THANKS
            return reply
    return None


def without_smalltalk(history: list[dict]) -> list[dict]:
    """History minus small-talk questions and the fixed replies to them, so that "hi" never
    becomes part of the search query or the cache key of the next real question."""
    kept, skip_reply = [], False
    for message in history or []:
        if message.get("role") == "user" and reply_for(message.get("content", "")):
            skip_reply = True
            continue
        if skip_reply and message.get("role") == "assistant":
            skip_reply = False
            continue
        skip_reply = False
        kept.append(message)
    return kept
