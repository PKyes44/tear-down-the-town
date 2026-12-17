"""export/ 산출물을 Godot 프로젝트(engine/)로 복사한다. 데이터 원본은 항상 export/.

  python -I tools/sync_engine.py

- export/bricks/bricks.glb            -> engine/assets/bricks/bricks.glb
- export/props/*.glb / *.json        -> engine/assets/props/, engine/data/props/
- export/plots/plot_<n>/*.json        -> engine/data/plots/plot_<n>/
- export/town/*.json                  -> engine/data/town/
- design/balance.json -> engine/data/balance.json
- blender/lib/palette.py BRICK_COLORS -> engine/data/palette.json (팔레트 원본은 palette.py 하나)
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "blender" / "lib"))
from palette import BRICK_COLORS  # noqa: E402

ENG = ROOT / "engine"


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    print(f"  {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")


def main() -> None:
    copy(ROOT / "export/bricks/bricks.glb", ENG / "assets/bricks/bricks.glb")
    for f in sorted((ROOT / "export/props").glob("*.glb")):
        copy(f, ENG / "assets/props" / f.name)
    for f in sorted((ROOT / "export/props").glob("*.json")):
        copy(f, ENG / "data/props" / f.name)
    for plot_dir in sorted((ROOT / "export/plots").glob("plot_*")):
        for f in sorted(plot_dir.glob("*.json")):
            copy(f, ENG / "data/plots" / plot_dir.name / f.name)
    for f in sorted((ROOT / "export/town").glob("*.json")):
        copy(f, ENG / "data/town" / f.name)
    copy(ROOT / "design/balance.json", ENG / "data/balance.json")
    pal = ENG / "data/palette.json"
    pal.write_text(json.dumps(BRICK_COLORS, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"  palette.py -> {pal.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
