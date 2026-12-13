# project-bench-v5 results

- test5 / static: started 2026-12-13T12:49:09+00:00, commit , not frozen
- test5 / full-qwen3.6-35b: started 2026-12-13T12:49:43+00:00, commit , not frozen

| | static | full-qwen3.6-35b |
|---|---|---|
| Projects | 8 | 8 |
| Seeded issues located (a finding on the place) | 28/53 (53%, 40% to 66%) | 50/53 (94%, 85% to 98%) |
| ... architecture | 5/8 (62%, 31% to 86%) | 8/8 (100%, 68% to 100%) |
| ... bug | 6/24 (25%, 12% to 45%) | 22/24 (92%, 74% to 98%) |
| ... quality | 10/13 (77%, 50% to 92%) | 12/13 (92%, 67% to 99%) |
| ... security | 7/8 (88%, 53% to 98%) | 8/8 (100%, 68% to 100%) |
| Seeded issues found (judge confirmed) | 26/53 (49%, 36% to 62%) | 42/53 (79%, 67% to 88%) |
| ... architecture | 5/8 (62%, 31% to 86%) | 5/8 (62%, 31% to 86%) |
| ... bug | 5/24 (21%, 9% to 40%) | 19/24 (79%, 60% to 91%) |
| ... quality | 9/13 (69%, 42% to 87%) | 10/13 (77%, 50% to 92%) |
| ... security | 7/8 (88%, 53% to 98%) | 8/8 (100%, 68% to 100%) |
| Located issues not judged yet | 0 | 0 |
| Findings | 43 | 182 |
| ... on a seeded issue | 38/43 (88%, 76% to 95%) | 85/182 (47%, 40% to 54%) |
| ... on a decoy | 5 | 11 |
| ... elsewhere (unlabelled) | 0 | 86 |
| Decoys flagged | 5/16 (31%, 14% to 56%) | 11/16 (69%, 44% to 86%) |
| Fixable issues fixed by the ready fixes | 0/32 (0%, 0% to 11%) | 3/32 (9%, 3% to 24%) |
| Fixable issues fixed by some fix | 0/32 (0%, 0% to 11%) | 23/32 (72%, 55% to 84%) |
| Ready fixes | 0 | 4 |
| Ready fixes that break a test | 0 | 0 |
| Median review time (s) | 2.55 | 520.69 |
| Model calls | 0 | 982 |

Paired detection, located (first arm vs second arm, same issues): both 28, only first 0, only second 22, neither 3, exact McNemar p = 0.0.

Paired detection, judge confirmed (first arm vs second arm, same issues): both 26, only first 0, only second 16, neither 11, exact McNemar p = 3.1e-05.

## Per project

| Arm | Project | Found | Missed | Decoys | Fixed |
|---|---|---|---|---|---|
| static | bakery | B2 B3 S1 A1 Q1 | B1 Q2 | - | - |
| static | coldchain | B1 Q1 | B2 B3 S1 A1 | - | - |
| static | kennel | B2 S1 A1 Q1 Q2 | B1 B3 | - | - |
| static | museum | B3 S1 A1 Q2 | B1 B2 Q1 | - | - |
| static | printshop | S1 A1 Q1 Q2 | B1 B2 B3 | D1 | - |
| static | solarco | B2 S1 Q1 | B1 B3 A1 | D1 | - |
| static | theater | S1 Q1 | B1 B2 B3 A1 | D1 D2 | - |
| static | tutoring | S1 A1 Q2 | B1 B2 B3 Q1 | D1 | - |
| full-qwen3.6-35b | bakery | B1 B2 B3 S1 A1 Q1 Q2 | - | D2 | - |
| full-qwen3.6-35b | coldchain | B1 B2 S1 A1 Q1 | B3 | D2 | B1 |
| full-qwen3.6-35b | kennel | B1 B2 S1 A1 Q1 Q2 | B3 | D1 | B1 |
| full-qwen3.6-35b | museum | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | B1 |
| full-qwen3.6-35b | printshop | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | - |
| full-qwen3.6-35b | solarco | B1 B2 B3 S1 A1 Q1 | - | D1 | - |
| full-qwen3.6-35b | theater | B1 B2 B3 S1 A1 Q1 | - | D1 D2 | - |
| full-qwen3.6-35b | tutoring | B1 B2 B3 S1 A1 Q2 | Q1 | D1 D2 | - |

## Fixes (disposition / outcome when applied alone)

- static: none
- full-qwen3.6-35b: proposal_ready/no_effect: 1, proposal_ready/resolves: 3, rejected/harmful: 27, rejected/no_effect: 11, rejected/no_proposal: 17, rejected/resolves: 1, uncertain/harmful: 1, uncertain/no_effect: 36, uncertain/resolves: 19
