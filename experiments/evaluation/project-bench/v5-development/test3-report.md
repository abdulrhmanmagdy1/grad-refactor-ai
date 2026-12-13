# project-bench-v4 results

- test3 / full-14b: started 2026-12-12T18:59:51+00:00, commit , not frozen
- test3 / full-14b: started 2026-12-13T00:32:31+00:00, commit , not frozen
- test3 / full-qwen3.6-35b: started 2026-12-13T08:24:44+00:00, commit , not frozen

| | full-14b | full-14b-2026-12-13T00:32:31+00:00 | full-qwen3.6-35b |
|---|---|---|---|
| Projects | 8 | 8 | 8 |
| Seeded issues located (a finding on the place) | 48/53 (91%, 80% to 96%) | 49/53 (92%, 82% to 97%) | 47/53 (89%, 77% to 95%) |
| ... architecture | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) |
| ... bug | 22/24 (92%, 74% to 98%) | 22/24 (92%, 74% to 98%) | 22/24 (92%, 74% to 98%) |
| ... quality | 12/13 (92%, 67% to 99%) | 12/13 (92%, 67% to 99%) | 11/13 (85%, 58% to 96%) |
| ... security | 7/8 (88%, 53% to 98%) | 8/8 (100%, 68% to 100%) | 7/8 (88%, 53% to 98%) |
| Seeded issues found (judge confirmed) | 38/53 (72%, 58% to 82%) | 41/53 (77%, 64% to 87%) | 44/53 (83%, 71% to 91%) |
| ... architecture | 4/8 (50%, 22% to 78%) | 5/8 (62%, 31% to 86%) | 6/8 (75%, 41% to 93%) |
| ... bug | 18/24 (75%, 55% to 88%) | 18/24 (75%, 55% to 88%) | 20/24 (83%, 64% to 93%) |
| ... quality | 9/13 (69%, 42% to 87%) | 11/13 (85%, 58% to 96%) | 11/13 (85%, 58% to 96%) |
| ... security | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) |
| Located issues not judged yet | 0 | 0 | 0 |
| Findings | 311 | 370 | 155 |
| ... on a seeded issue | 91/311 (29%, 24% to 35%) | 107/370 (29%, 25% to 34%) | 85/155 (55%, 47% to 62%) |
| ... on a decoy | 14 | 18 | 9 |
| ... elsewhere (unlabelled) | 206 | 245 | 61 |
| Decoys flagged | 11/16 (69%, 44% to 86%) | 9/16 (56%, 33% to 77%) | 8/16 (50%, 28% to 72%) |
| Fixable issues fixed by the ready fixes | 4/32 (12%, 5% to 28%) | 2/32 (6%, 2% to 20%) | 8/32 (25%, 13% to 42%) |
| Fixable issues fixed by some fix | 18/32 (56%, 39% to 72%) | 17/32 (53%, 36% to 69%) | 23/32 (72%, 55% to 84%) |
| Ready fixes | 5 | 3 | 9 |
| Ready fixes that break a test | 0 | 0 | 0 |
| Median review time (s) | 1480.09 | 1494.32 | 473.4 |
| Model calls | 1413 | 1433 | 930 |

## Per project

| Arm | Project | Found | Missed | Decoys | Fixed |
|---|---|---|---|---|---|
| full-14b | crm | B1 B2 S1 Q1 Q2 | B3 A1 | D1 D2 | B2 |
| full-14b | delivery | B1 B2 B3 S1 A1 Q1 | - | D1 | B1 |
| full-14b | gym | B2 B3 S1 A1 Q1 Q2 | B1 | D2 | - |
| full-14b | helpdesk | B1 B2 B3 S1 A1 Q1 | - | D2 | - |
| full-14b | orders | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-14b | pharmacy | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | B1 |
| full-14b | rental | B1 B2 B3 A1 Q2 | S1 Q1 | D1 D2 | B3 |
| full-14b | voting | B1 B2 B3 S1 A1 Q1 | - | D2 | - |
| full-14b | crm | B1 B2 B3 S1 Q1 Q2 | A1 | D1 D2 | B2 |
| full-14b | delivery | B1 B2 B3 S1 A1 Q1 | - | D2 | B1 |
| full-14b | gym | B2 B3 S1 A1 Q1 Q2 | B1 | D1 D2 | - |
| full-14b | helpdesk | B1 B2 B3 S1 A1 Q1 | - | D2 | - |
| full-14b | orders | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-14b | pharmacy | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-14b | rental | B2 B3 S1 A1 Q2 | B1 Q1 | D1 | - |
| full-14b | voting | B1 B2 B3 S1 A1 Q1 | - | - | - |
| full-qwen3.6-35b | crm | B1 B2 S1 Q1 Q2 | B3 A1 | D1 D2 | B2 S1 |
| full-qwen3.6-35b | delivery | B1 B2 B3 S1 A1 Q1 | - | D1 D2 | B1 |
| full-qwen3.6-35b | gym | B1 B2 B3 S1 A1 Q2 | Q1 | - | B2 B3 S1 |
| full-qwen3.6-35b | helpdesk | B1 B2 B3 S1 A1 Q1 | - | D1 D2 | - |
| full-qwen3.6-35b | orders | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-qwen3.6-35b | pharmacy | B1 B2 B3 S1 A1 Q1 Q2 | - | D2 | B1 |
| full-qwen3.6-35b | rental | B1 B2 B3 A1 Q2 | S1 Q1 | - | - |
| full-qwen3.6-35b | voting | B1 B3 S1 A1 Q1 | B2 | - | S1 |

## Fixes (disposition / outcome when applied alone)

- full-14b: proposal_ready/no_effect: 1, proposal_ready/resolves: 4, rejected/harmful: 64, rejected/no_effect: 18, rejected/no_proposal: 10, rejected/resolves: 2, uncertain/no_effect: 49, uncertain/resolves: 10
- full-14b-2026-12-13T00:32:31+00:00: proposal_ready/no_effect: 1, proposal_ready/resolves: 2, rejected/harmful: 78, rejected/no_effect: 16, rejected/no_proposal: 7, rejected/resolves: 2, uncertain/harmful: 1, uncertain/no_effect: 39, uncertain/resolves: 10
- full-qwen3.6-35b: proposal_ready/no_effect: 1, proposal_ready/resolves: 8, rejected/harmful: 20, rejected/no_effect: 5, rejected/no_proposal: 10, uncertain/no_effect: 33, uncertain/resolves: 15
