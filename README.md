# DASE7506 Project 3 — SQL Repair Agent

The official scorer marked **204 of 240 test questions correct (85.00%)**. Each correct query passed on all three grading databases.

The [agent](submission/submission.py) checks the draft SQL against SQLite, reads the fixed course hints, and uses database feedback to select or revise a query. The [report](submission/report.pdf) describes the method, ablations, resource use, and AI assistance.

## Reproduce the test score

Use Linux and Python 3.12. Place the extracted official `MP3_SQL_student_package/` directory next to `submission/`, then run these commands from the repository root.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r submission/requirements.txt
(cd MP3_SQL_student_package && python -m mp3_sql.check_data)
python submission/reproduce.py --package MP3_SQL_student_package --split test --variant full --out rerun
```

The [reproduction guide](submission/README.md) includes the pinned dependency, CPU and memory limits, validation experiments, and training commands.

## Submission files

- [Immutable source ZIP for the course form](https://github.com/Selectoup/dase7506-mp3/releases/download/mp3-v3/MP3-SQL-Repair-v3-7aab4c32f267.zip)
- [Official test-score JSON](submission/outputs/test-score.json)
- [Complete test predictions](submission/outputs/test.json)
