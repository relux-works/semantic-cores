from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tools.core_skills import (
    CoreSkillError,
    discover_cores,
    discover_skill_sources,
    install_skills,
    load_runtime_context,
)


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SKILL_DOCUMENT = (
    REPOSITORY_ROOT / "agents" / "skills" / "semantic-core-developer-writer" / "SKILL.md"
)
CORE_SKILLS_TOOL = REPOSITORY_ROOT / "tools" / "core_skills.py"
BOUNDARY_SUITE_TEST_COUNT = 22


def write_core(root: Path, name: str, text: str) -> Path:
    directory = root / "cores" / name
    directory.mkdir(parents=True, exist_ok=True)
    runtime = directory / "CORE.md"
    runtime.write_text(text, encoding="utf-8")
    return runtime


def write_skill(root: Path, core_name: str, body: str | None = None) -> Path:
    directory = root / "agents" / "skills" / f"semantic-core-{core_name}"
    directory.mkdir(parents=True, exist_ok=True)
    document = directory / "SKILL.md"
    document.write_text(
        "---\n"
        f"name: semantic-core-{core_name}\n"
        "description: >\n"
        f"  Apply the {core_name} writing core.\n"
        "---\n\n"
        f"{body or core_name + ' guidance'}\n",
        encoding="utf-8",
    )
    return document


def run_cli(*arguments: object) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(CORE_SKILLS_TOOL), *(str(argument) for argument in arguments)],
        cwd=REPOSITORY_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )


def run_mutated_boundary_suite(needle: str, replacement: str) -> subprocess.CompletedProcess[str]:
    """Run the boundary/install suite against one narrowed production mutant."""

    with tempfile.TemporaryDirectory() as temporary_directory:
        mutant_root = Path(temporary_directory)
        for directory in ("agents", "tests", "tools"):
            shutil.copytree(REPOSITORY_ROOT / directory, mutant_root / directory)

        tool_path = mutant_root / "tools" / "core_skills.py"
        source = tool_path.read_text(encoding="utf-8")
        if needle not in source:
            raise AssertionError(f"mutation needle not found in {tool_path}")
        tool_path.write_text(source.replace(needle, replacement, 1), encoding="utf-8")

        environment = os.environ.copy()
        environment["PYTHONDONTWRITEBYTECODE"] = "1"
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "tests.test_core_skills.SkillDocumentTests",
                "tests.test_core_skills.RuntimeContextBoundaryTests",
                "tests.test_core_skills.DiscoveryAndInstallTests",
            ],
            cwd=mutant_root,
            capture_output=True,
            text=True,
            check=False,
            env=environment,
        )


class SkillDocumentTests(unittest.TestCase):
    # Claim: the shipped developer-writer skill exposes valid multilingual trigger metadata.
    def test_developer_writer_skill_has_frontmatter_and_multilingual_triggers(self) -> None:
        text = SKILL_DOCUMENT.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        self.assertIn("name: semantic-core-developer-writer", text)
        self.assertIn("description: >", text)
        self.assertIn("developer writing", text)
        self.assertIn("technical article", text)
        self.assertIn("техническая статья", text)
        self.assertIn("инженерный текст", text)
        self.assertIn("cores/developer-writer/CORE.md", text)

    # Claim: per-core skill discovery maps the production source to its exact core name.
    def test_production_skill_source_is_discoverable(self) -> None:
        sources = discover_skill_sources(REPOSITORY_ROOT)
        self.assertEqual([source.core_name for source in sources], ["developer-writer"])
        self.assertEqual(sources[0].document_path, SKILL_DOCUMENT)



