"""Compare the two-level VNE approach with a priced Greedy First-Fit baseline.

Both approaches use the same request set, fresh substrate, DE-selected prices,
and the project's standard Results.xlsx schema.
"""
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parent / "VNE_Project"
sys.path.insert(0, str(ROOT))

import main as vne
vne.ALIB_ROOT = str(Path(__file__).resolve().parent / "ALIB_Source")

from excel_writer import write_results
from physical_network import PhysicalNetwork
from utility import calculate_cost, calculate_revenue, calculate_utility
import networkx as nx



def _as_float(value):
    return float(value)


def greedy(vnrs, substrate, cpu_price, bw_price):
    """CPU-first placement with the same revenue, cost, and utility rules."""
    pn = substrate.clone(name="PN1")
    rows = []
    strategy_rows = []
    start = time.perf_counter()

    for i, request in enumerate(vnrs, 1):
        original_cpu = dict(pn.nodes)
        original_bw = dict(pn.links)
        mapping = {}
        paths = {}
        ok = True

        node_demands = request["nodes"]
        link_demands = request["links"]

        for virtual_node, demand in sorted(
            node_demands.items(), key=lambda item: _as_float(item[1]), reverse=True
        ):
            demand = _as_float(demand)
            candidates = [
                node for node, available in pn.nodes.items()
                if available >= demand and node not in mapping.values()
            ]
            if not candidates:
                ok = False
                break
            physical_node = max(candidates, key=lambda node: pn.nodes[node])
            mapping[virtual_node] = physical_node
            pn.nodes[physical_node] -= demand

        if ok:
            reserved_bw = dict(pn.links)
            for (source, target), demand in link_demands.items():
                demand = _as_float(demand)
                feasible = nx.Graph()
                for (u, v), available in reserved_bw.items():
                    if available >= demand:
                        feasible.add_edge(u, v, weight=1)
                try:
                    path = nx.shortest_path(
                        feasible, mapping[source], mapping[target], weight="weight"
                    )
                except (nx.NetworkXNoPath, nx.NodeNotFound, KeyError):
                    ok = False
                    break
                paths[(source, target)] = path
                for u, v in zip(path, path[1:]):
                    reserved_bw[pn.edge_key(u, v)] -= demand

        revenue = calculate_revenue(request)
        cost, cpu_cost, bw_cost = (float("inf"),) * 3
        if ok:
            cost, cpu_cost, bw_cost = calculate_cost(
                request, paths, cpu_price, bw_price
            )
            utility = calculate_utility(revenue, cost)
            if utility < 0:
                ok = False

        if ok:
            for (source, target), demand in link_demands.items():
                for u, v in zip(paths[(source, target)], paths[(source, target)][1:]):
                    pn.links[pn.edge_key(u, v)] -= _as_float(demand)
            mapping_text = " | ".join(f"{a}->{b}" for a, b in mapping.items())
            paths_text = " | ".join(
                f"{a}-{b}:" + "->".join(path)
                for (a, b), path in paths.items()
            )
            reason = ""
            accepted = "YES"
        else:
            pn.nodes = original_cpu
            pn.links = original_bw
            revenue = cost = cpu_cost = bw_cost = utility = 0.0
            mapping_text = paths_text = ""
            reason = "Insufficient CPU/BW/path or negative utility"
            accepted = "NO"

        row = {
            "VNR": request.get("display_id", f"VNR{i}"),
            "Original_ID": request.get("id", f"VNR-{i}"),
            "Accepted": accepted,
            "Network": "PN1" if ok else "NONE",
            "Revenue": round(float(revenue), 4),
            "Cost": round(float(cost), 4),
            "Utility": round(float(utility), 4),
            "Mapping": mapping_text,
            "Paths": paths_text,
            "Strategy": "Greedy First-Fit",
            "Reason": reason,
        }
        rows.append(row)
        if ok:
            strategy_rows.append({
                "VNR": row["VNR"],
                "Original_ID": row["Original_ID"],
                "Network": "PN1",
                "Strategy": row["Strategy"],
                "Mapping": mapping_text,
                "Paths": paths_text,
                "Utility": row["Utility"],
                "Revenue": row["Revenue"],
                "Cost": row["Cost"],
            })

    elapsed_ms = (time.perf_counter() - start) * 1000
    total_requests = len(vnrs)
    accepted_rows = [row for row in rows if row["Accepted"] == "YES"]
    total_revenue = sum(row["Revenue"] for row in accepted_rows)
    total_cost = sum(row["Cost"] for row in accepted_rows)
    consumed_cpu = sum(substrate.nodes.values()) - sum(pn.nodes.values())
    consumed_bw = sum(substrate.links.values()) - sum(pn.links.values())
    pre_cpu = sum(substrate.nodes.values())
    pre_bw = sum(substrate.links.values())

    used_nodes = set()
    used_links = set()
    path_lengths = []
    for row in accepted_rows:
        for item in row["Mapping"].split(" | "):
            if "->" in item:
                used_nodes.add(item.split("->", 1)[1].strip())
        for item in row["Paths"].split(" | "):
            if ":" not in item:
                continue
            path = [part.strip() for part in item.split(":", 1)[1].split("->")]
            path_lengths.append(max(0, len(path) - 1))
            used_links.update(tuple(sorted((a, b))) for a, b in zip(path, path[1:]))

    all_requested_bw = [
        _as_float(demand)
        for request in vnrs for demand in request["links"].values()
    ]
    # The rows above contain display data; compute accepted virtual node counts
    # from their original request IDs for a directly comparable average.
    accepted_ids = {str(row["Original_ID"]) for row in accepted_rows}
    virtual_node_counts = [
        len(request["nodes"]) for i, request in enumerate(vnrs, 1)
        if str(request.get("id", f"VNR-{i}")) in accepted_ids
    ]

    summary = {
        "algorithm": "GREEDY_FIRST_FIT",
        "revenue": round(total_revenue, 4),
        "total_cost": round(total_cost, 4),
        "revenuetocostratio": round(total_revenue / total_cost * 100, 4) if total_cost else 0,
        "accepted": len(accepted_rows),
        "rejected": total_requests - len(accepted_rows),
        "total_request": total_requests,
        "embeddingratio": round(len(accepted_rows) / total_requests * 100, 4) if total_requests else 0,
        "pre_resource": pre_cpu,
        "post_resource": sum(pn.nodes.values()),
        "consumed": consumed_cpu,
        "avg_bw": round(sum(all_requested_bw) / len(all_requested_bw), 4) if all_requested_bw else 0,
        "avg_crb": round(consumed_cpu / pre_cpu * 100, 4) if pre_cpu else 0,
        "avg_link": round(consumed_bw / pre_bw * 100, 4) if pre_bw else 0,
        "No_of_Links_used": len(used_links),
        "avg_node": round(sum(virtual_node_counts) / len(virtual_node_counts), 4) if virtual_node_counts else 0,
        "No_of_Nodes_used": len(used_nodes),
        "avg_path": round(sum(path_lengths) / len(path_lengths), 4) if path_lengths else 0,
        "avg_exec": round(elapsed_ms / total_requests, 4) if total_requests else 0,
        "total_nodes": len(substrate.nodes),
        "total_links": len(substrate.links),
        "physical_networks": 1,
        "nash_iterations": 0,
    }

    resource_rows = []
    for node, before in substrate.nodes.items():
        after = pn.nodes[node]
        resource_rows.append({
            "Network": "PN1", "Resource": "CPU", "Item": node,
            "Before": before, "After": after, "Consumed": before - after,
        })
    for edge, before in substrate.links.items():
        after = pn.links[edge]
        resource_rows.append({
            "Network": "PN1", "Resource": "BW", "Item": str(edge),
            "Before": before, "After": after, "Consumed": before - after,
        })
    return summary, rows, strategy_rows, resource_rows


