# bakery

Back-office tools for a wholesale bakery that supplies cafes on standing orders.

- `recipes`: batch counts and ingredient weights for the quantities ordered.
- `stock`: flour and other ingredients on the shelf as dated lots, and supplier purchase orders.
- `orders`: cafes' standing orders, the daily production list and the weekly purchase.
- `ovens`: oven loads and the bake schedule for a production day.
- `delivery`: crates, vans and the order of the stops.
- `invoices`: invoices, statements and the invoice archive served to the cafe portal.

Amounts are kept in cents. Weights are in grams. Cafes never receive less than they ordered.

Run the tests with `pytest`.
