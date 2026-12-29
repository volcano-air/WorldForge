"""WorldForge 交互展品导出入口：昴日鸡（彩塑馆）。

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

from run_demos import run_demo

TITLE = '昴日鸡'
MODE = 'sculpture'
VARIANTS = [{'stem': '昴日鸡', 'subtitle': ''}]
EXTRA_OPTS = {'target_verts': 240000, 'bake_strategy': 'atlas', 'atlas_res': 2048, 'use_draco': True, 'max_html_mb': 15.0}


def main():
    run_demo(DEMO_DIR, TITLE, MODE, VARIANTS, **EXTRA_OPTS)


if __name__ == "__main__":
    main()
