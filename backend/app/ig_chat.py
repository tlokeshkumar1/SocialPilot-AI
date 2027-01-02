"""Positive scope for one explicitly enabled Instagram tester."""

import re
import unicodedata
from types import SimpleNamespace

from . import ai, conversation, ig_telugu, secretary

SOCIAL = re.compile(
    r"(?:(?:hi|hey|hello|namaste|hola|hii+|good (?:morning|night|evening|afternoon))(?: (?:jarvis|bro|dude))?|"
    r"how (?:are you|r u|is it going|are you doing)|(?:i am|i'm|im|am) (?:fine|good|great)|"
    r"thank(?:s| you)(?: so much)?|you(?:'re| are) welcome|see you|bye|nice to meet you|"
    r"ela (?:unnav|unnavu|unnaru|unav)|ba(?:gu|vu)nn?a(?:va|vu|ra|nu)|bagunna|dhanyavadalu|"
    r"ఎలా ఉన్నావు|ఎలా ఉన్నారు|బాగున్నాను|ధన్యవాదాలు|నమస్కారం|"
    r"kaise ho|kya haal hai|kaisa hai|main (?:theek|thik) hu[nm]?|shukriya|dhanyavaad|कैसे हो|धन्यवाद)"
    r"(?: (?:bro|bhai|yaar|ra|and you|aur tum|nuvvu))?"
)


def social(text):
    return ig_telugu.checkin(text) or bool(
        SOCIAL.fullmatch(text.casefold().strip(" !?.।"))
    )


def eligible(body, owner):
    text = body["text"]
    reply = body["reply"].strip()
    if (
        not social(text)
        or body.get("owner_request")
        or not body.get("ig_chat")
        or body.get("requires_approval") is not False
        or body.get("risk_level") != "low"
        or body.get("intent") != "unknown"
        or body.get("suggested_action") != "draft"
        or body.get("confidence", 0) < 0.9
        or not 1 <= len(reply) <= 160
        or ai.classify(reply) != "unknown"
        or secretary.CLAIM.search(reply.casefold())
    ):
        return False
    if ig_telugu.checkin(text):
        return ig_telugu.relevant(reply, body["language"])
    if any(not (unicodedata.category(c)[0] in "LM" or c in " !?.,'’।") for c in reply):
        return False
    if (owner and owner.casefold() in reply.casefold()) or re.search(
        r"\b(?:book|meet|meeting|tomorrow|money|pay|accept|confirm|address|owner|available|promise|call|mail|send|link|password|otp|phone|account|payment|kal|repu|vastanu|aaunga|lokesh|https?|www)\b|రేపు|వస్తాను|కలుద్దాం|कल |मिलेंगे",
        reply,
        re.I,
    ):
        return False
    words = re.sub(r"[ !?.,।]+", " ", reply.casefold().replace("’", chr(39))).split()
    if not words or not set(words).issubset(SOCIAL_WORDS):
        return False
    data = {
        "message": text,
        "profile": {"owner": owner, "assistant": ai.cfg.instagram_assistant},
    }
    out = SimpleNamespace(reply=reply, language=body["language"], intent="casual")
    return not conversation.issue(data, out)


# A generated answer can vary, but unfamiliar vocabulary goes to the owner.
SOCIAL_WORDS = set(
    """
hi hello hey there bro buddy friend good morning evening night afternoon nice to you too
how are doing i'm i am great fine well really thanks thank for asking and about what your
day going so far welcome you're glad hear that happy all here bye goodbye see later take care
no worries anytime very much pleasure my it's been pretty today hope having a wonderful
namaste bhai yaar main hoon hu hun theek thik badhiya sab hai hain aap tum kaise ho
aur kya haal chal raha shukriya dhanyavaad dhanyavad bas mast bhi accha achha
bagunnanu baagunnanu bagunna baagunna nenu nuvvu meeru ela unnav unnaru unnavu
unav cheppu ra dhanyavadalu chaala chala bagundi baagundi mari neeku meeku
హలో నమస్తే ఎలా ఉన్నావు ఉన్నారు నేను బాగున్నాను బాగున్నా మీరు నువ్వు మరి ధన్యవాదాలు
నమస్కారం చాలా సంతోషం బాగుంది నీకు మీకు
नमस्ते आप कैसे हैं हो मैं ठीक हूं हूँ धन्यवाद और तुम बढ़िया
""".split()
)
