"""The rendered Homebrew formula pins this checkout's version and tests the doctor command."""

import hashlib
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest

from typer.testing import CliRunner

from webcam_mods import entry

ROOT = Path(__file__).resolve().parents[1]


def _project_version() -> str:
    with (ROOT / "pyproject.toml").open("rb") as handle:
        version = tomllib.load(handle)["project"]["version"]
    assert isinstance(version, str)
    return version


class HomebrewFormulaTest(unittest.TestCase):
    def render(self, version: str) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            tarball = Path(tmp) / "source.tar.gz"
            tarball.write_bytes(b"synthetic source tarball")
            digest = hashlib.sha256(tarball.read_bytes()).hexdigest()
            result = subprocess.run(
                [
                    "sh",
                    str(ROOT / "scripts/homebrew-formula.sh"),
                    version,
                    tarball.as_uri(),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        return result.stdout, digest

    def test_formula_pins_version_and_tarball_digest(self) -> None:
        version = _project_version()
        formula, digest = self.render(version)
        self.assertIn(f'version "{version}"', formula)
        self.assertIn(f'sha256 "{digest}"', formula)

    def test_formula_test_block_runs_doctor(self) -> None:
        formula, _ = self.render(_project_version())
        test_block = formula.split("test do", 1)[1]
        self.assertIn('shell_output("#{bin}/webcam_mods doctor --help")', test_block)

    def test_doctor_help_matches_formula_assertion(self) -> None:
        result = CliRunner().invoke(entry.app, ["doctor", "--help"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Usage", result.output)


if __name__ == "__main__":
    unittest.main()
