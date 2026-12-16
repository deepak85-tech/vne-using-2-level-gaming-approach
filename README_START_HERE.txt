Edit VNE_Project/main.py: VNR_EXPERIMENTS is the comparison input.
Run from this folder: python -u compare_approaches.py
On SIT server: sbatch run_5_comparison.sh (requires .venv with dependencies).
Install dependencies: python -m pip install -r requirements.txt
Results: VNE_Project/Results.xlsx (existing historical workbook, overwritten on successful run).
VNR_Details_Log.txt: per-request log, overwritten on each run.
Five algorithms: original two-level game, greedy (fixed cumulative bandwidth feasibility), NRM-inspired, TOPSIS-inspired, PageRank-VNE. The last three are not exact paper reproductions.
All share the same request set, substrate and DE prices.
No fabricated measurements. Full ALIB execution requires dependencies including gurobipy.

PageRank-VNE is a custom resource-personalized weighted PageRank heuristic, not a reproduction of a named paper.
