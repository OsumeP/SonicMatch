"""Exporta la BD de huellas para la demo pública (Fase 9, despliegue en Vercel).

Copia `data/fingerprints.db` a `deploy/fingerprints.db` como un archivo
autocontenido (sin -wal/-shm, journal DELETE, compactado con VACUUM), que la API
abre en solo lectura (`SHAZAM_READ_ONLY=1`). Solo se publican las huellas y los
metadatos, nunca el audio.

Después verifica la copia: integridad de SQLite, mismo número de canciones y
hashes que el original y, para cada canción con su WAV normalizado en
`data/normalized/`, que un fragmento de 10 s se reconozca contra la copia. Esto
último detecta una BD generada con otros parámetros de picos/hashing (en ese
caso hay que borrar la BD y volver a ingestar antes de exportar).

Uso (desde backend/):
    python -m scripts.export_demo_db [--src ../data/fingerprints.db] [--dest ../deploy/fingerprints.db]
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path

import soundfile as sf

from db.database import FingerprintDB
from fingerprint import config
from fingerprint.audio_io import normalize
from fingerprint.matcher import recognize
from scripts import console

DEFAULT_DEST = config.REPO_ROOT / "deploy" / "fingerprints.db"
CLIP_S = 10.0


def export(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".db.tmp")
    tmp.unlink(missing_ok=True)
    # La API de backup copia una instantánea consistente, incluido lo que aún esté en el WAL
    # (`with sqlite3.connect(...)` no cierra la conexión, solo la transacción: se cierran a mano)
    source = sqlite3.connect(f"{src.resolve().as_uri()}?mode=ro", uri=True)
    target = sqlite3.connect(tmp)
    try:
        source.backup(target)
    finally:
        source.close()
        target.close()
    conn = sqlite3.connect(tmp)
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("VACUUM")
    conn.close()
    tmp.replace(dest)


def verify(src: Path, dest: Path) -> bool:
    ok = True
    with FingerprintDB(dest, read_only=True) as demo:
        integrity = demo.conn.execute("PRAGMA integrity_check").fetchone()[0]
        print(f"integridad: {integrity}")
        ok &= integrity == "ok"
        with FingerprintDB(src, read_only=True) as orig:
            a, b = orig.stats(), demo.stats()
        same = (a["n_songs"], a["n_hashes"]) == (b["n_songs"], b["n_hashes"])
        n_rows = demo.conn.execute("SELECT COUNT(*) FROM fingerprints").fetchone()[0]
        print(f"canciones: {b['n_songs']}  hashes: {b['n_hashes']:,} (filas: {n_rows:,})  "
              f"tamaño: {dest.stat().st_size / 1e6:.1f} MB  {'✓ igual al original' if same else '✕ DIFIERE del original'}")
        ok &= same and n_rows == b["n_hashes"]

        checked = 0
        for song in demo.list_songs():
            wav = config.NORMALIZED_DIR / (Path(song["file_name"]).stem + ".wav")
            if not wav.exists():
                print(f"  [sin WAV] {song['artist']} — {song['title']}")
                continue
            info = sf.info(str(wav))
            start = int(max(0.0, info.duration / 2 - CLIP_S / 2) * info.samplerate)
            clip, fs = sf.read(str(wav), start=start, frames=int(CLIP_S * info.samplerate),
                               dtype="float32", always_2d=True)
            r = recognize(normalize(clip, fs), demo)
            hit = r.recognized and r.best.song_id == song["id"]
            checked += 1
            ok &= hit
            print(f"  {'✓' if hit else '✕'} {song['artist']} — {song['title']}  (score {r.best.score if r.best else 0})")
        print(f"fragmentos verificados: {checked}/{b['n_songs']}")
    return ok


def main() -> None:
    console.setup()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, default=config.DB_PATH)
    parser.add_argument("--dest", type=Path, default=DEFAULT_DEST)
    args = parser.parse_args()

    if not args.src.is_file():
        sys.exit(f"No existe {args.src}; ejecuta primero `python -m scripts.ingest_folder`.")
    export(args.src, args.dest)
    print(f"Exportada: {args.dest}")
    if not verify(args.src, args.dest):
        sys.exit("La verificación falló: no publiques esta BD.")
    print("Lista para desplegar.")


if __name__ == "__main__":
    main()
