"""Export standalone offline interactive HTML exhibits under demos/.

Avoids accidentally starting a ~2-hour full rebuild: running with no flags opens
a compact interactive menu. Pass --all only when you explicitly want everything rebuilt.

Usage:
  python run_demos.py                        # interactive menu
  python run_demos.py --list                 # list all exhibits and HTML status/size
  python run_demos.py --missing              # only build versions missing HTML or GLB output
  python run_demos.py --hall 兵器馆          # build one or more halls
  python run_demos.py --only 秦王剑 鸣鸿刀    # build matching exhibits by keyword
  python run_demos.py --restored             # open menu with restored/neutral filter
  python run_demos.py --existing             # open menu with existing/neutral filter
  python run_demos.py --all                  # explicitly rebuild every demo HTML
"""
from __future__ import annotations

import argparse
import ast
import sys
import time
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.blender.launcher import discover_blender, launch, select_blender

VARIANT_NAMES = {"restored": "复原版", "existing": "现存版"}


def find_scripts() -> list[Path]:
    return sorted(ROOT.glob("demos/**/build.py"))


def nonempty_filter(value: str) -> str:
    if not value.strip():
        raise argparse.ArgumentTypeError("筛选条件不能为空，否则会匹配全部作品。")
    return value


@cache
def read_variants(script: Path) -> list[dict]:
    """Read VARIANTS literal safely via AST without importing bpy or executing the script."""
    tree = ast.parse(script.read_text(encoding="utf-8-sig"), filename=str(script))
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "VARIANTS" for t in node.targets
        ):
            val = ast.literal_eval(node.value)
            if not isinstance(val, list) or not val:
                raise ValueError(f"{script}: VARIANTS 应为非空列表。")
            stems = set()
            for item in val:
                stem = item.get("stem") if isinstance(item, dict) else None
                if not isinstance(stem, str) or not stem.strip() or stem in stems:
                    raise ValueError(f"{script}: VARIANTS 中 stem 缺失、为空或重复。")
                if not isinstance(item.get("subtitle", ""), str):
                    raise ValueError(f"{script}: subtitle 应为字符串。")
                stems.add(stem)
            return val
    return [{"stem": script.parent.name, "subtitle": ""}]


def selected_variants(variants: list[dict], variant_filter: str | None) -> list[dict]:
    # A version-neutral exhibit (e.g. 祈年殿) remains eligible under either flag.
    if not variant_filter:
        return variants
    return [v for v in variants if not v.get("subtitle") or v["subtitle"] == VARIANT_NAMES[variant_filter]]


def output_size(demo_dir: Path, stem: str) -> int:
    """Size of the offline page, or zero if either deliverable is absent or empty."""
    folder = ROOT / "output" / "demos" / demo_dir.relative_to(ROOT / "demos")
    html = folder / f"{stem}.html"
    glb = folder / "glb" / f"{stem}.glb"
    return html.stat().st_size if html.is_file() and glb.is_file() and glb.stat().st_size else 0


def variant_status(script: Path, variant_filter: str | None = None) -> tuple[int, int, float]:
    """Return (done_count, total_count, total_mb) for one demo build.py."""
    variants = selected_variants(read_variants(script), variant_filter)
    sizes = [output_size(script.parent, v["stem"]) for v in variants]
    return sum(bool(s) for s in sizes), len(sizes), sum(sizes) / 1024 / 1024


def add_variant_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--missing", action="store_true", help="only rebuild versions missing HTML or GLB")
    group = parser.add_mutually_exclusive_group()
    for key, name in VARIANT_NAMES.items():
        group.add_argument(f"--{key}", dest="variant", action="store_const", const=key,
                           help=f"仅导出{name}，无版本区分的作品照常导出")


def run_demo(demo_dir: Path, title: str, mode: str, variants: list[dict], **opts) -> None:
    """Single-exhibit entry point, shared by direct Python and Blender invocations."""
    script = demo_dir / "build.py"
    parser = argparse.ArgumentParser(prog=str(script), description=title, allow_abbrev=False)
    add_variant_options(parser)
    try:
        import bpy  # noqa: F401
    except ModuleNotFoundError as exc:
        if exc.name != "bpy":
            raise
        in_blender = False
    else:
        in_blender = True
    # Blender options precede -- and should never be handled as exhibit flags.
    argv = sys.argv[1:]
    if in_blender:
        argv = argv[argv.index("--") + 1:] if "--" in argv else []
    elif argv[:1] == ["--"]:
        argv = argv[1:]
    args = parser.parse_args(argv)
    selected = selected_variants(variants, args.variant)
    if not selected:
        parser.error(f"{title} 没有{VARIANT_NAMES[args.variant]}。")
    if args.missing:
        selected = [v for v in selected if not output_size(demo_dir, v["stem"])]
        if not selected:
            return
    if not in_blender:
        raise SystemExit(launch(script, [argv]))
    from shared.blender.demo_export import export_exhibit_html

    for v in selected:
        export_exhibit_html(demo_dir, stem=v["stem"], title=title, subtitle=v.get("subtitle", ""), mode=mode, **opts)


