# IaC-Eval policy classification — Codebook v1.0
**Date:** 2026-12-25 | **Status:** Pilot-agreed operational draft; independent reliability evaluation pending.

## Basis and scope
- Deductive basis: IaC-Eval (Kon et al., NeurIPS 2024), §2.3, valid resources, optional and required attributes, dependencies and resource counts: https://proceedings.neurips.cc/paper_files/paper/2024/file/f26b29298ae8acd94bd7e839688e329b-Paper-Datasets_and_Benchmarks_Track.pdf
- Inductive basis: 14 pilot policies (12 difficulty-stratified random, seed 42, plus known tasks 001 and 129); 202 AI-assisted source-check annotations. These are calibration data, not independent gold labels.
- Technical basis: Terraform JSON format (https://developer.hashicorp.com/terraform/internals/json-format) and OPA policy language/built-ins (https://www.openpolicyagent.org/docs/policy-language).
- Method basis: directed/conventional content analysis (Hsieh & Shannon, 2005, https://doi.org/10.1177/1049732305276687) and independent coder reliability (O'Connor & Joffe, 2020, https://doi.org/10.1177/1609406919899220).
- Static source classification, NOT Terraform execution, policy correctness, or confirmed defect detection.

## A. Target (one primary target per check)
| Label | Definition | Include / exclude |
|---|---|---|
| T1 | Resource existence/type | Resource type predicate under existential selection; not proof of exact cardinality. |
| T2 | Attribute | Attribute existence, value, type or content; ID/ARN non-null alone is an attribute check; node/capacity count as a numeric attribute. |
| T3 | Resource cardinality | Explicit count/quantity constraint over resource collection; not a numeric resource attribute or bare aggregation without a bound. |
| T4 | Relationship | Explicit reference metadata existence or reference/ID comparison; existence of a reference does NOT prove correct target identity. |
| T0 | Other/unclear | Target not safely identifiable or no explicit intended constraint; route to review, no forced inference. |

## B. Primary mechanism (one per check)
| Label | Definition | Example / boundary |
|---|---|---|
| M1 | Presence | Bare field or reference metadata, non-null presence (including `!= null`); notes record limited target identity. |
| M2 | Value comparison | Equality, unification of already selected data, inequality, numeric/range comparison (except specializations below). |
| M3 | String matching | Substring/prefix/suffix/regex matching; literal equality is M2 unless explicit reference comparison M5. |
| M4 | Structured data check | Explicit JSON parsing/structured-data validation or check using traceable decoded data; ordinary plan attribute access alone is not M4. |
| M5 | Reference checking | Explicit comparison of reference/relationship identities; may use equality/inequality; note fixed address constraints. |
| M6 | Aggregation | Count or other aggregation; classify target T3 only when resource cardinality constraint identifiable; bare count is T0. |
| M7 | Negation | Explicit logical negation; not mere non-null or ordinary inequality. Negated helper call may have unclear target. |
| M8 | Set membership | Membership/allowlist lookup, e.g. task 418 L78 and task 020 L223. Approved for pilot Codebook by Thinh. |
| M9 | Type validation | Type predicate: e.g. is_boolean in task 050 L17. Approved for pilot Codebook by Thinh. |
| M0 | Other/unclear | Mechanism cannot be established or unsupported construction; human review required. |

**Precedence:** explicit negation → M7; aggregation → M6; type → M9; known set membership → M8; explicit structured-data operation/decoded lineage → M4; text matching → M3; relationship comparison → M5; presence/non-null → M1; comparison → M2; fallback M0. Notes can retain secondary operations; labels are primary, not exhaustive. For membership in an aggregation/iteration, mere iteration is not a check. Automated recognition may yield T0/M0 when dataflow is unclear.

## C. Defect labels (separate, not inferred by this classifier)
D1 compilation; D2 overly strict surface matching; D3 missing semantic check; D4 missing relationship check; D5 requirement inconsistency; D0 not established. Record suspected/confirmed/not-confirmed, the prompt requirement, source evidence, controlled input and independent label. An operator or missing keyword alone is NOT a defect.

## Unit and scope
- A source predicate occurrence is one annotation, with rule, branch, line and column. Conditions inside comprehensions are distinct predicates even on one source line. Do not count header/default, comment, variable declaration or simple data-binding assignment. Do not count ordinary helper calls again. Unclear nontrivial expressions remain T0/M0. Calls under explicit logical negation are eligible for a separate negation annotation.
- Record repeated rule alternatives; do not collapse duplicates into unique requirements. Separate all static source annotations from execution coverage: compile-error policy rows marked STATIC_ONLY_COMPILE_ERROR; parameterized helpers with no static path from zero-argument roots marked NO_STATIC_ROOT_PATH (heuristic). Reachability is NOT proof of execution.
- Task 129 compilation defect confirmed in OPA 0.70.0, its source still analyzed. Task 330 unreferenced private_subnet_ids helper is static only.

## Automatic classification and validation
Use OPA parse JSON AST with source locations. Label by transparent primary-mechanism rules plus conservative target heuristics; not a full semantic/dataflow analyzer. Report unresolved labels, parse errors, static-check status, raw expression evidence and counts. If classifier differs from pilot AI annotations, review the differences rather than silently changing pilot labels. Pilot overlap is only a calibration diagnostic.
Before claiming validated accuracy, freeze decision rules, independently annotate a separate audit sample (including missed/extra check units), measure agreement and classifier precision/recall per label, report unresolved cases and limitations. Do not claim that every source check actually executed or that a policy is incorrect on these counts alone.
