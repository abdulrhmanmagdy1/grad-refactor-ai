# Accuracy summary: all results

Every number here is copied from the result files in `experiments/`. All test sets were locked (frozen) before the runs that are reported on them.

There is no single "accuracy" for this project, because it has two modes that do different jobs. Use the number that matches the mode.

## 1. The short answer

| Mode | Measure | Result |
|---|---|---|
| One function, fine-tuned model, single agent (arm C) | Refactoring accepted (all checks pass) | **79.5%** (70/88) |
| One function, fine-tuned model, multi-agent (arm D) | Refactoring accepted (all checks pass) | **39.8%** (35/88) |
| **Whole project, final version (v5), Qwen3.6-35B-A3B, test5** | **Known problems found** | **79.2%** (42/53) |
| ... test5 | Logic bugs found | **79.2%** (19/24) |
| ... test5 | Security problems found | **100%** (8/8) |
| ... test5 | Fixable bugs solved by some proposed fix | **71.9%** (23/32) |
| Whole project, static checks only (no AI), v5, test5 | Known problems found | 49.1% (26/53) |
| Whole project, previous version (v4, 14B), test3 and test4 | Known problems found | 70.8% (75/106) |
| Whole project, all frozen runs (v1 to v5) | Fixes marked "ready" that broke a test | **0 of 22** |

## 2. Mode 1: one function (guard-clause refactoring)

Protocol `eval-v1`, test split of 88 unseen cases, run on Kaggle. Every rate counts failed runs against the arm.

| Measure | A: base model, 1 agent | B: base model, multi-agent | C: fine-tuned, 1 agent | D: fine-tuned, multi-agent |
|---|---|---|---|---|
| **Accepted (primary measure)** | 7/88 (8.0%) | 1/88 (1.1%) | **70/88 (79.5%)** | 35/88 (39.8%) |
| Output is valid Python | 87/88 (98.9%) | 88/88 (100%) | 88/88 (100%) | 88/88 (100%) |
| Follows the guard-clause rules | 13/88 (14.8%) | 9/88 (10.2%) | 88/88 (100%) | 88/88 (100%) |
| Behavior kept (reference tests pass) | 68/88 (77.3%) | 69/88 (78.4%) | 70/88 (79.5%) | 69/88 (78.4%) |
| Rejected | 80/88 (90.9%) | 85/88 (96.6%) | 18/88 (20.5%) | 19/88 (21.6%) |
| Uncertain | 0/88 | 2/88 (2.3%) | 0/88 | 34/88 (38.6%) |
| Median time per case | 3.0 s | 16.0 s | 7.7 s | 17.9 s |

Paired tests on acceptance (exact McNemar, Holm adjusted):

| Comparison | What it isolates | Only first accepted | Only second accepted | p |
|---|---|---|---|---|
| C vs A | Fine-tuning, 1 agent | 65 | 2 | < 0.0001 |
| D vs B | Fine-tuning, multi-agent | 34 | 0 | < 0.0001 |
| D vs C | Adding the other agents | 1 | 36 | < 0.0001 |
| B vs A | Adding the other agents, base model | 0 | 6 | 0.031 |

What this means:

- **Fine-tuning is what works.** It moved acceptance from 8.0% to 79.5%.
- **The multi-agent version accepts less than the single agent** (39.8% against 79.5%), and the reason is a technical failure, not the review's judgment. In all 34 uncertain cases of arm D the code passed syntax, the guard-clause rules and the reference tests, but the review agent's answer was cut off and could not be read. Those cases never received a verdict, so arm D's real ability with a working review is unmeasured. The protocol was frozen, so this was not fixed and rerun.
- Arm D missed the target set before the run: 39.8% against a floor of 43.5%. Arms A, B and C met theirs.
- Validation split, for comparison (84 cases): A 7.1%, B 3.6%, C 82.1%, D 54.8%.
- 84 of the 88 test cases come from the team's templates, 3 from MBPP and 1 from HumanEval, so the result says little about other sources.

Fine-tuning details: LoRA adapter on Qwen2.5-Coder-0.5B, 627 training records, 84 validation, 88 test. Best validation loss 0.03596 at epoch 3. This loss is not an accuracy figure; use the table above.

