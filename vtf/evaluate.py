"""Benchmark harness: score any answerer on the dataset. Free, local-first.

Built-in answerers: oracle (sanity), random (chance), prior (question-only majority per template ->
shows that questions can't be answered without the image). Optional: `ollama:<model>` (free, local), `openai:<model>` (any OpenAI-compatible\nendpoint, key in OPENAI_API_KEY, optional OPENAI_BASE_URL), `anthropic:<model>` (key in ANTHROPIC_API_KEY).
"""
from __future__ import annotations

import base64
import json
import os
import urllib.request
from collections import Counter, defaultdict

import numpy as np

from .common import normalise_answer
from .pipeline import load_dataset

PROMPT = "{q}\nLook carefully at the image. Reply with ONLY the final answer (one word, a number, or yes/no)."


def _post_json(url: str, body: dict, headers: dict, timeout: int = 300, retries: int = 2) -> dict:
    import time
    last = None
    for k in range(retries + 1):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(1.5 * (k + 1))
    raise RuntimeError(f"request failed: {last}")


def _b64(path: str) -> str:
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()


def _openai(model: str):
    """Any OpenAI-compatible vision endpoint (OpenAI, Gemini-compat, Groq, OpenRouter, vLLM...). Key from env."""
    def answer(rec, image_path):
        base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        key = os.environ.get("OPENAI_API_KEY", "")
        body = dict(model=model, temperature=0, max_tokens=40, messages=[dict(role="user", content=[
            dict(type="text", text=PROMPT.format(q=rec["question"])),
            dict(type="image_url", image_url=dict(url="data:image/png;base64," + _b64(image_path)))])])
        r = _post_json(f"{base}/chat/completions", body, {"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        return r["choices"][0]["message"]["content"]
    return answer


def _anthropic(model: str):
    """Claude vision via the Messages API. Key from ANTHROPIC_API_KEY (never hard-code keys)."""
    def answer(rec, image_path):
        base = os.environ.get("ANTHROPIC_BASE_URL", "https://api.anthropic.com").rstrip("/")
        key = os.environ.get("ANTHROPIC_API_KEY", "")
        body = dict(model=model, max_tokens=40, temperature=0, messages=[dict(role="user", content=[
            dict(type="image", source=dict(type="base64", media_type="image/png", data=_b64(image_path))),
            dict(type="text", text=PROMPT.format(q=rec["question"]))])])
        r = _post_json(f"{base}/v1/messages", body, {"Content-Type": "application/json", "x-api-key": key,
                                                      "anthropic-version": "2023-06-01"})
        return "".join(b.get("text", "") for b in r["content"])
    return answer


def _ollama(model: str, url: str = "http://localhost:11434"):
    """Local vision model via Ollama. Uses /api/chat (best supported for vision); falls back to /api/generate if the
    reply is empty. Reply length is capped so a model that rambles or loops cannot stall the run."""
    opts = dict(temperature=0, num_predict=48)

    def answer(rec, image_path):
        prompt, img = PROMPT.format(q=rec["question"]), _b64(image_path)
        hdr = {"Content-Type": "application/json"}
        r = _post_json(f"{url}/api/chat", dict(model=model, stream=False, options=opts, messages=[
            dict(role="user", content=prompt, images=[img])]), hdr, timeout=180, retries=1)
        text = (r.get("message") or {}).get("content", "")
        if not text.strip():
            r = _post_json(f"{url}/api/generate", dict(model=model, prompt=prompt, images=[img], stream=False,
                                                       options=opts), hdr, timeout=180, retries=1)
            text = r.get("response", "")
        return text
    return answer


def make_answerer(name: str, train: list[dict], seed: int = 0):
    rng = np.random.default_rng(seed)
    if name == "oracle":
        return lambda rec, p: rec["answer"]
    if name == "random":
        def rnd(rec, p):
            opts = rec["options"] or ["0", "1", "2", "3"]
            return str(rng.choice(opts))
        return rnd
    if name == "prior":
        # Question-only baseline: most common answer for the template among the OTHER samples.
        # Leave-one-out: a sample's own answer is never used to predict it (otherwise a small dataset leaks).
        by_t: dict[str, Counter] = defaultdict(Counter)
        for r in train:
            by_t[r["template"]][r["answer"]] += 1

        def prior(rec, p):
            c = Counter(by_t[rec["template"]])
            c[rec["answer"]] -= 1
            c = +c  # drop zero/negative counts
            return c.most_common(1)[0][0] if c else ""
        return prior
    if name.startswith("ollama:"):
        return _ollama(name.split(":", 1)[1])
    if name.startswith("openai:"):
        return _openai(name.split(":", 1)[1])
    if name.startswith("anthropic:"):
        return _anthropic(name.split(":", 1)[1])
    raise ValueError(f"unknown model '{name}'")


def is_correct(rec: dict, pred: str) -> bool:
    numeric = rec["answer_type"] == "number"
    return normalise_answer(pred, rec["options"], numeric) == normalise_answer(rec["answer"], rec["options"], numeric)


def evaluate(dataset_dir: str, model: str, limit: int | None = None) -> dict:
    recs = load_dataset(dataset_dir)
    ans = make_answerer(model, recs)
    rows = recs[:limit] if limit else recs
    tot = defaultdict(lambda: [0, 0])
    for r in rows:
        pred = ans(r, os.path.join(dataset_dir, r["image"]))
        ok = is_correct(r, pred)
        for key in ("all", f"family:{r['family']}", f"difficulty:{r['difficulty']}", f"template:{r['template']}",
                    f"depth:{r['reasoning_depth']}"):
            tot[key][0] += ok
            tot[key][1] += 1
    return {k: dict(accuracy=round(a / n, 4), n=n) for k, (a, n) in sorted(tot.items())}
