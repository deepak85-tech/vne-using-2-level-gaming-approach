#!/bin/bash
#SBATCH --job-name=VNE_Comparison
#SBATCH --partition=gpu-nodes
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=24:00:00
#SBATCH --output=comparison_%j.out
#SBATCH --error=comparison_%j.err

set -e

cd "${SLURM_SUBMIT_DIR:-$(pwd)}"
source .venv/bin/activate

export PYTHONPATH="$PWD/ALIB_Source:${PYTHONPATH:-}"
export PYTHONUNBUFFERED=1

echo "Comparison started: $(date)"

# Use the VNR counts defined in Python code
python -u compare_approaches.py

echo "Comparison completed: $(date)"
