"""云行城 · 从已生成的建筑馆工程导出单件离线展品。"""
import sys
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent
PROJECT = next(p for p in DEMO_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(PROJECT))
from run_demos import run_demo

TITLE = '云行城'
MODE = 'architecture'
VARIANTS = [{'stem': '云行城', 'subtitle': ''}]
EXTRA_OPTS = dict(target_verts=1320000, bake_strategy='per_mat_tiles', tile_res=256,
                  tile_uv_scale=.65, tile_sample_span=1.55, max_dim_cutoff=55,
                  use_draco=True, max_html_mb=32.0, home_pos=(2.41, 2.54, 5.82))


def main():
    run_demo(DEMO_DIR, TITLE, MODE, VARIANTS, **EXTRA_OPTS)


if __name__ == "__main__":
    main()
