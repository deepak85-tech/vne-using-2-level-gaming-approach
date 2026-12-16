"""ALIB-compatible NRM, TOPSIS and PageRank VNE heuristics.
These are original simplified implementations, NOT exact published-paper reproductions.
"""
def _as_float(value):
    return float(value)
import networkx as nx
import time
from utility import calculate_cost, calculate_revenue, calculate_utility

def alib_baseline(vnrs, substrate, cpu_price, bw_price, mode):
    """Three ALIB-request-compatible VNE heuristics, with identical metrics."""
    assert mode in ("NRM_INSPIRED", "TOPSIS_INSPIRED", "PAGERANK_VNE")
    substrate_graph = nx.Graph()
    substrate_graph.add_nodes_from(substrate.nodes)
    for (u, v), bw in substrate.links.items():
        substrate_graph.add_edge(u, v, bandwidth=float(bw))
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
            # NRM: rank by remaining CPU multiplied by adjacent free bandwidth.
            def adjacent_bw(node):
                return sum(float(pn.links[pn.edge_key(node, other)])
                           for other in substrate_graph.neighbors(node))

            if mode == "NRM_INSPIRED":
                physical_node = max(candidates,
                    key=lambda node: (float(pn.nodes[node])*adjacent_bw(node), str(node)))
            elif mode == "TOPSIS_INSPIRED":
                # TOPSIS: benefit criteria = free CPU, adjacent BW, degree;
                # vector normalization, equal weights, ideal distances.
                import math
                criteria = [[float(pn.nodes[node]), adjacent_bw(node),
                             float(substrate_graph.degree(node))] for node in candidates]
                norms = [math.sqrt(sum(row[j]**2 for row in criteria)) or 1.0
                         for j in range(3)]
                weighted = [[row[j]/norms[j]/3.0 for j in range(3)]
                            for row in criteria]
                ideal = [max(row[j] for row in weighted) for j in range(3)]
                anti = [min(row[j] for row in weighted) for j in range(3)]
                def closeness(k):
                    plus = math.sqrt(sum((weighted[k][j]-ideal[j])**2 for j in range(3)))
                    minus = math.sqrt(sum((weighted[k][j]-anti[j])**2 for j in range(3)))
                    return minus/(plus+minus) if plus+minus else 0.5
                physical_node = max(candidates,
                    key=lambda node: (closeness(candidates.index(node)), str(node)))
            elif mode == "PAGERANK_VNE":
                graph = nx.Graph()
                graph.add_nodes_from(pn.nodes)
                graph.add_weighted_edges_from((u, v, float(bw))
                    for (u, v), bw in pn.links.items() if bw > 0)
                weights = {node: max(0.0, float(cpu)) for node, cpu in pn.nodes.items()}
                rank = nx.pagerank(graph, alpha=0.85,
                    personalization=weights if sum(weights.values()) else None,
                    max_iter=500, tol=1e-8, weight="weight")
                physical_node = max(candidates,
                    key=lambda node: (rank[node], pn.nodes[node], str(node)))
            mapping[virtual_node] = physical_node
            pn.nodes[physical_node] -= demand

        if ok:
            reserved_bw = dict(pn.links)
            for (source, target), demand in link_demands.items():
                demand = _as_float(demand)
                feasible = nx.Graph()
                for (u, v), available in reserved_bw.items():
                    if available >= demand:
                        weight = 1.0
                        feasible.add_edge(u, v, weight=weight)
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
            pn.links = reserved_bw
            mapping_text = " | ".join(f"{a}->{b}" for a, b in mapping.items())
            paths_text = " | ".join(
                f"{a}-{b}:" + "->".join(map(str, path))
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
            "Strategy": mode,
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
        "algorithm": mode,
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

