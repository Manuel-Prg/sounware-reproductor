use std::collections::HashMap;
use std::path::Path;

use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyDict, PyModule};

pub mod color;
pub mod database;
pub mod lastfm;
pub mod lyrics;
pub mod metadata;
pub mod player;
pub mod playlists;
pub mod scanner;
pub mod sync;
pub mod waveform;
pub mod watcher;

fn song_meta_to_pydict(py: Python<'_>, meta: &metadata::SongMetadata) -> PyResult<PyObject> {
    let dict = PyDict::new(py);
    dict.set_item("filepath", &meta.filepath)?;
    dict.set_item("title", &meta.title)?;
    dict.set_item("artist", &meta.artist)?;
    dict.set_item("album", &meta.album)?;
    dict.set_item("album_artist", &meta.album_artist)?;
    dict.set_item("track_number", meta.track_number)?;
    dict.set_item("disc_number", meta.disc_number)?;
    dict.set_item("duration", meta.duration)?;
    dict.set_item("genre", &meta.genre)?;
    dict.set_item("year", meta.year)?;
    dict.set_item("composer", &meta.composer)?;
    dict.set_item("has_embedded_art", meta.has_embedded_art)?;
    dict.set_item("art_mime", &meta.art_mime)?;
    dict.set_item("file_size", meta.file_size)?;
    dict.set_item("modified_at", meta.modified_at)?;
    dict.set_item("added_at", meta.added_at)?;
    dict.set_item("replaygain_track_gain", meta.replaygain_track_gain)?;
    dict.set_item("replaygain_album_gain", meta.replaygain_album_gain)?;
    Ok(dict.into_any().unbind())
}

// ─── Fase 1: Metadatos, Escáner, Waveforms y Colores ─────────────────────────

#[pyfunction]
fn version() -> &'static str {
    env!("CARGO_PKG_VERSION")
}

#[pyfunction]
fn is_music_file(filepath: &str) -> bool {
    metadata::is_music_file(Path::new(filepath))
}

#[pyfunction]
fn read_metadata(py: Python<'_>, filepath: &str) -> PyResult<Option<PyObject>> {
    let path_owned = filepath.to_owned();
    let parsed = py.allow_threads(move || metadata::read_metadata(Path::new(&path_owned)));
    match parsed {
        Some(meta) => Ok(Some(song_meta_to_pydict(py, &meta)?)),
        None => Ok(None),
    }
}

#[pyfunction]
fn extract_embedded_art(py: Python<'_>, filepath: &str) -> Option<Py<PyBytes>> {
    let path_owned = filepath.to_owned();
    let bytes = py.allow_threads(move || metadata::extract_embedded_art(Path::new(&path_owned)));
    bytes.map(|b| PyBytes::new(py, &b).unbind())
}

#[pyfunction]
fn scan_directories(
    py: Python<'_>,
    directories: Vec<String>,
    existing_stats: HashMap<String, (f64, u64)>,
) -> PyResult<(Vec<PyObject>, usize)> {
    let result = py.allow_threads(move || scanner::scan_directories(&directories, &existing_stats));
    let mut py_songs = Vec::with_capacity(result.songs.len());
    for song in &result.songs {
        py_songs.push(song_meta_to_pydict(py, song)?);
    }
    Ok((py_songs, result.skipped))
}

#[pyfunction]
#[pyo3(signature = (filepath, num_points = 150))]
fn generate_waveform_data(py: Python<'_>, filepath: &str, num_points: usize) -> Vec<f64> {
    let path_owned = filepath.to_owned();
    py.allow_threads(move || waveform::generate_waveform_data(Path::new(&path_owned), num_points))
}

#[pyfunction]
#[pyo3(signature = (image_path, num_colors = 3, sample_size = 64))]
fn extract_dominant_colors(
    py: Python<'_>,
    image_path: &str,
    num_colors: usize,
    sample_size: u32,
) -> Vec<(u8, u8, u8)> {
    let path_owned = image_path.to_owned();
    py.allow_threads(move || {
        color::extract_dominant_colors(Path::new(&path_owned), num_colors, sample_size)
    })
}

#[pyfunction]
#[pyo3(signature = (art_path = None))]
fn get_theme_colors_from_art(
    py: Python<'_>,
    art_path: Option<&str>,
) -> (String, String, String) {
    let owned = art_path.map(str::to_owned);
    py.allow_threads(move || color::get_theme_colors_from_art(owned.as_deref().map(Path::new)))
}

// ─── Fase 2: M3U8 / PLS Playlists ────────────────────────────────────────────

#[pyfunction]
fn import_playlist_from_m3u8(
    py: Python<'_>,
    db_path: &str,
    m3u8_path: &str,
    music_dirs: Vec<String>,
) -> PyResult<String> {
    let db_owned = db_path.to_owned();
    let m3u_owned = m3u8_path.to_owned();
    py.allow_threads(move || {
        playlists::import_m3u8_native(Path::new(&db_owned), Path::new(&m3u_owned), &music_dirs)
    })
}

