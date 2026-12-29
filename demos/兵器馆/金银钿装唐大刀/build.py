"""WorldForge 交互展品导出入口：金银钿装唐大刀（兵器馆）。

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

TITLE = '金银钿装唐大刀'
MODE = 'weapon'
VARIANTS = [{'stem': '金银钿装唐大刀-复原版', 'subtitle': '复原版'}, {'stem': '金银钿装唐大刀-现存版', 'subtitle': '现存版'}]
EXTRA_OPTS = {}


def main():
    run_demo(DEMO_DIR, TITLE, MODE, VARIANTS, **EXTRA_OPTS)


if __name__ == "__main__":
    main()
