"""Offline visitor for Rowan Beck House. Uses the existing model and shared exporter."""
import sys
from pathlib import Path

DEMO_DIR = Path(__file__).resolve().parent
PROJECT = next(p for p in DEMO_DIR.parents if (p / "shared/blender/launcher.py").is_file())
sys.path.insert(0, str(PROJECT))
from run_demos import run_demo

TITLE = 'Rowan Beck House'
MODE = 'architecture'
VARIANTS = [{'stem': 'Rowan Beck House', 'subtitle': ''}]
EXTRA_OPTS = dict(target_verts=520000, bake_strategy='per_mat_tiles', tile_res=256,
                  tile_uv_scale=.8, tile_sample_span=1.25, max_dim_cutoff=40.0,
                  use_draco=True, max_html_mb=25.0, home_pos=(2.3, 1.65, 5.1))


def main():
    run_demo(DEMO_DIR, TITLE, MODE, VARIANTS, **EXTRA_OPTS)


if __name__ == "__main__":
    main()

