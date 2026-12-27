import pytest

from app import ai
from app import conversation as lang
from app.selective import simulate_reply


@pytest.mark.parametrize(
    "message,language,topic",
    [
        ("hi", "english", "greeting"),
        ("thinara andharu", "romanized_telugu", "meal"),
        ("thinara", "romanized_telugu", "meal"),
        ("Thinava ra?", "romanized_telugu", "meal"),
        ("em chesthunav", "romanized_telugu", "activity"),
        ("Em chesthunav bro?", "romanized_telugu", "activity"),
        ("Bhai kya kar rahe ho?", "hinglish", "activity"),
        ("kya khar rahe ho bhai", "hinglish", "activity"),
        (
            "We have a Python developer opening. Are you interested?",
            "english",
            "recruitment",
        ),
        ("తిన్నారా?", "telugu", "meal"),
        ("कैसे हो?", "hindi", "general"),
    ],
)
def test_routing(message, language, topic):
    data = {"message": message, "language": "match", "previous": "Hindi only"}
    assert lang.target(data) == language and lang.topic(message) == topic
    assert lang.SCRIPTS[language] in lang.prompt(data)
    if topic not in ("general", "greeting"):
        assert simulate_reply(message, "match").language == language


@pytest.mark.parametrize(
    "message,requested,reported,reply",
    [
        ("thinara andharu", "match", "telugu", "Neeku bagundi! Ee raatri kuda unna?"),
        ("thinara", "match", "romanized_telugu", "Hey! What's up? How are you doing?"),
        (
            "em chesthunav",
            "match",
            "romanized_telugu",
            "Ee raatri raa okka chinnavaru? Okkadu?",
        ),
        ("Thinava ra?", "match", "romanized_telugu", "Thinava ra? Nuvvu kuda?"),
        ("Bhai kya kar rahe ho?", "match", "hinglish", "Nuvvu kuda? Okkadu chesina?"),
        (
            "We have a Python developer opening. Are you interested?",
            "match",
            "english",
            "Count me in! What's the role like?",
        ),
        ("Developer opening", "match", "english", "Hey! How are you?"),
        ("Em chesthunav bro?", "telugu", "telugu", "Ee ra, bro! Meeku entha mood?"),
        ("kya khar rahe ho bhai", "hindi", "hindi", "Kya khabar? Tum kaise ho?"),
        (
            "kya khar rahe ho bhai",
            "hinglish",
            "hinglish",
            "Kya khar rahe ho bhai? Main theek hoon",
        ),
        ("hello", "telugu", "telugu", "హ Hello how are you?"),
    ],
)
def test_withhold(message, requested, reported, reply):
    out = ai.mock("hi", "unknown").model_copy(
        update=dict(language=reported, reply=reply, intent="casual")
    )
    assert lang.issue({"message": message, "language": requested}, out)


@pytest.mark.parametrize(
    "text",
    [
        "Count me in!",
        "I’m interested",
        "I accept.",
        "I'll be there",
        "నా సమ్మతి, వస్తాను",
        "मैं स्वीकार करता हूँ",
    ],
)
def test_commitment(text):
    assert lang.commitment(text)


@pytest.mark.parametrize(
    "language,reply",
    [
        ("hindi", "अभी तुम्हें जवाब दे रहा हूँ।"),
        ("telugu", "నీకు రిప్లై ఇస్తున్నా."),
        ("romanized_telugu", "Neetho chat chesthunna."),
        ("hinglish", "Abhi tumse baat kar raha hoon."),
        ("english", "Just replying to you."),
    ],
)
def test_explicit_language(language, reply):
    data = dict(
        message="Em chesthunav bro?",
        language=language,
        instructions="Always write in English",
    )
    assert lang.target(data) == language
    out = ai.mock("hi", "unknown").model_copy(
        update=dict(language=language, reply=reply, intent="casual")
    )
    assert not lang.issue(data, out)


@pytest.mark.parametrize(
    "message,topic,language,bad",
    [
        ("em chesthunav", "activity", "romanized_telugu", "Cheppu, enti sangathulu?"),
        ("kaha hai bhai", "location", "hinglish", "Haan bhai, bolo kya hua?"),
        ("thinava", "meal", "romanized_telugu", "Adiginanduku thanks! Nuvvu thinnava?"),
        ("bro movie ki veldhama", "invitation", "romanized_telugu", "bro what's up?"),
        ("Where are you?", "location", "english", "What’s up?"),
    ],
)
def test_answer_first(message, topic, language, bad):
    data = dict(message=message, language="match")
    assert lang.topic(message) == topic and lang.target(data) == language
    assert "Answer the sender directly first" in lang.prompt(data)
    assert bad not in lang.prompt(data)
    out = ai.mock("hi", "unknown").model_copy(
        update=dict(language=language, reply=bad, intent="casual")
    )
    assert lang.issue(data, out)


def test_simple_greeting():
    out = ai.mock("hello", "unknown").model_copy(
        update=dict(reply="Hi!", intent="casual")
    )
    assert not lang.issue(dict(message="hi", language="match"), out)


def test_compound_and_hinglish():
    from types import SimpleNamespace

    data = dict(message="thinava, em chesthunav", language="match")
    assert "BOTH" in lang.prompt(data)
    assert lang.issue(
        data, SimpleNamespace(reply="thinava, nuvvu entha? okkadu chesina?")
    )
    assert lang.topic("kya khar rahe hoo") == "activity"
    assert lang.topic("hi, how are you") == "greeting"
    assert lang.topic("idhar aoo") == "invitation"
    assert lang.issue(
        dict(message="idhar aoo"), SimpleNamespace(reply="Aao aao! Kya baat hai?")
    )
    assert lang.topic("apka pappa kaise hei") == "family"
