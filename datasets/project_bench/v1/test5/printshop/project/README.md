# printshop

Back-office code for a small digital and litho print shop.

- `catalog.py`: paper stocks (priced per press sheet), finishing options and the job
  specification a customer orders.
- `quotes.py`: price quotes. Paper and printing are charged on every press sheet loaded,
  overs included; finishing is charged as set out on each finishing option. Quotes are
  valid for 30 days.
- `stock.py`: paper on the shelves and the sheets reserved for jobs.
- `orders.py`: customer orders in SQLite, with their status from `received` to
  `delivered`. Customer names come straight from the web order form.
- `scheduling.py`: the press-room queue. Rush jobs jump the queue; the rest go in order
  of due time. Each job goes on the press that is free first.
- `delivery.py`: packing and delivery slips. Boxes have a weight limit; big jobs go on a
  pallet.

Run the tests with `pytest`.
