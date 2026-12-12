# coldchain

Tools used by a refrigerated transport company to follow a shipment from shipper to
consignee and to prepare insurance claims when the goods got too warm or too cold.

- `products.py`: product classes (frozen, chilled, pharma, produce), their allowed
  temperature ranges and how long they may spend outside them.
- `readings.py`: parses trailer logger uploads (`sensor,timestamp,value,unit` lines,
  Celsius or Fahrenheit) into UTC readings.
- `excursions.py`: finds the periods a sensor stayed out of range for longer than the
  product class allows.
- `manifests.py`: shipment manifests submitted by shippers, values per class and the
  trailer setpoint check.
- `handovers.py`: the chain of custody between carriers.
- `claims.py`: the claim report (excursions, responsible carrier, value at risk), saved
  per shipment under the reports folder, and the summary for the covering email.

Values are in euros and kept as `Decimal`. Run the tests with `python -m pytest`.
