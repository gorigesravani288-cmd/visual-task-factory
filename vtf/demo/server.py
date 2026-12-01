"""Local live-demo server (stdlib only). Run:  python -m vtf demo"""
from __future__ import annotations

import base64
import io
import json
import os
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
from PIL import Image

from ..common import LEVELS, VerificationError, normalise_answer, sample_rng
from ..families import DEFAULT_FAMILIES, FAMILIES, try_once, verify_image
from .overlay import draw_overlay, summarise

HERE = os.path.dirname(__file__)


def _data_uri(img: Image.Image) -> str:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def build(family: str, level: str, seed: int, template: str | None = None) -> dict:
    """Deterministic: the same (family, level, seed, template) always gives the same image and question."""
    rng = sample_rng(seed, 0)
    u = rng.random(3)  # always consume the same draws, so sample/reveal/tamper rebuild the identical image
    if family not in FAMILIES:
        family = DEFAULT_FAMILIES[int(u[0] * len(DEFAULT_FAMILIES))]
    if level not in LEVELS:
        level = LEVELS[int(u[1] * len(LEVELS))]
    templates = list(FAMILIES[family]["qa"].TEMPLATES)
    tmpl = template if template in templates else templates[int(u[2] * len(templates))]
    for _ in range(80):
        res, _why = try_once(family, tmpl, level, rng)
        if res is None:
            continue
        scene, q = res
        img = FAMILIES[family]["render"].render(scene, rng)
        return dict(family=family, level=level, seed=seed, template=tmpl, scene=scene, q=q, img=img)
    raise RuntimeError("could not build a valid sample")


def _png_roundtrip(img: Image.Image) -> Image.Image:
    """The verifier reads the PNG bytes, exactly like the dataset audit does."""
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def api_sample(p: dict) -> dict:
    b = build(p.get("family", "any"), p.get("level", "any"), int(p["seed"]), p.get("template"))
    q = b["q"]
    return dict(seed=b["seed"], family=b["family"], level=b["level"], template=b["template"], question=q["text"],
                options=q["options"], answer_type=q["answer_type"], skills=q["skills"], depth=q["depth"],
                margin_px=q["margin_px"], image=_data_uri(b["img"]))


def api_reveal(p: dict) -> dict:
    b = build(p.get("family"), p.get("level"), int(p["seed"]), p.get("template"))
    q, fam = b["q"], b["family"]
    t0 = time.perf_counter()
    img = _png_roundtrip(b["img"])
    v_ans, measured = verify_image(fam, img, b["scene"], q["template"], q["params"])
    ms = (time.perf_counter() - t0) * 1000
    out = dict(answer=str(q["answer"]), verifier_answer=str(v_ans), agree=str(v_ans) == str(q["answer"]),
               measured=summarise(fam, measured), overlay=_data_uri(draw_overlay(img, fam, measured)),
               verify_ms=round(ms, 1))
    if p.get("user_answer") not in (None, ""):
        num = q["answer_type"] == "number"
        out["user_correct"] = (normalise_answer(p["user_answer"], q["options"], num)
                               == normalise_answer(str(q["answer"]), q["options"], num))
    return out


def api_tamper(p: dict) -> dict:
    b = build(p.get("family"), p.get("level"), int(p["seed"]), p.get("template"))
    q, fam = b["q"], b["family"]
    arr = np.asarray(b["img"].convert("RGB")).copy()
    mode = p.get("mode", "blank")
    h, w = arr.shape[:2]
    if mode == "blank":
        arr[:] = 255
    elif mode == "noise":
        arr = np.random.default_rng(0).integers(0, 256, arr.shape, dtype=np.uint8)
    else:  # erase: wipe the central 45% x 55% of the image
        arr[int(h * .22):int(h * .77), int(w * .28):int(w * .73)] = 255
    img = Image.fromarray(arr)
    res = dict(image=_data_uri(img), original_answer=str(q["answer"]))
    try:
        a, _ = verify_image(fam, img, b["scene"], q["template"], q["params"])
        res.update(status="answered", verifier_answer=str(a), changed=str(a) != str(q["answer"]))
    except (VerificationError, ValueError, KeyError, IndexError) as e:
        res.update(status="refused", message=str(e) or type(e).__name__)
    return res


def api_batch(p: dict) -> dict:
    n = max(4, min(int(p.get("n", 24)), 48))
    seed0 = int(p.get("seed", 1))
    stats = {f: dict(n=0, ok=0, ms=0.0) for f in DEFAULT_FAMILIES}
    t0 = time.perf_counter()
    for i in range(n):
        fam = DEFAULT_FAMILIES[i % len(DEFAULT_FAMILIES)]
        tm = list(FAMILIES[fam]["qa"].TEMPLATES)[(i // len(DEFAULT_FAMILIES)) % len(FAMILIES[fam]["qa"].TEMPLATES)]
        b = build(fam, "any", seed0 * 1000 + i, tm)
        img = _png_roundtrip(b["img"])
        a, _ = verify_image(fam, img, b["scene"], b["q"]["template"], b["q"]["params"])
        s = stats[fam]
        s["n"] += 1
        s["ok"] += str(a) == str(b["q"]["answer"])
    return dict(total=n, passed=sum(s["ok"] for s in stats.values()), seconds=round(time.perf_counter() - t0, 1),
                families=stats)


ROUTES = {"/api/sample": api_sample, "/api/reveal": api_reveal, "/api/tamper": api_tamper, "/api/batch": api_batch}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet
        pass

    def _send(self, code, body: bytes, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            with open(os.path.join(HERE, "index.html"), "rb") as f:
                self._send(200, f.read(), "text/html; charset=utf-8")
        elif self.path == "/api/templates":
            self._send(200, json.dumps({f: list(FAMILIES[f]["qa"].TEMPLATES) for f in DEFAULT_FAMILIES}).encode())
        else:
            self._send(404, b"{}")

    def do_POST(self):
        fn = ROUTES.get(self.path)
        if not fn:
            return self._send(404, b"{}")
        try:
            n = int(self.headers.get("Content-Length", 0))
            payload = json.loads(self.rfile.read(n) or b"{}")
            self._send(200, json.dumps(fn(payload)).encode())
        except Exception as e:  # noqa: BLE001
            self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}).encode())


def serve(port: int = 8000, open_browser: bool = True):
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}"
    print(f"Visual Task Factory live demo: {url}   (Ctrl+C to stop)")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
