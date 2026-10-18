from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools/gate_profiles.py"
WRITER = "semantic-cores-devwriter"
BASELINE = "semantic-cores-writer-baseline"


class ProfileGateTests(unittest.TestCase):
    """Exercise the documented production CLI, including named refusals."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        shutil.copytree(ROOT / "agents/profiles", self.root / "agents/profiles")
        runtime = self.root / "cores/developer-writer/CORE.md"
        runtime.parent.mkdir(parents=True)
        shutil.copyfile(ROOT / "cores/developer-writer/CORE.md", runtime)

    def package(self, name: str = WRITER) -> Path:
        return self.root / "agents/profiles" / name

    def manifest_path(self, name: str = WRITER) -> Path:
        return self.package(name) / "agent-context.json"

    def manifest(self, name: str = WRITER) -> dict:
        return json.loads(self.manifest_path(name).read_bytes())

    def write_manifest(self, manifest: dict, name: str = WRITER) -> None:
        self.manifest_path(name).write_text(json.dumps(manifest), encoding="utf-8")

    def run_gate(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(TOOL), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
            check=False,
        )

    def reject(self, code: str, detail: str) -> None:
        result = self.run_gate("--project", str(self.root))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn(code, result.stderr)
        self.assertIn(detail, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(result.stdout, "")

    @staticmethod
    def change_last_byte(path: Path) -> None:
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))

    def test_repository_packages_pass_with_default_project_from_another_cwd(
        self,
    ) -> None:
        result = self.run_gate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("CORE.md bytes identical", result.stdout)

    def test_explicit_project_passes(self) -> None:
        result = self.run_gate("--project", str(self.root))
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_rejects_one_byte_packaged_core_drift(self) -> None:
        self.change_last_byte(self.package() / "context/CORE.md")
        self.reject("CORE_DRIFT", "context/CORE.md")

    def test_rejects_one_byte_runtime_core_drift(self) -> None:
        self.change_last_byte(self.root / "cores/developer-writer/CORE.md")
        self.reject("CORE_DRIFT", "cores/developer-writer/CORE.md")

    def test_accepts_core_updated_in_both_places(self) -> None:
        self.change_last_byte(self.root / "cores/developer-writer/CORE.md")
        self.change_last_byte(self.package() / "context/CORE.md")
        self.assertEqual(self.run_gate("--project", str(self.root)).returncode, 0)

    def test_rejects_requires_skills_mcp_and_other_keys_at_every_level(self) -> None:
        for name in (WRITER, BASELINE):
            original = self.manifest(name)
            for level in ("root", "context", "module"):
                for key in ("requires", "skills", "MCP", "mcp", "mcp_servers", "other"):
                    with self.subTest(profile=name, level=level, key=key):
                        manifest = json.loads(json.dumps(original))
                        target = manifest
                        if level == "context":
                            target = manifest["context"]
                        elif level == "module":
                            target = manifest["context"]["modules"][0]
                        target[key] = []
                        self.write_manifest(manifest, name)
                        self.reject("MANIFEST_SHAPE", key)
                        self.write_manifest(original, name)

    def test_rejects_extra_environment_on_each_module(self) -> None:
        for name in (WRITER, BASELINE):
            original = self.manifest(name)
            for index in range(len(original["context"]["modules"])):
                with self.subTest(profile=name, module=index):
                    manifest = json.loads(json.dumps(original))
                    manifest["context"]["modules"][index]["environments"].append(
                        "claude_code"
                    )
                    self.write_manifest(manifest, name)
                    self.reject("MANIFEST_SHAPE", f"modules[{index}].environments")
                    self.write_manifest(original, name)

    def test_rejects_baseline_core_even_when_undeclared(self) -> None:
        (self.package(BASELINE) / "context/CORE.md").write_bytes(b"unexpected core")
        self.reject("PACKAGE_SHAPE", "CORE.md")

    def test_rejects_changed_identity_line_in_either_profile(self) -> None:
        for name in (WRITER, BASELINE):
            path = self.package(name) / "context/PROFILE.md"
            original = path.read_bytes()
            for replacement in (
                b"Profile: wrong\n",
                original[:-1],
                original + b"extra\n",
                original.replace(b"\n", b"\r\n"),
            ):
                with self.subTest(profile=name, replacement=replacement):
                    path.write_bytes(replacement)
                    self.reject("IDENTITY_DRIFT", name)
                    path.write_bytes(original)

    def test_rejects_extra_module(self) -> None:
        for name in (WRITER, BASELINE):
            original = self.manifest(name)
            manifest = json.loads(json.dumps(original))
            manifest["context"]["modules"].append(
                {"path": "EXTRA.md", "class": "root", "environments": ["codex_cli"]}
            )
            self.write_manifest(manifest, name)
            self.reject("MANIFEST_SHAPE", "context.modules")
            self.write_manifest(original, name)

    def test_rejects_wrong_manifest_values_types_and_order(self) -> None:
        for name in (WRITER, BASELINE):
            original = self.manifest(name)
            changes = [
                (("schema_version",), True),
                (("schema_version",), 1.0),
                (("schema_version",), 2),
                (("name",), "wrong"),
                (("version",), "1.0.1"),
                (("context",), []),
                (("context", "modules"), {}),
                (("context", "modules"), []),
                (("context", "modules", 0, "path"), "../PROFILE.md"),
                (("context", "modules", 0, "class"), "project"),
                (("context", "modules", 0, "environments"), ["claude_code"]),
                (("context", "modules", 0, "environments"), []),
            ]
            if name == WRITER:
                changes.append(
                    (("context", "modules"), original["context"]["modules"][::-1])
                )
            for keys, value in changes:
                with self.subTest(profile=name, keys=keys, value=value):
                    manifest = json.loads(json.dumps(original))
                    target = manifest
                    for key in keys[:-1]:
                        target = target[key]
                    target[keys[-1]] = value
                    self.write_manifest(manifest, name)
                    self.reject("MANIFEST_SHAPE", str(keys[-1]))
                    self.write_manifest(original, name)

    def test_rejects_missing_keys_at_every_level(self) -> None:
        original = self.manifest()
        for level, keys in (
            ("root", ("schema_version", "name", "version", "context")),
            ("context", ("modules",)),
            ("module", ("path", "class", "environments")),
        ):
            for key in keys:
                with self.subTest(level=level, key=key):
                    manifest = json.loads(json.dumps(original))
                    target = manifest
                    if level == "context":
                        target = manifest["context"]
                    elif level == "module":
                        target = manifest["context"]["modules"][0]
                    del target[key]
                    self.write_manifest(manifest)
                    self.reject("MANIFEST_SHAPE", key)
        self.write_manifest(original)

    def test_rejects_invalid_json_duplicate_keys_and_invalid_encoding(self) -> None:
        path = self.manifest_path()
        original = path.read_bytes()
        for raw, detail in (
            (b"{", "MANIFEST_INVALID"),
            (
                original.replace(
                    b'"schema_version": 1', b'"schema_version": 1, "schema_version": 1'
                ),
                "duplicate key",
            ),
            (
                original.replace(
                    b'"path": "PROFILE.md"',
                    b'"path": "PROFILE.md", "path": "PROFILE.md"',
                ),
                "duplicate key",
            ),
            (b"\xff", "MANIFEST_INVALID"),
        ):
            with self.subTest(raw=raw):
                path.write_bytes(raw)
                self.reject("MANIFEST_INVALID", detail)
        path.write_bytes(b"null")
        self.reject("MANIFEST_SHAPE", "None")

    def test_accepts_json_formatting_and_object_key_reordering(self) -> None:
        for name in (WRITER, BASELINE):
            self.manifest_path(name).write_text(
                json.dumps(self.manifest(name), sort_keys=True)
            )
        self.assertEqual(self.run_gate("--project", str(self.root)).returncode, 0)

    def test_rejects_missing_or_unreadable_inputs(self) -> None:
        targets = [
            self.root / "cores/developer-writer/CORE.md",
            self.manifest_path(),
            self.package() / "context/PROFILE.md",
            self.package() / "context/CORE.md",
        ]
        for path in targets:
            with self.subTest(path=path):
                data = path.read_bytes()
                path.unlink()
                code = (
                    "PACKAGE_SHAPE" if path.parent.name == "context" else "READ_ERROR"
                )
                if path == self.manifest_path():
                    code = "PACKAGE_SHAPE"
                self.reject(code, path.name)
                path.mkdir()
                self.reject("READ_ERROR", path.name)
                path.rmdir()
                path.write_bytes(data)

    def test_rejects_extra_package_and_context_files(self) -> None:
        for directory in (self.package(), self.package() / "context"):
            extra = directory / "EXTRA.md"
            extra.write_text("extra")
            self.reject("PACKAGE_SHAPE", "EXTRA.md")
            extra.unlink()

    def test_rejects_symlinked_package_content(self) -> None:
        for path in (
            self.package() / "context",
            self.manifest_path(),
            self.package() / "context/CORE.md",
        ):
            with self.subTest(path=path):
                saved = self.root / "saved"
                path.rename(saved)
                path.symlink_to(saved)
                self.reject("PACKAGE_SHAPE", "symlinks")
                path.unlink()
                saved.rename(path)


# Keep the gate present and weaken one rejection class at a time.
MUTANTS = {
    "ignore_last_core_byte": (
        "if packaged_core != runtime_core:",
        "if packaged_core != runtime_core and packaged_core[:-1] != runtime_core[:-1]:",
        "test_rejects_one_byte_packaged_core_drift",
    ),
    "allow_requires_key": (
        "extra = sorted(actual.keys() - expected.keys())",
        'extra = sorted((actual.keys() - expected.keys()) - {"requires"})',
        "test_rejects_requires_skills_mcp_and_other_keys_at_every_level",
    ),
}


def run_mutant_suite(needle: str, replacement: str) -> subprocess.CompletedProcess[str]:
    """Execute the CLI behavioral suite against an isolated narrowed gate."""
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for relative in ("agents/profiles", "cores/developer-writer"):
            shutil.copytree(ROOT / relative, root / relative)
        (root / "tools").mkdir()
        (root / "tests").mkdir()
        (root / "tests/__init__.py").touch()
        source = TOOL.read_text(encoding="utf-8")
        if source.count(needle) != 1:
            raise AssertionError(f"expected exactly one mutation site: {needle}")
        (root / "tools/gate_profiles.py").write_text(
            source.replace(needle, replacement, 1)
        )
        shutil.copyfile(Path(__file__), root / "tests/test_profile_packages.py")
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "unittest",
                "tests.test_profile_packages.ProfileGateTests",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"},
        )


class ProfileGateMutationTests(unittest.TestCase):
    def test_narrowing_mutants_are_killed_by_named_behavioral_tests(self) -> None:
        for name, (needle, replacement, killer) in MUTANTS.items():
            with self.subTest(mutant=name):
                result = run_mutant_suite(needle, replacement)
                self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                self.assertIn(f"FAIL: {killer}", result.stderr)
                self.assertNotIn("ERROR:", result.stderr)


if __name__ == "__main__":
    unittest.main()
