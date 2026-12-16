#!/bin/bash
#SBATCH --job-name=vne_compare
#SBATCH --output=vne_%j.out
#SBATCH --error=vne_%j.err
cd "$HOME/VNE_Approach_Comparison" || exit 1
source .venv/bin/activate
python compare_approaches.py
