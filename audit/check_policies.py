import csv
import subprocess
from pathlib import Path

POLICY_DIR = Path("audit/policies")
RESULT_PATH = Path("audit/results/static_check_results.csv")

results = []

for policy in sorted(POLICY_DIR.glob("*.rego")):

    result = subprocess.run(
        ["opa", "check", str(policy)],
        capture_output=True,
        text=True
    )

    status = "CHECK_OK" if result.returncode == 0 else "CHECK_ERROR"

    results.append({
        "task_id": policy.stem,
        "status": status,
        "return_code": result.returncode,
        "error": result.stderr
    })

    print(f"{policy.name}: {status}")

with RESULT_PATH.open("w", newline="", encoding="utf-8") as file:

    writer = csv.DictWriter(
        file,
        fieldnames=["task_id", "status", "return_code", "error"]
    )

    writer.writeheader()
    writer.writerows(results)

passed = sum(r["status"] == "CHECK_OK" for r in results)

print("\n===== SUMMARY =====")
print(f"Total policies: {len(results)}")
print(f"Passed: {passed}")
print(f"Failed: {len(results) - passed}")