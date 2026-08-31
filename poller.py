"""Send new Atomic Mass Games MCP transmissions to Discord."""

import argparse
import html
import json
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen


APP_NAME = "MCP Transmission Watcher"
API_URL = (
    "https://www.atomicmassgames.com/wp-json/wp/v2/transmission"
)
CONFIG_PATH = Path(__file__).with_name("config.json")
STATE_PATH = Path(__file__).with_name("state.json")
USER_AGENT = "mcp-transmission-watcher/1.0"


class PollerError(Exception):
    """An error that can be shown directly to the user."""


def log(message, level="INFO"):
    """Print a timestamped status message immediately."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{timestamp}] {level}: {message}", flush=True)


def load_config():
    """Load and validate the private local configuration."""
    if not CONFIG_PATH.exists():
        raise PollerError(
            "config.json was not found. Follow the setup steps in README.md."
        )

    try:
        with CONFIG_PATH.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError) as error:
        raise PollerError(f"Could not read config.json: {error}") from error

    webhook_url = config.get("discord_webhook_url", "").strip()
    if "PASTE_YOUR" in webhook_url or not webhook_url:
        raise PollerError(
            "Add your Discord webhook URL to config.json."
        )
    if not webhook_url.startswith("https://"):
        raise PollerError("The Discord webhook URL must start with https://.")
    if "/api/webhooks/" not in webhook_url:
        raise PollerError(
            "The configured URL does not look like a Discord webhook URL."
        )

    interval = config.get("poll_interval_minutes", 10)
    if not isinstance(interval, (int, float)) or interval < 1:
        raise PollerError(
            "poll_interval_minutes must be a number of at least 1."
        )

    return {
        "discord_webhook_url": webhook_url,
        "poll_interval_minutes": interval,
    }


def request_json(url, service):
    """Request JSON and turn network failures into readable errors."""
    request = Request(url)
    try:
        with urlopen(request, timeout=30) as response:
            body = response.read().decode("utf-8")
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise PollerError(
            f"{service} returned HTTP {error.code}. {detail}"
        ) from error
    except URLError as error:
        raise PollerError(f"Could not connect to {service}: {error.reason}") \
            from error

    try:
        return json.loads(body)
    except json.JSONDecodeError as error:
        message = f"{service} returned an invalid response."
        raise PollerError(message) from error


def fetch_transmissions():
    """Fetch the newest Marvel: Crisis Protocol transmissions."""
    query = urlencode(
        {
            "game_line": 147,
            "orderby": "date",
            "order": "desc",
            "per_page": 20,
            "_fields": "id,date,link,title",
        }
    )
    transmissions = request_json(f"{API_URL}?{query}", "the AMG website")
    if not isinstance(transmissions, list):
        raise PollerError("The AMG website returned an unexpected response.")
    if not transmissions:
        raise PollerError("The AMG website returned no transmissions.")
    try:
        for transmission in transmissions:
            int(transmission["id"])
            transmission["title"]["rendered"]
            transmission["link"]
    except (KeyError, TypeError, ValueError) as error:
        raise PollerError(
            "The AMG response format changed. Please report this error."
        ) from error
    return transmissions


def load_last_seen_id():
    """Read the ID of the last transmission sent or initialized."""
    if not STATE_PATH.exists():
        return None
    try:
        with STATE_PATH.open(encoding="utf-8") as state_file:
            state = json.load(state_file)
        return int(state["last_seen_id"])
    except (KeyError, TypeError, ValueError, OSError,
            json.JSONDecodeError) as error:
        raise PollerError(
            "state.json is damaged. Delete it, then start the poller again."
        ) from error


def save_last_seen_id(transmission_id):
    """Save progress only after initialization or a successful message."""
    state = {"last_seen_id": transmission_id}
    try:
        with STATE_PATH.open("w", encoding="utf-8") as state_file:
            json.dump(state, state_file, indent=2)
            state_file.write("\n")
    except OSError as error:
        raise PollerError(f"Could not save state.json: {error}") from error


def webhook_url_with_confirmation(webhook_url):
    """Ask Discord to confirm that it created the message."""
    parts = urlsplit(webhook_url)
    query = dict(parse_qsl(parts.query, keep_blank_values=True))
    query["wait"] = "true"
    confirmed_query = urlencode(query)
    return urlunsplit(
        (
            parts.scheme,
            parts.netloc,
            parts.path,
            confirmed_query,
            parts.fragment,
        )
    )


def post_to_discord(webhook_url, transmission=None):
    """Post either a transmission or a setup test to Discord."""
    if transmission is None:
        payload = {
            "username": APP_NAME,
            "content": (
                "Test successful! MCP transmission notifications are ready."
            ),
            "allowed_mentions": {"parse": []},
        }
    else:
        title = html.unescape(transmission["title"]["rendered"])
        payload = {
            "username": APP_NAME,
            "content": "New Marvel: Crisis Protocol transmission!",
            "embeds": [
                {
                    "title": title[:256],
                    "url": transmission["link"],
                    "color": 14109973,
                }
            ],
            "allowed_mentions": {"parse": []},
        }

    body = json.dumps(payload).encode("utf-8")
    request = Request(
        webhook_url_with_confirmation(webhook_url),
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=30) as response:
            response.read()
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:300]
        raise PollerError(
            f"Discord returned HTTP {error.code}. {detail}"
        ) from error
    except URLError as error:
        raise PollerError(f"Could not connect to Discord: {error.reason}") \
            from error


def check_once(config):
    """Check AMG once and send every newly published transmission."""
    transmissions = fetch_transmissions()
    last_seen_id = load_last_seen_id()

    if last_seen_id is None:
        latest_id = int(transmissions[0]["id"])
        save_last_seen_id(latest_id)
        log(
            "First run initialized. Existing transmissions will not be sent."
        )
        return

    new_items = [
        item for item in transmissions
        if int(item["id"]) > last_seen_id
    ]
    if not new_items:
        log("Checked AMG: no new transmissions.")
        return

    for transmission in reversed(new_items):
        title = html.unescape(transmission["title"]["rendered"])
        post_to_discord(config["discord_webhook_url"], transmission)
        save_last_seen_id(int(transmission["id"]))
        log(f"Sent to Discord: {title}")


def parse_args():
    """Parse the two small troubleshooting options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--test",
        action="store_true",
        help="send one test message to Discord and exit",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="check AMG once and exit",
    )
    return parser.parse_args()


def main():
    """Run once, test Discord, or poll until stopped."""
    args = parse_args()
    try:
        config = load_config()
    except PollerError as error:
        log(str(error), "ERROR")
        return 1

    if args.test:
        try:
            post_to_discord(config["discord_webhook_url"])
        except PollerError as error:
            log(str(error), "ERROR")
            return 1
        log("Discord test message sent successfully.")
        return 0

    interval = config["poll_interval_minutes"]
    log(f"Starting {APP_NAME}. Checking every {interval} minute(s).")

    while True:
        try:
            check_once(config)
        except (PollerError, KeyError, TypeError, ValueError) as error:
            log(str(error), "ERROR")
            if args.once:
                return 1

        if args.once:
            return 0
        log(f"Next check in {interval} minute(s).")
        try:
            time.sleep(interval * 60)
        except KeyboardInterrupt:
            log("Stopped by user.")
            return 0


if __name__ == "__main__":
    sys.exit(main())
