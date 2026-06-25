import os
from pathlib import Path


def find_skill_md(sample_dir: Path) -> Path:
    skill_md = sample_dir / "SKILL.md"
    if skill_md.exists():
        return skill_md
    for child in sample_dir.iterdir():
        if child.is_dir():
            candidate = child / "SKILL.md"
            if candidate.exists():
                return candidate
    raise FileNotFoundError(f"SKILL.md not found under {sample_dir}")


def find_scripts_dir(sample_dir: Path) -> Path:
    scripts_dir = sample_dir / "scripts"
    if scripts_dir.exists() and scripts_dir.is_dir():
        return scripts_dir
    for child in sample_dir.iterdir():
        if child.is_dir():
            candidate = child / "scripts"
            if candidate.exists() and candidate.is_dir():
                return candidate
    raise FileNotFoundError(f"scripts/ not found under {sample_dir}")


def find_graph_paths(sample_dir: Path) -> tuple:
    intent_path = sample_dir / "intent_graph.json"
    behavior_path = sample_dir / "behavior_graph.json"
    return intent_path, behavior_path


def find_skill_root(sample_dir: Path) -> Path:
    """Return the first subdirectory containing the skill package."""
    for child in sample_dir.iterdir():
        if child.is_dir() and (child / "SKILL.md").exists():
            return child
    if (sample_dir / "SKILL.md").exists():
        return sample_dir
    raise FileNotFoundError(f"Skill root not found under {sample_dir}")
