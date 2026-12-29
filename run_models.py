"""Build Blender exhibits under models/ into .blend files and optional preview PNGs.

Usage:
  python run_models.py                   # rebuild all .blend files
  python run_models.py --preview         # rebuild and render preview PNGs
  python run_models.py --missing         # only build exhibits missing .blend files
  python run_models.py --hall 兵器馆     # filter by hall name
  python run_models.py --only 越王 祈年  # filter by exhibit name keywords
  python run_models.py --list            # list exhibits and current build status
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.blender.launcher import discover_blender, launch, select_blender
from run_demos import nonempty_filter, read_variants


def find_scripts() -> list[Path]:
    return sorted(ROOT.glob("models/**/build.py"))


@cache
def build_targets(script: Path) -> list[tuple[Path, list[str]]]:
    """Expected .blend paths and the flags needed to build each one."""
    rel = script.parent.relative_to(ROOT / "models")
    out_dir = ROOT / "output" / "models" / rel
    if "--restored" in script.read_text(encoding="utf-8"):
        return [(out_dir / f"{rel.name}-现存版.blend", []),
                (out_dir / f"{rel.name}-复原版.blend", ["--restored"])]
    # Single builds may use a suffix (e.g. 秦王剑-复原版) or a bare title (祈年殿).
    demo = ROOT / "demos" / rel / "build.py"
    stem = read_variants(demo)[0]["stem"] if demo.is_file() else rel.name
    return [(out_dir / f"{stem}.blend", [])]


def is_complete(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0


def variant_status(script: Path) -> tuple[int, int]:
    targets = build_targets(script)
    return sum(is_complete(path) for path, _ in targets), len(targets)


def is_built(script: Path) -> bool:
    done, expected = variant_status(script)
    return done >= expected


def filter_scripts(scripts: list[Path], halls: list[str] | None, keywords: list[str] | None, missing_only: bool) -> list[Path]:
    result = []
    for sc in scripts:
        rel = sc.parent.relative_to(ROOT / "models")
        hall = rel.parts[0] if rel.parts else ""
        if halls and not any(h in hall for h in halls):
            continue
        if keywords and not any(k.lower() in str(rel).lower() for k in keywords):
            continue
        if missing_only and is_built(sc):
            continue
        result.append(sc)
    return result


def run_exhibit(script: Path, blender: Path, preview: bool, missing_only: bool = False) -> int:
    if preview or missing_only:
        flag = "--preview" if preview else "--build-only"
        arg_sets = [[flag, *extra] for path, extra in build_targets(script)
                    if not missing_only or not is_complete(path)]
        return launch(script, arg_sets, blender=blender) if arg_sets else 0

    # Preserve each model's Python entry point and its own default build options.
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
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--preview", action="store_true", help="render preview PNGs in addition to saving .blend files")
    parser.add_argument("--list", action="store_true", help="list discovered build.py scripts and exit")
    parser.add_argument("--missing", action="store_true", help="only run exhibits without generated .blend files")
    parser.add_argument("--hall", nargs="+", type=nonempty_filter, help="filter by hall name (e.g. 兵器馆 建筑馆 彩塑馆 礼器馆)")
    parser.add_argument("--only", nargs="+", type=nonempty_filter, help="filter by exhibit name keyword(s)")
    args = parser.parse_args()

    all_scripts = find_scripts()
    if not all_scripts:
        raise SystemExit("暂未找到 models 目录下的 build.py。")

    scripts = filter_scripts(all_scripts, args.hall, args.only, args.missing)
    if args.list:
        for i, script in enumerate(scripts, 1):
            rel = script.parent.relative_to(ROOT / "models")
            done, expected = variant_status(script)
            if done >= expected:
                status = f"已生成 {done}/{expected}"
            elif done > 0:
                status = f"部分生成 {done}/{expected}"
            else:
                status = f"未生成 0/{expected}"
            print(f"{i:2d}. [{status:10s}] models/{rel}")
        print(f"共 {len(scripts)}/{len(all_scripts)} 件。")
        return 0

    if not scripts:
        print("没有匹配的待运行作品。")
        return 0

    blender = discover_blender() or select_blender()
    print(f"Blender: {blender}", flush=True)
    print(f"共找到 {len(scripts)} 件作品，开始{'生成并渲染预览' if args.preview else '更新 .blend 工程'}...\n", flush=True)

    started = time.monotonic()
    failed: list[tuple[str, int]] = []
    for idx, script in enumerate(scripts, 1):
        label = str(script.parent.relative_to(ROOT))
        print(f"[{idx}/{len(scripts)}] {label}", flush=True)
        code = run_exhibit(script, blender, preview=args.preview, missing_only=args.missing)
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
