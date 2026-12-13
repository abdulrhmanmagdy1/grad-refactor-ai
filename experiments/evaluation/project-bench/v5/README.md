# project-bench-v5 results

- `test5/`: the frozen run (static arm and the Qwen3.6-35B-A3B model arm) on Kaggle, with
  the kernel status and the judged report. The model arm matched `../freeze-test5.json`
  with no differences; the static arm reports "projects differs" only because of the
  Windows/Linux file order in the project hash, which the model arm corrects.
- `judge/`: the 85 pairs given to the judge and its labels.
- `SEEN-BEFORE-FREEZE.md`: what the developer saw of test5 before the freeze.

Result: 42/53 (79.2%) judge confirmed, static checks alone 26/53. Summary:
`docs/evaluation/accuracy-summary.md`.
