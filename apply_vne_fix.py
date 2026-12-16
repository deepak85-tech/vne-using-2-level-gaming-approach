#!/usr/bin/env python3
"""Patch the existing VNE comparison on the SIT server without changing algorithms."""
from pathlib import Path
import ast
import shutil

root = Path(__file__).resolve().parent
source = root / 'compare_approaches.py'
job = root / 'run_comparison.sh'
if not source.exists() or not job.exists():
    raise SystemExit('Run this script in ~/VNE_Approach_Comparison beside compare_approaches.py and run_comparison.sh')
original = source.read_text()
if 'VNE_CHECKPOINT_V1' in original:
    raise SystemExit('Already patched; no changes made')
ast.parse(original)
needle = 'from pathlib import Path\n'
assert original.count(needle) == 1
original = original.replace(needle, 'from pathlib import Path\nimport os\nimport pickle\n', 1)
needle = '    summaries, strategies, request_rows, resources, prices, logs = [], [], [], [], [], []\n'
assert original.count(needle) == 1
replacement = '''    # VNE_CHECKPOINT_V1: persist each completed experiment atomically.
    checkpoint_dir = Path(__file__).resolve().parent / "comparison_checkpoints"
    checkpoint_dir.mkdir(exist_ok=True)
    output = Path(__file__).resolve().parent / "Results.xlsx"
    summaries, strategies, request_rows, resources, prices, logs = [], [], [], [], [], []
    completed = []
    for experiment, count in enumerate(counts, 1):
        checkpoint = checkpoint_dir / f"experiment_{experiment}_{count}.pkl"
        if not checkpoint.exists():
            break
        with checkpoint.open("rb") as handle:
            data = pickle.load(handle)  # Only load locally generated trusted checkpoints.
        if data.get("version") != 1 or data.get("experiment") != experiment or data.get("count") != count:
            raise RuntimeError(f"Checkpoint mismatch: {checkpoint}")
        for key, destination in (("summaries", summaries), ("strategies", strategies),
                                 ("request_rows", request_rows), ("resources", resources),
                                 ("prices", prices), ("logs", logs)):
            destination.extend(data[key])
        completed.append((experiment, count))
        print(f"RESUMED completed experiment {experiment}: {count} VNRs", flush=True)
    if completed:
        write_results(output, summaries, strategies, request_rows, resources, prices, logs)
        print(f"Restored Excel: {output}", flush=True)
'''
original = original.replace(needle, replacement, 1)
needle = '    for experiment, count in enumerate(counts, 1):\n        if vne.USE_ALIB_VNR:\n'
assert original.count(needle) == 1
original = original.replace(needle, '''    for experiment, count in enumerate(counts, 1):
        if (experiment, count) in completed:
            continue
        print(f"START experiment {experiment}/{len(counts)}: {count} VNRs", flush=True)
        before_lengths = {key: len(value) for key, value in (
            ("summaries", summaries), ("strategies", strategies),
            ("request_rows", request_rows), ("resources", resources),
            ("prices", prices), ("logs", logs))}
        if vne.USE_ALIB_VNR:
''', 1)
needle = '''    output = ROOT / "Results.xlsx"
    write_results(output, summaries, strategies, request_rows, resources, prices, logs)
    print(f"Saved combined results to {output}")
'''
assert original.count(needle) == 1
replacement = '''        # Checkpoint only after both approaches finish successfully.
        checkpoint_data = {
            "version": 1, "experiment": experiment, "count": count,
            **{key: value[before_lengths[key]:] for key, value in (
                ("summaries", summaries), ("strategies", strategies),
                ("request_rows", request_rows), ("resources", resources),
                ("prices", prices), ("logs", logs))}
        }
        checkpoint = checkpoint_dir / f"experiment_{experiment}_{count}.pkl"
        temporary = checkpoint.with_suffix(".tmp")
        with temporary.open("wb") as handle:
            pickle.dump(checkpoint_data, handle, protocol=pickle.HIGHEST_PROTOCOL)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, checkpoint)
        print(f"CHECKPOINT saved: {checkpoint}", flush=True)
        write_results(output, summaries, strategies, request_rows, resources, prices, logs)
        print(f"EXCEL updated: {output}", flush=True)

    if not completed and not counts:
        raise ValueError("No VNR counts supplied")
    write_results(output, summaries, strategies, request_rows, resources, prices, logs)
    print(f"Saved combined results to {output}", flush=True)
'''
original = original.replace(needle, replacement, 1)
ast.parse(original)
backup = root / 'compare_approaches_before_checkpoint.py.bak'
if not backup.exists():
    shutil.copy2(source, backup)
source.write_text(original)
job_backup = root / 'run_comparison_before_checkpoint.sh.bak'
if not job_backup.exists():
    shutil.copy2(job, job_backup)
job.write_text('''#!/bin/bash
#SBATCH --job-name=VNE_Comparison
#SBATCH --partition=gpu-nodes
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --output=comparison_%j.out
#SBATCH --error=comparison_%j.err

set -Eeuo pipefail
cd /home/gpuuser16/VNE_Approach_Comparison
source .venv/bin/activate
export PYTHONPATH="$PWD/ALIB_Source:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

echo "Job ${SLURM_JOB_ID:-unknown} started: $(date -Is) on $(hostname)"
trap 'status=$?; echo "Job exit code: $status at $(date -Is)"; exit "$status"' EXIT
python -u compare_approaches.py 50 100 150 200 250
echo "Comparison completed: $(date -Is)"
''')
job.chmod(0o755)
print('Patched compare_approaches.py and run_comparison.sh')
print('Backup:', backup)
print('Run: python -m py_compile compare_approaches.py')
print('Then: sbatch run_comparison.sh')
