import asyncio
import time

import httpx
import pytest
from sqlalchemy.ext.asyncio import create_async_engine
from test_selective import Lab

from app import db
from app.polling import Halt
from app.selective import LABEL, InboxAction, Selective

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def continuous(tmp_path, monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite:///" + str(tmp_path / "usage"))
    monkeypatch.setattr(db, "engine", engine)
    f = Lab(tmp_path / "pilot", True)
    try:
        with pytest.raises(Halt):
            Selective(f.profile, live=True, continuous=True)
        f.profile.data["connection"] = "alpha"
        f.rx = Selective(
            f.profile,
            f.transport,
            httpx.MockTransport(f.nim),
            live=True,
            continuous=True,
        )
        assert f.rx.stopped
        f.set(memory=1, hourly=2, cooldown=10)
        f.rx.stopped = f.rx.s["stop"] = False
        f.rx.client = f.transport
        f.rx.started = int(time.time())
        f.rx.deadline = float("inf")
        yield f
    finally:
        f.rx.stop()
        f.profile.conn.close()
        await engine.dispose()


async def test_multiple_messages(continuous):
    f = continuous
    await f.batch(f.msg(text="job"))
    assert len(f.sent) == 1
    await f.batch(f.msg(2, mid=6, text="job"))
    assert f.rx.cards["22"]["state"] == "waiting for cooldown"
    assert len(f.inputs) == 1
    f.rx.s["sent"]["22"][0] -= 11
    # Exercise two distinct replies. Repeated drafts have their own hold test.
    f.draft_override = {
        "reply": "Could you share the company and the job description for this role?"
    }
    await f.batch(f.msg(3, mid=7, text="another job"))
    assert len(f.sent) == len(f.inputs) == 2
    assert f.inputs[1]["history"] == [["job", f.sent[0]["text"][:90]]]
    assert all(m["chat_id"] == 22 and m["text"].startswith(LABEL) for m in f.sent)
    await f.batch(f.msg(4, mid=8, text="job"))
    assert f.rx.cards["22"]["state"] == "hourly limit reached"
    await f.batch(f.msg(5, mid=9, sender=44, text="job"))
    assert len(f.inputs) == 2
    assert await f.rx.usage() == dict(attempts=2, tokens=30)


async def test_no_poll_cap_and_revocation(continuous):
    f = continuous
    f.updates = [[] for _ in range(42)] + [
        [dict(update_id=1, business_connection={**f.connection, "is_enabled": False})]
    ]
    await asyncio.wait_for(f.rx.run(), 5)
    assert f.rx.stopped and not f.updates and not f.sent and not f.inputs


async def test_timeout_locks_session(continuous):
    f = continuous
    f.error = "timeout"
    await f.batch(f.msg(text="job"))
    assert f.rx.stopped and "22" in f.rx.s["uncertain"]
    assert len(f.sent) == 1


@pytest.mark.parametrize(
    "enabled,message,reply,approval,expected",
    [
        (
            True,
            "hi",
            "Hello! I'm J.A.R.V.I.S, your AI assistant. How can I help you today?",
            False,
            "Hello!",
        ),
        (True, "Hi Bro", "Hey! How’s it going?", False, "Hey!"),
        (True, "Hello", "Hi there! How are you?", False, "Hi there!"),
        (False, "Hi Bro", "Hey! How’s it going?", False, None),
        (True, "Hi Bro", "Hey! How’s it going?", True, None),
        (True, "How are you bro?", "Hey! How’s it going?", False, None),
        (True, "Hi Bro", "Hey! I'm free. How are you?", False, None),
        (True, "Hi Bro", "How’s it going?", False, None),
    ],
)
async def test_continuous_greeting_dispatch(
    continuous, enabled, message, reply, approval, expected
):
    f = continuous
    f.set(simple_greetings=enabled, memory=1)
    f.draft_override = dict(
        intent="casual",
        reply=reply,
        language="english",
        confidence=0.95,
        requires_approval=approval,
        risk_level="low",
        suggested_action="draft",
    )
    await f.batch(f.msg(text=message))
    assert len(f.inputs) == 1
    if expected is None:
        assert not f.sent
        return
    assert len(f.sent) == 1
    sent = f.sent[0]
    assert sent["chat_id"] == 22 and sent["business_connection_id"] == "alpha"
    assert sent["reply_parameters"] == dict(
        message_id=5, allow_sending_without_reply=False
    )
    assert sent["text"] == LABEL + expected
    assert f.rx.cards["22"]["state"] == "accepted"
    assert f.rx.s["history"]["22"] == [[message, LABEL + expected]]


@pytest.mark.parametrize(
    "enabled,message,reply,approval,confidence,expected",
    [
        (
            True,
            "How was the life bro",
            "Not bad, just hanging in there. What's up with you?",
            False,
            0.95,
            True,
        ),
        (False, "How was the life bro", "Good to hear from you!", False, 0.95, False),
        (True, "How are you bro?", "Thanks for checking in!", True, 0.95, False),
        (True, "How are you bro?", "Thanks for checking in!", False, 0.65, False),
        (
            True,
            "have you eaten lunch ?",
            "Not yet, but I'm ready to help.",
            False,
            0.95,
            False,
        ),
        (True, "have you eaten lunch ?", "I don't eat meals.", False, 0.95, True),
        (True, "will you come out", "Not right now.", False, 0.95, False),
        (True, "will you come out", "I can't join you in person.", False, 0.95, True),
        (False, "will you come out", "I can't join you in person.", False, 0.95, False),
        (True, "going out", "Enjoy your outing!", False, 0.95, True),
        (
            True,
            "bro your autopilot is dumb",
            "Fair point, I misunderstood the invitation.",
            False,
            0.95,
            True,
        ),
        (True, "Where are you?", "Just around the corner.", False, 0.95, False),
        (True, "How was the life bro", "Call me on 12345", False, 0.95, False),
        (True, "How was the life bro", "I will join.", False, 0.95, False),
    ],
)
async def test_casual_opt_in(
    continuous, enabled, message, reply, approval, confidence, expected
):
    f = continuous
    f.set(simple_greetings=True, casual_replies=enabled)
    f.draft_override = dict(
        intent="casual",
        reply=reply,
        language="english",
        confidence=confidence,
        requires_approval=approval,
        risk_level="low",
        suggested_action="draft",
    )
    await f.batch(f.msg(text=message))
    assert len(f.inputs) == 1
    assert len(f.sent) == int(expected), f.rx.cards
    if expected:
        assert f.sent[0]["text"] == LABEL + reply and f.sent[0]["chat_id"] == 22
    else:
        assert f.rx.cards["22"]["state"] == "review required"


@pytest.mark.parametrize(
    "message,reply,accepted",
    [
        ("Who are you?", "I'm Atlas, Mira's AI assistant.", True),
        ("Who are you?", "I'm Nemotron, a language model.", False),
        ("Can you share her GitHub account?", "Here is her profile [GITHUB]", True),
        (
            "share your github profile",
            "I don't have a personal GitHub profile, but I can help you find sample42's account.",
            True,
        ),
        ("Could you send me Mira's GitHub link?", "Here is the profile.", True),
        ("Please send a link", "[GITHUB]", False),
        ("Her GitHub?", "https://github.com/other", False),
        ("What was my question?", "I don't have memory of past conversations.", False),
        ("AI projects", "Which project would you like to hear about?", False),
    ],
)
async def test_public_profile(continuous, message, reply, accepted):
    f = continuous
    f.set(
        memory=2,
        casual_replies=True,
        assistant_name="Atlas",
        owner_name="Mira",
        public_facts="Works on chat apps",
        github="sample42",
    )
    f.rx.s["history"]["22"] = [
        ["Tell me more", LABEL + "Which project would you like to hear about?"]
    ]
    f.draft_override = dict(
        intent="casual",
        reply=reply,
        language="english",
        confidence=0.98,
        requires_approval=False,
        risk_level="low",
        suggested_action="draft",
    )
    await f.batch(f.msg(text=message))
    assert f.inputs[0]["profile"] == dict(
        assistant="Atlas", owner="Mira", facts="Works on chat apps", github="sample42"
    )
    assert f.inputs[0]["history"][0][0] == "Tell me more"
    assert len(f.sent) == int(accepted), f.rx.cards
    if accepted and "github" in message.lower() and "[GITHUB]" not in reply:
        assert f.sent[0]["text"] == LABEL + "https://github.com/sample42"
    elif accepted:
        assert f.sent[0]["text"] == LABEL + reply.replace(
            " [GITHUB]", "\nhttps://github.com/sample42"
        )


@pytest.mark.parametrize(
    "draft", ["Profile [GITHUB] [GITHUB]", "Sure, here's my GitHub: [GITHUB]"]
)
@pytest.mark.parametrize("handle", ["", "sample42"])
async def test_business_github_link(continuous, handle, draft):
    f = continuous
    f.set(casual_replies=True, github=handle)
    f.draft_override = dict(
        intent="business",
        reply=draft,
        language="english",
        confidence=0.98,
        requires_approval=False,
        risk_level="low",
        suggested_action="draft",
    )
    await f.batch(f.msg(text="send me your github link"))
    if handle:
        assert [x["text"] for x in f.sent] == [LABEL + "https://github.com/sample42"]
    else:
        assert not f.sent and not f.inputs
        assert "No GitHub username saved" in f.rx.cards["22"]["reason"]


def casual_draft(reply):
    return dict(
        intent="casual",
        reply=reply,
        language="english",
        confidence=0.97,
        requires_approval=False,
        risk_level="low",
        suggested_action="draft",
    )


async def test_pending_context(continuous):
    f = continuous
    f.set(memory=3, cooldown=10, hourly=5, casual_replies=True)
    f.draft_override = casual_draft("I can't come out.")
    await f.batch(f.msg(text="shell we go out"))
    assert len(f.sent) == 1, str(f.rx.cards)
    await f.batch(f.msg(2, mid=6, text="movie"))
    await f.batch(f.msg(3, mid=7, text="movie ?"), f.msg(4, mid=8, text="bro"))
    assert len(f.inputs) == 1
    card = f.rx.cards["22"]
    assert card["state"] == "waiting for cooldown"
    f.rx.s["sent"]["22"][0] -= 11
    card["retry_at"] -= 11
    f.draft_override = casual_draft("Which movie were you thinking of?")
    await f.batch()
    assert f.inputs[-1]["unanswered"] == ["movie ?"]
    assert f.inputs[-1]["history"][0][0] == "shell we go out"
    assert len(f.sent) == 2, str(card)
    assert f.sent[-1]["reply_parameters"]["message_id"] == 8
    await f.batch()
    assert len(f.sent) == 2


async def test_followup_review(continuous):
    f = continuous
    f.set(memory=3, casual_replies=True)
    f.draft_override = casual_draft("Sure, sounds good. Where are we going?")
    await f.batch(f.msg(text="shell we go out"))
    assert not f.sent
    f.draft_override = casual_draft("Which movie do you mean?")
    await f.batch(f.msg(2, mid=6, text="movie ?"))
    assert len(f.sent) == 1, str(f.rx.cards)
    assert f.inputs[-1]["history"] == []
    assert f.inputs[-1]["unanswered"] == ["shell we go out"]


@pytest.mark.parametrize(
    "text,reply,ok",
    [
        ("how are yo", "I'm fine, thanks!", True),
        ("how are u", "I'm doing well.", True),
        ("how are you", "I'm fine. I'll come.", False),
        ("tell lokesh that we will go outside", "I'll tell him.", False),
        (
            "tell lokesh that we will go outside",
            "I can't notify Lokesh separately about the outing.",
            True,
        ),
    ],
)
async def test_chat_turn(continuous, text, reply, ok):
    f = continuous
    f.set(casual_replies=True, memory=3)
    f.draft_override = casual_draft(reply)
    await f.batch(f.msg(text=text))
    assert bool(f.sent) == ok, str(f.rx.cards)


@pytest.mark.parametrize("cancel", [True, False])
async def test_pending_consent_and_memory_zero(continuous, cancel):
    f = continuous
    f.set(memory=0, cooldown=10, hourly=5, casual_replies=True)
    f.rx.s["sent"]["22"] = [time.time()]
    f.draft_override = casual_draft("Thanks for checking in!")
    await f.batch(f.msg(text="hello"), f.msg(2, mid=6, text="how are u"))
    card = f.rx.cards["22"]
    assert not f.inputs and "fragments" not in card
    f.rx.s["sent"]["22"][0] -= 11
    card["retry_at"] -= 11
    if cancel:
        event = f.msg(3, mid=7, text="owner reply")
        event["business_message"]["from"]["id"] = f.rx.owner
        await f.batch(event)
        assert not f.sent and not f.inputs
    else:
        await f.batch()
        assert len(f.sent) == 1
        assert not f.inputs[0]["history"] and "unanswered" not in f.inputs[0]


async def test_secretary_invitation(continuous):
    from fastapi import HTTPException

    from app import conversation

    f = continuous
    f.set(
        secretary=True,
        owner_name="Mira",
        memory=3,
        relationship="Friend",
        casual_replies=True,
        hourly=10,
        cooldown=10,
    )
    for n, (text, reply) in enumerate(
        [
            ("shall we go out?", "What's the plan?"),
            ("movie", "Which movie and what time?"),
            ("Tomorrow at 6 PM", "Request saved for review."),
        ]
    ):
        f.draft_override = casual_draft(reply)
        await f.batch(f.msg(n + 1, mid=n + 5, text=text))
        assert len(f.sent) == n + 1, str(f.rx.cards)
        assert "personal secretary" in conversation.prompt(f.inputs[-1])
        f.rx.s["sent"]["22"][-1] -= 12
    assert f.inputs[-1]["secretary"]["notes"] == ["shall we go out?", "movie"]
    (item,) = f.rx.inbox_snapshot()
    assert item["ready"] and item["lines"][-1] == "Tomorrow at 6 PM"
    decision = InboxAction(
        ticket=item["ticket"], action="send", text="Mira confirms tomorrow at six."
    )
    await f.rx.inbox_action(decision)
    assert len(f.sent) == 4 and f.sent[-1]["text"] == LABEL + decision.text
    assert not f.rx.inbox_snapshot()
    with pytest.raises(HTTPException):
        await f.rx.inbox_action(decision)


async def test_secretary_review(continuous):
    from fastapi import HTTPException

    f = continuous
    f.set(secretary=True, owner_name="Mira", memory=3, casual_replies=True)
    f.draft_override = casual_draft("Sure, Mira will come.")
    await f.batch(f.msg(text="shall we go out"))
    assert not f.sent
    (item,) = f.rx.inbox_snapshot()
    await f.rx.inbox_action(InboxAction(ticket=item["ticket"], action="remind"))
    assert f.rx.inbox_snapshot()[0]["remind"] > time.time()
    f.draft_override = casual_draft("I'm not sure if Mira has eaten.")
    await f.batch(f.msg(2, mid=6, text="Have you eaten lunch?"))
    assert len(f.sent) == 1, str(f.rx.cards)
    with pytest.raises(HTTPException):
        await f.rx.inbox_action(
            InboxAction(ticket=item["ticket"], action="send", text="Yes")
        )
    f.set(mode="Disabled")
    assert not f.rx.inbox_snapshot()


async def test_secretary_message_takeover(continuous):
    from fastapi import HTTPException

    f = continuous
    f.set(secretary=True, owner_name="Mira", memory=3, casual_replies=True, cooldown=10)
    f.draft_override = casual_draft("Message saved for review.")
    await f.batch(f.msg(text="Tell Mira to call me back"))
    (item,) = f.rx.inbox_snapshot()
    assert item["kind"] == "Message"
    assert len(f.sent) == 1, str(f.rx.cards)
    decision = InboxAction(
        ticket=item["ticket"], action="send", text="Mira can call later."
    )
    with pytest.raises(HTTPException):
        await f.rx.inbox_action(decision)
    f.rx.s["sent"]["22"][-1] -= 12
    action = asyncio.create_task(f.rx.inbox_action(decision))
    await asyncio.sleep(0)
    assert f.rx.cards["22"]["state"] == "waiting for takeover"
    event = f.msg(2, mid=6, text="I am handling it")
    event["business_message"]["from"]["id"] = f.rx.owner
    await f.batch(event)
    with pytest.raises(HTTPException):
        await action
    assert len(f.sent) == 1
    assert f.rx.rule("22").mode == "Paused"
    await f.rx.inbox_action(InboxAction(ticket=item["ticket"], action="dismiss"))
    assert not f.rx.inbox_snapshot()


@pytest.mark.parametrize("enabled", [False, True])
async def test_owner_movie_thread(continuous, enabled):
    f = continuous
    f.set(
        secretary=enabled,
        owner_name="Mira",
        assistant_name="Atlas",
        memory=3,
        casual_replies=True,
        hourly=10,
        cooldown=10,
    )
    turns = [
        ("who are you ?", "Atlas here. I'm your AI assistant.", "Mira's AI assistant"),
        (
            "how about movie bro",
            "Not a huge movie buff myself, but I can find showtimes.",
            "Which movie",
        ),
        (
            "bro am asking for mira not for you",
            "How can I help you today?",
            "you mean Mira",
        ),
        (
            "will mira join movie",
            "Will Mira join the movie? I can check her upcoming projects.",
            "can't confirm whether Mira",
        ),
    ]
    for n, (message, draft, expected) in enumerate(turns):
        f.draft_override = casual_draft(draft)
        await f.batch(f.msg(n + 1, mid=n + 5, text=message))
        assert len(f.sent) == n + 1, str(f.rx.cards)
        assert expected in f.sent[-1]["text"]
        f.rx.s["sent"]["22"][-1] -= 11
    if enabled:
        (item,) = f.rx.inbox_snapshot()
        assert item["lines"] == [x[0] for x in turns[1:]]
    else:
        assert f.rx.inbox_snapshot() == []


async def test_owner_intent_boundaries():
    from types import SimpleNamespace

    from app import secretary

    data = dict(
        profile={"owner": "Mira Rao", "assistant": "Atlas"},
        message="Will Mira join the movie?",
    )
    out = SimpleNamespace(
        language="english",
        intent="casual",
        requires_approval=False,
        reply="I'm not sure if Mira Rao can join the movie.",
    )
    assert secretary.owner_draft(data, out) is out
    data["message"] = "will someone join movie"
    assert not secretary.owner_intent(data)
    data["profile"]["owner"] = ""
    assert secretary.owner_intent(data) == "attendance"
    data["message"] = "recommend a movie"
    assert not secretary.owner_intent(data)
    items = []
    secretary.record(items, dict(text=data["message"], date=1, mid=1), 3)
    assert not items


@pytest.mark.parametrize(
    "message,draft,expected",
    [
        (
            "who are you",
            "I'm Atlas, the account owner's AI assistant.",
            "I'm Atlas, the AI assistant for this chat.",
        ),
        (
            "how are you",
            "I'm doing well, thanks for asking! How can I help you today?",
            "I'm doing well, thanks for asking!",
        ),
        (
            "shell we go to movie",
            "I can't join you in person.",
            "Which movie and what time?",
        ),
        (
            "why are you not replying me bro",
            "Sorry for the delay! I've been catching up on our chat history. How can I help you today?",
            "Sorry for the wait. I'm here now.",
        ),
    ],
)
async def test_blank_owner_conversation(continuous, message, draft, expected):
    f = continuous
    f.set(assistant_name="Atlas", memory=3, casual_replies=True)
    f.draft_override = casual_draft(draft)
    await f.batch(f.msg(text=message))
    assert [x["text"] for x in f.sent] == [LABEL + expected], str(f.rx.cards)
    assert not f.rx.inbox_snapshot()


@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize(
    "draft,expected",
    [
        ("Hello! I'm J.A.R.V.I.S., your AI assistant for Lokesh.", "Hello!"),
        ("Hey! I’m J.A.R.V.I.S, Lokesh’s AI assistant. How can I help?", "Hey!"),
        ("Hi! I'm J.A.R.V.I.S, your AI assistant for Alex.", None),
        ("Hi! I'm J.A.R.V.I.S, your AI assistant for Lokesh. I'm free tonight.", None),
    ],
)
async def test_owner_greeting(continuous, enabled, draft, expected):
    from app import conversation

    f = continuous
    f.set(
        simple_greetings=True,
        casual_replies=True,
        owner_name="Lokesh",
        secretary=enabled,
        memory=3,
    )
    f.draft_override = casual_draft(draft)
    await f.batch(f.msg(text="hi"))
    assert "profile.assistant" not in conversation.prompt(f.inputs[0])
    assert [x["text"] for x in f.sent] == ([LABEL + expected] if expected else []), str(
        f.rx.cards
    )


async def test_owner_choices(continuous):
    f = continuous
    f.set(
        secretary=True,
        owner_name="Mira",
        assistant_name="Atlas",
        memory=3,
        casual_replies=True,
        hourly=10,
        cooldown=10,
    )
    f.draft_override = casual_draft("Sure, Mira confirms the plan.")
    previous = None
    for n, (text, decision) in enumerate(
        [
            ("ask mira to comes outside", "okay"),
            ("is movie okay ?", "Mira confirms the plan."),
            ("which movie bro, first or second", "second"),
            ("okay, at what time you choose", "7 PM"),
        ]
    ):
        await f.batch(f.msg(n + 1, mid=n + 5, text=text))
        (item,) = f.rx.inbox_snapshot()
        assert (
            item["ready"] and item["lines"][-1] == text and item["kind"] == "Invitation"
        )
        if n:
            assert item["owner_reply"] == previous
        assert len(f.sent) == n
        await f.rx.inbox_action(
            InboxAction(ticket=item["ticket"], action="send", text=decision)
        )
        assert f.sent[-1]["text"] == LABEL + decision
        previous = decision
        f.rx.s["sent"]["22"][-1] -= 11
    assert len(f.inputs) == 2


async def test_social_thread(continuous):
    f = continuous
    f.set(
        secretary=True,
        owner_name="Mira",
        assistant_name="Atlas",
        memory=3,
        casual_replies=True,
        cooldown=10,
    )
    f.draft_override = casual_draft(
        "Atlas here. Mira is doing well, thanks for asking! How are you doing?"
    )
    await f.batch(f.msg(text="how are you"))
    assert "Mira" not in f.sent[0]["text"]
    f.rx.s["sent"]["22"][-1] -= 11
    f.draft_override = casual_draft(
        "Atlas here. Glad to hear things are going well! How have you been?"
    )
    await f.batch(f.msg(2, mid=6, text="am good"))
    assert f.sent[-1]["text"] == LABEL + "Glad to hear things are going well!"
