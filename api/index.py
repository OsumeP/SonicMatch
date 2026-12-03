"""Punto de entrada de la API en Vercel (Fase 9, demo pública).

Vercel convierte cada archivo .py de la carpeta `api/` de la raíz en una función.
Este archivo solo prepara el entorno y reutiliza sin cambios la API de
`backend/api/main.py`:

- agrega `backend/` al sys.path para que funcionen los imports `db.*` y `fingerprint.*`;
- carga `backend/api/main.py` por su ruta (con otro nombre de módulo), porque
  `api` ya es el nombre de esta carpeta;
- por defecto usa la BD exportada `deploy/fingerprints.db` en modo solo lectura.

Las variables de entorno del proyecto en Vercel, si existen, tienen prioridad.
Desarrollo local: seguir usando `uvicorn api.main:app` desde `backend/`.
"""

import importlib.util
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"

os.environ.setdefault("SHAZAM_DB_PATH", str(ROOT / "deploy" / "fingerprints.db"))
os.environ.setdefault("SHAZAM_READ_ONLY", "1")
sys.path.insert(0, str(BACKEND))

_spec = importlib.util.spec_from_file_location("sonicmatch_api", BACKEND / "api" / "main.py")
_module = importlib.util.module_from_spec(_spec)
sys.modules["sonicmatch_api"] = _module
_spec.loader.exec_module(_module)

app = _module.app
