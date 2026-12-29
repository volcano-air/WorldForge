"""WorldForge 交互展品导出入口：Παρθενώνας（建筑馆）。

复用 `shared/blender/demo_export.py`，从 `output/models/` 读取源 `.blend`，
生成离线单文件 HTML 及 `glb/` 子目录导出模型至 `output/demos/`。
直接运行：python build.py（可传 `--restored` / `--existing` 指定单一版本）
"""
import sys
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent
PROJECT = next((p for p in DEMO_DIR.parents if (p / "shared" / "blender" / "launcher.py").is_file()), None)
if PROJECT is None:
    raise SystemExit("请保留 WorldForge 仓库目录及 shared/blender/launcher.py。")
sys.path.insert(0, str(PROJECT))

try:
    import bpy  # noqa: F401
except ModuleNotFoundError as exc:
    if exc.name != "bpy":
        raise
    from shared.blender.launcher import launch_artwork

    raise SystemExit(launch_artwork(__file__, sys.argv[1:], defaults=[[]]))

from shared.blender.demo_export import export_exhibit_html

TITLE = 'Παρθενώνας'
MODE = 'architecture'
VARIANTS = [{'stem': 'Παρθενώνας-现存版', 'subtitle': '现存版'}, {'stem': 'Παρθενώνας-复原版', 'subtitle': '复原版'}]
EXTRA_OPTS = {'target_verts': 520000, 'bake_strategy': 'per_mat_tiles', 'tile_res': 256, 'tile_uv_scale': 0.22, 'tile_sample_span': 2.5, 'max_dim_cutoff': 150.0, 'use_draco': True, 'max_html_mb': 24.0}


def main():
    args = [a for a in sys.argv[1:] if a != "--"]
    selected = VARIANTS
    if "--restored" in args:
        selected = [v for v in VARIANTS if v["subtitle"] == "复原版"] or VARIANTS
    elif "--existing" in args:
        selected = [v for v in VARIANTS if v["subtitle"] == "现存版"] or VARIANTS
    for v in selected:
        export_exhibit_html(
            DEMO_DIR,
            stem=v["stem"],
            title=TITLE,
            subtitle=v["subtitle"],
            mode=MODE,
            **EXTRA_OPTS,
        )


if __name__ == "__main__":
    main()
