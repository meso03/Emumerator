# tests/utils.py
import json
from pathlib import Path

import emumerator
from emumerator import StitchHandle


def run_stitch(
    *,
    domain: str,
    model: str,
    task_file: Path,
    unigrams_path: Path | None = None,
    bigrams_path: Path | None = None,
    threads: int = 1,
    register_python_prims: bool = False,
) -> dict:
    """
    Call into the Rust synthesizer via StitchHandle.run_cli and return parsed JSON.
    """

    parts: list[str] = [
        f'--file "{task_file}"',
        f'--domain {domain}',
        f'--model {model}',
        f'--threads {threads}',
    ]

    if unigrams_path is not None:
        parts.append(f'--unigrams-path "{unigrams_path}"')
    if bigrams_path is not None:
        parts.append(f'--bigrams-path "{bigrams_path}"')

    args = " ".join(parts)

    handle = StitchHandle()

    if register_python_prims and domain == "python":
        def sum_list_py(args):
            (vec,) = args
            return sum(vec)

        def mul_py(args):
            x, y = args
            return x * y

        def add_py(args):
            x, y = args
            return x + y

        handle.register("sum_py", "list int -> int", sum_list_py)
        handle.register("mul_py", "int -> int -> int", mul_py)
        handle.register("add_py", "int -> int -> int", add_py)
        handle.register("py_const_0", "int", 0)
        handle.register("py_const_1", "int", 1)
        handle.register("py_const_2", "int", 2)

    raw = handle.run_cli(args)
    return json.loads(raw)
