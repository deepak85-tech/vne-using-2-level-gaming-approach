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

cd /home/gpuuser16/VNE_Approach_Comparison
source .venv/bin/activate

export PYTHONPATH="$HOME/alib-py3:$PYTHONPATH"
export PYTHONUNBUFFERED=1

echo "Comparison started: $(date)"

# Use the VNR counts defined in Python code
python -u compare_approaches.py

echo "Comparison completed: $(date)"
