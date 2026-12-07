import argparse
import csv
import json
import os
from pathlib import Path
import sys


FIELDS = (
    "run_id", "scenario", "status", "sequence", "previous_action", "action",
    "timestamp", "step_seconds", "elapsed_seconds", "total_seconds",
)


def analyze(path):
    events = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    if not events:
        raise ValueError(f"Пустой журнал: {path}")
    first, last = events[0], events[-1]
    status = last.get("result", "in_progress")
    total = f"{last['elapsed_ms'] / 1000:.3f}" if status == "completed" else ""
    previous = first
    for sequence, event in enumerate(events, 1):
        elapsed = event["elapsed_ms"]
        if (event["sequence"] != sequence or event["run_id"] != first["run_id"]
                or event["scenario"] != first["scenario"] or elapsed < previous["elapsed_ms"]):
            raise ValueError(f"Нарушена последовательность событий в {path}, строка {sequence}")
        yield {
            "run_id": first["run_id"],
            "scenario": first["scenario"],
            "status": status,
            "sequence": sequence,
            "previous_action": previous["action"] if sequence > 1 else "",
            "action": event["action"],
            "timestamp": event["timestamp"],
            "step_seconds": f"{(elapsed - previous['elapsed_ms']) / 1000:.3f}",
            "elapsed_seconds": f"{elapsed / 1000:.3f}",
            "total_seconds": total,
        }
        previous = event


def write_rows(output, rows):
    writer = csv.DictWriter(output, fieldnames=FIELDS)
    writer.writeheader()
    writer.writerows(rows)


def main():
    data = Path(os.getenv("LAB2_DATA_DIR", Path(__file__).parent / "data"))
    parser = argparse.ArgumentParser(description="Рассчитать интервалы и полное время сценариев по JSONL.")
    parser.add_argument("source", type=Path, nargs="?",
                        help="Файл JSONL или каталог журналов. По умолчанию data/usability.")
    parser.add_argument("-o", "--output", type=Path, help="Сохранить CSV в указанный файл.")
    args = parser.parse_args()
    source = args.source if args.source is not None else data / "usability"
    try:
        if args.source is not None and not source.exists():
            raise ValueError(f"Путь к журналам не найден: {source}")
        paths = [source] if source.is_file() else sorted(source.glob("*.jsonl"))
        if not paths:
            raise ValueError(
                f"В папке {source} пока нет журналов JSONL.\n"
                "Откройте «Замеры для лабораторной» на сайте, пройдите задание "
                "и дождитесь сообщения «Журнал сохранён»."
            )
        rows = [row for path in paths for row in analyze(path)]
        if args.output:
            with args.output.open("w", encoding="utf-8-sig", newline="") as output:
                write_rows(output, rows)
        else:
            write_rows(sys.stdout, rows)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
