# tests/test_domains.py
import json
from pathlib import Path

import pytest

from .utils import run_stitch

UROP_ROOT = Path(__file__).resolve().parents[2]
SYNTH_ROOT = UROP_ROOT / "synthestitch"
DATA = SYNTH_ROOT / "data" / "origami"
BIGRAM_PROBS_DIR = DATA / "test_probs_bigrams"

TEST_CASES = [
    # Test simple domain
    (
        "simple",
        "bigram",
        "bigram_test.json",
        None,
        "probs_0.json",
        1,
    ),

    # Test list domain
    (
        "list",
        "bigram",
        "bigram_test_list_small.json",
        None,
        "probs_0.json",
        1,
    ),

    # Test python domain
    (
        "python",
        "bigram",
        "bigram_test_py.json",
        None,
        "probs_0.json",
        1,
    ),
]

def load_expected_solutions(path: Path) -> dict[str, list[str]]:
    """
    Load expected JSON, return {task_name: [expr1, expr2, ...]}.
    """
    data = json.loads(path.read_text())
    sols = {}
    for task_name, solns in data["solutions"].items():
        sols[task_name] = [s["expr"] for s in solns]
    return sols


@pytest.mark.parametrize(
    "domain,model,tasks,unigrams,bigrams,threads",
    TEST_CASES,
)
def test_domains_end_to_end(
    domain,
    model,
    tasks,
    unigrams,
    bigrams,
    threads,
):
    task_file = DATA / tasks
    bigrams = BIGRAM_PROBS_DIR / bigrams if bigrams else None

    result = run_stitch(
        domain=domain,
        model=model,
        task_file=task_file,
        unigrams_path=unigrams,
        bigrams_path=bigrams,
        threads=threads,
        register_python_prims=(domain == "python"),
    )

    assert "solutions" in result
    for task_name, sols in result["solutions"].items():
        assert len(sols) > 0, f"{domain}: task {task_name} has no solutions"