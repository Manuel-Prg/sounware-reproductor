import os
import json
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Callable, Optional

from soundwave.core.rust_bridge import is_rust_enabled, rust_scan_directories
from soundwave.library.database.database import Database, Song
from soundwave.library.metadata.metadata import is_music_file, read_metadata


ProgressCallback = Callable[[int, int, str], None]


class MusicScanner:
    def __init__(self, db: Database):
        self.db = db
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def scan_directories(self, directories: list[Path],
                         progress_cb: Optional[ProgressCallback] = None,
                         max_workers: Optional[int] = None) -> tuple[int, int]:
        self._cancelled = False
        if is_rust_enabled():
            return self._scan_directories_rust(directories, progress_cb)

        workers = max_workers or max(4, os.cpu_count() or 4)
        all_files: list[Path] = []
        for directory in directories:
            if directory.exists():
                all_files.extend(self._walk_directory(directory))
            else:
                print(f"[Scanner] La carpeta no existe: {directory}")

        music_files = [f for f in all_files if is_music_file(f)]
        total = len(music_files)
        added = 0
        skipped = 0

        if total == 0:
            if progress_cb:
                progress_cb(0, 0, "No se encontraron archivos de música")
            return added, skipped

        if progress_cb:
            progress_cb(0, total, f"Analizando {total} archivos...")

        existing_stats = self.db.get_file_stats_map()
        files_to_process = []
        for f in music_files:
            str_path = str(f)
            if str_path in existing_stats:
                try:
                    st = f.stat()
                    mod_at, size = existing_stats[str_path]
                    if abs(st.st_mtime - mod_at) < 1.0 and st.st_size == size:
                        skipped += 1
                        continue
                except OSError:
                    pass
            files_to_process.append(f)

        if not files_to_process:
            if progress_cb:
                progress_cb(total, total, f"Sin cambios: {skipped} omitidos/inalterados")
            return added, skipped

        if progress_cb:
            progress_cb(skipped, total, f"Procesando {len(files_to_process)} archivos nuevos/modificados...")

        songs_to_insert: list[Song] = []
        batch_size = 200

        with ThreadPoolExecutor(max_workers=workers) as executor:
            fut_to_path = {
                executor.submit(read_metadata, str(f)): f
                for f in files_to_process
            }
            done_count = skipped
            for future in as_completed(fut_to_path):
                if self._cancelled:
                    executor.shutdown(wait=False)
                    break
                done_count += 1
                try:
                    song = future.result(timeout=120)
                    if song:
                        songs_to_insert.append(song)
                    else:
                        skipped += 1
                except Exception as e:
                    print(f"[Scanner] Error leyendo metadatos: {e}")
                    skipped += 1

                if len(songs_to_insert) >= batch_size:
                    batch = songs_to_insert[:]
                    songs_to_insert.clear()
                    try:
                        ids = self.db.add_songs_batch(batch)
                        added += len(ids)
                    except Exception as e:
                        print(f"[Scanner] Error guardando lote en BD: {e}")

                if progress_cb:
                    path = fut_to_path[future]
                    progress_cb(done_count, total, f"Procesando: {path.name}")

        if songs_to_insert and not self._cancelled:
            try:
                ids = self.db.add_songs_batch(songs_to_insert)
                added += len(ids)
            except Exception as e:
                print(f"[Scanner] Error guardando lote final en BD: {e}")

        if progress_cb:
            progress_cb(total, total, f"Completado: {added} añadidos/actualizados, {skipped} omitidos")

        return added, skipped

    def _scan_directories_rust(
        self,
        directories: list[Path],
        progress_cb: Optional[ProgressCallback] = None,
    ) -> tuple[int, int]:
        existing_dirs = [d for d in directories if d.exists()]
        for directory in directories:
            if not directory.exists():
                print(f"[Scanner] La carpeta no existe: {directory}")

        if not existing_dirs:
            if progress_cb:
                progress_cb(0, 0, "No se encontraron archivos de música")
            return 0, 0

        if progress_cb:
            progress_cb(0, 0, "Escaneando biblioteca con motor Rust...")

        existing_stats = self.db.get_file_stats_map()
        scan_out = rust_scan_directories(existing_dirs, existing_stats)
        if scan_out is None:
            return 0, 0

        raw_songs, skipped = scan_out
        total = len(raw_songs) + skipped

        if total == 0:
            if progress_cb:
                progress_cb(0, 0, "No se encontraron archivos de música")
            return 0, 0

        if not raw_songs:
            if progress_cb:
                progress_cb(total, total, f"Sin cambios: {skipped} omitidos/inalterados")
            return 0, skipped

        added = 0
        batch_size = 200
        for start in range(0, len(raw_songs), batch_size):
            if self._cancelled:
                break
            chunk = [Song(**item) for item in raw_songs[start : start + batch_size]]
            try:
                ids = self.db.add_songs_batch(chunk)
                added += len(ids)
            except Exception as e:
                print(f"[Scanner] Error guardando lote en BD: {e}")
            if progress_cb:
                done = min(total, skipped + start + len(chunk))
                progress_cb(done, total, f"Guardando lote ({added} canciones)...")

        if progress_cb and not self._cancelled:
            progress_cb(total, total, f"Completado: {added} añadidos/actualizados, {skipped} omitidos")

        return added, skipped

    def scan_single_file(self, filepath: Path) -> Optional[Song]:
        if not is_music_file(filepath):
            return None
        song = read_metadata(str(filepath))
        if song is None:
            return None
        song_id = self.db.add_song(song)
        song.id = song_id
        try:
            from soundwave.library.metadata.album_art import get_art_path
            get_art_path(song_id, self.db)
        except Exception as e:
            print(f"Error pre-cacheando carátula para archivo único: {e}")
            
        # Waveform will be dynamically calculated when the song is played to prevent GUI lags
        return song

    def remove_missing_files(self) -> int:
        from soundwave.library.config.config import load_settings
        settings = load_settings()
        raw_dirs = settings.get("music_directories", [])

        configured_dirs = []
        for d in raw_dirs:
            try:
                configured_dirs.append((Path(d), Path(d).resolve(strict=False)))
            except Exception:
                configured_dirs.append((Path(d), Path(d)))

        removed = 0
        for song in self.db.get_all_songs():
            song_path = Path(song.filepath)
            try:
                resolved_song_path = song_path.resolve(strict=False)
            except Exception:
                resolved_song_path = song_path

            # Si la carpeta contenedora o el directorio raíz no existe (ej. USB sin montar), NO eliminar
            if not song_path.parent.exists():
                continue

            belongs_to_config = False
            root_dir_exists = False
            for orig_d, res_d in configured_dirs:
                try:
                    resolved_song_path.relative_to(res_d)
                    belongs_to_config = True
                    if orig_d.exists() or res_d.exists():
                        root_dir_exists = True
                    break
                except ValueError:
                    pass

            if belongs_to_config and not root_dir_exists:
                continue

            if not song_path.exists():
                self.db.remove_song(song.id)
                removed += 1
        return removed

    def _walk_directory(self, directory: Path, visited: Optional[set[Path]] = None) -> list[Path]:
        files = []
        if visited is None:
            visited = set()
        try:
            real = directory.resolve(strict=False)
            if real in visited:
                return files
            visited.add(real)
        except (OSError, RuntimeError):
            return files

        try:
            for entry in os.scandir(str(directory)):
                if self._cancelled:
                    break
                try:
                    if entry.is_file(follow_symlinks=False):
                        files.append(Path(entry.path))
                    elif entry.is_dir(follow_symlinks=False) and not entry.name.startswith("."):
                        files.extend(self._walk_directory(Path(entry.path), visited))
                except PermissionError:
                    continue
                except OSError:
                    continue
        except PermissionError:
            pass
        return files

    def _process_file(self, filepath: Path) -> str | tuple[str, int]:
        try:
            song = read_metadata(str(filepath))
            if song is None:
                return "skipped"
            song_id = self.db.add_song(song)
            try:
                from soundwave.library.metadata.album_art import get_art_path
                get_art_path(song_id, self.db)
            except Exception as e:
                print(f"Error pre-cacheando carátula en lote: {e}")
            
            # Return song_id for deferred waveform processing
            return ("added", song_id)
        except Exception:
            return "skipped"


