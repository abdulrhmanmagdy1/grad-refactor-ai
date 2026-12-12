from datetime import datetime

from printshop.scheduling import PressSchedule, PrintJob, queue_order, run_minutes

OPENS = datetime(2026, 3, 9, 8, 0)


def job(job_id, minutes, due_hour, **extra):
    return PrintJob(job_id, f"P-{job_id}", minutes, datetime(2026, 3, 9, due_hour, 0), **extra)


def test_run_minutes_include_make_ready():
    assert run_minutes(3000, 6000) == 50
    assert run_minutes(1001, 6000) == 31


def test_queue_orders_by_due_time_then_id():
    jobs = [job("J3", 30, 12), job("J1", 30, 15), job("J2", 30, 12)]
    assert [j.job_id for j in queue_order(jobs)] == ["J2", "J3", "J1"]


def test_jobs_spread_over_presses_with_changeover():
    schedule = PressSchedule(["Heidelberg", "Konica"], OPENS)
    done = schedule.schedule([job("J1", 60, 10), job("J2", 45, 11), job("J3", 30, 12)])
    assert [(j.job_id, j.press) for j in done] == [
        ("J1", "Heidelberg"),
        ("J2", "Konica"),
        ("J3", "Konica"),
    ]
    assert done[2].start == datetime(2026, 3, 9, 9, 0)
    assert schedule.timeline("Konica")[1][2] == "J3"


def test_late_jobs_are_reported():
    schedule = PressSchedule(["Konica"], OPENS)
    schedule.schedule([job("J1", 120, 9), job("J2", 30, 16)])
    assert [j.job_id for j in schedule.late_jobs()] == ["J1"]