class DeveloperWriterRuntimeContractTests(unittest.TestCase):
    # Claim: the production runtime entry exposes the refined whole-text rules,
    # including local evidence, bounded recommendations, and honest unknowns.
    def test_refined_runtime_contract_is_loaded_by_production_entry(self) -> None:
        context = load_runtime_context(REPOSITORY_ROOT, "developer-writer")

        for required_phrase in (
            "each major conceptual section",
            "first substantive sentence or paragraph",
            "concrete work, problem, tension, decision, or observation that gives it purpose",
            "a concrete technique or workload may lead when it makes the task or choice recognizable",
            "a generic benefit or broad history cannot",
            "measured result, failure, or limit relevant to the section",
            "lead with that fact or the decision it drives",
            "Keep history and supporting detail after the concrete lead",
            "use supplied facts only",
            "do not invent a failure",
            "do not invent a failure or force a metric or failure-first formula",
            "check each heading's opening",
            "revise any generic or unsupported lead",
            "same sentence or immediately adjacent prose paragraph",
            "actual supporting facts",
            "name their kind",
            "same subject and quantity as the claim",
            "recommendation grounded in an incident",
            "incident's actor, action, consequence, and actual experience",
            "move the evidence itself beside the claim",
            "put procedural detail afterward",
            "Preserve the source's scope and negative caveats",
            "keep or update a cross-reference only when it remains useful and accurate",
            "A “measured” label, generic workload, caveat, later measurement of another metric, forward pointer, or substitute evidence is not support",
            "qualify an unsupported claim instead of broadening it, inventing facts, or silently deleting its useful meaning",
            "say plainly what the supplied evidence does and does not show",
            "remove a claim only when the source itself contradicts it",
            "benefit, concrete tradeoff or failure mode",
            "same local explanation",
            "When the recommendation begins a conceptual section",
            "the benefit may lead when that concrete context is clear",
            "failure-first wording is not required",
            "do not invent a failure or force a metric or failure-first formula",
            "Put the benefit, tradeoff, and boundary in the recommendation paragraph itself",
            "do not leave the required limitation in a later subsection",
            "buffering or batching",
            "freshness or invalidation cost",
            "Replace a universal recommendation with the bounded instruction",
            "do not merely say that the universal recommendation lacks a boundary",
            "A TTL, refresh mechanism, or limit alone is not a tradeoff or boundary",
            "Do not frame a technical limitation as commentary about the editing process",
            "clearly qualitative implications of the mechanism",
            "Never invent results or provenance",
            "When supplied measurements exist, preserve the relevant before-and-after quantities",
            "the comparison is unverified",
            "reproducible before-and-after measurement plan",
            "If either side or the measurement basis is missing at the claim site",
            "a worksheet pointer, partial method, or later section is not enough",
            "A proposed plan is not a recovered source fact",
            "unprovided population, retention window, or scope",
            "Do not mechanically append a stock phrase or recipe",
            "state it directly for the reader",
            "A cross-reference may remain when it is useful and accurate",
            "preserve supplied actors, quantities, temporal qualifiers, conditions, negation, and causal relationships",
            "Across any rewrite, condensation, or reordering, including procedures and operational checklists",
            "preserve supplied actors, quantities, temporal qualifiers, conditions, negation, and causal relationships",
            "turn a conditional step into an unconditional one",
            "Preserve measurement provenance as well as values",
            "keep a sampling or capture window distinct from the time spent processing or replaying it",
            "keep an observed, measured, or accepted result distinct from a planned, target, estimated, or proposed value",
            "Keep each quantity attached to the event, method, and scope that produced it",
            "never turn an observed result into a plan or a sample window into a processing duration",
        ):
            with self.subTest(required_phrase=required_phrase):
                self.assertIn(required_phrase, context.prompt)
        # Regression (v24 run-70 daily-summary-current): an unsupported source claim is qualified,
        # not deleted; the earlier "qualify or remove" licence must not return.
        self.assertNotIn("qualify or remove an unsupported claim", context.prompt)

    # Regression: a concrete technique/decision lead is valid, while broad-history-first remains a violation.
    def test_opening_cases_cover_concrete_lead_and_history_first_regression(self) -> None:
        cases = REPOSITORY_ROOT / "cores" / "developer-writer" / "cases"
        positive = json.loads((cases / "concrete-problem-opening-positive.json").read_text(encoding="utf-8"))
        negative = json.loads((cases / "concrete-problem-opening-negative.json").read_text(encoding="utf-8"))

        self.assertEqual(positive["expected"]["judgment"], "satisfies")
        self.assertIn("concrete technique or workload may lead", positive["prompt"])
        self.assertEqual(negative["expected"]["judgment"], "violates")
        self.assertIn("broad history and generic service context", negative["prompt"])

        core = load_runtime_context(REPOSITORY_ROOT, "developer-writer").prompt
        self.assertNotIn("old readers", core)
        self.assertNotIn("run-44", core)