#[pyfunction]
#[pyo3(signature = (db_path, playlist_id, target_path, also_export_pls = false))]
fn export_playlist_to_m3u8(
    py: Python<'_>,
    db_path: &str,
    playlist_id: i64,
    target_path: &str,
    also_export_pls: bool,
) -> PyResult<()> {
    let db_owned = db_path.to_owned();
    let target_owned = target_path.to_owned();
    py.allow_threads(move || {
        playlists::export_m3u8_native(
            Path::new(&db_owned),
            playlist_id,
            Path::new(&target_owned),
            also_export_pls,
        )
    })
}

// ─── Fase 3: Letras, Last.fm y Sincronización ────────────────────────────────

#[pyfunction]
fn parse_lrc_text(text: &str) -> Option<Vec<(i64, String)>> {
    lyrics::parse_lrc_text(text)
}

#[pyfunction]
fn parse_lrc_file(filepath: &str) -> Option<Vec<(i64, String)>> {
    lyrics::parse_lrc_file(Path::new(filepath))
}

#[pyfunction]
fn search_lrc_file(song_path: &str) -> Option<Vec<(i64, String)>> {
    lyrics::search_lrc_file(Path::new(song_path))
}

#[pyfunction]
fn extract_embedded_lyrics(py: Python<'_>, filepath: &str) -> Option<Vec<(i64, String)>> {
    let owned = filepath.to_owned();
    py.allow_threads(move || lyrics::extract_embedded_lyrics(Path::new(&owned)))
}

#[pyfunction]
#[pyo3(signature = (artist, title, album = "", duration = 0, song_path = None, cache_dir = None))]
fn search_lrclib(
    py: Python<'_>,
    artist: &str,
    title: &str,
    album: &str,
    duration: i64,
    song_path: Option<&str>,
    cache_dir: Option<&str>,
) -> Option<Vec<(i64, String)>> {
    let artist = artist.to_owned();
    let title = title.to_owned();
    let album = album.to_owned();
    let sp = song_path.map(str::to_owned);
    let cd = cache_dir.map(str::to_owned);
    py.allow_threads(move || {
        lyrics::search_lrclib(
            &artist,
            &title,
            &album,
            duration,
            sp.as_deref().map(Path::new),
            cd.as_deref().map(Path::new),
        )
    })
}

#[pyfunction]
#[pyo3(signature = (artist, title, album = "", duration = 0, song_path = None, cache_dir = None))]
fn get_lyrics(
    py: Python<'_>,
    artist: &str,
    title: &str,
    album: &str,
    duration: i64,
    song_path: Option<&str>,
    cache_dir: Option<&str>,
) -> Option<Vec<(i64, String)>> {
    let artist = artist.to_owned();
    let title = title.to_owned();
    let album = album.to_owned();
    let sp = song_path.map(str::to_owned);
    let cd = cache_dir.map(str::to_owned);
    py.allow_threads(move || {
        lyrics::get_lyrics_full(
            &artist,
            &title,
            &album,
            duration,
            sp.as_deref().map(Path::new),
            cd.as_deref().map(Path::new),
        )
    })
}

#[pyfunction]
fn lastfm_sign(params: HashMap<String, String>, api_secret: &str) -> String {
    lastfm::sign_params(&params, api_secret)
}

#[pyfunction]
fn lastfm_request(
    py: Python<'_>,
    base_url: &str,
    params: HashMap<String, String>,
) -> PyResult<String> {
    let url_owned = base_url.to_owned();
    let res = py.allow_threads(move || lastfm::post_signed_request(&url_owned, &params));
    res.map_err(PyRuntimeError::new_err)
}

#[pyfunction]
fn export_library_json(py: Python<'_>, db_path: &str) -> PyResult<String> {
    let owned = db_path.to_owned();
    py.allow_threads(move || sync::export_library_json(Path::new(&owned)))
        .map_err(PyRuntimeError::new_err)
}

#[pyfunction]
fn import_library_json(py: Python<'_>, db_path: &str, json_str: &str) -> PyResult<()> {
    let db_owned = db_path.to_owned();
    let json_owned = json_str.to_owned();
    py.allow_threads(move || sync::import_library_json(Path::new(&db_owned), &json_owned))
        .map_err(PyRuntimeError::new_err)
}

#[pyfunction]
fn sync_with_local_folder(py: Python<'_>, db_path: &str, folder_path: &str) -> PyResult<bool> {
    let db_owned = db_path.to_owned();
    let folder_owned = folder_path.to_owned();
    py.allow_threads(move || sync::sync_local_folder(Path::new(&db_owned), Path::new(&folder_owned)))
        .map_err(PyRuntimeError::new_err)
}

#[pyfunction]
#[pyo3(signature = (db_path, webdav_url, username, password, remote_filename = "soundwave_sync.json"))]
fn sync_with_webdav(
    py: Python<'_>,
    db_path: &str,
    webdav_url: &str,
    username: &str,
    password: &str,
    remote_filename: &str,
) -> PyResult<bool> {
    let db_owned = db_path.to_owned();
    let url_owned = webdav_url.to_owned();
    let user_owned = username.to_owned();
    let pass_owned = password.to_owned();
    let file_owned = remote_filename.to_owned();
    py.allow_threads(move || {
        sync::sync_webdav(
            Path::new(&db_owned),
            &url_owned,
            &user_owned,
            &pass_owned,
            &file_owned,
        )
    })
    .map_err(PyRuntimeError::new_err)
}

