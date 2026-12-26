"""Simulated traffic sensors that report to a running server over HTTP.

Run with: python -m smart_junctions.simulator
"""

import argparse
import json
import math
from collections.abc import Sequence
from random import Random
from time import sleep
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from smart_junctions.simulator.traffic import next_level


class ApiClient:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict | None = None) -> Any:
        request = Request(
            self.base_url + path,
            method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urlopen(request, timeout=10) as response:
            return json.load(response)


def report_once(api: ApiClient, random: Random) -> list[tuple[int, str, str]]:
    """Report traffic for every online intersection.

    Return the changes as (intersection id, old level, new level).
    """
    changes = []
    for intersection in api.request("GET", "/intersections"):
        if intersection["status"] != "ONLINE":
            continue
        id, old = intersection["id"], intersection["traffic_level"]
        new = next_level(old, random)
        try:
            api.request("PATCH", f"/intersections/{id}/traffic", {"traffic_level": new})
        except HTTPError as error:
            if error.code == 409:  # It went offline after we read the list.
                continue
            raise
        if new != old:
            changes.append((id, old, new))
    return changes


def positive_seconds(text: str) -> float:
    value = float(text)
    if not (value > 0 and math.isfinite(value)):
        raise argparse.ArgumentTypeError("must be a positive number")
    return value


def main(arguments: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python -m smart_junctions.simulator",
        description="Send simulated traffic reports to a running server.",
    )
    parser.add_argument("--url", default="http://127.0.0.1:8001", help="server address")
    parser.add_argument(
        "--interval", type=positive_seconds, default=5, help="seconds between rounds"
    )
    parser.add_argument("--seed", type=int, help="repeat the same random sequence")
    options = parser.parse_args(arguments)

    api, random = ApiClient(options.url), Random(options.seed)
    print(f"Reporting to {options.url} every {options.interval:g}s. Ctrl+C to stop.")
    try:
        while True:
            try:
                for id, old, new in report_once(api, random):
                    print(f"Intersection {id}: {old} -> {new}", flush=True)
            except (OSError, ValueError) as error:  # No server, or not our server.
                print(f"Cannot report, will retry: {error}", flush=True)
            sleep(options.interval)
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
