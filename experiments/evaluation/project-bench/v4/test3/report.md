# project-bench-v4 results

- test3 / static: started 2026-12-12T18:59:15+00:00, commit , not frozen
- test3 / full-14b: started 2026-12-12T18:59:51+00:00, commit , not frozen

| | static | full-14b |
|---|---|---|
| Projects | 8 | 8 |
| Seeded issues located (a finding on the place) | 23/53 (43%, 31% to 57%) | 48/53 (91%, 80% to 96%) |
| ... architecture | 4/8 (50%, 22% to 78%) | 7/8 (88%, 53% to 98%) |
| ... bug | 5/24 (21%, 9% to 40%) | 22/24 (92%, 74% to 98%) |
| ... quality | 9/13 (69%, 42% to 87%) | 12/13 (92%, 67% to 99%) |
| ... security | 5/8 (62%, 31% to 86%) | 7/8 (88%, 53% to 98%) |
| Seeded issues found (judge confirmed) | 23/53 (43%, 31% to 57%) | 38/53 (72%, 58% to 82%) |
| ... architecture | 4/8 (50%, 22% to 78%) | 4/8 (50%, 22% to 78%) |
| ... bug | 5/24 (21%, 9% to 40%) | 18/24 (75%, 55% to 88%) |
| ... quality | 9/13 (69%, 42% to 87%) | 9/13 (69%, 42% to 87%) |
| ... security | 5/8 (62%, 31% to 86%) | 7/8 (88%, 53% to 98%) |
| Located issues not judged yet | 0 | 0 |
| Findings | 30 | 311 |
| ... on a seeded issue | 29/30 (97%, 83% to 99%) | 91/311 (29%, 24% to 35%) |
| ... on a decoy | 1 | 14 |
| ... elsewhere (unlabelled) | 0 | 206 |
| Decoys flagged | 1/16 (6%, 1% to 28%) | 11/16 (69%, 44% to 86%) |
| Fixable issues fixed by the ready fixes | 0/32 (0%, 0% to 11%) | 4/32 (12%, 5% to 28%) |
| Fixable issues fixed by some fix | 0/32 (0%, 0% to 11%) | 18/32 (56%, 39% to 72%) |
| Ready fixes | 0 | 5 |
| Ready fixes that break a test | 0 | 0 |
| Median review time (s) | 2.67 | 1480.09 |
| Model calls | 0 | 1413 |

Paired detection, located (first arm vs second arm, same issues): both 23, only first 0, only second 25, neither 5, exact McNemar p = 0.0.

Paired detection, judge confirmed (first arm vs second arm, same issues): both 23, only first 0, only second 15, neither 15, exact McNemar p = 6.1e-05.

## Per project

| Arm | Project | Found | Missed | Decoys | Fixed |
|---|---|---|---|---|---|
| static | crm | B1 S1 Q1 Q2 | B2 B3 A1 | - | - |
| static | delivery | S1 A1 Q1 | B1 B2 B3 | - | - |
| static | gym | S1 A1 Q2 | B1 B2 B3 Q1 | - | - |
| static | helpdesk | B1 S1 Q1 | B2 B3 A1 | - | - |
| static | orders | B1 Q1 | B2 B3 S1 A1 Q2 | D1 | - |
| static | pharmacy | B1 A1 Q2 | B2 B3 S1 Q1 | - | - |
| static | rental | B3 A1 Q2 | B1 B2 S1 Q1 | - | - |
| static | voting | S1 Q1 | B1 B2 B3 A1 | - | - |
| full-14b | crm | B1 B2 S1 Q1 Q2 | B3 A1 | D1 D2 | B2 |
| full-14b | delivery | B1 B2 B3 S1 A1 Q1 | - | D1 | B1 |
| full-14b | gym | B2 B3 S1 A1 Q1 Q2 | B1 | D2 | - |
| full-14b | helpdesk | B1 B2 B3 S1 A1 Q1 | - | D2 | - |
| full-14b | orders | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-14b | pharmacy | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | B1 |
| full-14b | rental | B1 B2 B3 A1 Q2 | S1 Q1 | D1 D2 | B3 |
| full-14b | voting | B1 B2 B3 S1 A1 Q1 | - | D2 | - |

## Fixes (disposition / outcome when applied alone)

- static: none
- full-14b: proposal_ready/no_effect: 1, proposal_ready/resolves: 4, rejected/harmful: 64, rejected/no_effect: 18, rejected/no_proposal: 10, rejected/resolves: 2, uncertain/no_effect: 49, uncertain/resolves: 10