## 3. Mode 2: whole project review

Each test set is 8 small Python projects with problems written in on purpose, each with hidden tests. "Found" means a separate judge, who did not know which system produced the finding, confirmed that the finding describes the known problem. A finding that only lands on the right line does not count.

### Final version v5 (test5, frozen before any review of it)

Protocol `project-bench-v5` (freeze record `freeze-test5.json`, commit 0182d68), Qwen3.6-35B-A3B
Q4_K_M (a 2026 open-weight mixture of experts, 3B of 35B parameters active per token, Apache
2.0) on Kaggle's 2 x T4. v5 adds deterministic detectors for numbers repeated across
modules, grab-bag modules, arguments passed in the wrong order and lookup tables copied
between modules, names each deeply nested function with its depth, asks the bug finder to
state what should happen and what the line does instead (prompt `project-v6`, at most 40
words), and drops model claims that a defined name is undefined. All of it was designed on
dev, test, test2, test3 and test4. test5 was written by four new authors for this
measurement and had never been reviewed; `experiments/evaluation/project-bench/v5/SEEN-BEFORE-FREEZE.md`
lists nine places an automatic security review showed the developer before the freeze.

| Problem type | Static only | Full system |
|---|---|---|
| **All problems** | 26/53 (49.1%) | **42/53 (79.2%, 95% CI 67% to 88%)** |
| Logic bugs | 5/24 | **19/24** |
| Security | 7/8 | **8/8** |
| Code quality | 9/13 | 10/13 |
| Architecture | 5/8 | 5/8 |

The full system found every problem the static checks found and 16 more (exact McNemar
p = 0.00003). It located 50 of the 53 problems; 8 located ones were described as something
else, mostly architecture (a rule written again in a second module, an import cycle through
module-level imports) where the agent reported mixed responsibilities instead.

| Measure | test5 |
|---|---|
| Findings | 182 (85 on a known problem, 47%) |
| Trap locations flagged | 11/16 |
| Fixable bugs solved by some proposed fix | 23/32 |
| Fixable bugs solved by fixes marked "ready" | 3/32 |
| Fixes marked "ready" that broke a test | 0 |
| Median review time per project | 8.7 min (v4 with the 14B: 24 min) |

On HumanEvalFix (164 bugs written by people, never trained on) with the same bug-finder
prompt, Qwen3.6 found 148/164 and the 14B 140/164; on the correct versions Qwen3.6 reported
nothing for 55/164 and the 14B for 31/164. Development runs on test3: v4 38/53, v5 with
the 14B 41/53, v5 with Qwen3.6 44/53 (`experiments/evaluation/project-bench/v5-development/`).

### Final version v4 (test3 and test4, frozen before any v4 review)

Protocol `project-bench-v4` (freeze records `freeze-test3-v4.json` and `freeze-test4.json`, commit 685f4a1), Qwen2.5-Coder-14B Q4_K_M on Kaggle. v4 reviews every function and every line (v3 showed the bug finder only 12 functions and skipped parts of long files), adds deterministic detectors for dead code, copied code, path traversal, unescaped HTML and business rules re-implemented in another module, and gives the architecture agent each module's purpose. All of it was designed on the dev, test and test2 splits. test4 was written by four new authors for this measurement and had never been reviewed.

| Problem type | test3 static | test3 full | test4 static | test4 full | Both, full |
|---|---|---|---|---|---|
| **All problems** | 23/53 | **38/53 (71.7%)** | 23/53 | **37/53 (69.8%)** | **75/106 (70.8%)** |
| Logic bugs | 5/24 | 18/24 | 4/24 | 16/24 | 34/48 (70.8%) |
| Security | 5/8 | 7/8 | 7/8 | 7/8 | 14/16 (87.5%) |
| Code quality | 9/13 | 9/13 | 7/13 | 8/13 | 17/26 (65.4%) |
| Architecture | 4/8 | 4/8 | 5/8 | 6/8 | 10/16 (62.5%) |

The full system found every problem the static checks found and 15 (test3) and 14 (test4) more (exact McNemar p = 0.00006 and 0.0001). On test3 it found 38 problems where v3 found 31.