def _attach_run_fields(rows, experiment, count, algorithm, cpu_price, bw_price):
    for row in rows:
        row["Experiment"] = experiment
        row["VNR_Count"] = count
        row["Algorithm"] = algorithm
        row["CPU_Price"] = round(float(cpu_price), 6)
        row["BW_Price"] = round(float(bw_price), 6)
    return rows


def main():
    counts = list(vne.VNR_EXPERIMENTS)
    summaries, strategies, request_rows, resources, prices, logs = [], [], [], [], [], []

    for experiment, count in enumerate(counts, 1):
        if vne.USE_ALIB_VNR:
            from alib_vnr_converter import generate_random_alib_requests
            requests = generate_random_alib_requests(
                pickle_file=vne.PICKLE_FILE, alib_root=vne.ALIB_ROOT,
                number_of_requests=count, scenario_index=0,
            )
        else:
            from vnr_data import get_vnrs
            requests = get_vnrs()[:count]

        if len(requests) != count:
            raise ValueError(f"Expected {count} requests, got {len(requests)}")
        for i, request in enumerate(requests, 1):
            if not isinstance(request["nodes"], dict):
                request["nodes"] = dict(request["nodes"])
            if not isinstance(request["links"], dict):
                request["links"] = {(u,v): bw for u,v,bw in request["links"]}
            request.setdefault("display_id", f"VNR{i}")
        vne.CURRENT_VNRS = requests
        substrate = vne.create_physical_networks()[0]
        start = time.perf_counter()
        price_vector, objective = vne.run_upper_level_de()
        de_runtime = (time.perf_counter() - start) * 1000

        game_networks = vne.create_physical_networks()
        game_summary, game_result, game_resources = vne.run_lower_level(
            price_vector[0], price_vector[1], game_networks
        )
        greedy_summary, greedy_rows, greedy_strategies, greedy_resources = greedy(
            requests, substrate, price_vector[0], price_vector[1]
        )

        from alib_baselines import alib_baseline
        additional_results = []
        for mode in ("NRM_INSPIRED", "TOPSIS_INSPIRED", "PAGERANK_VNE"):
            extra_summary, extra_rows, extra_strategies, extra_resources = alib_baseline(
                requests, substrate, price_vector[0], price_vector[1], mode
            )
            additional_results.append((mode, extra_summary, extra_rows, extra_strategies, extra_resources))

        for source_summary, algorithm, iteration_count in (
            (game_summary, "SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME", game_summary.get("nash_iterations", 0)),
            (greedy_summary, "GREEDY_FIRST_FIT", 0),
            *((summary, mode, 0) for mode, summary, _, _, _ in additional_results),
        ):
            row = dict(source_summary)
            row.update({"algorithm": algorithm, "experiment": experiment, "vnr_count": count})
            row["nash_iterations"] = iteration_count
            summaries.append(row)

        game_rows = game_result.get("accepted", [])
        for row in game_rows:
            row.setdefault("Reason", "")
            row.setdefault("Strategy", "")
        _attach_run_fields(
            game_rows, experiment, count, "SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME",
            price_vector[0], price_vector[1],
        )
        _attach_run_fields(
            greedy_rows, experiment, count, "GREEDY_FIRST_FIT", price_vector[0], price_vector[1]
        )
        request_rows.extend(game_rows)
        request_rows.extend(greedy_rows)
        for mode, _, extra_rows, extra_strategies, extra_resources in additional_results:
            _attach_run_fields(extra_rows, experiment, count, mode, price_vector[0], price_vector[1])
            _attach_run_fields(extra_strategies, experiment, count, mode, price_vector[0], price_vector[1])
            _attach_run_fields(extra_resources, experiment, count, mode, price_vector[0], price_vector[1])
            request_rows.extend(extra_rows)
            strategies.extend(extra_strategies)
            resources.extend(extra_resources)

        _attach_run_fields(
            game_result.get("strategies", []), experiment, count,
            "SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME", price_vector[0], price_vector[1],
        )
        _attach_run_fields(
            greedy_strategies, experiment, count, "GREEDY_FIRST_FIT",
            price_vector[0], price_vector[1],
        )
        strategies.extend(game_result.get("strategies", []))
        strategies.extend(greedy_strategies)

        _attach_run_fields(
            game_resources, experiment, count, "SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME",
            price_vector[0], price_vector[1],
        )
        _attach_run_fields(
            greedy_resources, experiment, count, "GREEDY_FIRST_FIT",
            price_vector[0], price_vector[1],
        )
        resources.extend(game_resources)
        resources.extend(greedy_resources)

        for algorithm in ("SINGLE_PHYSICAL_NETWORK_TWO_LEVEL_GAME", "GREEDY_FIRST_FIT", "NRM_INSPIRED", "TOPSIS_INSPIRED", "PAGERANK_VNE"):
            prices.append({
                "Level": "Shared", "Method": "Differential Evolution price vector",
                "CPU_Price": round(float(price_vector[0]), 6),
                "BW_Price": round(float(price_vector[1]), 6),
                "Role": "Same prices applied to all five algorithms",
                "Objective": round(float(objective), 6),
                "Experiment": experiment, "VNR_Count": count, "Algorithm": algorithm,
            })
        logs.append(f"EXPERIMENT {experiment} : {count} VNRs")
        logs.append(f"Shared prices: CPU={price_vector[0]:.6f}, BW={price_vector[1]:.6f}")
        logs.append(f"DE objective: {objective:.6f}; DE runtime: {de_runtime:.4f} ms; Greedy runtime: {greedy_summary['avg_exec'] * count:.4f} ms")
        for mode, extra_summary, _, _, _ in additional_results:
            logs.append(f"{mode}: accepted={extra_summary['accepted']}/{count}, revenue={extra_summary['revenue']}, cost={extra_summary['total_cost']}, avg_exec_ms={extra_summary['avg_exec']}")

    # Uniform per-request detail log, all algorithms, no unrelated DE debug lines.
    detail_log = Path(__file__).resolve().parent / "VNR_Details_Log.txt"
    columns = ["Experiment", "VNR_Count", "Algorithm", "VNR", "Original_ID",
               "Accepted", "Network", "Revenue", "Cost", "Utility",
               "Mapping", "Paths", "Strategy", "Reason", "CPU_Price", "BW_Price"]
    with detail_log.open("w", encoding="utf-8") as fh:
        for row in request_rows:
            fh.write(" | ".join(f"{key}={row.get(key, '')}" for key in columns) + "\n")
    print(f"Saved VNR-only log to {detail_log}")
    output = ROOT / "Results.xlsx"
    write_results(output, summaries, strategies, request_rows, resources, prices, logs)
    print(f"Saved combined results to {output}")


if __name__ == "__main__":
    main()
