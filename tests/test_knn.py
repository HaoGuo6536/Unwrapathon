"""Hand-computed exact-neighbour, sparse export, and boundary checks."""

import numpy as np
import pytest
from scipy.sparse import csr_matrix

from unwrapathon.graph.export import load_graph, save_graph, to_networkx
from unwrapathon.graph.knn import knn_graph
from unwrapathon.paths import processed_dir


@pytest.fixture(autouse=True)
def isolated_data(monkeypatch, tmp_path):
    monkeypatch.setenv("UNWRAPATHON_DATA_DIR", str(tmp_path))


@pytest.fixture
def vectors():
    return np.array([[1, 0, 0], [.8, .6, 0], [0, 1, 0], [0, .8, .6],
                     [0, 0, 1], [-1, 0, 0]], dtype=np.float32)


def test_expected_neighbours(vectors):
    graph = knn_graph(vectors, k=1, chunk=2)
    assert set(zip(*graph.nonzero())) == {(0, 1), (1, 0), (2, 3), (3, 2), (3, 4), (4, 3)}
    assert graph[0, 1] == pytest.approx(.8)
    assert graph[3, 4] == pytest.approx(.6)


def test_no_edge_below_threshold(vectors):
    graph = knn_graph(vectors, k=15, min_sim=.7)
    assert np.all(graph.data >= .7)
    assert graph[3, 4] == 0


def test_symmetric_zero_diagonal(vectors):
    graph = knn_graph(vectors, k=2, chunk=1)
    assert isinstance(graph, csr_matrix)
    assert graph.dtype == np.float32
    assert (graph != graph.T).nnz == 0
    assert not graph.diagonal().any()
    np.testing.assert_array_equal(graph.toarray(), knn_graph(vectors, k=2, chunk=1024).toarray())


def test_mutual_is_subset(vectors):
    union = knn_graph(vectors, k=1)
    mutual = knn_graph(vectors, k=1, mutual=True)
    assert 0 < mutual.nnz < union.nnz
    assert (mutual > union).nnz == 0
    assert (mutual != mutual.T).nnz == 0
    assert mutual[3, 4] == 0


def test_networkx_matches_csr(vectors):
    graph = knn_graph(vectors, k=1)
    ids = [f"block-{i}" for i in range(len(vectors))]
    directory = processed_dir("sample")
    directory.mkdir(parents=True)
    (directory / "block_ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    save_graph("sample", graph)
    loaded, loaded_ids = load_graph("sample")
    assert loaded_ids == ids
    assert (loaded != graph).nnz == 0
    network = to_networkx(loaded, loaded_ids)
    assert set(network) == set(ids)
    assert network.degree[ids[-1]] == 0
    assert network.number_of_edges() == graph.nnz // 2
    for i, j in zip(*graph.nonzero()):
        assert network[ids[i]][ids[j]]["weight"] == graph[i, j]


@pytest.mark.parametrize("n,k", [(0, 15), (1, 15), (2, 15), (6, 0)])
def test_small_graph(n, k):
    graph = knn_graph(np.tile([[1, 0]], (n, 1)), k=k)
    assert graph.shape == (n, n)
    assert graph.nnz == (2 if n == 2 else 0)
    assert not graph.diagonal().any()


def test_topk_cutoff_ties_are_deterministic():
    graph = knn_graph(np.ones((4, 1)), k=1, mutual=True)
    assert set(zip(*graph.nonzero())) == {(0, 1), (1, 0)}


@pytest.mark.parametrize("mutual", [False, True])
@pytest.mark.parametrize("chunk", [37, 1024])
def test_random_graph_equals_brute_force_reference(mutual, chunk):
    vectors = np.random.default_rng(2026).normal(size=(300, 16)).astype(np.float32)
    vectors /= np.linalg.norm(vectors, axis=1, keepdims=True)
    k, min_sim = 5, 0.5
    # Production re-normalises every row (stored rows are rounded, not unit length), so the
    # reference does too; that moves already-unit float32 rows by ~1 ulp.
    unit = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    similarities = unit @ unit.T
    directed = np.zeros((len(vectors), len(vectors)), dtype=np.float32)
    for i in range(len(vectors)):
        neighbours = sorted(
            (j for j in range(len(vectors)) if i != j),
            key=lambda j: (-float(similarities[i, j]), j),
        )[:k]
        for j in neighbours:
            if similarities[i, j] >= min_sim:
                directed[i, j] = similarities[i, j]
    expected = np.zeros_like(directed)
    for i in range(len(vectors)):
        for j in range(len(vectors)):
            if mutual:
                expected[i, j] = min(directed[i, j], directed[j, i])
            else:
                expected[i, j] = max(directed[i, j], directed[j, i])
    reference = csr_matrix(expected)
    graph = knn_graph(vectors, k=k, min_sim=min_sim, mutual=mutual, chunk=chunk)
    np.testing.assert_array_equal(graph.indptr, reference.indptr)
    np.testing.assert_array_equal(graph.indices, reference.indices)
    np.testing.assert_array_equal(graph.data, reference.data)


@pytest.mark.parametrize("kwargs", [{"k": -1}, {"chunk": 0}, {"min_sim": float("nan")}])
def test_invalid_parameters(vectors, kwargs):
    with pytest.raises(ValueError):
        knn_graph(vectors, **kwargs)


def test_export_rejects_misaligned_ids():
    with pytest.raises(ValueError, match="unique"):
        to_networkx(csr_matrix((2, 2)), ["same", "same"])
    with pytest.raises(ValueError, match="unique"):
        to_networkx(csr_matrix((2, 2)), ["one"])
