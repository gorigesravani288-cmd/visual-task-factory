"""Family registry. A family = (qa templates + solver, renderer, independent verifier)."""
from .qa import bars as qa_bars, lines as qa_lines, pies as qa_pies, shapes as qa_shapes
from .render import bars as r_bars, lines as r_lines, pies as r_pies, shapes as r_shapes
from .verify import bars as v_bars, lines as v_lines, pies as v_pies, shapes as v_shapes

FAMILIES = {
    "bars": dict(qa=qa_bars, render=r_bars, verify=v_bars),
    "shapes": dict(qa=qa_shapes, render=r_shapes, verify=v_shapes),
    "lines": dict(qa=qa_lines, render=r_lines, verify=v_lines),
    "pies": dict(qa=qa_pies, render=r_pies, verify=v_pies),
}
DEFAULT_FAMILIES = ("bars", "lines", "pies", "shapes")


def try_once(family: str, template: str, level: str, rng):
    """Sample a scene + question. Returns ((scene, question), None) or (None, reason)."""
    fam = FAMILIES[family]
    scene = fam["render"].sample_for(rng, level, fam["qa"].TEMPLATES[template])
    if scene is None:
        return None, "scene_constraints_failed"
    q = fam["qa"].make_question(template, scene, rng)
    if q is None:
        return None, "insufficient_margin_or_ambiguous"
    return (scene, q), None


def verify_image(family: str, image, scene: dict, template: str, params: dict):
    """Re-answer from pixels only. Returns (answer, measured_scene)."""
    fam = FAMILIES[family]
    measured = fam["verify"].measure_public(image, scene)
    return fam["qa"].solve(template, params, measured), measured
