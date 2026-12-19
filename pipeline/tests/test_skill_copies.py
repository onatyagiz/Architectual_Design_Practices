import shutil
import subprocess
import sys

from conftest import ROOT


def test_skill_copies(tmp_path):
    script = ROOT / "tools/check_skill_copies.py"
    subprocess.run([sys.executable, str(script)], check=True)
    (tmp_path / "tools").mkdir()
    checker = shutil.copy(script, tmp_path / "tools")
    for folder in (".agents", ".claude"):
        copy = tmp_path / folder / "skills/survey-to-dxf/SKILL.md"
        copy.parent.mkdir(parents=True)
        copy.write_bytes(b"same")
    subprocess.run([sys.executable, checker], check=True)
    copy.write_bytes(b"changed")
    assert subprocess.run([sys.executable, checker]).returncode == 1
    copy.unlink()
    assert subprocess.run([sys.executable, checker]).returncode == 1
