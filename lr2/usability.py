import json
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from database import data_directory


router = APIRouter(prefix="/usability", include_in_schema=False)
write_lock = Lock()

STEPS = {
    "search": {"players_set", "price_set", "filters_applied", "game_opened"},
    "booking": {
        "filters_applied", "game_opened", "dates_entered", "availability_confirmed",
        "booking_submitted", "booking_confirmed", "payment_submitted", "payment_confirmed",
    },
    "extension": {
        "rentals_opened", "extension_opened", "extension_date_set",
        "extension_submitted", "extension_confirmed",
    },
}
FINISH_STEPS = {
    "search": "game_opened",
    "booking": "payment_confirmed",
    "extension": "extension_confirmed",
}


class Event(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: str
    timestamp: AwareDatetime
    elapsed_ms: int = Field(ge=0)
    result: Literal["completed", "stopped"] | None = None


class Run(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scenario: Literal["search", "booking", "extension"]
    events: list[Event] = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def check_sequence(self):
        first = self.events[0]
        if first.action != "started" or first.elapsed_ms != 0 or first.result is not None:
            raise ValueError("Замер должен начинаться с события started")

        for index, (previous, event) in enumerate(zip(self.events, self.events[1:]), 2):
            if previous.result or event.elapsed_ms < previous.elapsed_ms:
                raise ValueError("Нарушена последовательность событий замера")
            valid_step = event.action in STEPS[self.scenario]
            if event.result == "completed":
                valid_step = event.action == FINISH_STEPS[self.scenario]
            if event.result == "stopped":
                valid_step = event.action == "stopped"
            if not valid_step:
                raise ValueError(f"Недопустимое событие замера в строке {index}")
        return self


@router.put("/runs/{run_id}", status_code=204)
def save_run(run_id: UUID, run: Run):
    records = [
        json.dumps({
            "run_id": str(run_id), "scenario": run.scenario, "sequence": sequence,
            **event.model_dump(mode="json", exclude_none=True),
        }, ensure_ascii=False) + "\n"
        for sequence, event in enumerate(run.events, 1)
    ]
    content = "".join(records)
    directory = data_directory() / "usability"
    path = directory / f"{run_id}.jsonl"
    with write_lock:
        directory.mkdir(parents=True, exist_ok=True)
        previous = path.read_text(encoding="utf-8") if path.exists() else ""
        if previous.startswith(content):
            return Response(status_code=204)
        if not content.startswith(previous):
            raise HTTPException(409, "События расходятся с сохранённым журналом")

        # A failed write leaves the previous complete snapshot readable.
        temp = NamedTemporaryFile(dir=directory, delete=False)
        temporary_path = Path(temp.name)
        try:
            with temp:
                temp.write(content.encode("utf-8"))
            temporary_path.replace(path)
        finally:
            temporary_path.unlink(missing_ok=True)
    return Response(status_code=204)
