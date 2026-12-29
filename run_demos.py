"""Export standalone offline interactive HTML exhibits under demos/.

Avoids accidentally starting a ~2-hour full rebuild: running with no flags opens
a compact interactive menu. Pass --all only when you explicitly want everything rebuilt.

Usage:
  python run_demos.py                        # interactive menu
  python run_demos.py --list                 # list all exhibits and HTML status/size
  python run_demos.py --missing              # only build exhibits missing HTML output
  python run_demos.py --hall 兵器馆          # build one or more halls
  python run_demos.py --only 秦王剑 鸣鸿刀    # build matching exhibits by keyword
  python run_demos.py --restored             # export restored variant only (where available)
  python run_demos.py --existing             # export existing variant only (where available)
  python run_demos.py --all                  # explicitly rebuild every demo HTML
"""
from __future__ import annotations

import argparse
import ast
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from shared.blender.launcher import discover_blender, launch, select_blender


def find_scripts() -> list[Path]:
    return sorted(ROOT.glob("demos/**/build.py"))


def read_variants(script: Path) -> list[dict]:
    """Read VARIANTS literal safely via AST without importing bpy or executing the script."""
    try:
        tree = ast.parse(script.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Assign):
                if any(isinstance(t, ast.Name) and t.id == "VARIANTS" for t in node.targets):
                    val = ast.literal_eval(node.value)
                    if isinstance(val, list):
                        return val
    except Exception:
        pass
    return [{"stem": script.parent.name, "subtitle": ""}]


def variant_status(script: Path, variant_filter: str | None = None) -> tuple[int, int, float]:
    """Return (done_count, total_count, total_mb) for one demo build.py."""
    rel = script.parent.relative_to(ROOT / "demos")
    out_dir = ROOT / "output" / "demos" / rel
    variants = read_variants(script)
    if variant_filter == "restored":
        variants = [v for v in variants if v.get("subtitle") == "复原版"] or variants
    elif variant_filter == "existing":
        variants = [v for v in variants if v.get("subtitle") == "现存版"] or variants
    done, total_bytes = 0, 0
    for v in variants:
        hp = out_dir / f"{v['stem']}.html"
        if hp.is_file():
            done += 1
            total_bytes += hp.stat().st_size
    return done, len(variants), total_bytes / 1024 / 1024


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
        if missing_only:
            done, total, _ = variant_status(sc, variant_filter)
            if done >= total:
                continue
        result.append(sc)
    return result


def interactive_choose(all_scripts: list[Path], variant_filter: str | None) -> list[Path]:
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
        return filter_scripts(all_scripts, None, None, True, variant_filter)
    if choice == "2":
        for i, h in enumerate(halls, 1):
            print(f"  {i}. {h}")
        pick = input("输入馆编号（可空格分隔多个）：").strip()
        sel_halls = [halls[int(x) - 1] for x in pick.split() if x.isdigit() and 1 <= int(x) <= len(halls)]
        return filter_scripts(all_scripts, sel_halls, None, False, variant_filter) if sel_halls else []
    if choice == "3":
        kws = input("输入作品关键词（可空格分隔多个）：").strip().split()
        return filter_scripts(all_scripts, None, kws, False, variant_filter) if kws else []
    if choice == "4":
        confirm = input("全量重烤可能需要约 1.5～2 小时，确认请输入 YES：").strip()
        if confirm != "YES":
            print("已取消。")
            raise SystemExit(0)
        return all_scripts
    raise SystemExit("无效选项。")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list exhibits and current HTML status")
    parser.add_argument("--missing", action="store_true", help="only export exhibits missing HTML output")
    parser.add_argument("--hall", nargs="+", help="filter by hall name (e.g. 兵器馆 建筑馆 彩塑馆 礼器馆)")
    parser.add_argument("--only", nargs="+", help="filter by exhibit name keyword(s)")
    parser.add_argument("--restored", action="store_true", help="export restored variant only where supported")
    parser.add_argument("--existing", action="store_true", help="export existing variant only where supported")
    parser.add_argument("--all", action="store_true", help="explicitly rebuild all exhibits")
    args = parser.parse_args()

    if args.restored and args.existing:
        raise SystemExit("--restored 与 --existing 不能同时使用。")
    variant_filter = "restored" if args.restored else ("existing" if args.existing else None)

    all_scripts = find_scripts()
    if not all_scripts:
        raise SystemExit("暂未找到 demos 目录下的 build.py。")

    explicit = args.list or args.missing or args.hall or args.only or args.all
    if not explicit:
        scripts = interactive_choose(all_scripts, variant_filter)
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
