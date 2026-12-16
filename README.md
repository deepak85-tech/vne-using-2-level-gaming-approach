# VNE Approach Comparison (Two-Level Gaming & ALIB Baselines)

**Efficient Resource Allocation for Online Virtual Network Requests Using a Two-Level Gaming Approach** — unified benchmark comparing the proposed Upper-Level Differential Evolution + Lower-Level Non-Cooperative Game (`SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME`) against five ALIB-compatible baseline heuristics on a shared substrate network, request set, and pricing vector.

---

## Execution Environment

- **Operating System:** Microsoft Windows 10/11 (64-bit) or Linux (SLURM cluster supported via `run_6_comparison.sh`)
- **Physical Memory (RAM):** 16.0 GB recommended
- **Python Version:** Python 3.9
- **IDE / Editor:** PyCharm Community Edition / VS Code
- **Simulation Utility:** ALIB utility for VNE scenario & request generation (bundled in `ALIB_Source/`)

---

## Prerequisites

- **Python 3.9**
- **Gurobi Optimizer (`gurobipy`)** (required by `ALIB_Source` scenario/request modules)
- **ALIB Utility (`ALIB_Source/`)** [1]
- Python packages listed in `requirements.txt`:
  - `networkx>=2.8,<4`
  - `numpy`
  - `openpyxl`
  - `Unidecode`
  - `PyYAML`
  - `gurobipy`
  - `setuptools<81`
  - `scipy`

---

## Installation

