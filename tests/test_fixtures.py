from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPOSITORY_ROOT / "fixtures" / "blog"
PIN_SCRIPT = REPOSITORY_ROOT / ".scripts" / "pin-blog-fixtures.sh"


def run_verifier(fixture_root: Path) -> subprocess.CompletedProcess[str]:
    verifier = Path(os.environ.get("FIXTURE_VERIFIER", REPOSITORY_ROOT / "tools" / "verify_fixtures.py"))
    return subprocess.run(
        [sys.executable, str(verifier), str(fixture_root)],
        check=False,
        capture_output=True,
        text=True,
    )


def run_pin_script(
    source_repository: Path,
    commit: str,
    output_directory: str,
    script: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    script_path = script or Path(os.environ.get("PIN_SCRIPT", PIN_SCRIPT))
    environment = os.environ.copy()
    environment["BLOG_SOURCE_REPOSITORY"] = str(source_repository)
    return subprocess.run(
        ["bash", str(script_path), commit, output_directory],
        cwd=REPOSITORY_ROOT,
        env=environment,
        check=False,
        capture_output=True,
        text=True,
    )


def create_local_blog_repository(root: Path) -> tuple[Path, str]:
    repository = root / "source-blog"
    (repository / "posts").mkdir(parents=True)
    (repository / "posts" / "sample.en.md").write_text(
        "---\ntitle: Sample\n---\n\nA local test post.\n",
        encoding="utf-8",
    )
    subprocess.run(["git", "init", "--quiet", str(repository)], check=True, capture_output=True, text=True)
    subprocess.run(
        ["git", "-C", str(repository), "config", "user.name", "Fixture Test"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "config", "user.email", "fixture-test@example.invalid"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "add", "posts"],
        check=True,
        capture_output=True,
        text=True,
    )
    subprocess.run(
        ["git", "-C", str(repository), "commit", "--quiet", "-m", "fixture source"],
        check=True,
        capture_output=True,
        text=True,
    )
    commit = subprocess.run(
        ["git", "-C", str(repository), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return repository, commit


class BlogFixtureVerificationTests(unittest.TestCase):
    # Proves the shipped manifest drives the production CLI across every declared file.
    def test_shipped_fixtures_pass_offline_verification(self) -> None:
        manifest = json.loads((FIXTURES / "manifest.json").read_text(encoding="utf-8"))
        result = run_verifier(FIXTURES)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            result.stdout,
            f"OK: verified {len(manifest['files'])} fixtures at pinned commit {manifest['pinned_commit']}\n",
        )

    # Proves a same-size, one-byte content change is refused specifically by the SHA-256 gate.
    def test_same_size_one_byte_tamper_fails_with_named_hash_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            manifest = json.loads((copied / "manifest.json").read_text(encoding="utf-8"))
            target = copied / manifest["files"][-1]["path"]
            data = bytearray(target.read_bytes())
            data[0] ^= 1
            target.write_bytes(data)

            result = run_verifier(copied)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"SHA256_MISMATCH: {manifest['files'][-1]['path']}", result.stderr)

    # Proves completeness is fail-closed when a post exists outside the manifest inventory.
    def test_unmanifested_post_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            extra = copied / "en" / "unmanifested.md"
            extra.write_text("unmanifested fixture\n", encoding="utf-8")

            result = run_verifier(copied)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("UNMANIFESTED_FILE: en/unmanifested.md", result.stderr)

    # Proves only the two root metadata files are exempt from the completeness inventory.
    def test_nested_reserved_name_fails_with_named_error(self) -> None:
        for filename in ("README.md", "manifest.json"):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as temporary_directory:
                copied = Path(temporary_directory) / "blog"
                shutil.copytree(FIXTURES, copied)
                extra = copied / "en" / filename
                extra.write_text("unmanifested fixture\n", encoding="utf-8")

                result = run_verifier(copied)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn(f"UNMANIFESTED_FILE: en/{filename}", result.stderr)

    # Proves malformed top-level JSON is refused by the production CLI without a traceback.
    def test_manifest_list_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            (copied / "manifest.json").write_text("[]\n", encoding="utf-8")

            result = run_verifier(copied)

        self.assertEqual(result.returncode, 1)
        self.assertEqual(
            result.stderr,
            "MANIFEST_INVALID: top-level JSON value must be an object\n",
        )
        self.assertNotIn("Traceback", result.stderr)

    # Proves malformed file-entry types are named at the production CLI boundary.
    def test_null_file_path_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            manifest_path = copied / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["files"][0]["path"] = None
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            result = run_verifier(copied)

        self.assertEqual(result.returncode, 1)
        self.assertEqual(result.stderr, "FILE_ENTRY_INVALID: invalid field type\n")
        self.assertNotIn("Traceback", result.stderr)

    # Proves embedded NULs are rejected lexically before Path APIs can leak a traceback.
    def test_manifest_path_with_embedded_nul_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            manifest_path = copied / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["files"][0]["path"] = "en/invalid\x00.md"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")

            result = run_verifier(copied)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn("FILE_PATH_INVALID: embedded NUL in path", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    # Proves a declared file cannot escape an offline copy through an external symlink.
    def test_declared_symlink_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            relative = "en/agent-ready-website.md"
            declared = copied / relative
            declared.unlink()
            declared.symlink_to(FIXTURES / relative)

            result = run_verifier(copied)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"SYMLINK_NOT_ALLOWED: {relative}", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    # Proves inventory traversal rejects an unmanifested symlink even when the target bytes match.
    def test_unmanifested_symlink_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            relative = "en/unmanifested.md"
            (copied / relative).symlink_to(FIXTURES / "en/agent-ready-website.md")

            result = run_verifier(copied)

        self.assertNotEqual(result.returncode, 0)
        self.assertIn(f"SYMLINK_NOT_ALLOWED: {relative}", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    # Proves a failed nested directory read is not mistaken for an absent subtree.
    def test_unreadable_nested_directory_fails_with_named_error(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            copied = Path(temporary_directory) / "blog"
            shutil.copytree(FIXTURES, copied)
            unreadable = copied / "en" / "unreadable"
            unreadable.mkdir()
            (unreadable / "hidden.md").write_text("unmanifested fixture\n", encoding="utf-8")
            unreadable.chmod(0)
            try:
                result = run_verifier(copied)
            finally:
                unreadable.chmod(0o700)

        self.assertEqual(result.returncode, 1)
        self.assertIn("DIRECTORY_READ_ERROR:", result.stderr)
        self.assertIn("unreadable", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    # Drives the production pin script on a local commit and verifies source bytes are copied unchanged.
    def test_pin_script_reproduces_local_commit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            source_repository, commit = create_local_blog_repository(root)
            output = root / "reproduced"

            result = run_pin_script(source_repository, commit, str(output))

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                (output / "en" / "sample.md").read_bytes(),
                (source_repository / "posts" / "sample.en.md").read_bytes(),
            )
            manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["pinned_commit"], commit)
            self.assertEqual(manifest["files"][0]["source_path"], "posts/sample.en.md")

    # Drives the production pin script and proves internal traversal is refused before deletion.
    def test_pin_script_rejects_internal_parent_component_before_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            source_repository, commit = create_local_blog_repository(root)
            output_root = root / "output"
            child = output_root / "child"
            child.mkdir(parents=True)

            file_sentinel = output_root / "sentinel.txt"
            file_sentinel.write_text("keep this file\n", encoding="utf-8")
            result = run_pin_script(
                source_repository,
                commit,
                str(child / ".." / "sentinel.txt"),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("UNSAFE_OUTPUT_DIR:", result.stderr)
            self.assertTrue(file_sentinel.is_file())
            self.assertFalse(file_sentinel.is_symlink())

            directory_sentinel_root = output_root / "outside"
            directory_sentinel_root.mkdir()
            directory_sentinel = directory_sentinel_root / "sentinel.txt"
            directory_sentinel.write_text("keep this file too\n", encoding="utf-8")
            result = run_pin_script(
                source_repository,
                commit,
                str(child / ".." / "outside"),
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("UNSAFE_OUTPUT_DIR:", result.stderr)
            self.assertTrue(directory_sentinel.is_file())
            self.assertFalse(directory_sentinel.is_symlink())

    # Drives the production pin script's non-directory refusal before it can remove a file target.
    def test_pin_script_rejects_existing_file_output_before_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            source_repository, commit = create_local_blog_repository(root)
            output_file = root / "existing-output"
            output_file.write_text("keep this file\n", encoding="utf-8")

            result = run_pin_script(source_repository, commit, str(output_file))

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("UNSAFE_OUTPUT_DIR:", result.stderr)
            self.assertTrue(output_file.is_file())
            self.assertFalse(output_file.is_symlink())

    # Drives the production pin script through an intermediate symlink and preserves the outside sentinel.
    def test_pin_script_rejects_intermediate_symlink_parent_before_deletion(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            source_repository, commit = create_local_blog_repository(root)
            external_root = root / "external"
            external_target = external_root / "target"
            external_target.mkdir(parents=True)
            sentinel = external_target / "sentinel.txt"
            sentinel.write_text("keep this outside file\n", encoding="utf-8")

            output_root = root / "output"
            output_root.mkdir()
            intermediate = output_root / "link"
            intermediate.symlink_to(external_root, target_is_directory=True)

            result = run_pin_script(source_repository, commit, str(intermediate / "target"))

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("UNSAFE_OUTPUT_DIR:", result.stderr)
            self.assertTrue(sentinel.is_file())
            self.assertFalse(sentinel.is_symlink())
            self.assertEqual(sentinel.read_text(encoding="utf-8"), "keep this outside file\n")

    # The mutant retains the guard token but narrows it to exact spellings; the behavioral test must kill it.
    def test_pin_script_narrowing_mutant_is_killed_by_production_regression(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            mutant = root / "pin-blog-fixtures-mutant.sh"
            original = PIN_SCRIPT.read_text(encoding="utf-8")
            original_guard = 'if [[ "$component" == "." || "$component" == ".." ]]; then'
            narrowed_guard = 'if [[ "$OUTPUT_DIR" == "." || "$OUTPUT_DIR" == ".." ]]; then'
            self.assertEqual(original.count(original_guard), 1)
            mutant.write_text(original.replace(original_guard, narrowed_guard, 1), encoding="utf-8")

            environment = os.environ.copy()
            environment["PIN_SCRIPT"] = str(mutant)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_fixtures.BlogFixtureVerificationTests.test_pin_script_rejects_internal_parent_component_before_deletion",
                ],
                cwd=REPOSITORY_ROOT,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)

    # The mutant retains a symlink guard but narrows it to the final output component; the intermediate-path regression must kill it.
    def test_pin_script_intermediate_symlink_narrowing_mutant_is_killed_by_production_regression(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            mutant = root / "pin-blog-fixtures-mutant.sh"
            original = PIN_SCRIPT.read_text(encoding="utf-8")
            original_guard = 'if [[ -L "$candidate" ]]; then'
            narrowed_guard = 'if [[ -L "$OUTPUT_DIR" ]]; then'
            self.assertEqual(original.count(original_guard), 1)
            mutant.write_text(original.replace(original_guard, narrowed_guard, 1), encoding="utf-8")

            environment = os.environ.copy()
            environment["PIN_SCRIPT"] = str(mutant)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "tests.test_fixtures.BlogFixtureVerificationTests.test_pin_script_rejects_intermediate_symlink_parent_before_deletion",
                ],
                cwd=REPOSITORY_ROOT,
                env=environment,
                check=False,
                capture_output=True,
                text=True,
            )

        self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
