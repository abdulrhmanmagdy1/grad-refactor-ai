# tutoring

Back-office package for a private tutoring agency.

- `models.py`: subjects, tutors, prepaid session packages and sessions.
- `availability.py`: tutors' weekly slots, finding tutors for a requested session and
  listing free start times.
- `sessions.py`: booking with or without a package, cancellations (less than 24 hours
  notice is a late cancellation and is charged), completion and no-shows.
- `billing.py`: session prices and the monthly invoice for each student.
- `reports.py`: hours taught and tutor pay (70% of what students were charged).
- `notes.py`: progress notes in SQLite and expiring share links for guardians.

Money is in pounds and kept as `Decimal`, rounded to whole pence.

Run the tests with `python -m pytest`.
