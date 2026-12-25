# IaC-Eval policy audit — v1.1 and independent validation

See [Codebook v1.1](methodology/codebook_v1_1.md) and [automatic results](results/auto_v1_1/auto_summary_v1_1.json).

- 458 policies; 5,530 static source-check candidates.
- 5,507 candidates have both primary labels; 23 remain structurally unresolved (15 bare aggregates, seven quantifier wrappers, one undefined helper).
- 99.58% label coverage is not accuracy. The AI-assisted development alignment is not independent validation. The original v1.0 results and review snapshot are preserved.

## Reproduce classification

From the repository root, after obtaining the original dataset/policies as described in `audit/data_manifest.md`, use OPA 0.70.0 and Python 3:

```bash
python audit/methodology/classify_policies_v1_1.py
```

The classifier refuses to overwrite an existing output directory. For a repeat experiment, use a new `--output-dir` path. The v1.0 engine remains a dependency.

## Independent reviewers

The coordinator supplies two private ZIP packets containing the same 30 randomly stratified policies and blank annotation/completion tables. Reviewers must not open the automatic results, previous labels, or the other reviewer's annotations, and must not use AI to generate or verify labels. Read the supplied codebook, independently extract source-check candidates and annotate both axes and unit roles. Submit `annotations.csv` and `policy_completion.csv` privately to the coordinator. Do not commit individual annotations, sample IDs or packets before adjudication. The coordinator freezes both submissions before resolving disagreements and comparing against locked automatic predictions.

The preparation script is `audit/methodology/prepare_independent_validation_v1_1.py`; the team must agree to freeze the codebook and sample protocol before running with `--confirm-codebook-frozen`. Validation packets and working files are ignored under `audit/validation/` to preserve the blind review. Report the eligible-frame scope and the lack of independent support for rare labels; do not claim validated accuracy until the human evaluation has completed.
