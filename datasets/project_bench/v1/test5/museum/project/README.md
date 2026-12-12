# museum

Helpers used by the registrar's office of a mid-sized art museum.

- `accessions`: accession numbers (`YYYY.N` or `YYYY.N.P` for one part of a set) and the
  object register.
- `condition`: condition reports written by conservators, graded from excellent to unstable.
- `loans`: outgoing loans to other museums. A loan period runs from its first day to its
  last day, both included.
- `valuation`: insurance values and premiums. Underwriters quote annual rates per mille
  (per thousand of insured value).
- `exhibition`: which object hangs on which gallery wall, within light limits for
  sensitive materials.
- `media`: photographs and report files on the collections file share. Photographers
  upload images through a web form, so the file name comes from the upload.

Run the tests with `python -m pytest`.
