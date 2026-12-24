import csv
from pathlib import Path

DATA_PATH = Path("audit/data/data.csv")
OUTPUT_DIR = Path("audit/policies")

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

with DATA_PATH.open(
    encoding="utf-8-sig",
    newline=""
) as file:
    reader = csv.DictReader(file)
    rows = list(reader)

assert len(rows) == 458, "Dataset phải có 458 tasks"

for index, row in enumerate(rows, start=1):
    policy = row["Rego intent"]

    filename = f"task_{index:03d}.rego"
    filepath = OUTPUT_DIR / filename

    filepath.write_bytes(policy.encode("utf-8"))

print(f"Successfully extracted {len(rows)} policies.")