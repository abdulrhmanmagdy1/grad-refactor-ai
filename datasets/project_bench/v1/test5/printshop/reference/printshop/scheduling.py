"""The press room: the job queue and which press runs each job when."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta

CHANGEOVER = timedelta(minutes=15)
MAKE_READY_MINUTES = 20


@dataclass
class PrintJob:
    """One press run belonging to an order."""

    job_id: str
    order_id: str
    press_minutes: int
    due: datetime
    rush: bool = False
    press: str = ""
    start: datetime | None = None

    @property
    def end(self) -> datetime:
        """When the job comes off the press; only known once it is scheduled."""
        if self.start is None:
            raise ValueError(f"job {self.job_id} is not scheduled")
        return self.start + timedelta(minutes=self.press_minutes)


def run_minutes(sheets: int, sheets_per_hour: int) -> int:
    """Press time for a run: make-ready plus the sheets at the press's speed."""
    return MAKE_READY_MINUTES + math.ceil(sheets * 60 / sheets_per_hour)


def queue_order(jobs: list[PrintJob]) -> list[PrintJob]:
    """The order jobs go to press: rush jobs first, then by due time, then by job id."""
    return sorted(jobs, key=lambda job: (not job.rush, job.due, job.job_id))


def _overlaps(first: PrintJob, second: PrintJob) -> bool:
    return first.press == second.press and first.start < second.end and second.start < first.end


class PressSchedule:
    """Puts queued jobs on presses. A press needs a changeover between two jobs."""

    def __init__(self, presses: list[str], opens: datetime) -> None:
        if not presses:
            raise ValueError("at least one press is needed")
        self.free_at = {press: opens for press in presses}
        self.jobs: list[PrintJob] = []

    def assign(self, job: PrintJob) -> PrintJob:
        """Run the job on the press that is free first; ties go to the first press name."""
        press = min(sorted(self.free_at), key=lambda name: self.free_at[name])
        job.press = press
        job.start = self.free_at[press]
        self.free_at[press] = job.end + CHANGEOVER
        self.jobs.append(job)
        return job

    def schedule(self, jobs: list[PrintJob]) -> list[PrintJob]:
        """Assign the jobs in queue order and return them in that order."""
        return [self.assign(job) for job in queue_order(jobs)]

    def late_jobs(self) -> list[PrintJob]:
        """Scheduled jobs that come off the press after they are due."""
        return [job for job in self.jobs if job.end > job.due]

    def timeline(self, press: str) -> list[tuple[datetime, datetime, str]]:
        """Start, end and job id of every job on one press, in time order."""
        return sorted(
            (job.start, job.end, job.job_id)
            for job in self.jobs
            if job.press == press and job.start is not None
        )