class RuntimeContextBoundaryTests(unittest.TestCase):
    # Claim: the real runtime CLI reads exactly the selected CORE.md by default, even when eval files are unreadable.
    def test_cli_default_reads_only_selected_runtime_core(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runtime = write_core(root, "developer-writer", "selected runtime\n")
            write_core(root, "blogger", "sibling must not be read\n")
            evaluation = root / "cores" / "developer-writer"
            (evaluation / "taxonomy.json").write_bytes(b"not valid utf-8: \xff")
            (evaluation / "cases").mkdir()
            (evaluation / "reports").mkdir()
            write_skill(root, "developer-writer")

            result = run_cli("runtime", "--project", root, "--core", "developer-writer", "--json")

        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["loaded_paths"], [str(runtime.resolve())])
        self.assertFalse(payload["evaluation_opt_in"])
        self.assertEqual(payload["prompt"], "selected runtime\n")

    # Claim: selecting a sibling core changes the runtime file, but never mixes sibling content into the prompt.
    def test_selected_core_is_exact_and_sibling_content_is_not_prompted(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            developer = write_core(root, "developer-writer", "developer\n")
            blogger = write_core(root, "blogger", "blogger\n")

            context = load_runtime_context(root, "blogger")

        self.assertEqual(context.core.runtime_path, blogger.resolve())
        self.assertEqual(context.loaded_paths, (blogger.resolve(),))
        self.assertEqual(context.prompt, "blogger\n")
        self.assertNotIn(developer.resolve(), context.loaded_paths)

    # Claim: role guidance is an explicit, project-bounded addition and repeated paths are loaded once.
    def test_role_guidance_is_loaded_only_when_named_and_is_deduplicated(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runtime = write_core(root, "developer-writer", "core\n")
            guidance = root / "role-guidance.md"
            guidance.write_text("explicit guidance\n", encoding="utf-8")

            context = load_runtime_context(root, role_guidance=[guidance, guidance])

        self.assertEqual(
            context.loaded_paths,
            (runtime.resolve(), guidance.resolve()),
        )
        self.assertEqual(context.prompt, "core\n\nexplicit guidance\n")

    # Claim: evaluation files are loaded only on opt-in and remain outside the runtime prompt.
    def test_evaluation_files_are_opt_in_and_separate_from_runtime_prompt(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runtime = write_core(root, "developer-writer", "runtime only\n")
            core_directory = runtime.parent
            taxonomy = core_directory / "taxonomy.json"
            taxonomy.write_text("taxonomy document\n", encoding="utf-8")
            cases = core_directory / "cases"
            reports = core_directory / "reports"
            cases.mkdir()
            reports.mkdir()
            case = cases / "case.json"
            report = reports / "coverage.json"
            case.write_text("case document\n", encoding="utf-8")
            report.write_text("report document\n", encoding="utf-8")

            context = load_runtime_context(root, include_evaluation=True)

        self.assertIsNotNone(context.evaluation)
        assert context.evaluation is not None
        self.assertEqual(
            context.evaluation.files,
            (taxonomy.resolve(), case.resolve(), report.resolve()),
        )
        self.assertIn(taxonomy.resolve(), context.loaded_paths)
        self.assertNotIn("taxonomy document", context.prompt)
        self.assertEqual(context.prompt, "runtime only\n")

    # Claim: malformed evaluation content raises a read error instead of being treated as absent evaluation data.
    def test_evaluation_read_failure_is_not_treated_as_missing_evaluation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runtime = write_core(root, "developer-writer", "runtime\n")
            runtime.parent.joinpath("taxonomy.json").write_bytes(b"bad utf-8: \xff")
            (runtime.parent / "cases").mkdir()
            (runtime.parent / "reports").mkdir()

            with self.assertRaisesRegex(CoreSkillError, "EVALUATION_READ_ERROR"):
                load_runtime_context(root, include_evaluation=True)

    # Claim: explicitly requested role guidance cannot escape the project boundary.
    def test_role_guidance_cannot_escape_project_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            outside = Path(temporary_directory).parent / "outside-guidance.md"
            outside.write_text("outside\n", encoding="utf-8")
            try:
                with self.assertRaisesRegex(CoreSkillError, "GUIDANCE_OUTSIDE_PROJECT"):
                    load_runtime_context(root, role_guidance=[outside])
            finally:
                outside.unlink()

    # Claim: an independent audit hook observes exactly the selected CORE.md open on the default production path.
    def test_default_runtime_audit_opens_only_selected_core(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            runtime = write_core(root, "developer-writer", "runtime only\n")
            write_core(root, "blogger", "sibling runtime\n")
            evaluation = runtime.parent
            (evaluation / "taxonomy.json").write_text("taxonomy\n", encoding="utf-8")
            (evaluation / "cases").mkdir()
            (evaluation / "reports").mkdir()
            (evaluation / "cases" / "case.json").write_text("case\n", encoding="utf-8")
            (evaluation / "reports" / "report.json").write_text("report\n", encoding="utf-8")

            cores_root = (root / "cores").resolve()
            opened_under_cores: list[Path] = []

            def record_open(event: str, arguments: tuple[object, ...]) -> None:
                if event != "open" or not arguments:
                    return
                candidate = arguments[0]
                if not isinstance(candidate, (str, bytes, os.PathLike)):
                    return
                try:
                    candidate_path = Path(
                        os.fsdecode(candidate) if isinstance(candidate, bytes) else candidate
                    ).resolve()
                    candidate_path.relative_to(cores_root)
                except (OSError, TypeError, ValueError):
                    return
                opened_under_cores.append(candidate_path)

            sys.addaudithook(record_open)
            context = load_runtime_context(root)

            self.assertEqual(opened_under_cores, [runtime.resolve()])
            self.assertEqual(context.loaded_paths, (runtime.resolve(),))


class DiscoveryAndInstallTests(unittest.TestCase):
    # Claim: sorted discovery and source-linked installation add a future core without editing an existing skill body.
    def test_discovery_is_sorted_and_supports_a_future_core_without_editing_existing_body(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "developer runtime\n")
            developer_skill = write_skill(root, "developer-writer", "developer body\n")
            developer_body_before = developer_skill.read_text(encoding="utf-8")
            first = discover_cores(root)
            self.assertEqual([core.name for core in first], ["developer-writer"])

            write_core(root, "blogger", "blogger runtime\n")
            write_skill(root, "blogger", "blogger body\n")
            report = install_skills(root)
            second = install_skills(root)

            self.assertEqual(report.cores, ("blogger", "developer-writer"))
            self.assertEqual(len(report.links), len(report.cores) * 2)
            self.assertEqual([core.name for core in discover_cores(root)], ["blogger", "developer-writer"])
            self.assertEqual([entry[2] for entry in second.links], ["unchanged"] * 4)
            self.assertEqual(developer_skill.read_text(encoding="utf-8"), developer_body_before)

            for surface_name in (".claude", ".codex"):
                surface = root / surface_name / "skills"
                self.assertEqual(
                    sorted(path.name for path in surface.iterdir()),
                    ["semantic-core-blogger", "semantic-core-developer-writer"],
                )
                for core_name in ("blogger", "developer-writer"):
                    link = surface / f"semantic-core-{core_name}"
                    source = root / "agents" / "skills" / link.name
                    self.assertTrue(link.is_symlink())
                    self.assertEqual(link.resolve(), source.resolve())

    # Claim: the documented install CLI reaches both agent surfaces and reports an idempotent rerun.
    def test_install_cli_is_idempotent_and_reaches_both_agent_surfaces(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            first = run_cli("install", "--project", root)
            second = run_cli("install", "--project", root)

        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(
            [entry["action"] for entry in json.loads(second.stdout)["links"]],
            ["unchanged", "unchanged"],
        )

    # Claim: installation refuses before creating any surface when a discovered core has no matching skill source.
    def test_missing_matching_skill_source_fails_before_install(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_core(root, "blogger", "runtime\n")
            write_skill(root, "developer-writer")

            with self.assertRaisesRegex(CoreSkillError, "SKILL_SOURCE_MISSING"):
                install_skills(root)

            self.assertFalse((root / ".claude").exists())
            self.assertFalse((root / ".codex").exists())

    # Claim: a project that declares its skills for Curator refuses the link
    # installer before creating any surface, through the API and the CLI,
    # while the runtime loader still reads the selected core.
    def test_curator_declared_project_refuses_link_install(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            (root / "Skillfile.json").write_text('{"schema_version": 2}\n', encoding="utf-8")

            with self.assertRaisesRegex(CoreSkillError, "CURATOR_DECLARED"):
                install_skills(root)
            with self.assertRaisesRegex(CoreSkillError, "CURATOR_DECLARED"):
                install_skills(root, surfaces=(Path("custom") / "skills",))
            result = run_cli("install", "--project", root)
            explicit_surface = run_cli("install", "--project", root, "--surface", "custom/skills")

            for refused in (result, explicit_surface):
                self.assertEqual(refused.returncode, 1)
                self.assertIn("CURATOR_DECLARED", refused.stderr)
                self.assertIn("curator install", refused.stderr)
            self.assertFalse((root / ".claude").exists())
            self.assertFalse((root / ".codex").exists())
            self.assertFalse((root / "custom").exists())
            self.assertEqual(load_runtime_context(root, "developer-writer").prompt, "runtime\n")

    # Claim: without a Curator declaration the link installer still installs,
    # so the refusal is keyed to the declaration and not to every project.
    def test_link_install_without_curator_declaration_still_installs(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            (root / "Skillfile.lock.json").write_text("{}\n", encoding="utf-8")

            report = install_skills(root)

            self.assertEqual(report.cores, ("developer-writer",))
            self.assertTrue((root / ".codex" / "skills" / "semantic-core-developer-writer").is_symlink())

    # Claim: a skill source without a runtime core is rejected instead of becoming an orphaned install.
    def test_orphan_skill_source_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            write_skill(root, "orphan")

            with self.assertRaisesRegex(CoreSkillError, "SKILL_CORE_MISSING"):
                install_skills(root)

    # Claim: an existing non-managed surface entry is refused and its bytes remain untouched.
    def test_existing_non_managed_surface_entry_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            surface = root / ".claude" / "skills"
            surface.mkdir(parents=True)
            collision = surface / "semantic-core-developer-writer"
            collision.write_text("user-owned\n", encoding="utf-8")

            with self.assertRaisesRegex(CoreSkillError, "INSTALL_COLLISION"):
                install_skills(root)

            self.assertFalse(collision.is_symlink())
            self.assertEqual(collision.read_text(encoding="utf-8"), "user-owned\n")

    # Claim: a skill with no opening frontmatter delimiter is rejected before discovery.
    def test_skill_frontmatter_without_opening_delimiter_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            document = write_skill(root, "developer-writer")
            document.write_text("name: missing-frontmatter\n", encoding="utf-8")

            with self.assertRaisesRegex(CoreSkillError, "SKILL_FRONTMATTER_INVALID"):
                discover_skill_sources(root)

    # Claim: a foreign symlink at a managed surface path is a collision and is never retargeted.
    def test_foreign_surface_symlink_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            surface = root / ".claude" / "skills"
            surface.mkdir(parents=True)
            foreign_target = root / "foreign-skill"
            foreign_target.mkdir()
            collision = surface / "semantic-core-developer-writer"
            collision.symlink_to(foreign_target, target_is_directory=True)
            original_target = os.readlink(collision)

            with self.assertRaisesRegex(CoreSkillError, "INSTALL_COLLISION"):
                install_skills(root)

            self.assertTrue(collision.is_symlink())
            self.assertEqual(os.readlink(collision), original_target)
            self.assertEqual(collision.resolve(), foreign_target.resolve())

    # Claim: a broken symlink at a managed surface path is a collision and is never replaced.
    def test_broken_surface_symlink_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            write_skill(root, "developer-writer")
            surface = root / ".codex" / "skills"
            surface.mkdir(parents=True)
            collision = surface / "semantic-core-developer-writer"
            original_target = "missing-skill"
            collision.symlink_to(original_target, target_is_directory=True)

            with self.assertRaisesRegex(CoreSkillError, "INSTALL_COLLISION"):
                install_skills(root)

            self.assertTrue(collision.is_symlink())
            self.assertEqual(os.readlink(collision), original_target)

    # Claim: a frontmatter name that does not match the per-core skill directory is rejected.
    def test_skill_frontmatter_name_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            document = write_skill(root, "developer-writer")
            document.write_text(
                "---\n"
                "name: semantic-core-other\n"
                "description: >\n"
                "  mismatched skill\n"
                "---\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(CoreSkillError, "SKILL_FRONTMATTER_INVALID"):
                discover_skill_sources(root)

    # Claim: frontmatter without a description is rejected instead of becoming an undiscoverable skill.
    def test_skill_frontmatter_missing_description_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            document = write_skill(root, "developer-writer")
            document.write_text(
                "---\n"
                "name: semantic-core-developer-writer\n"
                "---\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(CoreSkillError, "SKILL_FRONTMATTER_INVALID"):
                discover_skill_sources(root)

    # Claim: frontmatter without a closing delimiter is rejected instead of accepting a partial metadata block.
    def test_skill_frontmatter_unclosed_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_core(root, "developer-writer", "runtime\n")
            document = write_skill(root, "developer-writer")
            document.write_text(
                "---\n"
                "name: semantic-core-developer-writer\n"
                "description: >\n"
                "  unclosed metadata\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(CoreSkillError, "SKILL_FRONTMATTER_INVALID"):
                discover_skill_sources(root)


class NarrowingMutantTests(unittest.TestCase):
    """Keep selected-core, context-boundary, and per-core installation bounds tied to behavior."""

    def assert_named_boundary_failure(
        self, result: subprocess.CompletedProcess[str], test_name: str
    ) -> None:
        output = result.stdout + result.stderr
        self.assertNotEqual(result.returncode, 0, output)
        self.assertIn(f"Ran {BOUNDARY_SUITE_TEST_COUNT} tests", output)
        failed_names = set(re.findall(r"^(?:FAIL|ERROR): ([^ (]+)", output, re.MULTILINE))
        self.assertEqual(failed_names, {test_name}, output)

    # Claim: narrowing selected-core resolution to the default core fails the named sibling-selection test.
    def test_selected_core_mutant_is_caught_at_cli_and_library_boundary(self) -> None:
        result = run_mutated_boundary_suite(
            "core = select_core(root, core_name)",
            "core = select_core(root, DEFAULT_CORE)",
        )
        self.assert_named_boundary_failure(
            result,
            "test_selected_core_is_exact_and_sibling_content_is_not_prompted",
        )

    # Claim: narrowing the default context boundary to a silent sibling read fails the independent audit-hook test.
    def test_silent_sibling_read_mutant_is_caught_at_open_boundary(self) -> None:
        result = run_mutated_boundary_suite(
            'core_text = _read_text(core.runtime_path, "CORE")',
            'for sibling in discover_cores(root):\n'
            '        if sibling.name != core.name:\n'
            '            _read_text(sibling.runtime_path, "CORE")\n'
            '    core_text = _read_text(core.runtime_path, "CORE")',
        )
        self.assert_named_boundary_failure(
            result,
            "test_default_runtime_audit_opens_only_selected_core",
        )

    # Claim: narrowing missing-source refusal to only multiple omissions fails the single-missing-core test.
    def test_missing_core_skill_mutant_is_caught_before_surface_install(self) -> None:
        result = run_mutated_boundary_suite(
            "if missing:",
            "if len(missing) > 1:",
        )
        self.assert_named_boundary_failure(
            result,
            "test_missing_matching_skill_source_fails_before_install",
        )


if __name__ == "__main__":
    unittest.main()
