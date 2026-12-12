# project-bench-v4 results

- test4 / static: started 2026-12-12T18:58:51+00:00, commit , not frozen
- test4 / full-14b: started 2026-12-12T18:59:26+00:00, commit , not frozen

| | static | full-14b |
|---|---|---|
| Projects | 8 | 8 |
| Seeded issues located (a finding on the place) | 24/53 (45%, 33% to 59%) | 49/53 (92%, 82% to 97%) |
| ... architecture | 5/8 (62%, 31% to 86%) | 8/8 (100%, 68% to 100%) |
| ... bug | 5/24 (21%, 9% to 40%) | 21/24 (88%, 69% to 96%) |
| ... quality | 7/13 (54%, 29% to 77%) | 12/13 (92%, 67% to 99%) |
| ... security | 7/8 (88%, 53% to 98%) | 8/8 (100%, 68% to 100%) |
| Seeded issues found (judge confirmed) | 23/53 (43%, 31% to 57%) | 37/53 (70%, 56% to 80%) |
| ... architecture | 5/8 (62%, 31% to 86%) | 6/8 (75%, 41% to 93%) |
| ... bug | 4/24 (17%, 7% to 36%) | 16/24 (67%, 47% to 82%) |
| ... quality | 7/13 (54%, 29% to 77%) | 8/13 (62%, 36% to 82%) |
| ... security | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) |
| Located issues not judged yet | 0 | 0 |
| Findings | 35 | 336 |
| ... on a seeded issue | 30/35 (86%, 71% to 94%) | 95/336 (28%, 24% to 33%) |
| ... on a decoy | 5 | 22 |
| ... elsewhere (unlabelled) | 0 | 219 |
| Decoys flagged | 5/16 (31%, 14% to 56%) | 13/16 (81%, 57% to 93%) |
| Fixable issues fixed by the ready fixes | 0/32 (0%, 0% to 11%) | 3/32 (9%, 3% to 24%) |
| Fixable issues fixed by some fix | 0/32 (0%, 0% to 11%) | 17/32 (53%, 36% to 69%) |
| Ready fixes | 0 | 3 |
| Ready fixes that break a test | 0 | 0 |
| Median review time (s) | 2.55 | 1422.65 |
| Model calls | 0 | 1418 |

Paired detection, located (first arm vs second arm, same issues): both 24, only first 0, only second 25, neither 4, exact McNemar p = 0.0.

Paired detection, judge confirmed (first arm vs second arm, same issues): both 23, only first 0, only second 14, neither 16, exact McNemar p = 0.000122.

## Per project

| Arm | Project | Found | Missed | Decoys | Fixed |
|---|---|---|---|---|---|
| static | boatyard | B2 S1 A1 Q1 | B1 B3 Q2 | - | - |
| static | catering | S1 A1 Q2 | B1 B2 B3 Q1 | D1 D2 | - |
| static | claims | B1 S1 A1 Q1 | B2 B3 | - | - |
| static | coworking | S1 Q2 | B1 B2 B3 A1 Q1 | - | - |
| static | festival | B2 A1 Q1 | B1 B3 S1 | - | - |
| static | harvest | S1 | B1 B2 B3 A1 Q1 Q2 | D1 D2 | - |
| static | laundromat | B3 S1 A1 Q1 | B1 B2 | - | - |
| static | translation | B3 S1 Q1 | B1 B2 A1 Q2 | D1 | - |
| full-14b | boatyard | B1 B2 S1 A1 Q1 Q2 | B3 | D1 | B2 |
| full-14b | catering | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | - |
| full-14b | claims | B1 B2 S1 A1 Q1 | B3 | D1 D2 | - |
| full-14b | coworking | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | - |
| full-14b | festival | B1 B2 B3 S1 A1 Q1 | - | D1 | B2 |
| full-14b | harvest | B1 B2 B3 S1 A1 Q2 | Q1 | D1 D2 | - |
| full-14b | laundromat | B1 B3 S1 A1 Q1 | B2 | D2 | - |
| full-14b | translation | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | B3 |

## Fixes (disposition / outcome when applied alone)

- static: none
- full-14b: proposal_ready/resolves: 3, rejected/harmful: 47, rejected/no_effect: 39, rejected/no_proposal: 6, rejected/resolves: 3, uncertain/harmful: 3, uncertain/no_effect: 48, uncertain/resolves: 11
