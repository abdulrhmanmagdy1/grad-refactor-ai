"""Kaggle kernel: compare GGUF models on HumanEvalFix with the review's bug-finder prompt.

lane.py replaces the JOB line and pushes this file as a private script kernel. On
Kaggle it installs a pinned prebuilt llama-cpp-python CUDA wheel (JOB["wheel"]),
downloads each model of the job at its pinned revision and checks its SHA-256, and
asks every HumanEvalFix record (datasets/review_train/v1/external/humanevalfix.jsonl:
164 buggy and 164 correct functions, never trained on) with the review's own prompt,
greedy, scoring the answer the way training/train_review.py does: a bug is found when
a reported line is one of the record's accept_lines; a correct function should get no
findings. For a model with a thinking mode the job can render the chat template with
enable_thinking false.
Outputs: results-<model>.jsonl, summary.json, status.json, outputs-manifest.json.
"""

import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
import zipfile
from datetime import UTC, datetime
from pathlib import Path

JOB = {}  # replaced by lane.py

WORK = Path("/kaggle/working")
TMP = Path("/tmp/grad")
REPO = TMP / "repo"
STATUS = {"job": JOB, "started_at": datetime.now(UTC).isoformat(timespec="seconds"), "steps": []}


def log(message: str) -> None:
    print(f"[{datetime.now(UTC):%H:%M:%S}] {message}", flush=True)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def step(name, function, *args):
    started = time.time()
    log(f"== {name}")
    try:
        result = function(*args)
        STATUS["steps"].append({"step": name, "ok": True, "seconds": round(time.time() - started)})
        return result
    except Exception as error:
        STATUS["steps"].append(
            {
                "step": name,
                "ok": False,
                "seconds": round(time.time() - started),
                "error": f"{type(error).__name__}: {error}"[-3000:],
            }
        )
        log(traceback.format_exc()[-3000:])
        raise


def bundle() -> None:
    """The bundle dataset, as Kaggle mounts it: an extracted tree or bundle.zip."""
    import shutil

    manifests = sorted(Path("/kaggle/input").rglob("bundle-manifest.json"))
    zips = sorted(Path("/kaggle/input").rglob("bundle.zip"))
    if manifests:
        shutil.copytree(manifests[0].parent, REPO)
    elif zips:
        REPO.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(zips[0]) as archive:
            archive.extractall(REPO)
    else:
        raise FileNotFoundError("no bundle under /kaggle/input")
    manifest = json.loads((REPO / "bundle-manifest.json").read_text(encoding="utf-8"))
    if manifest["bundle_sha256"] != JOB["bundle_sha256"]:
        raise ValueError("the bundle is not the one the job expects")


def build_llama() -> dict:
    """Install the pinned prebuilt CUDA 12.4 wheel and the CUDA 12 runtime it links to.

    The official project publishes no CUDA wheel for versions that know the newest model
    architectures, and building from source needs nvcc, which the image lacks. The wheel
    (JamePeng/llama-cpp-python, a maintained fork) is pinned by URL and SHA-256 and only
    runs in this Kaggle session.
    """
    import ctypes
    import urllib.request

    wheel = TMP / JOB["wheel"]["name"]
    urllib.request.urlretrieve(JOB["wheel"]["url"], wheel)
    digest = sha256_file(wheel)
    if digest != JOB["wheel"]["sha256"]:
        raise ValueError(f"wheel sha256 {digest} != {JOB['wheel']['sha256']}")
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--quiet",
            "--no-deps",
            str(wheel),
            "diskcache==5.6.3",
            "nvidia-cuda-runtime-cu12==12.4.127",
            "nvidia-cublas-cu12==12.4.5.8",
        ],
        capture_output=True,
        text=True,
    )
    (WORK / "llama-install.log").write_text(process.stdout[-20000:] + process.stderr[-20000:])
    if process.returncode != 0:
        raise RuntimeError("installing the llama-cpp-python wheel failed")
    import nvidia.cublas
    import nvidia.cuda_runtime

    # the loader reads LD_LIBRARY_PATH only at start, so load the CUDA 12 libraries first
    for package, names in (
        (nvidia.cuda_runtime, ("libcudart.so.12",)),
        (nvidia.cublas, ("libcublasLt.so.12", "libcublas.so.12")),
    ):
        for name in names:
            ctypes.CDLL(
                str(Path(list(package.__path__)[0]) / "lib" / name), mode=ctypes.RTLD_GLOBAL
            )
    import llama_cpp

    # Newer llama.cpp loads its CUDA backend as a separate library; when GPU offload is
    # off, record which libraries the wheel has and why the CUDA one does not load.
    lib = Path(llama_cpp.__file__).parent / "lib"
    info = {
        "version": llama_cpp.__version__,
        "wheel_sha256": digest,
        "libs": sorted(p.name for p in lib.glob("*.so*")),
    }
    for backend in sorted(lib.glob("libggml-cuda*.so*")):
        try:
            ctypes.CDLL(str(backend), mode=ctypes.RTLD_GLOBAL)
            info[f"load:{backend.name}"] = "ok"
        except OSError as error:
            info[f"load:{backend.name}"] = str(error)[:500]
    # The CUDA backend is a plugin: it is only used once registered with ggml's loader.
    ggml = ctypes.CDLL(str(lib / "libggml.so"), mode=ctypes.RTLD_GLOBAL)
    if hasattr(ggml, "ggml_backend_load_all_from_path"):
        ggml.ggml_backend_load_all_from_path.argtypes = [ctypes.c_char_p]
        ggml.ggml_backend_load_all_from_path(str(lib).encode())
        info["called:ggml_backend_load_all_from_path"] = "ok"
    elif hasattr(ggml, "ggml_backend_load_all"):
        ggml.ggml_backend_load_all()
        info["called:ggml_backend_load_all"] = "ok"
    for name in ("ggml_backend_load_all", "llama_backend_init"):
        function = getattr(llama_cpp, name, None)
        if function is not None:
            try:
                function()
                info[f"called:{name}"] = "ok"
            except Exception as error:  # recorded; the GPU check below decides
                info[f"called:{name}"] = str(error)[:300]
    info["gpu"] = bool(llama_cpp.llama_supports_gpu_offload())
    smi = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True)
    info["nvidia_smi"] = smi.stdout.strip()[:300]
    if not info["gpu"]:
        (WORK / "llama-diagnostics.json").write_text(json.dumps(info, indent=2))
        raise RuntimeError("llama-cpp-python has no GPU offload; see llama-diagnostics.json")
    return info


