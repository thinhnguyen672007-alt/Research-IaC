# IaC-Eval policy audit

Research snapshot: static investigation of 458 original Rego policies. See [dataset attribution and input hash](data_manifest.md).

## Reproduce

Run commands from the repository root. Use Python 3 and OPA 0.70.0 (the OPA version used for these results). Terraform 1.9.8 was installed in the study environment; this static phase does not require Terraform or cloud resources.

```bash
# Restore the dataset CSV as described in audit/data_manifest.md first.
python audit/extract_policies.py
python audit/check_policies.py
python audit/methodology/select_pilot_sample.py
python audit/methodology/classify_policies_v1.py --repo . --overwrite
```

The extraction and check scripts write their outputs. The last command intentionally overwrites the generated classification outputs; keep a copy if you have since made changes. The pilot annotations are committed as an AI-assisted snapshot. The optional `fill_remaining_pilot_annotations.py --dry-run --repo .` checks the draft generation against the original policies and does not write annotations. Do not overwrite independent future annotations.

## Recorded results

- 458 original policies; all 458 parsed by the AST classifier.
- OPA compilation: 457 passed, 1 failed (task 129).
- 14 pilot tasks; 202 AI-assisted source-check annotations.
- 5,530 automatic source-check candidates: 5,436 draft-labelled, 94 flagged for review (across 59 policies).
- 98.3% draft label coverage, **not classification accuracy**.

## Methodology and limitations

- See `methodology/codebook_v1_0.md` for the provisional two-axis codebook. Earlier codebook and addendum are retained as historical records.
- The pilot is for calibration; the AI-assisted review is not an independent second rater. Pilot alignment is diagnostic, not independent validation.
- These counts describe source-check candidates, not confirmed evaluator defects or runtime behavior. Some candidates are unreachable or belong to a policy with a compile error.
- Independent annotation/validation, resolution of flagged candidates, Terraform plan evaluation and controlled semantic test cases remain future work.
