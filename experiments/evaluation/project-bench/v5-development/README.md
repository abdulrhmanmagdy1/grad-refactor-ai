# Development runs towards v5 (not frozen)

test3 is a development split since the v4 results. Judge-confirmed on test3 (53 issues):
v4 with Qwen2.5-Coder-14B 38/53; the v5 code at 72091a9 with the 14B 41/53
(`test3-full-14b`); the same code with Qwen3.6-35B-A3B 44/53 (`test3-full-qwen3.6-35b`,
about 8 minutes per project against 25, 155 findings against 370, 23/32 fixable bugs
solved by some proposed fix). Both runs predate the arguments-out-of-order and
copied-table detectors (2cfb662). `labels.json` holds the judge's labels, `test3-report.md`
the comparison. `humanevalfix-probe-status.json` and `results-*.jsonl`: HumanEvalFix with
the bug-finder prompt, Qwen3.6 148/164 bugs and 55/164 correct functions left alone
(35 rambling answers cut off before their JSON closed are counted as wrong), the 14B
140/164 and 31/164.
