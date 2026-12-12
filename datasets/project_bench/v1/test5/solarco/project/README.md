# solarco

Back-office code of a small residential solar installer.

- `survey`: roof planes and electrical details recorded on the site visit, and the
  assessment the designer works from.
- `sizing`: panel count for a customer's yearly usage and inverter choice. A system is
  sized to cover the customer's usage, never to fall short of it.
- `permits`: permit applications in the office SQLite database. The jurisdiction is
  typed by the sales rep on the job form.
- `crews`: crew calendars and install scheduling. Crews work Monday to Saturday.
- `financing`: quotes with the federal tax credit, loan payments from our lending
  partners and simple payback.

Run the tests with `python -m pytest`.
