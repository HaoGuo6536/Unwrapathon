"""Persist sparse block graphs and expose their evidence ids in NetworkX."""

import networkx as nx
from scipy.sparse import csr_matrix, load_npz, save_npz

from unwrapathon.io import write_bytes_atomic
from unwrapathon.paths import processed_dir


def save_graph(dataset: str, graph: csr_matrix) -> None:
    write_bytes_atomic(processed_dir(dataset) / "knn.npz",
                       lambda stream: save_npz(stream, graph, compressed=True))


def load_graph(dataset: str) -> tuple[csr_matrix, list[str]]:
    directory = processed_dir(dataset)
    graph = load_npz(directory / "knn.npz").tocsr()
    block_ids = (directory / "block_ids.txt").read_text(encoding="utf-8").splitlines()
    if graph.shape != (len(block_ids), len(block_ids)):
        raise ValueError("Graph and block ids are not row-aligned")
    return graph, block_ids


def to_networkx(graph: csr_matrix, block_ids: list[str]) -> nx.Graph:
    if graph.shape != (len(block_ids), len(block_ids)) or len(set(block_ids)) != len(block_ids):
        raise ValueError("Graph requires one unique block id per row")
    return nx.relabel_nodes(nx.from_scipy_sparse_array(graph), dict(enumerate(block_ids)))
