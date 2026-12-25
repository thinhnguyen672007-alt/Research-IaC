import csv
import random
from collections import defaultdict
from pathlib import Path

random.seed(42)

with open("audit/data/data.csv",
          encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

groups = defaultdict(list)

# Hai task đã biết, dành cho việc hiệu chỉnh Codebook
known_tasks = {1, 129}

for index, row in enumerate(rows, start=1):
    if index not in known_tasks:
        difficulty = row["Difficulty"]
        groups[difficulty].append(index)

selected = set(known_tasks)

# Chọn ngẫu nhiên tối đa 2 task ở mỗi độ khó
for difficulty in sorted(groups):
    group = groups[difficulty]
    selected.update(
        random.sample(group, min(2, len(group)))
    )

output = Path("audit/methodology/pilot_sample.csv")

with output.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)

    writer.writerow([
        "task_id",
        "difficulty",
        "resource",
        "sample_reason"
    ])

    for index in sorted(selected):
        row = rows[index - 1]

        writer.writerow([
            f"task_{index:03d}",
            row["Difficulty"],
            row["Resource"],
            "known_case" if index in known_tasks
            else "stratified_random"
        ])

print(f"Selected {len(selected)} policies")
print(f"Saved to {output}")