def download(spec: dict) -> Path:
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    from huggingface_hub import hf_hub_download

    path = Path(
        hf_hub_download(
            spec["repo"],
            spec["file"],
            revision=spec["revision"],
            local_dir=str(TMP / "models" / spec["name"]),
        )
    )
    digest = sha256_file(path)
    if digest != spec["sha256"]:
        raise ValueError(f"{spec['file']} sha256 {digest} != {spec['sha256']}")
    return path


def evaluate(spec: dict, path: Path) -> dict:
    sys.path.insert(0, str(REPO / "src"))
    import jinja2
    import llama_cpp
    from jinja2.sandbox import ImmutableSandboxedEnvironment

    from refactor_ai.project import agents

    llm = llama_cpp.Llama(model_path=str(path), n_ctx=8192, n_gpu_layers=-1, seed=0, verbose=False)
    # A sandboxed environment, as transformers renders chat templates; the template comes
    # from the checksum-verified GGUF but is still code from a download.
    environment = ImmutableSandboxedEnvironment(
        trim_blocks=True, lstrip_blocks=True, extensions=["jinja2.ext.loopcontrols"]
    )
    environment.filters["tojson"] = lambda value, **kwargs: json.dumps(value, **kwargs)

    def raise_exception(message):
        raise jinja2.exceptions.TemplateError(message)

    environment.globals["raise_exception"] = raise_exception
    # {% generation %} marks the assistant text for training masks (a transformers
    # extension); it does not change the rendered text, so it is removed.
    source = llm.metadata["tokenizer.chat_template"]
    for tag in (
        "{% generation %}",
        "{%- generation %}",
        "{% generation -%}",
        "{% endgeneration %}",
        "{%- endgeneration %}",
        "{% endgeneration -%}",
    ):
        source = source.replace(tag, "")
    template = environment.from_string(source)
    records = [
        json.loads(line)
        for line in (REPO / "datasets/review_train/v1/external/humanevalfix.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line
    ]
    results, tokens_out, started = [], 0, time.time()
    for record in records:
        extra = {"enable_thinking": False} if spec.get("no_thinking") else {}
        prompt = template.render(
            messages=record["messages"],
            add_generation_prompt=True,
            bos_token="",
            eos_token="",
            **extra,
        )
        output = llm.create_completion(
            prompt, max_tokens=spec.get("max_tokens", 512), temperature=0.0, top_k=1
        )
        text = output["choices"][0]["text"]
        tokens_out += output["usage"]["completion_tokens"]
        if "</think>" in text:
            text = text.split("</think>", 1)[1]
        parsed = agents.parse_findings(text)
        lines = {item["line"] for item in parsed.items}
        bug = bool(record["accept_lines"])
        ok = bool(lines & set(record["accept_lines"])) if bug else not parsed.items
        results.append(
            {
                "id": record["id"],
                "kind": "bug" if bug else "clean",
                "ok": ok,
                "parsed": parsed.error is None,
                "output": text[:800],
            }
        )
    seconds = time.time() - started
    with open(WORK / f"results-{spec['name']}.jsonl", "w", encoding="utf-8") as handle:
        for row in results:
            handle.write(json.dumps(row) + "\n")
    summary = {
        kind: {
            "n": sum(r["kind"] == kind for r in results),
            "correct": sum(r["ok"] for r in results if r["kind"] == kind),
        }
        for kind in ("bug", "clean")
    }
    summary.update(
        seconds=round(seconds),
        tokens_per_s=round(tokens_out / seconds, 1),
        unparsed=sum(not r["parsed"] for r in results),
    )
    del llm
    return summary


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    ok = True
    try:
        step("bundle", bundle)
        if JOB.get("wheel"):
            STATUS["llama"] = step("build-llama", build_llama)
        STATUS["summary"] = {}
        for spec in JOB["models"]:
            path = step(f"download-{spec['name']}", download, spec)
            STATUS["summary"][spec["name"]] = step(f"eval-{spec['name']}", evaluate, spec, path)
            log(json.dumps(STATUS["summary"][spec["name"]]))
            path.unlink()
    except Exception:
        ok = False
    STATUS["ok"] = ok
    (WORK / "status.json").write_text(json.dumps(STATUS, indent=2), encoding="utf-8")
    files = {
        p.relative_to(WORK).as_posix(): sha256_file(p)
        for p in sorted(WORK.rglob("*"))
        if p.is_file() and p.name != "outputs-manifest.json"
    }
    (WORK / "outputs-manifest.json").write_text(json.dumps(files, indent=2), encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