def filter_scripts(
    scripts: list[Path],
    halls: list[str] | None,
    keywords: list[str] | None,
    missing_only: bool,
    variant_filter: str | None,
) -> list[Path]:
    result = []
    for sc in scripts:
        rel = sc.parent.relative_to(ROOT / "demos")
        hall = rel.parts[0] if rel.parts else ""
        if halls and not any(h in hall for h in halls):
            continue
        if keywords and not any(k.lower() in str(rel).lower() for k in keywords):
            continue
        if variant_filter and not selected_variants(read_variants(sc), variant_filter):
            continue
        if missing_only:
            done, total, _ = variant_status(sc, variant_filter)
            if done == total:
                continue
        result.append(sc)
    return result


def interactive_choose(all_scripts: list[Path], variant_filter: str | None) -> tuple[list[Path], bool]:
    all_scripts = filter_scripts(all_scripts, None, None, False, variant_filter)
    halls = sorted({s.parent.relative_to(ROOT / "demos").parts[0] for s in all_scripts})
    missing_n = len(filter_scripts(all_scripts, None, None, True, variant_filter))
    print("\n选择要导出的交互 HTML 范围：")
    print(f"  1. 仅补跑未生成的展品（{missing_n} 件）")
    print(f"  2. 按馆导出（{' / '.join(halls)}）")
    print("  3. 按关键词指定作品")
    print(f"  4. 全量重烤全部展品（{len(all_scripts)} 件，耗时较长）")
    print("  q. 退出")
    choice = input("输入编号（回车默认 1）：").strip().lower()
    if choice == "q":
        raise SystemExit(0)
    if choice in ("", "1"):
        return filter_scripts(all_scripts, None, None, True, variant_filter), True
    if choice == "2":
        for i, h in enumerate(halls, 1):
            print(f"  {i}. {h}")
        pick = input("输入馆编号（可空格分隔多个）：").strip()
        sel_halls = [halls[int(x) - 1] for x in pick.split() if x.isdigit() and 1 <= int(x) <= len(halls)]
        return (filter_scripts(all_scripts, sel_halls, None, False, variant_filter) if sel_halls else []), False
    if choice == "3":
        kws = input("输入作品关键词（可空格分隔多个）：").strip().split()
        return (filter_scripts(all_scripts, None, kws, False, variant_filter) if kws else []), False
    if choice == "4":
        confirm = input("全量重烤可能需要约 1.5～2 小时，确认请输入 YES：").strip()
        if confirm != "YES":
            print("已取消。")
            raise SystemExit(0)
        return all_scripts, False
    raise SystemExit("无效选项。")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False)
    parser.add_argument("--list", action="store_true", help="list exhibits and current HTML status")
    add_variant_options(parser)
    parser.add_argument("--hall", nargs="+", type=nonempty_filter, help="filter by hall name (e.g. 兵器馆 建筑馆 彩塑馆 礼器馆)")
    parser.add_argument("--only", nargs="+", type=nonempty_filter, help="filter by exhibit name keyword(s)")
    parser.add_argument("--all", action="store_true", help="explicitly rebuild all exhibits")
    args = parser.parse_args()

    variant_filter = args.variant

    all_scripts = find_scripts()
    if not all_scripts:
        raise SystemExit("暂未找到 demos 目录下的 build.py。")

    explicit = args.list or args.missing or args.hall or args.only or args.all
    if not explicit:
        scripts, args.missing = interactive_choose(all_scripts, variant_filter)
    else:
        scripts = filter_scripts(all_scripts, args.hall, args.only, args.missing, variant_filter)

    if args.list:
        done_exhibits = 0
        for i, script in enumerate(scripts, 1):
            rel = script.parent.relative_to(ROOT / "demos")
            done, total, mb = variant_status(script, variant_filter)
            if done == total and total > 0:
                status = f"已生成 {done}/{total} ({mb:.1f} MB)"
                done_exhibits += 1
            elif done > 0:
                status = f"部分生成 {done}/{total} ({mb:.1f} MB)"
            else:
                status = f"未生成 0/{total}"
            print(f"{i:2d}. [{status:22s}] demos/{rel}")
        print(f"共 {len(scripts)}/{len(all_scripts)} 件（已完成 {done_exhibits} 件）。")
        return 0

    if not scripts:
        print("没有匹配的待导出展品。")
        return 0

    blender = discover_blender() or select_blender()
    print(f"Blender: {blender}", flush=True)
    print(f"共 {len(scripts)} 件交互展品，开始导出离线 HTML...\n", flush=True)

    extra_args = [f"--{variant_filter}"] if variant_filter else []
    if args.missing:
        extra_args.append("--missing")
    started = time.monotonic()
    failed: list[tuple[str, int]] = []
    for idx, script in enumerate(scripts, 1):
        label = str(script.parent.relative_to(ROOT))
        print(f"[{idx}/{len(scripts)}] {label}", flush=True)
        code = launch(script, [extra_args], blender=blender)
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
