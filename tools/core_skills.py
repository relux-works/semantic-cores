#!/usr/bin/env python3
"""Discover, load, and install project-local semantic-core skills.

The runtime path is intentionally narrow: loading a selected core reads only
that core's ``CORE.md`` plus role-guidance files explicitly named by the
caller. Evaluation files are a separate opt-in path.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Sequence


DEFAULT_CORE = "developer-writer"
SKILL_PREFIX = "semantic-core-"
DEFAULT_SURFACES = (Path(".claude") / "skills", Path(".codex") / "skills")
SAFE_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CoreSkillError(ValueError):
    """A named, fail-closed semantic-core skill error."""

    def __init__(self, code: str, source: Path | str, detail: str) -> None:
        self.code = code
        self.source = str(source)
        self.detail = detail
        super().__init__(f"{code}: {self.source}: {self.detail}")


@dataclass(frozen=True)
class CoreSpec:
    """One discovered runtime core."""

    name: str
    directory: Path
    runtime_path: Path


@dataclass(frozen=True)
class SkillSpec:
    """One project-local skill source associated with a core."""

    name: str
    core_name: str
    directory: Path
    document_path: Path


@dataclass(frozen=True)
class EvaluationContext:
    """Evaluation documents loaded only after an explicit opt-in."""

    files: tuple[Path, ...]
    documents: tuple[tuple[Path, str], ...]


@dataclass(frozen=True)
class RuntimeContext:
    """Selected runtime core, optional role guidance, and optional eval data."""

    core: CoreSpec
    core_text: str
    role_guidance: tuple[tuple[Path, str], ...]
    evaluation: EvaluationContext | None
    loaded_paths: tuple[Path, ...]

    @property
    def prompt(self) -> str:
        """Return runtime instructions without evaluation metadata."""

        texts = (self.core_text, *(text for _, text in self.role_guidance))
        texts = tuple(text for text in texts if text)
        if len(texts) <= 1:
            return texts[0] if texts else ""
        return "\n\n".join(text.rstrip("\n") for text in texts) + "\n"


@dataclass(frozen=True)
class InstallReport:
    """Deterministic result of installing all discovered core skills."""

    cores: tuple[str, ...]
    links: tuple[tuple[Path, Path, str], ...]


def _project_root(value: Path | str) -> Path:
    root = Path(value).expanduser().resolve()
    if not root.is_dir():
        raise CoreSkillError("PROJECT_MISSING", root, "project root is not a directory")
    return root


def _safe_name(name: str, *, label: str) -> str:
    if not SAFE_NAME.fullmatch(name):
        raise CoreSkillError("INVALID_NAME", name, f"invalid {label}; use lowercase hyphenated names")
    return name


def _read_text(path: Path, code: str) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise CoreSkillError(f"{code}_MISSING", path, "file does not exist") from error
    except (OSError, UnicodeDecodeError) as error:
        raise CoreSkillError(f"{code}_READ_ERROR", path, str(error)) from error


def _ensure_within(path: Path, root: Path, *, code: str, detail: str) -> Path:
    resolved = path.resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError as error:
        raise CoreSkillError(code, path, detail) from error
    return resolved


def discover_cores(project_root: Path | str) -> tuple[CoreSpec, ...]:
    """Discover direct ``cores/<name>/CORE.md`` runtime cores in name order."""

    root = _project_root(project_root)
    cores_root = root / "cores"
    if not cores_root.is_dir():
        raise CoreSkillError("CORE_ROOT_MISSING", cores_root, "cores directory does not exist")

    discovered: list[CoreSpec] = []
    for directory in sorted(cores_root.iterdir(), key=lambda item: item.name):
        if not directory.is_dir() or directory.name.startswith("."):
            continue
        if not SAFE_NAME.fullmatch(directory.name):
            raise CoreSkillError(
                "INVALID_CORE_NAME",
                directory,
                "core directory names must be lowercase hyphenated names",
            )
        runtime_path = directory / "CORE.md"
        if runtime_path.is_file():
            _ensure_within(
                runtime_path,
                cores_root,
                code="CORE_OUTSIDE_ROOT",
                detail="runtime core must remain inside cores/",
            )
            discovered.append(CoreSpec(directory.name, directory, runtime_path))
    return tuple(discovered)


def _skill_core_name(skill_name: str) -> str:
    if not skill_name.startswith(SKILL_PREFIX):
        raise CoreSkillError(
            "INVALID_SKILL_NAME",
            skill_name,
            f"project-local core skills must start with {SKILL_PREFIX!r}",
        )
    return _safe_name(skill_name[len(SKILL_PREFIX) :], label="skill core name")


def discover_skill_sources(project_root: Path | str) -> tuple[SkillSpec, ...]:
    """Discover per-core ``SKILL.md`` sources in deterministic name order."""

    root = _project_root(project_root)
    skills_root = root / "agents" / "skills"
    if not skills_root.is_dir():
        raise CoreSkillError("SKILL_ROOT_MISSING", skills_root, "agents/skills directory does not exist")

    discovered: list[SkillSpec] = []
    for directory in sorted(skills_root.iterdir(), key=lambda item: item.name):
        if not directory.is_dir() or directory.name.startswith("."):
            continue
        if not directory.name.startswith(SKILL_PREFIX):
            continue
        core_name = _skill_core_name(directory.name)
        document_path = directory / "SKILL.md"
        if not document_path.is_file():
            raise CoreSkillError("SKILL_DOCUMENT_MISSING", document_path, "SKILL.md does not exist")
        _ensure_within(
            document_path,
            skills_root,
            code="SKILL_OUTSIDE_ROOT",
            detail="skill source must remain inside agents/skills/",
        )
        _validate_skill_document(document_path, directory.name)
        discovered.append(SkillSpec(directory.name, core_name, directory, document_path))
    return tuple(discovered)


def select_core(project_root: Path | str, core_name: str) -> CoreSpec:
    """Resolve exactly one selected core without scanning sibling content."""

    root = _project_root(project_root)
    name = _safe_name(core_name, label="core name")
    cores_root = root / "cores"
    directory = cores_root / name
    runtime_path = directory / "CORE.md"
    if not directory.is_dir() or not runtime_path.is_file():
        raise CoreSkillError("CORE_MISSING", runtime_path, "selected core has no CORE.md")
    _ensure_within(
        runtime_path,
        cores_root,
        code="CORE_OUTSIDE_ROOT",
        detail="selected runtime core must remain inside cores/",
    )
    return CoreSpec(name, directory, runtime_path)


def _resolve_guidance(project_root: Path, value: Path | str) -> Path:
    candidate = Path(value).expanduser()
    if not candidate.is_absolute():
        candidate = project_root / candidate
    resolved = _ensure_within(
        candidate,
        project_root,
        code="GUIDANCE_OUTSIDE_PROJECT",
        detail="role guidance must be inside the project root",
    )
    if not resolved.is_file():
        raise CoreSkillError("GUIDANCE_MISSING", resolved, "requested role guidance is not a file")
    return resolved


def _evaluation_files(core: CoreSpec) -> tuple[Path, ...]:
    taxonomy = core.directory / "taxonomy.json"
    cases = core.directory / "cases"
    reports = core.directory / "reports"
    if not taxonomy.is_file():
        raise CoreSkillError("EVALUATION_MISSING", taxonomy, "taxonomy.json does not exist")
    for directory in (cases, reports):
        if not directory.is_dir():
            raise CoreSkillError("EVALUATION_MISSING", directory, "evaluation directory does not exist")
    nested_files = [path for directory in (cases, reports) for path in directory.rglob("*") if path.is_file()]
    return (taxonomy, *sorted(nested_files, key=lambda path: path.relative_to(core.directory).as_posix()))


def _load_evaluation(core: CoreSpec) -> EvaluationContext:
    files = _evaluation_files(core)
    documents = tuple((path, _read_text(path, "EVALUATION")) for path in files)
    return EvaluationContext(files, documents)


def load_runtime_context(
    project_root: Path | str,
    core_name: str = DEFAULT_CORE,
    *,
    role_guidance: Iterable[Path | str] = (),
    include_evaluation: bool = False,
) -> RuntimeContext:
    """Load a selected core and explicit additions for a runtime prompt.

    With default arguments, this function reads exactly one file: the
    selected core's ``CORE.md``. It never discovers or reads sibling cores or
    evaluation directories unless the caller opts into them.
    """

    root = _project_root(project_root)
    core = select_core(root, core_name)
    core_text = _read_text(core.runtime_path, "CORE")
    loaded_paths: list[Path] = [core.runtime_path]

    guidance_documents: list[tuple[Path, str]] = []
    seen_guidance: set[Path] = set()
    for requested in role_guidance:
        path = _resolve_guidance(root, requested)
        if path in seen_guidance:
            continue
        seen_guidance.add(path)
        guidance_documents.append((path, _read_text(path, "GUIDANCE")))
        loaded_paths.append(path)

    evaluation = _load_evaluation(core) if include_evaluation else None
    if evaluation is not None:
        loaded_paths.extend(evaluation.files)

    return RuntimeContext(
        core=core,
        core_text=core_text,
        role_guidance=tuple(guidance_documents),
        evaluation=evaluation,
        loaded_paths=tuple(loaded_paths),
    )


def _validate_skill_document(path: Path, expected_name: str) -> None:
    text = _read_text(path, "SKILL")
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        raise CoreSkillError("SKILL_FRONTMATTER_INVALID", path, "frontmatter must start on line 1")

    opening_end = 4 if text.startswith("---\n") else 5
    closing_match = re.search(
        r"^---[ \t]*(?:\r?\n|$)",
        text[opening_end:],
        flags=re.MULTILINE,
    )
    if closing_match is None:
        raise CoreSkillError("SKILL_FRONTMATTER_INVALID", path, "frontmatter is not closed")

    frontmatter = text[opening_end : opening_end + closing_match.start()]
    name_match = re.search(r"^name:\s*(\S+)\s*$", frontmatter, re.MULTILINE)
    if name_match is None or name_match.group(1) != expected_name:
        raise CoreSkillError(
            "SKILL_FRONTMATTER_INVALID",
            path,
            f"frontmatter name must be {expected_name!r}",
        )
    description_match = re.search(r"^description:\s*(?:\S.*|>|\|)\s*$", frontmatter, re.MULTILINE)
    if description_match is None:
        raise CoreSkillError("SKILL_FRONTMATTER_INVALID", path, "frontmatter description is required")


def _surface_path(project_root: Path, value: Path | str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = project_root / candidate
    return _ensure_within(
        candidate,
        project_root,
        code="SURFACE_OUTSIDE_PROJECT",
        detail="install surface must be inside the project root",
    )


def _install_link(source: SkillSpec, surface: Path) -> tuple[Path, Path, str]:
    surface.mkdir(parents=True, exist_ok=True)
    link = surface / source.name
    source_path = source.directory.resolve()
    if link.is_symlink():
        try:
            existing_target = link.resolve(strict=True)
        except OSError as error:
            raise CoreSkillError("INSTALL_COLLISION", link, f"existing link is broken: {error}") from error
        if existing_target == source_path:
            return link, source_path, "unchanged"
        raise CoreSkillError(
            "INSTALL_COLLISION",
            link,
            f"existing symlink does not point to {source_path}",
        )
    if link.exists():
        raise CoreSkillError(
            "INSTALL_COLLISION",
            link,
            "existing non-managed file or directory would be overwritten",
        )
    relative_target = Path(os.path.relpath(source_path, surface))
    link.symlink_to(relative_target, target_is_directory=True)
    return link, source_path, "created"


def install_skills(
    project_root: Path | str,
    *,
    surfaces: Iterable[Path | str] = DEFAULT_SURFACES,
) -> InstallReport:
    """Install every discovered core skill as one source-linked surface entry."""

    root = _project_root(project_root)
    # A project that declares its skills for Curator lets Curator own the
    # generated surfaces; installing links here as well would make two owners.
    skillfile = root / "Skillfile.json"
    if skillfile.exists():
        raise CoreSkillError(
            "CURATOR_DECLARED",
            skillfile,
            "skills are declared for Curator; install them with "
            "`curator project resolve . && curator install .`",
        )
    cores = discover_cores(root)
    if not cores:
        raise CoreSkillError("NO_CORES", root / "cores", "no runtime cores were discovered")
    sources = discover_skill_sources(root)
    core_names = {core.name for core in cores}
    source_by_core: dict[str, SkillSpec] = {}
    for source in sources:
        if source.core_name not in core_names:
            raise CoreSkillError(
                "SKILL_CORE_MISSING",
                source.directory,
                f"no runtime core named {source.core_name!r} was discovered",
            )
        if source.core_name in source_by_core:
            raise CoreSkillError(
                "DUPLICATE_SKILL_CORE",
                source.directory,
                f"another skill source already represents {source.core_name!r}",
            )
        source_by_core[source.core_name] = source

    missing = [core.name for core in cores if core.name not in source_by_core]
    if missing:
        raise CoreSkillError(
            "SKILL_SOURCE_MISSING",
            root / "agents" / "skills",
            "missing per-core skill source(s): " + ", ".join(missing),
        )

    selected_surfaces = tuple(_surface_path(root, surface) for surface in surfaces)
    if not selected_surfaces:
        raise CoreSkillError("NO_SURFACES", root, "at least one install surface is required")

    links: list[tuple[Path, Path, str]] = []
    for core in cores:
        source = source_by_core[core.name]
        for surface in selected_surfaces:
            links.append(_install_link(source, surface))
    return InstallReport(tuple(core.name for core in cores), tuple(links))


def _runtime_command(args: argparse.Namespace) -> int:
    context = load_runtime_context(
        _project_argument(args),
        args.core,
        role_guidance=args.role_guidance,
        include_evaluation=args.evaluation,
    )
    if args.json:
        payload = {
            "core": context.core.name,
            "runtime_path": str(context.core.runtime_path),
            "role_guidance": [str(path) for path, _ in context.role_guidance],
            "evaluation_opt_in": context.evaluation is not None,
            "loaded_paths": [str(path) for path in context.loaded_paths],
            "prompt": context.prompt,
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(context.prompt, end="" if context.prompt.endswith("\n") else "\n")
    return 0


def _discover_command(args: argparse.Namespace) -> int:
    project = _project_argument(args)
    cores = discover_cores(project)
    sources = discover_skill_sources(project)
    payload = {
        "cores": [core.name for core in cores],
        "skills": [
            {"name": source.name, "core": source.core_name, "path": str(source.directory)}
            for source in sources
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _install_command(args: argparse.Namespace) -> int:
    report = install_skills(_project_argument(args), surfaces=args.surface or DEFAULT_SURFACES)
    payload = {
        "cores": list(report.cores),
        "links": [
            {"path": str(link), "target": str(target), "action": action}
            for link, target, action in report.links
        ],
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


def _project_argument(args: argparse.Namespace) -> Path | str:
    """Accept ``--project`` both before and after the subcommand."""

    return args.project if args.project is not None else args.global_project or "."


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", dest="global_project", type=Path, help="project root")
    subparsers = parser.add_subparsers(dest="command", required=True)

    discover = subparsers.add_parser("discover", help="list runtime cores and per-core skill sources")
    discover.add_argument("--project", type=Path, help="project root (default: current directory)")
    discover.set_defaults(handler=_discover_command)

    runtime = subparsers.add_parser("runtime", aliases=("load",), help="render one selected runtime context")
    runtime.add_argument("--project", type=Path, help="project root (default: current directory)")
    runtime.add_argument("--core", default=DEFAULT_CORE)
    runtime.add_argument("--role-guidance", action="append", default=[])
    runtime.add_argument("--evaluation", action="store_true", help="explicitly load evaluation documents")
    runtime.add_argument("--json", action="store_true")
    runtime.set_defaults(handler=_runtime_command)

    install = subparsers.add_parser("install", help="install source-linked skills into agent surfaces")
    install.add_argument("--project", type=Path, help="project root (default: current directory)")
    install.add_argument("--surface", action="append", default=[])
    install.set_defaults(handler=_install_command)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except CoreSkillError as error:
        print(error, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
