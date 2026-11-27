# SQL Repair Agent, revision 3

The official DASE7506 scorer awarded **204/240 (85.00%)** on the complete test split. Each correct query passed all three grading instances. Revision 2 scored 203/240. Revision 3 recovered two questions and lost one. Validation improved from 107/120 to **116/120 (96.67%)**.

The grading agent checks the exact draft, requests the fixed hints and schema, and seeks a checked public match. It can preserve that answer or investigate a specific ambiguity, for example a numeric ordering key in an alphabetical request or a comparison attached to the wrong named entity. When early checks fail, it can build additional query plans with the remaining tool budget. It reuses observations from this episode, including measured counts, value spellings and failures shared by a family of candidates.

## Reproduce the test run

Extract the ZIP into a directory that contains the unchanged `MP3_SQL_student_package/` course release. The ZIP creates `submission/`. Use a fresh output directory and a Linux environment with Python 3.12.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r submission/requirements.txt
(cd MP3_SQL_student_package && python -m mp3_sql.check_data)
python submission/reproduce.py --package MP3_SQL_student_package --split test --variant full --out rerun
```

The only runtime package is SQLGlot 27.29.0. With a local wheel directory, install it using `python -m pip install --no-index --find-links /path/to/wheels -r submission/requirements.txt`. Prediction and scoring run offline. The wrapper pins four available CPUs, enforces a 2 GiB per-process virtual-address limit, and records process-tree measurements. The grading agent reads its local configuration, the bundled numerical weights and its official observations.

Under the wrapper, the two official commands run from `MP3_SQL_student_package/`, with `S` set to the absolute submission directory and `OUT` to a fresh absolute output directory.

```bash
export PYTHONPATH="$S" PYTHONHASHSEED=0 MALLOC_ARENA_MAX=2 PYTHONDONTWRITEBYTECODE=1
python -m mp3_sql.predict --split test --workers 4 --method "$S/submission.py" \
  --checkpoint "$S/configs/full.json" --output "$OUT/test.json"
python -m mp3_sql.score --split test --workers 4 \
  --predictions "$OUT/test.json" --output "$OUT/test-score.json"
```

Compare `correct`, `n`, `accuracy` and `per_question` in the reproduced and archived scores. The complete `predictions` arrays can also be compared directly. The official JSON embeds elapsed time, which can change the file hashes across reruns.

## Validation ablations

```bash
for config in submission/configs/*.json
do
  variant=$(basename "$config" .json)
  python submission/reproduce.py --package MP3_SQL_student_package \
    --split validation --variant "$variant" --out "validation-$variant"
done
python submission/reproduce.py --package MP3_SQL_student_package --split validation --variant starter --out validation-starter
```

Each named ablation changes one setting relative to `configs/full.json`. The original course entry point supplies the additional starter baseline. `validation-summary.json` contains the measured scores, tool counts and paired outcomes. `comparison.json` compares the previous and revised submissions using the same benchmark and evaluator identities.

## Rebuild the non-LLM weights

The release contains 6,001 numerical coefficients for 17 logistic classifiers. They estimate the structure of a query from the question, example header, draft and fixed course hints. The actual runtime parameter count for live language models is zero. Training uses 480 training questions, their course-provided gold SQL and train-only tool observations. A brief training rollout checks the exact original draft before requesting its cached hints.

From the same directory and activated environment, the following optional commands reproduce the weights. NumPy is a training-only dependency.

```bash
python -m pip install -r submission/training/requirements.txt
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python submission/training/fit.py --package MP3_SQL_student_package \
  --work fit-work --out fit-weights
cmp fit-weights/structure-weights.json submission/structure-weights.json
```

`training-log.json` records the bank identities, feature count, hyperparameters and weight hash. `training/training-cost.json` records a separate full fitting run including its official training rollouts. The packaged weights are loaded by the standard library from the directory containing `intent_prior.py`.

## Files

| File | Contents |
| --- | --- |
| `submission.py`, `configs/` | Entry point, per-episode policy and ablation configurations |
| `repair_sql.py`, `relational_edits.py` | Validated query parsing, schema catalog, projection, aggregation, joins and ordering edits |
| `semantic_sql.py`, `query_plan.py`, `precision_edits.py` | Entity and predicate grounding, foreign-key plans, count bounds and column origins |
| `measure_plans.py`, `grain_plans.py`, `clause_plans.py` | Scalar comparisons, grouping by entity, ordering and grounded Boolean combinations |
| `predicate_edits.py`, `cue_edits.py`, `relationship_score.py` | Named-entity filters, literal handling, relation and ordering checks |
| `search_memory.py`, `domain_search.py`, `feedback_edits.py`, `monotone.py` | Verified spellings, targeted public lookups, ambiguity checks and pruning by filter containment |
| `evidence.py`, `recovery.py` | Feedback-based elimination of candidates, clause recombination and recovery from incomplete foreign-key metadata |
| `value_probe.py`, `literal_lookup.py` | Bounded, read-only categorical lookups through the official execute tool |
| `intent_prior.py`, `structure-weights.json`, `training/`, `training-log.json` | Numerical structure model, training source, configuration and records |
| `reproduce.py`, `requirements.txt` | Official evaluation launcher and pinned runtime dependency |
| `report.pdf`, `comparison.json`, `validation-summary.json` | Report, revision comparison and controlled ablations |
| `outputs/test.json`, `outputs/test-score.json`, `outputs/run-metrics.json` | Unmodified official test predictions, score and separate resource measurements |

## Provenance and assistance

The data and fixed model generations came from the DASE7506 public evaluation release v3. Its NOTICE attributes Spider to Yu et al. (EMNLP 2018) and the course modifications to CC BY-SA 4.0. Exact database and upstream model revisions are recorded in the report. OpenAI Codex (GPT-6) assisted with design, implementation, training, evaluation, diagnosis and report writing. Development used training tasks, regular validation and validation with the fixed hints disabled. Two earlier frozen candidates in this round scored 202/240 and 203/240 on the public test split. The final configuration was frozen before its official run. The shipped numerical weights match the revision 2 weights byte for byte.
