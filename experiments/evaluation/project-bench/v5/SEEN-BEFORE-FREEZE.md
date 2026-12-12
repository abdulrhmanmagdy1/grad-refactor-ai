# test5: what the developer saw before the freeze

test5 is written by four new authors who do not see the review code, the training data or
the other splits and do not report their seeded issues; the developer sees only the
validator's `ok` lines.

While the authors wrote test5, the automatic security review that runs in the developer's
environment reported nine probable seeded places:

- `tutoring/project/tutoring/notes.py`: a token made with `random.choices`;
- `kennel/project/kennel/records.py`: a file path joined from a dog id without a check;
- `museum/project/museum/media.py`: an upload path joined from a file name without a
  containment check.
- `solarco/project/solarco/permits.py`: a SQL query built with an f-string;
- `printshop/project/printshop/orders.py`: a SQL query built with an f-string;
- `bakery/project/bakery/invoices.py`: an archive path joined from a file name without a
  containment check.
- `coldchain/project/coldchain/manifests.py`: a shipment id from a manifest used in a
  report path without validation;
- `tutoring/project/tutoring/sessions.py`: notice computed with `timedelta.seconds`
  (ignores days);
- `kennel/project/kennel/billing.py`: a mutable default argument (`lines = []`).

No review code, prompt, setting or model choice is changed because of these reports. The
detectors for predictable tokens (ruff S311), SQL built from strings (ruff S608) and path
traversal existed before test5.

The `timedelta.seconds` and mutable-default kinds also occur in earlier splits (test2 and
others); any detector for them in v5 comes from those splits and existed in its design
before this report (mutable defaults: ruff B006 since v1).
