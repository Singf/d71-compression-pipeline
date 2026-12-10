# Release validation for compressed LLMs

A baseline and a compressed candidate both answer six of eight questions correctly. The candidate now misses Q1 and gets Q7 right. Should it replace the baseline?

I built a Python pipeline that compares saved evaluation results and requires explicit approval before updating the local release record. For this individual AIFFEL project, I extended the supplied fixtures and 14 baseline tests with ratio-based thresholds, a reviewer report, and 11 boundary tests. [Full write-up in Korean](README.md)

## One candidate, two decisions

The default policy allows up to 1% regressions. On eight questions that rounds down to zero, so Q1 blocks the candidate. Raising the minimum allowance to one makes the same candidate eligible for review. The report still identifies the lost answer on Q1 and the gain on Q7. Of six synthetic fixtures, only this decision changed. [Default report](work_d71/review_report.txt) · [Alternative report](work_d71/review_report_alternate.txt)

## What the tests show

| Question | Recorded result |
| --- | --- |
| Can a total score hide a regression? | Two 1,000-question cases each lose three correct answers overall. Only the case with 11 regressions crosses the 1% limit. [Boundary tests](work_d71/test_my_boundary.py) |
| Does retrying a release destroy its rollback target? | After promoting A and then B, reapproving B leaves both records byte-identical. A rejected candidate leaves the current record intact. Rollback restores A. [Release rehearsal](work_d71/rehearsal_evidence.json) |

## Reproduce the Q1 decision

Run from the repository root with Python 3.12.

```bash
cd work_d71
python release_cli.py --pair cases/same_total_flip/pair.json --rules rules.json --check-only
```

Expect exit code 1 and Q1 in the rejection reasons. The [local test log](work_d71/ci_test.log) records 25 passing tests. The experiment uses synthetic JSON on CPU and covers evaluation logic and one-step local rollback. GPU performance and live deployment require separate measurements.
