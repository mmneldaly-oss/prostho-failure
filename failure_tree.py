from __future__ import annotations

import io
import textwrap
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx


def build_failure_tree_graph(
    failure_mode_name: str,
    ranked_causes: list[dict[str, Any]],
) -> nx.DiGraph:
    """Build a 3-level Directed Graph (Root -> Branches -> Scored Leaves)."""
    G = nx.DiGraph()
    root_id = "ROOT"
    G.add_node(
        root_id,
        label=failure_mode_name,
        level=0,
        node_type="root",
        prob=100.0,
    )

    branches_seen: set[str] = set()
    for item in ranked_causes:
        branch_name = item["branch"]
        branch_id = f"BR::{branch_name}"
        if branch_id not in branches_seen:
            branches_seen.add(branch_id)
            branch_prob = sum(
                c["probability_pct"] for c in ranked_causes if c["branch"] == branch_name
            )
            G.add_node(
                branch_id,
                label=f"{branch_name}\n({branch_prob:.1f}%)",
                level=1,
                node_type="branch",
                prob=branch_prob,
            )
            G.add_edge(root_id, branch_id)

        leaf_id = item["rule_id"]
        short_cause = textwrap.fill(item["cause"], width=28)
        status = "EXCLUDED" if item["hard_excluded"] else f"{item['probability_pct']:.1f}%"
        G.add_node(
            leaf_id,
            label=f"{short_cause}\n[{status}]",
            level=2,
            node_type="leaf",
            prob=item["probability_pct"],
            excluded=item["hard_excluded"],
        )
        G.add_edge(branch_id, leaf_id)

    return G


def render_failure_tree_figure(
    failure_mode_name: str,
    ranked_causes: list[dict[str, Any]],
) -> plt.Figure:
    """Render a clean hierarchical Failure Tree diagram using NetworkX + Matplotlib."""
    G = build_failure_tree_graph(failure_mode_name, ranked_causes)

    level_nodes: dict[int, list[str]] = {0: [], 1: [], 2: []}
    for n, d in G.nodes(data=True):
        level_nodes[d["level"]].append(n)

    # Order leaves grouped by branch to prevent edge crossings
    ordered_leaves: list[str] = []
    for br in level_nodes[1]:
        ordered_leaves.extend(list(G.successors(br)))
    level_nodes[2] = ordered_leaves

    n_leaves = max(1, len(level_nodes[2]))
    fig_height = max(5.2, n_leaves * 1.15)
    fig, ax = plt.subplots(figsize=(12.5, fig_height), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#FFFFFF")

    pos: dict[str, tuple[float, float]] = {}
    # Horizontal left-to-right tree: Root (x=0.08) -> Branches (x=0.40) -> Leaves (x=0.78)
    leaf_ys = [1.0 - (i + 0.5) / n_leaves for i in range(n_leaves)]
    for leaf, y in zip(level_nodes[2], leaf_ys):
        pos[leaf] = (0.76, y)

    for br in level_nodes[1]:
        children = list(G.successors(br))
        y_mean = sum(pos[c][1] for c in children) / max(1, len(children))
        pos[br] = (0.40, y_mean)

    pos["ROOT"] = (0.09, 0.5)

    # Draw smooth curved edges
    for u, v in G.edges():
        x0, y0 = pos[u]
        x1, y1 = pos[v]
        prob = G.nodes[v].get("prob", 0.0)
        color = "#0F766E" if prob >= 30 else ("#64748B" if prob > 0 else "#CBD5E1")
        lw = 2.4 if prob >= 30 else (1.5 if prob > 0 else 1.0)
        ax.annotate(
            "",
            xy=(x1 - 0.09, y1),
            xytext=(x0 + 0.09, y0),
            arrowprops=dict(
                arrowstyle="-|>",
                color=color,
                lw=lw,
                connectionstyle="arc3,rad=0.06",
            ),
        )

    # Draw nodes as clean rounded label boxes
    for n, d in G.nodes(data=True):
        x, y = pos[n]
        ntype = d["node_type"]
        prob = d.get("prob", 0.0)
        if ntype == "root":
            fc, ec, tc, fs = "#0F172A", "#0F172A", "#FFFFFF", 9.5
            label = textwrap.fill(d["label"], width=22)
        elif ntype == "branch":
            fc, ec, tc, fs = "#F1F5F9", "#0F766E", "#0F172A", 8.8
            label = d["label"]
        else:
            if d.get("excluded"):
                fc, ec, tc, fs = "#F8FAFC", "#CBD5E1", "#94A3B8", 8.2
            elif prob >= 35:
                fc, ec, tc, fs = "#CCFBF1", "#0F766E", "#0F172A", 8.6
            elif prob >= 18:
                fc, ec, tc, fs = "#FEF3C7", "#B45309", "#0F172A", 8.4
            else:
                fc, ec, tc, fs = "#FFFFFF", "#94A3B8", "#334155", 8.2
            label = d["label"]

        ax.text(
            x,
            y,
            label,
            ha="center",
            va="center",
            fontsize=fs,
            fontweight="bold" if ntype == "root" or prob >= 35 else "normal",
            color=tc,
            bbox=dict(
                boxstyle="round,pad=0.45,rounding_size=0.18",
                facecolor=fc,
                edgecolor=ec,
                linewidth=1.5 if ntype != "leaf" or prob >= 35 else 1.0,
            ),
        )

    ax.set_xlim(-0.04, 1.02)
    ax.set_ylim(-0.06, 1.06)
    ax.axis("off")
    ax.set_title(
        "Prostho Failure Forensics — Directed Failure Tree",
        fontsize=12.5,
        fontweight="bold",
        color="#0F172A",
        loc="left",
        pad=10,
    )
    fig.tight_layout()
    return fig


def figure_to_png_bytes(fig: plt.Figure) -> bytes:
    """Export a Matplotlib figure to PNG bytes for Streamlit display or PDF embedding."""
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    return buf.getvalue()
