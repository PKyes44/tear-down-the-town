# Tear Down the Town (가제)

1인칭 코지 "해체 → 복원 → 재건" 블록 마을 게임. 규칙은 `CLAUDE.md`, 단계 프롬프트는 `PROMPTS.md`.

## 폴더
- `design/` 기획 문서, `balance.json`
- `blender/` 에셋·레벨 데이터 생성 스크립트 (Blender 5.2 LTS)
- `tools/` 검증 스크립트 (순수 Python 3.11+, Blender 없이 실행)
- `export/` 엔진이 읽는 산출물
- `engine/` Godot 4.8 프로젝트

## Windows PC 설치
1. Git for Windows + Git LFS: https://git-scm.com/download/win → 설치 후 `git lfs install`
2. Godot 4.8 stable (Standard, .NET 아님): https://godotengine.org/download/windows/
3. Blender 5.2 LTS: https://www.blender.org/download/lts/
   - 설치 경로를 `CLAUDE.md` 0장에 적는다. 예: `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`
4. Python 3.11+: https://www.python.org/downloads/windows/ (검증 스크립트용)

## 확인
- Godot: `engine/project.godot`를 Import → 빈 프로젝트가 열리면 OK
- Blender: `blender -b --python-expr "import bpy; print(bpy.app.version_string)"`
