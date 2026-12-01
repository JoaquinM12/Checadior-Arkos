# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules
import mediapipe


ROOT = Path(SPECPATH).resolve()
MP_MODELOS = Path(mediapipe.__file__).resolve().parent / "modules" / "face_landmark"
MP_DETECCION = Path(mediapipe.__file__).resolve().parent / "modules" / "face_detection"
datas = [
    (str(ROOT / "Imagenes" / "LogoReportes.png"), "Imagenes"),
    (str(ROOT / "Recursos" / "ArkosChecadorIcono.png"), "Recursos"),
    (str(ROOT / "Recursos" / "ModelosIA" / "auraface.onnx"), "Recursos/ModelosIA"),
    (str(ROOT / "Recursos" / "ModelosIA" / "yunet.onnx"), "Recursos/ModelosIA"),
    (str(ROOT / "Recursos" / "ModelosIA" / "minifasnet_v2.onnx"), "Recursos/ModelosIA"),
    (str(MP_MODELOS / "face_landmark_front_cpu.binarypb"), "mediapipe/modules/face_landmark"),
    (str(MP_MODELOS / "face_landmark.tflite"), "mediapipe/modules/face_landmark"),
    (str(MP_MODELOS / "face_landmark_with_attention.tflite"), "mediapipe/modules/face_landmark"),
    # FaceMesh inicializa este detector auxiliar al arrancar la cámara.
    (str(MP_DETECCION / "face_detection_short_range.tflite"), "mediapipe/modules/face_detection"),
    (str(MP_DETECCION / "face_detection_short_range_cpu.binarypb"), "mediapipe/modules/face_detection"),
    (str(MP_DETECCION / "face_detection_full_range_sparse.tflite"), "mediapipe/modules/face_detection"),
    (str(MP_DETECCION / "face_detection_full_range_cpu.binarypb"), "mediapipe/modules/face_detection"),
]
binaries = []
hiddenimports = []

# Los hooks oficiales de PyInstaller incorporan las DLL de MediaPipe/ONNX;
# solo agregamos los modelos locales que Face Mesh usa en tiempo de ejecución.

# MySQL selecciona sus plugins de autenticación en tiempo de ejecución.
hiddenimports += collect_submodules("mysql.connector.plugins")
hiddenimports += collect_submodules("mysql.connector.locales")
hiddenimports += ["Servicios.ServicioCargaInicialVistas"]

a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[str(ROOT / "RuntimeHooks" / "qt_dll_path.py")],
    excludes=["pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="ArkosChecador",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(ROOT / "Recursos" / "ArkosChecador.ico"),
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="ArkosChecador",
)