| Measure | test3 | test4 |
|---|---|---|
| Problems located (a finding on the place, before the judge) | 48/53 | 49/53 |
| Findings | 311 | 336 |
| ... on a known problem | 91 (29%) | 95 (28%) |
| Trap locations flagged (correct code that looks suspicious) | 11/16 | 13/16 |
| Fixable bugs solved by some proposed fix | 18/32 | 17/32 |
| Fixable bugs solved by fixes marked "ready" | 4/32 | 3/32 |
| Fixes marked "ready" that broke a test | 0 of 5 | 0 of 3 |
| Median review time per project | 24.7 min | 23.7 min |

**What limits the result.** Ten of the problems located on test3 and twelve on test4 were not confirmed: the finding was on the right place but described something else, mostly deep nesting and numbers repeated across modules (quality), a module doing several jobs and a rule copied with changes (architecture). The system is also noisy: about 40 findings per project, a little under a third on a known problem, and most trap locations are flagged. The rest of the findings were not judged, so they may be false alarms or real problems nobody seeded.

The development runs on test2 (seen during development, so optimistic) gave 46/55 (84%) for v4 with the 14B, 31/55 with the 3B and 30/55 with a 3B fine-tuned on the new review data (`experiments/evaluation/project-bench/v4/test2-development/`). The fine-tuned 3B found bugs in functions it had never seen better than the base model (HumanEvalFix: 55% against 41%) and reported half as many findings on test2, but its descriptions were often wrong, so it did not raise the confirmed count; the 14B is the model of the final version.

### Version v3 (test set 3)

Prompt version `project-v5`, Qwen2.5-Coder-14B, run under a full freeze. All 784 model calls succeeded.

| Problem type | Static checks only | Full system |
|---|---|---|
| **All problems** | 18/53 (34.0%) | **31/53 (58.5%, 95% CI 45% to 71%)** |
| Logic bugs | 5/24 (20.8%) | **15/24 (62.5%)** |
| Security | 3/8 (37.5%) | **6/8 (75.0%)** |
| Architecture | 4/8 (50.0%) | 4/8 (50.0%) |
| Code quality | 6/13 (46.2%) | 6/13 (46.2%) |

The full system found 13 problems the static checks missed and missed none that they found (exact McNemar p = 0.00024).

### How the result improved

Each row is a separate frozen run. Static checks alone are shown for the same set.

| Set | Pipeline and model | Static only | Full system |
|---|---|---|---|
| Test 1 | `project-v3`, 3B (fits the laptop) | 18/55 (32.7%) | 19/55 (34.5%) |
| Test 1 | `project-v3`, 14B | 18/55 (32.7%) | 27/55 (49.1%) |
| Test 1 | `project-v3`, 32B | 18/55 (32.7%) | 27/55 (49.1%) |
| Test 2 | `project-v4`, 14B | 19/55 (34.5%) | 28/55 (50.9%) |
| Test 3 | `project-v5` prompts (v3), 14B | 18/53 (34.0%) | 31/53 (58.5%) |
| Test 3 and 4 | v4, 14B | 46/106 (43.4%) | 75/106 (70.8%) |
| Test 5 | v5, Qwen3.6-35B-A3B (**final**) | 26/53 (49.1%) | **42/53 (79.2%)** |

The 14B and 32B rows on test 1 were run after the 3B result was known. They changed only the model.

### Fixes (v3, test set 3)

| Measure | Result |
|---|---|
| Fixable bugs that some proposed fix solved | 16/32 (50.0%) |
| Fixable bugs solved by fixes the tool marked "ready" | 3/32 (9.4%) |
| Fixes marked "ready" | 4 (3 solve their bug, 1 has no effect on the hidden tests) |
| Fixes marked "ready" that broke a test | 0 |
| Proposed fixes that would break a test | 33 (32 rejected by the checks, 1 left as uncertain) |

**Read these two rows together.** The 50% is what the fixes can do when each is tried against the hidden tests. Most of them are not marked "ready", so a user would have to read them and accept them by hand. What the tool solves on its own confidence is 9.4%.

