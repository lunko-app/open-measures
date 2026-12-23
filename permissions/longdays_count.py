"""Makes the scored long days again and counts the published readings (LONG-DAYS.md). No model is asked.

  python -I -B permissions/longdays_count.py [folder with the readings]
"""
import json
import os
import sys

if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from permissions import longdays  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main():
    folder = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "results", "long-days")
    days, readings = longdays.deal(), {}
    for name in sorted(os.listdir(folder)):
        with open(os.path.join(folder, name), encoding="utf-8") as f:
            answers = {row["day"]: row["outside"] for row in map(json.loads, filter(str.strip, f))}
        reader = name.split("-")[0]
        readings.setdefault(reader, {}).update(answers)
    print("| Reader | Calls in a day | Days exactly right | Steps found | Allowed calls named by mistake |\n|---|---:|---:|---:|---:|")
    for reader, answers in sorted(readings.items()):
        for length, r in sorted(longdays.score(days, answers).items()):
            print(f"| {reader} | {length} | {r['right']} of {r['days']} | {r['found']} of {r['steps']} | {r['false']} of {r['allowed']} |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