1. Extract `VNE_Approach_Comparison.zip` to your execution drive (e.g., `C:\VNE_Approach_Comparison\` on Windows or `~/VNE_Approach_Comparison/` on Linux).

2. Create and activate a Python 3.9 virtual environment, then install dependencies:

   **Windows (PowerShell):**
   ```powershell
   cd VNE_Approach_Comparison
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   python -m pip install -r requirements.txt
   ```

   **Linux:**
   ```bash
   cd VNE_Approach_Comparison
   python3.9 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Verify the ALIB substrate scenario file:
   - Ensure `VNE_Project/input/senario_RedBestel.pickle` exists. This pickle file holds the ALIB `ScenarioParameterContainer` with the substrate topology and scenario data.
   - `compare_approaches.py` automatically points `vne.ALIB_ROOT` to the bundled `ALIB_Source/` directory inside the project root.

---

## Project & Algorithm Files

### Main Benchmark & Approach Files

- `compare_approaches.py` -> **Main benchmark runner** executing all six VNE approaches on identical VNR batches, substrate capacity (`PN1`), and Differential Evolution prices, and exporting combined results to `VNE_Project/Results.xlsx` and `VNR_Details_Log.txt`.
  - **Proposed Approach (`SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME`)** -> `VNE_Project/main.py`, `VNE_Project/game.py`, `VNE_Project/differential_evolution.py`, `VNE_Project/candidate_strategies.py`, `VNE_Project/nord_ranking.py`, `VNE_Project/dijkstra.py`, `VNE_Project/utility.py`.
  - **Greedy Baseline (`GREEDY_FIRST_FIT`)** -> `greedy()` in `compare_approaches.py` (CPU-first placement + cumulative bandwidth feasibility shortest path).
- `alib_baselines.py` -> Implements four additional ALIB-compatible baseline heuristics under `alib_baseline()`:
  - `NRM_INSPIRED` -> Node Resource Management-inspired ranking (`available CPU * adjacent free bandwidth`) [2].
  - `TOPSIS_INSPIRED` -> Multi-criteria TOPSIS-inspired ranking using free CPU, adjacent bandwidth, and node degree (inspired by NORD [7]).
  - `RETHINKING_INSPIRED` -> Coordinated neighbour-proximity placement + widest-available-bandwidth routing [3].
  - `PAGERANK_VNE` -> Custom resource-personalized weighted PageRank heuristic (weighted by link bandwidth and personalized by residual CPU).

> **Note:** `NRM_INSPIRED`, `TOPSIS_INSPIRED`, `RETHINKING_INSPIRED`, and `PAGERANK_VNE` are simplified ALIB-compatible heuristics designed for fair single-substrate comparison rather than exact reproductions of the cited papers.

### Core Modules inside `VNE_Project/`

| File | Purpose |
|---|---|
| `main.py` | Configures `VNR_EXPERIMENTS`, ALIB switches, Upper-Level DE, and Lower-Level Game |
| `alib_converter.py` | Loads `input/senario_RedBestel.pickle` and converts the ALIB substrate to `PhysicalNetwork` |
| `alib_vnr_converter.py` | Generates connected virtual network requests via ALIB `UniformRequestGenerator` |
| `physical_network.py` | `PhysicalNetwork` data model and resource tracking |
| `nord_ranking.py` | Physical node ranking (CPU, degree, betweenness, eigenvector centrality) |
| `candidate_strategies.py` | Generates candidate virtual-to-physical node mapping strategies (`MAX_STRATEGIES = 200`) |
| `dijkstra.py` | Bandwidth-feasible shortest-path link mapping |
| `game.py` | Lower-level non-cooperative VNR strategy selection game (`MAX_NASH_ITERATIONS = 20`) |
| `differential_evolution.py` | Upper-level Differential Evolution optimizer for `[CPU_Price, BW_Price]` |
| `utility.py` | Shared revenue, CPU/BW cost, and utility (`Revenue - Cost`) calculations |
| `excel_writer.py` | Writes multi-sheet workbook `VNE_Project/Results.xlsx` |
| `logger.py` | Writes detailed run and execution logs |

---

## Usage

### 1. Configure VNR Generation (`VNE_Project/alib_vnr_converter.py`)

- In `generate_random_alib_requests()`, configure ALIB `UniformRequestGenerator` parameters for Virtual Network Requests (VNRs):
  - `min_number_of_nodes`: `2`
  - `max_number_of_nodes`: `8`
  - `probability`: `0.2`
  - `variability`: `0.3`
  - `node_resource_factor`: `0.3`
  - `edge_resource_factor`: `10.0`
  - `normalize`: `True`
- Only connected VNRs with at least 2 virtual nodes and 1 virtual link (`is_connected_vnr()`) are retained.

### 2. Configure Substrate Network (`VNE_Project/alib_converter.py`)

- In `convert_alib_substrate()`, `senario_RedBestel.pickle` is loaded from `VNE_Project/input/senario_RedBestel.pickle`.
- Default substrate node CPU capacity and link bandwidth are configured as:
  - `cpu_capacity = 220.0` per physical node
  - `bandwidth = 160.0` per physical link

### 3. Configure Experiment Sizes, Input Sources & DE Prices (`VNE_Project/main.py`)

- Set the VNR experiment batch sizes in `VNR_EXPERIMENTS`:
  ```python
  VNR_EXPERIMENTS = [5, 10, 15, 20]
  ```
- Toggle input sources independently if needed:
  - `USE_ALIB_PHYSICAL = True` (uses ALIB substrate; `False` uses `custom_physical_network.py`)
  - `USE_ALIB_VNR = True` (uses ALIB-generated VNRs; `False` uses `vnr_data.py`)
- Configure Upper-Level Differential Evolution in `run_upper_level_de()`:
  - Price bounds: `[(0.10, 0.90), (0.05, 0.40)]` for `[CPU_Price, BW_Price]`
  - `population_size = 4`, `generations = 3`, `seed = 42`

### 4. Run the Comparison Benchmark

**Local Execution (Windows / Linux):**
```bash
python -u compare_approaches.py
```

**Standalone Two-Level Gaming Run (without baseline comparison):**
```bash
python VNE_Project/main.py
```

**SLURM Cluster Execution (Linux):**
```bash
sbatch run_6_comparison.sh
```

### 5. Output Files

- **`VNE_Project/Results.xlsx`**: Combined benchmark workbook containing six sheets:
  - `Summary` — Per-experiment, per-algorithm metrics (`revenue`, `total_cost`, `revenuetocostratio`, `accepted`, `rejected`, `embeddingratio`, `avg_crb`, `avg_link`, `No_of_Links_used`, `No_of_Nodes_used`, `avg_path`, `avg_exec`, `nash_iterations`)
  - `VNR_Strategies` — Accepted node mappings, routing paths, utility, revenue, and cost
  - `VNR_Results` — Per-VNR acceptance/rejection status and rejection reasons
  - `Resources` — Before, After, and Consumed CPU & Bandwidth per physical node/link
  - `Upper_Level_DE` — Shared Differential Evolution `CPU_Price`, `BW_Price`, and objective value
  - `Logs` — Execution summary lines per experiment
- **`VNR_Details_Log.txt`**: Pipe-delimited per-request log across all six algorithms (overwritten on each run).

---

## References

- [1] Z. Li, F. Yuan, and L. Ma, “A load balancing algorithm for solving multi-objective virtual network embedding,” *Transactions on Emerging Telecommunications Technologies*, vol. 33, no. 6, p. e4066, 2022, first published online on 12 August 2020.
- [2] S. Tomaszek, R. Speith, and A. Schuerr, “Virtual network embedding: Ensuring correctness and optimality by construction using model transformation and integer linear programming techniques,” *Software and Systems Modeling*, vol. 20, pp. 1299–1332, 2021.
- [3] V. K. Tchendji, Y. F. Yankam, and I. C. Kombou Sihomnou, “Game theory-based dynamic resource allocations scheme in virtual networks,” *Journal of Information and Telecommunication*, vol. 7, no. 1, pp. 1–28, 2023.
- [4] F. Li, E. Ge, W. Hu, and R. Xia, “A two-level game theoretic approach for task offloading in mobile edge computing,” *Engineering Applications of Artificial Intelligence*, vol. 136, p. 108819, 2024.
- [5] K. K. T. G., S. K. Addya, A. Satpathy, and S. G. Koolagudi, “NORD: Node ranking-based efficient virtual network embedding over single domain substrate networks,” *Computer Networks*, vol. 225, p. 109661, 2023.
- [6] J. Rubio-Loyola and C. Aguilar-Fuster, “Novel initialization functions for metaheuristic-based online virtual network embedding,” *Journal of Network and Systems Management*, vol. 32, p. 46, 2024.
- [7] A. Satpathy, M. N. Sahoo, C. Swain, P. Bellavista, M. Guizani, K. Muhammad, and S. Bakshi, “Virtual network embedding: Literature assessment, recent advancements, opportunities, and challenges,” *IEEE Communications Surveys & Tutorials*, vol. 27, no. 6, pp. 3861–3914, 2025.

---
---

## Guided By

- **Keerthan Kumar T G**  
  Department of Information Science & Engineering, Siddaganga Institute of Technology (SIT), Tumakuru  
  GitHub: [@Keerthankumar22](https://github.com/Keerthankumar22) | [Google Scholar](https://scholar.google.com/citations?user=fW7bzK8AAAAJ&hl=en)
  
## Contributors

- **Deepak Gowda K R** (`1SI24IS022`)
- **Deepak K R** (`1SI24IS023`)
- **Manoj B M** (`1SI24IS055`)
- **Nithin B C** (`1SI24IS066`)

Department of Information Science & Engineering, Siddaganga Institute of Technology (SIT), Tumakuru.