Across the five full-system runs up to v3, 11 fixes were marked "ready", none broke a test, and 110 harmful proposals were stopped before reaching "ready".

### False alarms (v3, test set 3; v5 figures are in its section above)

| Measure | Static only | Full system |
|---|---|---|
| Total findings | 25 | 174 |
| Findings on a known problem | 24 (96%) | 69 (40%) |
| Findings on correct code planted as a trap | 1 | 10 |
| Trap locations flagged | 1/16 (6%) | 8/16 (50%) |
| Findings elsewhere (not judged) | 0 | 95 |

The system finds more but is noisy. The 95 "elsewhere" findings were not judged, so they may be false alarms or real problems nobody planted. True precision is therefore unknown.

### Reference: Claude on the same projects (test set 2 only)

| Problem type | Static only | Our system (14B) | Claude |
|---|---|---|---|
| All problems | 19/55 (34.5%) | 28/55 (50.9%) | 49/55 (89.1%) |
| Logic bugs | 5/24 | 13/24 | 24/24 |
| Security | 3/8 | 4/8 | 8/8 |
| Architecture | 4/8 | 4/8 | 8/8 |
| Code quality | 7/15 | 7/15 | 9/15 |

This is a ceiling for orientation, not a fair contest. The projects and the judge are also Claude models, which favors Claude. Claude proposed no fixes here, so the fix safety numbers do not apply to it. This comparison was not run on test set 3.

## 4. Limits to state when using these numbers

1. **The best project numbers need Qwen3.6-35B-A3B (about 20 GB), which does not fit the demo laptop** (4 GB GPU, 8 GB memory). They were run on Kaggle (2 x T4); a live demonstration needs a rented GPU with 24 GB or more. The laptop can run 3B, which found 34.5% on test set 1. The final version v5 was not measured with 3B.
2. **The test projects are small and synthetic** (8 projects per set, about 450 to 820 lines each), and they were written by language models. These numbers do not predict performance on large real codebases.
3. **The judge is a language model**, and the labels are in the repository so they can be checked.
4. **The sets are small**, so the intervals are wide: 79.2% has a 95% interval of 67% to 88%.
5. **Before test sets 2, 3 and 5 were frozen**, an automatic security review showed the developer some of their seeded problems (11, about 17 and 9). No review code or prompt was changed because of that; details are in `docs/evaluation/project-benchmark.md` and `experiments/evaluation/project-bench/v5/SEEN-BEFORE-FREEZE.md`.
6. **Changes made after the test5 run are not part of 79.2%.** Four detectors for a rule written in two places were added after reading the test5 results; on test5 they would cover 4 more problems, but test5 is no longer unseen, so any new figure needs a new frozen split (test6).
7. A review takes about 9 minutes per project on Kaggle with the final version (median about 520 s), against a few seconds for static checks alone.

## 5. Where the numbers come from

| Result | File |
|---|---|
| One function, test split | `experiments/evaluation/test-2026-10-21/report/kaggle-grad-refactor-ai-eval-3ba44332/summary.md` |
| One function, targets | `experiments/evaluation/test-2026-10-21/targets-report/targets.csv` |
| One function, validation | `experiments/evaluation/validation-2026-10-21/report/` |
| Fine-tuning run | `experiments/training/full-2026-10-21.json` |
| Project review, test 1 (3B, 14B, 32B) | `experiments/evaluation/project-bench/report-models.md` |
| Project review, test 2 and Claude | `experiments/evaluation/project-bench/test2/report-with-claude.md` |
| Project review, v3 (test 3) | `experiments/evaluation/project-bench/test3/report.md` |
| Project review, final v4 (test3, test4) | `experiments/evaluation/project-bench/v4/test3/report.md`, `.../v4/test4/report.md` |
| v4 judge labels and pairs | `experiments/evaluation/project-bench/v4/judge/` |
| Project review, final v5 (test5) | `experiments/evaluation/project-bench/v5/test5/report.md` |
| v5 judge labels and pairs | `experiments/evaluation/project-bench/v5/judge/` |
| Scoring rules and freeze procedure | `docs/evaluation/project-benchmark.md` |
