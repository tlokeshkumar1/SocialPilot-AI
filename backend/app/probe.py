"""Single synthetic request. No public endpoint. Network access requires interactive, one-shot authorization."""

import httpx
from sqlalchemy.exc import IntegrityError

from . import ai, db


async def synthetic(transport, settings, diagnostics=None, *, approved=False):
    if (
        (
            not isinstance(transport, httpx.MockTransport)
            and not (
                transport is None
                and approved is True
                and settings.llm_provider == "nim"
                and settings.nvidia_api_key.get_secret_value()
            )
        )
        or settings.nvidia_model != ai.LIGHTNING
        or settings.nvidia_max_output_tokens != 256
        or settings.nvidia_daily_request_limit > 200
    ):
        raise ai.Unavailable
    day = db.today()

    async def reserve():
        try:
            async with db.engine.begin() as c:
                await c.execute(
                    db.connections.insert().values(
                        id="lightning-single-synthetic", rights={"reserved": day}
                    )
                )
        except IntegrityError:
            return False
        return await db.count(day, settings.nvidia_daily_request_limit)

    client = ai.Nim(settings, transport)
    try:
        result, tokens = await client.infer(
            {"message": "Could we discuss a Python developer vacancy?"},
            reserve,
            single=True,
        )
    finally:
        if diagnostics is not None:
            diagnostics.update(client.metrics)
    await db.count(day, settings.nvidia_daily_request_limit, tokens)
    return result, tokens


async def run(live=False, check_key=False):
    import getpass
    import json
    import logging
    import sys
    import warnings

    if (
        ai.cfg.nvidia_model != ai.LIGHTNING
        or ai.cfg.llm_provider != "mock"
        or ai.cfg.nvidia_max_output_tokens != 256
    ):
        raise ai.Unavailable

    def read_key():
        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise ai.Unavailable
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            key = getpass.getpass(
                "Dedicated NVIDIA key (hidden, memory only): "
            ).strip()
        if len(key) < 20 or not key.isascii() or any(x.isspace() for x in key):
            raise ai.Unavailable
        return key

    if check_key:
        read_key()
        print(
            "OFFLINE: Key entered privately and discarded. Format check only. Account access untested."
        )
        return
    if not live:
        print(
            "OFFLINE: Lightning, 256 output tokens, thinking disabled, JSON schema, one request maximum. No network or credential access by probe."
        )
        return
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise ai.Unavailable
    logging.disable(logging.CRITICAL)
    print(
        "One NVIDIA quota attempt. Synthetic text only: Could we discuss a Python developer vacancy?"
    )
    if (
        input("After explicit approval, type APPROVE ONE LIGHTNING REQUEST: ")
        != "APPROVE ONE LIGHTNING REQUEST"
    ):
        print("Cancelled before inference.")
        return
    async with db.engine.begin() as c:
        await c.run_sync(db.connections.create, checkfirst=True)
        await c.run_sync(db.usage.create, checkfirst=True)
        if await c.scalar(
            db.connections.select().where(
                db.connections.c.id == "lightning-single-synthetic"
            )
        ):
            print("Reservation already exists. No retry.")
            return
    key = read_key()
    cfg = ai.cfg.model_copy(
        update={"llm_provider": "nim", "nvidia_api_key": ai.SecretStr(key)}
    )
    metrics = {}
    try:
        result, _ = await synthetic(None, cfg, metrics, approved=True)
        metrics.update(
            validated=True,
            intent=result.intent,
            draft_present=bool(result.reply.strip()),
        )
    finally:
        print(json.dumps(metrics))
        await db.engine.dispose()


if __name__ == "__main__":
    import argparse
    import asyncio

    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--live-once", action="store_true")
    mode.add_argument("--check-key", action="store_true")
    args = parser.parse_args()
    try:
        asyncio.run(run(args.live_once, args.check_key))
    except (Exception, KeyboardInterrupt):
        raise SystemExit(
            "Probe stopped. No automatic retry. Review the local reservation before any further action."
        ) from None
