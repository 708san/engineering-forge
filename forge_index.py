"""Render the source path index from Git's tracked paths (no network)."""
import argparse
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
HEADER = """# Engineering Forge — ソース構成索引

取得方法は [bootstrap/acquisition.md](bootstrap/acquisition.md)。開始は [START.md](START.md)。
これは追跡ファイルのパス一覧であり、版識別子や全資料の本文ではない。
必ず観測した完全コミットに固定してこの索引と資料を参照する。
Web参照では raw.githubusercontent.com/708san/engineering-forge/<COMMIT>/<PATH> を使う。
以下はソースリポジトリの全追跡パス。skill-only配布物には一部のみ同梱する。
用途: bootstrap/ は導入・運用、knowledge/ は専門知識、.agents/ は専門作業手順、
schemas/ は構造、forge*.py は任意ツール、tests/・evaluation/ は検証、
examples/ は校正例、audit/・self/ は基盤自身の開発記録（他案件の規範ではない）。

## 追跡ファイル
"""


def render(paths):
    return HEADER + "".join("- `" + path + "`\n" for path in sorted(set(paths)))


def tracked(repo):
    raw = subprocess.check_output(["git", "ls-files", "-z"], cwd=repo)
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="regenerate INDEX.md from tracked paths")
    args = parser.parse_args()
    expected = render(tracked(ROOT))
    path = ROOT / "INDEX.md"
    if args.write:
        path.write_text(expected, encoding="utf-8")
        return 0
    if path.read_text(encoding="utf-8") != expected:
        print("INDEX.md is stale: stage new paths, then run python forge_index.py --write", file=sys.stderr)
        return 1
    print("INDEX.md matches tracked paths")
    return 0


if __name__ == "__main__":
    sys.exit(main())
