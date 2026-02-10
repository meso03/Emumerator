import sys
from pathlib import Path
import json

LOCATION = Path(__file__).resolve()

EMU_ROOT = LOCATION.parents[1]
UROP_ROOT = LOCATION.parents[2]

# Ensure we can import tests.utils
sys.path.insert(0, str(EMU_ROOT))

from tests.utils import run_stitch  # <-- use the same helper as pytest

SYNTH_ROOT = UROP_ROOT / "synthestitch"
DATA = SYNTH_ROOT / "data" / "origami"

BIGRAM_PROBS = DATA / "test_probs_bigrams"
UNIGRAM_PROBS = DATA / "test_probs_unigrams"
EXPECTED = DATA / "test_expected"

DOMAIN_TASKS = {
    "simple": DATA / "bigram_test.json",
    "list": DATA / "bigram_test_list_small.json",
    "python": DATA / "bigram_test_py.json",
}

DOMAINS = ["simple", "list", "python"]

def extract_expr_only(result: dict, top_k: int | None = None) -> dict:
    """
    Convert:
      {task: [{"expr": ..., "ll": ...}, ...]}
    into:
      {task: ["expr1", "expr2", ...]}
    """
    out = {"solutions": {}}

    for task, sols in result["solutions"].items():
        exprs = [s["expr"] for s in sols]
        if top_k is not None:
            exprs = exprs[:top_k]
        out["solutions"][task] = exprs

    return out


def write_expected(domain, model, prob_file=None):
    task_file = DOMAIN_TASKS[domain]

    unigrams = None
    bigrams = None

    if model == "unigram":
        unigrams = prob_file
    elif model == "bigram":
        bigrams = prob_file

    print(f"Generating: {model}/{domain}/{prob_file.name if prob_file else 'uniform'}")

    result = run_stitch(
        domain=domain,
        model=model,
        task_file=task_file,
        unigrams_path=unigrams,
        bigrams_path=bigrams,
        threads=1,
        register_python_prims=(domain == "python"),
    )

    # import pprint
    # pprint.pprint(result["solutions"]["constant_2"])
    # print(f"Generating: {model}/{domain}/{prob_file.name if prob_file else 'uniform'}")
    # exit(0)

    out_dir = EXPECTED / model / domain
    out_dir.mkdir(parents=True, exist_ok=True)

    if model == "uniform":
        out_path = out_dir / "expected.json"
    else:
        out_path = out_dir / f"expected_{prob_file.stem}.json"

    with open(out_path, "w") as f:
        expr_only = extract_expr_only(result, top_k=1)
        json.dump(expr_only, f, indent=2)

    print(f"  wrote {out_path}")


def main():
    # ---- Uniform ----
    for domain in DOMAINS:
        write_expected(domain, "uniform")

    # ---- Unigram ----
    for prob in sorted(UNIGRAM_PROBS.glob("probs_*.json")):
        for domain in DOMAINS:
            write_expected(domain, "unigram", prob)

    # ---- Bigram ----
    for prob in sorted(BIGRAM_PROBS.glob("probs_*.json")):
        for domain in DOMAINS:
            write_expected(domain, "bigram", prob)


if __name__ == "__main__":
    main()
