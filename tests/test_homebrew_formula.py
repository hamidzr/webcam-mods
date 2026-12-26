"""The rendered Homebrew formula and cask pass strict audit and livecheck only this product."""

import hashlib
from pathlib import Path
import re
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
            tarball = Path(tmp) / f"v{version}.tar.gz"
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

    def test_formula_pins_tarball_digest(self) -> None:
        version = _project_version()
        formula, digest = self.render(version)
        self.assertIn('url "file://', formula)
        self.assertIn(f"/v{version}.tar.gz", formula)
        self.assertIn(f'sha256 "{digest}"', formula)

    def test_formula_has_no_version_line(self) -> None:
        # strict audit: version is redundant with the one scanned from the url
        formula, _ = self.render(_project_version())
        self.assertNotIn("\n  version ", formula)

    def test_formula_test_block_runs_doctor(self) -> None:
        formula, _ = self.render(_project_version())
        test_block = formula.split("test do", 1)[1]
        self.assertIn('shell_output("#{bin}/webcam_mods doctor --help")', test_block)

    def test_doctor_help_matches_formula_assertion(self) -> None:
        result = CliRunner().invoke(entry.app, ["doctor", "--help"])
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Usage", result.output)


class HomebrewCaskTest(unittest.TestCase):
    def render(self, version: str) -> tuple[str, str]:
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / "app.zip"
            archive.write_bytes(b"synthetic app zip")
            digest = hashlib.sha256(archive.read_bytes()).hexdigest()
            result = subprocess.run(
                ["sh", str(ROOT / "scripts/homebrew-cask.sh"), version, str(archive)],
                check=True,
                capture_output=True,
                text=True,
            )
        return result.stdout, digest

    def test_cask_pins_version_and_zip_digest(self) -> None:
        version = _project_version()
        cask, digest = self.render(version)
        self.assertIn(f'version "{version}"', cask)
        self.assertIn(f'sha256 "{digest}"', cask)

    def test_cask_url_interpolates_version(self) -> None:
        # strict audit rejects a hardcoded versioned url without sha256 :no_check
        cask, _ = self.render(_project_version())
        self.assertIn(
            'url "https://github.com/latentbyte/homebrew-tap/releases/download/'
            'webcam-mods-v#{version}/webcam-mods-app-#{version}.zip"',
            cask,
        )

    def test_cask_livecheck_matches_only_webcam_mods_tags(self) -> None:
        # the tap repo also tags combo-switcher-v*
        cask, _ = self.render(_project_version())
        self.assertIn(
            "  livecheck do\n"
            "    url :url\n"
            "    regex(/^webcam-mods[._-]v?(\\d+(?:\\.\\d+)+)$/i)\n"
            "  end\n",
            cask,
        )


class HomebrewMacosMinimumTest(unittest.TestCase):
    """Formula and cask promise macOS 13, so the lock must install there without a compiler."""

    def test_formula_and_cask_state_the_same_minimum(self) -> None:
        for script in ("homebrew-formula.sh", "homebrew-cask.sh"):
            text = (ROOT / "scripts" / script).read_text()
            self.assertIn("\n  depends_on macos: :ventura\n", text, script)

    def test_locked_mac_wheels_install_on_macos_13(self) -> None:
        with (ROOT / "uv.lock").open("rb") as handle:
            packages = tomllib.load(handle)["package"]
        # cp314, stable abi or pure python wheels that run on Apple silicon
        tag = re.compile(
            r"-(?:cp314-cp314|cp3\d+-abi3|py3-none|py2\.py3-none)"
            r"-macosx_(\d+)_\d+_(?:arm64|universal2)\.whl$"
        )
        checked = []
        for package in packages:
            files = [
                wheel.get("url") or wheel.get("filename", "")
                for wheel in package.get("wheels", [])
            ]
            if any(name.endswith("-any.whl") for name in files):
                continue
            minimums = [int(m[1]) for name in files if (m := tag.search(name))]
            if minimums:
                checked.append(package["name"])
                self.assertLessEqual(min(minimums), 13, package["name"])
        for name in ("numpy", "opencv-contrib-python", "mediapipe"):
            self.assertIn(name, checked)


if __name__ == "__main__":
    unittest.main()
