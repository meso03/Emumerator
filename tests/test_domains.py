# tests/test_domains.py
import json
from itertools import product
from pathlib import Path

import pytest

from .utils import run_stitch
from _pytest.mark.structures import ParameterSet

UROP_ROOT = Path(__file__).resolve().parents[2]
SYNTH_ROOT = UROP_ROOT / "synthestitch"
DATA = SYNTH_ROOT / "data" / "origami"

# --- Probability directories (adjust names if yours differ) ---
BIGRAM_PROBS_DIR = DATA / "test_probs_bigrams"
UNIGRAM_PROBS_DIR = DATA / "test_probs_unigrams"

# --- Expected directory root (recommended structure) ---
EXPECTED_DIR = DATA / "test_expected"

# --- Task files per domain ---
DOMAIN_TASKS = {
    "simple": DATA / "bigram_test.json",
    "list": DATA / "bigram_test_list_small.json",
    "python": DATA / "bigram_test_py.json",
}

DOMAINS = ["simple", "list", "python"]
MODELS = ["uniform", "unigram", "bigram"]

def load_expected(path: Path) -> dict[str, list[dict]]:
    """
    Expected JSON format:
      { "solutions": { task_name: [ {"expr": ..., "ll": ...}, ... ] } }
    Returns: {task_name: [ {"expr": ..., "ll": ...}, ... ]}
    """
    data = json.loads(path.read_text())
    return data["solutions"]


def expected_path(domain: str, model: str, prob_file: Path | None) -> Path:
    """
    Suggested expected layout:
      DATA/test_expected/<model>/<domain>/expected.json                     (uniform)
      DATA/test_expected/<model>/<domain>/expected_probs_0.json             (unigram/bigram)
    """
    base = EXPECTED_DIR / model / domain
    if model == "uniform":
        return base / "expected.json"

    # unigram/bigram: expected depends on prob file stem
    # probs_3.json -> expected_probs_3.json
    if prob_file is None:
        raise ValueError(f"{model} requires a prob file")
    return base / f"expected_{prob_file.stem}.json"


def list_prob_files(dirpath: Path) -> list[Path]:
    if not dirpath.exists():
        return []
    return sorted(dirpath.glob("probs_*.json"))


def build_test_cases() -> list[ParameterSet]:
    """
    Builds all combinations of:
      domain ∈ {simple,list,python}
      model  ∈ {uniform,unigram,bigram}
      prob file ∈ {probs_*.json} for unigram/bigram (None for uniform)

    Any combo that lacks required files (task/prob/expected) is SKIPPED via pytest.param marks.
    """
    bigram_files = list_prob_files(BIGRAM_PROBS_DIR)
    unigram_files = list_prob_files(UNIGRAM_PROBS_DIR)

    cases = []

    for domain, model in product(DOMAINS, MODELS):
        task_file = DOMAIN_TASKS[domain]

        # Determine prob files for this model
        if model == "uniform":
            prob_files = [None]
        elif model == "unigram":
            prob_files = unigram_files
        else:  # bigram
            prob_files = bigram_files

        # If a model expects prob files but we have none, skip the whole model-domain block
        if model in {"unigram", "bigram"} and not prob_files:
            cases.append(
                pytest.param(
                    domain, model, task_file, None, None,
                    marks=pytest.mark.skip(reason=f"No prob files found for model={model}"),
                    id=f"{domain}-{model}-NO_PROBS",
                )
            )
            continue

        for prob_file in prob_files:
            # Resolve expected path
            exp_path = expected_path(domain, model, prob_file)

            marks = []
            # Verify required inputs exist; otherwise skip *this* case.
            if not task_file.exists():
                marks.append(pytest.mark.skip(reason=f"Missing task file: {task_file}"))

            if model == "unigram" and prob_file is not None:
                if not (UNIGRAM_PROBS_DIR / prob_file.name).exists():
                    marks.append(pytest.mark.skip(reason=f"Missing unigram prob file: {prob_file}"))

            if model == "bigram" and prob_file is not None:
                if not (BIGRAM_PROBS_DIR / prob_file.name).exists():
                    marks.append(pytest.mark.skip(reason=f"Missing bigram prob file: {prob_file}"))

            if not exp_path.exists():
                marks.append(pytest.mark.skip(reason=f"Missing expected file: {exp_path}"))

            cases.append(
                pytest.param(
                    domain,
                    model,
                    task_file,
                    prob_file,
                    exp_path,
                    marks=marks,
                    id=f"{domain}-{model}-{prob_file.name if prob_file else 'NONE'}",
                )
            )

    return cases


def assert_topk_matches(domain: str, task: str, got: list[dict], exp: list[str], k: int):
    assert len(got) >= k, (
        f"{domain}: task {task} returned only {len(got)} solutions, need {k}"
    )
    assert len(exp) >= k, (
        f"{domain}: expected has only {len(exp)} solutions for {task}, need {k}"
    )

    for i in range(k):
        result = got[i]["expr"]   # from stitch output
        expected = exp[i]         # from expected file (string)
        assert result == expected, (
            f"{domain}: {task} expr mismatch at rank {i} "
            f"- expected: {expected}, got: {result}"
        )



@pytest.mark.parametrize(
    "domain,model,task_file,prob_file,expected_file",
    build_test_cases(),
)
def test_domains_end_to_end(domain: str, model: str, task_file: Path, prob_file: Path | None, expected_file: Path):
    # Map probs into the run_stitch arguments
    unigrams_path = None
    bigrams_path = None

    if model == "unigram":
        # If your unigram path needs to be a Path to the file:
        unigrams_path = UNIGRAM_PROBS_DIR / prob_file.name  # type: ignore[union-attr]
    elif model == "bigram":
        bigrams_path = BIGRAM_PROBS_DIR / prob_file.name  # type: ignore[union-attr]

    result = run_stitch(
        domain=domain,
        model=model,
        task_file=task_file,
        unigrams_path=unigrams_path,
        bigrams_path=bigrams_path,
        threads=1,
        register_python_prims=(domain == "python"),
    )

    assert "solutions" in result

    expected = load_expected(expected_file)

    # Ensure we got all expected tasks
    missing = set(expected.keys()) - set(result["solutions"].keys())
    assert not missing, f"{domain}-{model}: missing tasks in output: {sorted(missing)}"

    # Compare each expected task
    for task_name, exp_sols in expected.items():
        got_sols = result["solutions"].get(task_name, [])
        assert got_sols, f"{domain}-{model}: task {task_name} has no solutions"
        assert_topk_matches(domain, task_name, got_sols, exp_sols, k=1)
