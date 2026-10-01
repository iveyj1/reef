"""Render the fidelity register as Markdown.

Regenerate the document with:
    PYTHONPATH=src python -m reef.edu.fidelity_doc > docs/fidelity_register.md
"""

from __future__ import annotations

from .service import load_fidelity_register


def render() -> str:
    lines = [
        "# Trainer Model Fidelity Register",
        "",
        "Generated from `src/reef/edu/fidelity.json`, which also feeds the trainer's help drawer.",
        "Regenerate with `PYTHONPATH=src python -m reef.edu.fidelity_doc > docs/fidelity_register.md`.",
        "",
        "| Element | Tier | Summary |",
        "|---|---|---|",
    ]
    register = load_fidelity_register()
    for entry in register:
        lines.append(f"| {entry['title']} | {entry['tier']} | {entry['summary']} |")
    for entry in register:
        lines += ["", f"## {entry['title']}", "", f"Tier: **{entry['tier']}**", "", entry["represents"]]
        if entry["good_for"]:
            lines += ["", "Shows well:", ""] + [f"- {item}" for item in entry["good_for"]]
        if entry["compromises"]:
            lines += ["", "Compromises:", ""] + [f"- {item}" for item in entry["compromises"]]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    print(render(), end="")
