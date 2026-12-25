# Dataset provenance

- Source: [IaC-Eval dataset by AutoIaC Project](https://huggingface.co/datasets/autoiac-project/iac-eval) (DOI: 10.57967/hf/2400).
- Upstream dataset license: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), as stated on the dataset card.
- Original dataset content remains attributed to the upstream creators. The 458 Rego files are verbatim extracts of the `Rego intent` column, with task IDs based on the CSV row order. The annotation and classification tables add analytical labels to the original policy expressions.
- Input: `audit/data/data.csv` (458 rows, UTF-8 CSV).
- SHA-256 of the local input: `f9be349e27595efa2bc362fb46917c4fcdd939dc5173a593c1efef2c3e59335f`.
- Initial benchmark code commit for this audit: `b75a90b`.

The raw CSV is deliberately not committed. Obtain it from the original dataset repository and place it at `audit/data/data.csv`. Verify the SHA-256 above to confirm you are using the same bytes. Do not commit private credentials, local plans, or execution logs.
