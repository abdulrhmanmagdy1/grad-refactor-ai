# kennel

Front-desk software for a small dog boarding kennel.

- `models.py`: owners, dogs, vaccination records, medicines, kennel runs and stays.
- `bookings.py`: the booking book. A dog is put in the smallest free run that fits its
  weight, and only when its vaccinations cover the whole stay.
- `vaccines.py`: the vaccination rules and booster reminders for upcoming stays.
- `rounds.py`: the feeding and medication rounds the carers walk several times a day,
  with a checklist per round.
- `billing.py`: invoices and estimates (nightly rate by run size, medication handling
  fee, 20% VAT).
- `records.py`: one JSON record file per dog, with checksums to notice files that were
  edited by hand.

Run the tests with `pytest`.
