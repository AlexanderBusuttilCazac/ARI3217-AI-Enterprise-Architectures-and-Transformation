# Send a steady stream of questions to the /ask endpoint, with as-of dates drawn at random around a centre.
# Uses only the Python standard library, so it runs with any Python 3, without a virtual environment.
#
# Examples:
#   python3 monitoring/traffic_ask.py --mean 0 --sd 30
#   python3 monitoring/traffic_ask.py --mean 120 --sd 40

import argparse
import datetime
import json
import random
import time
import urllib.error
import urllib.request

QUESTIONS = [
    "From when does Article 26 apply to deployers of high-risk AI systems?",
    "Which article of the AI Act deals with record-keeping?",
    "From when does Article 50 apply?",
    "Which article of the AI Act deals with transparency obligations?",
    "What obligations do providers of general-purpose AI models have?",
    "From when does the AI Act apply?",
]


def parse_args():
    parser = argparse.ArgumentParser(description="Send a steady stream of questions to the /ask endpoint")
    parser.add_argument("--url", default="http://localhost:8888/ask",
                        help="question endpoint")
    parser.add_argument("--snapshot", default="2026-10-13",
                        help="date of the data snapshot (snapshot in config/config.yaml)")
    parser.add_argument("--mean", type=float, default=0.0,
                        help="mean of the as-of dates, in days after the snapshot")
    parser.add_argument("--sd", type=float, default=30.0,
                        help="standard deviation of the as-of dates, in days")
    parser.add_argument("--rate", type=float, default=5.0,
                        help="requests per second")
    parser.add_argument("--duration", type=float, default=120.0,
                        help="how long to run, in seconds")
    parser.add_argument("--seed", type=int, default=None,
                        help="random seed, for a repeatable stream")
    return parser.parse_args()


def send(url, question, as_of):
    body = json.dumps({"question": question, "as_of": str(as_of)}).encode()
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return response.status


def main():
    args = parse_args()
    rng = random.Random(args.seed)
    snapshot = datetime.date.fromisoformat(args.snapshot)
    pause = 1.0 / args.rate
    end = time.monotonic() + args.duration
    sent = failed = 0
    next_report = time.monotonic() + 10
    print(f"Sending questions with as_of ~ {snapshot} + N({args.mean}, {args.sd}) days "
          f"at {args.rate}/s for {args.duration:.0f}s to {args.url}")
    while time.monotonic() < end:
        started = time.monotonic()
        as_of = snapshot + datetime.timedelta(days=round(rng.gauss(args.mean, args.sd)))
        try:
            send(args.url, rng.choice(QUESTIONS), as_of)
            sent += 1
        except (urllib.error.URLError, OSError) as error:
            failed += 1
            if failed == 1:
                print(f"Request failed: {error}")
        if time.monotonic() >= next_report:
            print(f"{sent} sent, {failed} failed")
            next_report += 10
        time.sleep(max(0.0, pause - (time.monotonic() - started)))
    print(f"Done: {sent} sent, {failed} failed")


if __name__ == "__main__":
    main()
