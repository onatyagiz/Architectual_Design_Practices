"""Check shared skills, excluding legacy Claude-only skills."""

from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    shared = root / ".agents/skills"
    names = {"survey-to-dxf"} | {p.parent.name for p in shared.glob("*/SKILL.md")}
    failed = False
    for name in sorted(names):
        left = shared / name / "SKILL.md"
        right = root / ".claude/skills" / name / "SKILL.md"
        if not left.is_file() or not right.is_file() or left.read_bytes() != right.read_bytes():
            print(f"{name}: missing or different skill copies in .agents and .claude")
            failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