// ─── Fase 4: DSP Ecualizador, AutoEQ, ReplayGain y Espectro ──────────────────

#[pyfunction]
fn clamp_gain(value: f64) -> f64 {
    player::clamp_gain(value)
}

#[pyfunction]
fn interpolate_gains(src_freqs: Vec<f64>, src_gains: Vec<f64>, dst_freqs: Vec<f64>) -> Vec<f64> {
    player::interpolate_gains(&src_freqs, &src_gains, &dst_freqs)
}

#[pyfunction]
#[pyo3(signature = (name, n_bands = 10, user_presets = None))]
fn get_eq_preset(
    name: &str,
    n_bands: usize,
    user_presets: Option<HashMap<String, Vec<f64>>>,
) -> Vec<f64> {
    player::get_eq_preset(name, n_bands, user_presets.as_ref())
}

#[pyfunction]
fn gains_for_engine(ui_bands: Vec<f64>, n_bands: usize) -> Vec<f64> {
    player::gains_for_engine(&ui_bands, n_bands)
}

#[pyfunction]
fn compute_engine_band_gains(
    eq_bands: Vec<f64>,
    n_bands: usize,
    enabled: bool,
    preamp: f64,
) -> Vec<f64> {
    player::compute_engine_band_gains(&eq_bands, n_bands, enabled, preamp)
}

#[pyfunction]
fn parse_autoeq_parametric(text: &str, target_freqs: Vec<f64>) -> (Vec<f64>, f64) {
    player::parse_autoeq_parametric(text, &target_freqs)
}

#[pyfunction]
fn compute_replaygain_volume(
    base_volume: f64,
    mode: &str,
    track_gain: f64,
    album_gain: f64,
) -> f64 {
    player::compute_replaygain_volume(base_volume, mode, track_gain, album_gain)
}

#[pyfunction]
fn parse_spectrum_structure(struct_str: &str) -> Vec<f64> {
    player::parse_spectrum_structure(struct_str)
}

#[pymodule]
fn soundwave_core(m: &Bound<'_, PyModule>) -> PyResult<()> {
    // Clases nativas (Fases 2 y 4)
    m.add_class::<database::RustDatabase>()?;
    m.add_class::<watcher::RustFolderWatcher>()?;
    m.add_class::<player::RustQueueManager>()?;

    // Fase 1
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(is_music_file, m)?)?;
    m.add_function(wrap_pyfunction!(read_metadata, m)?)?;
    m.add_function(wrap_pyfunction!(extract_embedded_art, m)?)?;
    m.add_function(wrap_pyfunction!(scan_directories, m)?)?;
    m.add_function(wrap_pyfunction!(generate_waveform_data, m)?)?;
    m.add_function(wrap_pyfunction!(extract_dominant_colors, m)?)?;
    m.add_function(wrap_pyfunction!(get_theme_colors_from_art, m)?)?;

    // Fase 2
    m.add_function(wrap_pyfunction!(import_playlist_from_m3u8, m)?)?;
    m.add_function(wrap_pyfunction!(export_playlist_to_m3u8, m)?)?;

    // Fase 3
    m.add_function(wrap_pyfunction!(parse_lrc_text, m)?)?;
    m.add_function(wrap_pyfunction!(parse_lrc_file, m)?)?;
    m.add_function(wrap_pyfunction!(search_lrc_file, m)?)?;
    m.add_function(wrap_pyfunction!(extract_embedded_lyrics, m)?)?;
    m.add_function(wrap_pyfunction!(search_lrclib, m)?)?;
    m.add_function(wrap_pyfunction!(get_lyrics, m)?)?;
    m.add_function(wrap_pyfunction!(lastfm_sign, m)?)?;
    m.add_function(wrap_pyfunction!(lastfm_request, m)?)?;
    m.add_function(wrap_pyfunction!(export_library_json, m)?)?;
    m.add_function(wrap_pyfunction!(import_library_json, m)?)?;
    m.add_function(wrap_pyfunction!(sync_with_local_folder, m)?)?;
    m.add_function(wrap_pyfunction!(sync_with_webdav, m)?)?;

    // Fase 4
    m.add_function(wrap_pyfunction!(clamp_gain, m)?)?;
    m.add_function(wrap_pyfunction!(interpolate_gains, m)?)?;
    m.add_function(wrap_pyfunction!(get_eq_preset, m)?)?;
    m.add_function(wrap_pyfunction!(gains_for_engine, m)?)?;
    m.add_function(wrap_pyfunction!(compute_engine_band_gains, m)?)?;
    m.add_function(wrap_pyfunction!(parse_autoeq_parametric, m)?)?;
    m.add_function(wrap_pyfunction!(compute_replaygain_volume, m)?)?;
    m.add_function(wrap_pyfunction!(parse_spectrum_structure, m)?)?;

    Ok(())
}
