# project-bench-v4 results

- test2 / static: started 2026-12-12T15:23:47+00:00, commit , not frozen
- test2 / full-14b: started 2026-10-27T11:42:28+00:00, commit , not frozen
- test2 / full-3b-review-6cce4da0: started 2026-12-12T14:40:23+00:00, commit , not frozen
- test2 / full-14b: started 2026-12-12T15:24:21+00:00, commit , not frozen

| | static | full-14b | full-3b-review-6cce4da0 | full-14b-2026-12-12T15:24:21+00:00 |
|---|---|---|---|---|
| Projects | 8 | 8 | 8 | 8 |
| Seeded issues located (a finding on the place) | 29/55 (53%, 40% to 65%) | 39/55 (71%, 58% to 81%) | 46/55 (84%, 72% to 91%) | 51/55 (93%, 83% to 97%) |
| ... architecture | 4/8 (50%, 22% to 78%) | 8/8 (100%, 68% to 100%) | 7/8 (88%, 53% to 98%) | 7/8 (88%, 53% to 98%) |
| ... bug | 5/24 (21%, 9% to 40%) | 15/24 (62%, 43% to 79%) | 16/24 (67%, 47% to 82%) | 21/24 (88%, 69% to 96%) |
| ... quality | 13/15 (87%, 62% to 96%) | 10/15 (67%, 42% to 85%) | 15/15 (100%, 80% to 100%) | 15/15 (100%, 80% to 100%) |
| ... security | 7/8 (88%, 53% to 98%) | 6/8 (75%, 41% to 93%) | 8/8 (100%, 68% to 100%) | 8/8 (100%, 68% to 100%) |
| Seeded issues found (judge confirmed) | 29/55 (53%, 40% to 65%) | 28/55 (51%, 38% to 64%) | 30/55 (55%, 42% to 67%) | 46/55 (84%, 72% to 91%) |
| ... architecture | 4/8 (50%, 22% to 78%) | 4/8 (50%, 22% to 78%) | 4/8 (50%, 22% to 78%) | 5/8 (62%, 31% to 86%) |
| ... bug | 5/24 (21%, 9% to 40%) | 13/24 (54%, 35% to 72%) | 6/24 (25%, 12% to 45%) | 19/24 (79%, 60% to 91%) |
| ... quality | 13/15 (87%, 62% to 96%) | 7/15 (47%, 25% to 70%) | 13/15 (87%, 62% to 96%) | 14/15 (93%, 70% to 99%) |
| ... security | 7/8 (88%, 53% to 98%) | 4/8 (50%, 22% to 78%) | 7/8 (88%, 53% to 98%) | 8/8 (100%, 68% to 100%) |
| Located issues not judged yet | 0 | 0 | 0 | 0 |
| Findings | 44 | 166 | 150 | 325 |
| ... on a seeded issue | 42/44 (95%, 85% to 99%) | 72/166 (43%, 36% to 51%) | 81/150 (54%, 46% to 62%) | 107/325 (33%, 28% to 38%) |
| ... on a decoy | 2 | 9 | 5 | 10 |
| ... elsewhere (unlabelled) | 0 | 85 | 64 | 208 |
| Decoys flagged | 2/16 (12%, 4% to 36%) | 6/16 (38%, 18% to 61%) | 4/16 (25%, 10% to 50%) | 9/16 (56%, 33% to 77%) |
| Fixable issues fixed by the ready fixes | 0/32 (0%, 0% to 11%) | 1/32 (3%, 1% to 16%) | 0/32 (0%, 0% to 11%) | 3/32 (9%, 3% to 24%) |
| Fixable issues fixed by some fix | 0/32 (0%, 0% to 11%) | 14/32 (44%, 28% to 61%) | 9/32 (28%, 16% to 45%) | 19/32 (59%, 42% to 74%) |
| Ready fixes | 0 | 1 | 0 | 3 |
| Ready fixes that break a test | 0 | 0 | 0 | 0 |
| Median review time (s) | 2.51 | 852.06 | 243.74 | 1449.67 |
| Model calls | 0 | 693 | 830 | 1383 |

## Per project

