"""Build all Blender exhibits under models/. Uses only standard Python.

Usage:
  python run_all.py            # rebuild all .blend files (each exhibit's own defaults)
  python run_all.py --preview  # rebuild and render preview PNGs for all exhibits
  python run_all.py --list     # list exhibits that would be built
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.blender.launcher import discover_blender, launch, select_blender


def find_scripts() -> list[Path]:
    return sorted(ROOT.glob("models/**/build.py"))


def run_exhibit(script: Path, blender: Path, preview: bool) -> int:
    if preview:
        source = script.read_text(encoding="utf-8")
        arg_sets = [["--preview"]]
        if "--restored" in source:
            arg_sets.append(["--preview", "--restored"])
        return launch(script, arg_sets, blender=blender)

    env = os.environ.copy()
    env["BLENDER_EXE"] = str(blender)
    result = subprocess.run(
        [sys.executable, str(script)],
        cwd=script.parent,
        env=env,
        check=False,
    )
    return result.returncode


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preview", action="store_true", help="render preview PNGs in addition to saving .blend files")
    parser.add_argument("--list", action="store_true", help="list discovered build.py scripts and exit")
    args = parser.parse_args()

    scripts = find_scripts()
    if not scripts:
        raise SystemExit("暂未找到 models 目录下的 build.py。")

    if args.list:
        for i, script in enumerate(scripts, 1):
            print(f"{i:2d}. {script.parent.relative_to(ROOT)}")
        return 0

    blender = discover_blender() or select_blender()
    print(f"Blender: {blender}", flush=True)
    print(f"共找到 {len(scripts)} 件作品，开始{'生成并渲染预览' if args.preview else '更新 .blend 工程'}...\n", flush=True)

    started = time.monotonic()
    failed: list[tuple[str, int]] = []
    for idx, script in enumerate(scripts, 1):
        label = str(script.parent.relative_to(ROOT))
        print(f"[{idx}/{len(scripts)}] {label}", flush=True)
        code = run_exhibit(script, blender, preview=args.preview)
        if code != 0:
            failed.append((label, code))
            print(f"  -> 失败（退出码 {code}）\n", flush=True)
        else:
            print("", flush=True)

    elapsed = time.monotonic() - started
    succeeded = len(scripts) - len(failed)
    print(f"全部完成：{succeeded}/{len(scripts)} 成功，耗时 {elapsed:.1f}s。")
    if failed:
        print("失败列表：")
        for label, code in failed:
            print(f"  - {label} (exit {code})")
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
