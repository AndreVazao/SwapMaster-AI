# PyInstaller onedir package. Run PyInstaller from the repository root.
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path.cwd().resolve()
ENTRYPOINT = ROOT / "src" / "swapmaster" / "__main__.py"
if not ENTRYPOINT.is_file():
    raise FileNotFoundError(f"SwapMaster AI entry point not found: {ENTRYPOINT}")

hidden_imports = collect_submodules("swapmaster")

a = Analysis(
    [str(ENTRYPOINT)],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[],
    hiddenimports=hidden_imports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SwapMasterAI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SwapMasterAI",
)