| Arm | Project | Found | Missed | Decoys | Fixed |
|---|---|---|---|---|---|
| static | budget | S1 Q2 | B1 B2 B3 A1 Q1 | D1 | - |
| static | enrollment | B1 Q1 Q2 | B2 B3 S1 A1 | - | - |
| static | fleet | B2 S1 Q1 | B1 B3 A1 | - | - |
| static | forum | B1 S1 A1 Q1 Q2 | B2 B3 | - | - |
| static | hotel | B2 S1 A1 Q1 Q2 | B1 B3 | - | - |
| static | payroll | S1 Q1 Q2 | B1 B2 B3 A1 | D1 | - |
| static | ticketing | S1 A1 Q1 Q2 | B1 B2 B3 | - | - |
| static | weatherlog | B3 S1 A1 Q1 | B1 B2 Q2 | - | - |
| full-14b | budget | B1 B2 S1 A1 Q1 | B3 Q2 | D1 D2 | - |
| full-14b | enrollment | B1 B2 B3 S1 A1 Q1 | Q2 | - | - |
| full-14b | fleet | B1 B2 B3 A1 Q1 | S1 | D2 | - |
| full-14b | forum | B1 B2 A1 Q1 Q2 | B3 S1 | D2 | - |
| full-14b | hotel | B2 B3 S1 A1 Q1 | B1 Q2 | D1 | B2 |
| full-14b | payroll | S1 A1 Q1 | B1 B2 B3 Q2 | D1 | - |
| full-14b | ticketing | B3 S1 A1 Q2 | B1 B2 Q1 | - | - |
| full-14b | weatherlog | B2 B3 S1 A1 Q1 Q2 | B1 | - | - |
| full-3b-review-6cce4da0 | budget | B3 S1 Q1 Q2 | B1 B2 A1 | D1 | - |
| full-3b-review-6cce4da0 | enrollment | B1 B2 B3 S1 A1 Q1 Q2 | - | - | - |
| full-3b-review-6cce4da0 | fleet | B1 B2 B3 S1 A1 Q1 | - | - | - |
| full-3b-review-6cce4da0 | forum | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-3b-review-6cce4da0 | hotel | B1 B2 S1 A1 Q1 Q2 | B3 | - | - |
| full-3b-review-6cce4da0 | payroll | B3 S1 A1 Q1 Q2 | B1 B2 | D1 D2 | - |
| full-3b-review-6cce4da0 | ticketing | B1 B3 S1 A1 Q1 Q2 | B2 | - | - |
| full-3b-review-6cce4da0 | weatherlog | B3 S1 A1 Q1 Q2 | B1 B2 | - | - |
| full-14b | budget | B1 B2 S1 A1 Q1 Q2 | B3 | D1 D2 | - |
| full-14b | enrollment | B1 B2 B3 S1 A1 Q1 Q2 | - | D2 | - |
| full-14b | fleet | B1 B2 B3 S1 Q1 | A1 | - | - |
| full-14b | forum | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 D2 | B1 |
| full-14b | hotel | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | B2 B3 |
| full-14b | payroll | B1 S1 A1 Q1 Q2 | B2 B3 | D1 | - |
| full-14b | ticketing | B1 B2 B3 S1 A1 Q1 Q2 | - | D1 | - |
| full-14b | weatherlog | B1 B2 B3 S1 A1 Q1 Q2 | - | D2 | - |

## Fixes (disposition / outcome when applied alone)

- static: none
- full-14b: proposal_ready/resolves: 1, rejected/harmful: 23, rejected/no_effect: 12, rejected/no_proposal: 7, rejected/resolves: 1, uncertain/harmful: 2, uncertain/no_effect: 21, uncertain/resolves: 9
- full-3b-review-6cce4da0: failed/no_proposal: 1, rejected/harmful: 45, rejected/no_effect: 30, rejected/no_proposal: 8, rejected/resolves: 2, uncertain/harmful: 3, uncertain/no_effect: 12, uncertain/resolves: 5
- full-14b-2026-12-12T15:24:21+00:00: proposal_ready/resolves: 3, rejected/harmful: 62, rejected/no_effect: 29, rejected/no_proposal: 6, rejected/resolves: 6, uncertain/harmful: 3, uncertain/no_effect: 42, uncertain/resolves: 9
