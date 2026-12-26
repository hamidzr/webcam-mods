"""Linux installs must not need a C compiler: evdev has no wheels and is unused."""

from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LinuxInstallTest(unittest.TestCase):
    def test_just_install_repeats_every_project_override(self) -> None:
        with (ROOT / "pyproject.toml").open("rb") as handle:
            overrides = tomllib.load(handle)["tool"]["uv"]["override-dependencies"]
        self.assertIn("evdev; sys_platform == 'never'", overrides)
        recipe = (ROOT / "justfile").read_text()
        for override in overrides:
            self.assertIn(f'echo "{override}"', recipe)
        self.assertIn('--overrides "$stage/overrides.txt"', recipe)


if __name__ == "__main__":
    unittest.main()
