use std::collections::{HashMap, HashSet};
use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::time::UNIX_EPOCH;

use rayon::prelude::*;
use walkdir::{DirEntry, WalkDir};

use crate::metadata::{is_music_file, read_metadata, SongMetadata};

pub struct ScanResult {
    pub songs: Vec<SongMetadata>,
    pub skipped: usize,
}

fn is_hidden_dir(entry: &DirEntry) -> bool {
    if entry.depth() == 0 {
        return false;
    }
    entry.file_type().is_dir()
        && entry
            .file_name()
            .to_str()
            .map(|s| s.starts_with('.'))
            .unwrap_or(false)
}

fn collect_music_files(directories: &[String]) -> Vec<PathBuf> {
    let mut seen_files: HashSet<PathBuf> = HashSet::new();
    let mut files: Vec<PathBuf> = Vec::new();

    for dir_str in directories {
        let root = Path::new(dir_str);
        if !root.exists() {
            continue;
        }

        let walker = WalkDir::new(root)
            .follow_links(false)
            .into_iter()
            .filter_entry(|e| !is_hidden_dir(e));

        for entry in walker.flatten() {
            if entry.file_type().is_file() && is_music_file(entry.path()) {
                let path = entry.into_path();
                let key = fs::canonicalize(&path).unwrap_or_else(|_| path.clone());
                if seen_files.insert(key) {
                    files.push(path);
                }
            }
        }
    }

    files
}

fn is_unchanged(path: &Path, existing_stats: &HashMap<String, (f64, u64)>) -> bool {
    let lookup_keys = [
        path.to_string_lossy().into_owned(),
        fs::canonicalize(path)
            .ok()
            .map(|p| p.to_string_lossy().into_owned())
            .unwrap_or_default(),
    ];

    for key in &lookup_keys {
        if key.is_empty() {
            continue;
        }
        if let Some(&(mod_at, size)) = existing_stats.get(key) {
            if let Ok(st) = fs::metadata(path) {
                let current_size = st.len();
                let current_mtime = st
                    .modified()
                    .ok()
                    .and_then(|t| t.duration_since(UNIX_EPOCH).ok())
                    .map(|d| d.as_secs_f64())
                    .unwrap_or(0.0);
                if (current_mtime - mod_at).abs() < 1.0 && current_size == size {
                    return true;
                }
            }
        }
    }
    false
}

pub fn scan_directories(
    directories: &[String],
    existing_stats: &HashMap<String, (f64, u64)>,
) -> ScanResult {
    let all_music_files = collect_music_files(directories);
    if all_music_files.is_empty() {
        return ScanResult {
            songs: Vec::new(),
            skipped: 0,
        };
    }

    let skipped = AtomicUsize::new(0);
    let mut to_parse: Vec<PathBuf> = Vec::with_capacity(all_music_files.len());

    for file in all_music_files {
        if is_unchanged(&file, existing_stats) {
            skipped.fetch_add(1, Ordering::Relaxed);
        } else {
            to_parse.push(file);
        }
    }

    let songs: Vec<SongMetadata> = to_parse
        .par_iter()
        .filter_map(|path| match read_metadata(path) {
            Some(song) => Some(song),
            None => {
                skipped.fetch_add(1, Ordering::Relaxed);
                None
            }
        })
        .collect();

    ScanResult {
        songs,
        skipped: skipped.load(Ordering::Relaxed),
    }
}
