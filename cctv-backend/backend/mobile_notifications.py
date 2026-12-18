"""Send possible collar-pull alerts to saved private Telegram chats."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from itertools import groupby
import json
import os
import re
import runpy
import sqlite3
import threading
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from backend import config_manager, mobile_recipients
from backend.ai.collar_pull import CATEGORY


def telegram(token, method, **payload):
    request = Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=8) as response:
            result = json.load(response)
    except HTTPError as error:
        status = error.code
        error.close()
        raise RuntimeError(f"Telegram returned HTTP {status}.") from None
    except (URLError, OSError, ValueError):
        raise RuntimeError("Telegram is temporarily unreachable.") from None

    if not result.get("ok"):
        raise RuntimeError("Telegram rejected the request.")
    return result["result"]


def send(token, chat_id, text):
    telegram(token, "sendMessage", chat_id=chat_id, text=text[:4096])


def display_time(timestamp):
    return datetime.fromisoformat(timestamp).astimezone().strftime("%d %b %Y, %H:%M %Z")


def deliver_to_chat(token, chat_id, alerts):
    for alert in alerts:
        sequence = alert["sequence"]
        created = datetime.fromisoformat(alert["timestamp"])
        age = (datetime.now(timezone.utc) - created).total_seconds()
        if age > mobile_recipients.ALERT_MAX_AGE:
            continue

        if not mobile_recipients.still_pending(chat_id, sequence):
            continue

        try:
            send(token, chat_id, "\n".join([
                "VISIONPULSE | LIVE REVIEW",
                alert["category"],
                display_time(alert["timestamp"]),
                "",
                alert["message"],
            ]))
        except RuntimeError as error:
            print(f"Telegram chat ending {chat_id[-4:]}: {error}", flush=True)
            return

        mobile_recipients.mark_delivered(chat_id, sequence)


def run_notifications(token):
    database_path = config_manager.DATA_DIR / "live_camera.sqlite3"
    with ThreadPoolExecutor(max_workers=mobile_recipients.LIMIT) as pool:
        while True:
            if database_path.is_file():
                try:
                    alerts = mobile_recipients.pending_alerts(CATEGORY)
                    tasks = [
                        pool.submit(deliver_to_chat, token, chat_id, list(group))
                        for chat_id, group in groupby(alerts, key=lambda row: row["chat_id"])
                    ]
                    for task in tasks:
                        task.result()
                except sqlite3.Error as error:
                    print(f"Mobile notifications will retry. {type(error).__name__}", flush=True)
            sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--chat-id", action="store_true", help="Show private chats that messaged the bot.")
    modes.add_argument(
        "--test", nargs="?", const="", metavar="CHAT_ID", help="Send one test notification."
    )
    args = parser.parse_args()

    token = os.getenv("VISIONPULSE_TELEGRAM_TOKEN", "").strip()
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        parser.error("Set VISIONPULSE_TELEGRAM_TOKEN to your BotFather token.")

    if args.chat_id:
        try:
            updates = telegram(token, "getUpdates", allowed_updates=["message"])
        except RuntimeError as error:
            parser.exit(1, f"{error}\n")

        chats = {}
        for update in updates:
            chat = update.get("message", {}).get("chat", {})
            if chat.get("type") == "private":
                chats[chat["id"]] = chat.get("first_name", "Telegram user")

        for chat_id, name in chats.items():
            print(f"{name}: {chat_id}")
        if not chats:
            print("Open the bot on your phone, tap Start, send a message, then retry.")
        return

    if args.test is not None:
        chat_id = args.test or os.getenv("VISIONPULSE_TELEGRAM_CHAT_ID", "").strip()
        if not mobile_recipients.valid_chat_id(chat_id):
            parser.error("Use --test followed by one private Telegram chat ID.")
        try:
            send(token, chat_id, "VisionPulse test notification. Your phone is connected.")
        except RuntimeError as error:
            parser.exit(1, f"{error}\n")
        print("Telegram accepted the test message.")
        return

    threading.Thread(
        target=run_notifications,
        args=(token,),
        name="visionpulse-telegram",
        daemon=True,
    ).start()
    runpy.run_module("backend.api", run_name="__main__")


if __name__ == "__main__":
    main()