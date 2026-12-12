# project-bench-v4 results

- `test3/`, `test4/`: the frozen runs (static arm and the 14B model arm) on Kaggle, with the
  kernel status and the judged report. The model arm matched the freeze records
  (`../freeze-test3-v4.json`, `../freeze-test4.json`) with no differences; the static arm
  reports "projects differs" only because of the Windows/Linux file order in the project
  hash, which the model arm corrects (see `scripts/project_benchmark_model_arm.py`).
- `judge/`: the pairs given to the judge and its labels (labels reused from the v3 test3
  judge where a pair is identical).
- `test2-development/`: development runs on test2 (seen while v4 was built, so optimistic):
  static, base 3B, fine-tuned 3B and 14B, with the judged report.

Summary: `docs/evaluation/accuracy-summary.md`.
