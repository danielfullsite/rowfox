"""Explicit project-only skill installation; no agent configuration or global writes."""
from pathlib import Path
from importlib.resources import files
from .core import InvalidInput

CLIENT_PATHS={"codex":(".agents","skills"),"claude":(".claude","skills")}

def install_skill(project: Path,client: str):
    if client not in CLIENT_PATHS:raise InvalidInput("Supported clients: codex, claude.")
    project=Path(project).resolve(strict=True)
    if not project.is_dir() or project in (Path(project.anchor),Path.home().resolve()):
        raise InvalidInput("Choose a specific existing project folder, not a home or filesystem root.")
    current=project
    for part in (*CLIENT_PATHS[client],"rowfox"):
        current=current/part
        if current.is_symlink():raise InvalidInput("Installer rejects symbolic-link destination directories.")
        current.mkdir(exist_ok=True)
        if not current.is_dir():raise InvalidInput("Skill destination is not a directory.")
    target=current/"SKILL.md"
    skill=files("rowfox").joinpath("bundled_skill.txt").read_bytes()
    try:
        with target.open("xb") as f:f.write(skill)
    except FileExistsError as e:raise InvalidInput("Skill already exists; installer never overwrites.") from e
    return {"status":"INSTALLED","client":client,"relative_path":target.relative_to(project).as_posix(),"scope":"Project directory only; restart or reload the client to discover the skill. Native client execution not verified by installer."}
