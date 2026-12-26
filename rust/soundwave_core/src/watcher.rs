use std::collections::VecDeque;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use notify::event::{ModifyKind, RenameMode};
use notify::{Config, Event, EventKind, RecommendedWatcher, RecursiveMode, Watcher};
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;

fn has_hidden_component(path: &Path) -> bool {
    path.components().any(|c| {
        c.as_os_str()
            .to_str()
            .map(|s| s.starts_with('.') && s.len() > 1)
            .unwrap_or(false)
    })
}

fn classify_event(kind: &EventKind) -> Option<&'static str> {
    match kind {
        EventKind::Create(_) => Some("created"),
        EventKind::Remove(_) => Some("deleted"),
        EventKind::Modify(ModifyKind::Name(RenameMode::From)) => Some("deleted"),
        EventKind::Modify(ModifyKind::Name(RenameMode::To)) => Some("created"),
        EventKind::Modify(ModifyKind::Data(_)) | EventKind::Modify(ModifyKind::Any) => {
            Some("modified")
        }
        _ => None,
    }
}

#[pyclass]
pub struct RustFolderWatcher {
    watcher: Mutex<Option<RecommendedWatcher>>,
    events: Arc<Mutex<VecDeque<(String, String)>>>,
    watched_roots: Mutex<Vec<PathBuf>>,
}

#[pymethods]
impl RustFolderWatcher {
    #[new]
    pub fn new() -> Self {
        Self {
            watcher: Mutex::new(None),
            events: Arc::new(Mutex::new(VecDeque::new())),
            watched_roots: Mutex::new(Vec::new()),
        }
    }

    pub fn start_watching(&self, paths: Vec<String>) -> PyResult<()> {
        self.stop()?;

        let events_sink = Arc::clone(&self.events);
        let mut rec_watcher = RecommendedWatcher::new(
            move |res: notify::Result<Event>| {
                if let Ok(event) = res {
                    if let Some(tag) = classify_event(&event.kind) {
                        if let Ok(mut queue) = events_sink.lock() {
                            for p in event.paths {
                                if has_hidden_component(&p) || p.is_dir() {
                                    continue;
                                }
                                let path_str = p.to_string_lossy().into_owned();
                                // Evitar duplicados consecutivos idénticos (debounce ligero)
                                if queue.back().map(|(lp, lt)| lp == &path_str && lt == tag)
                                    == Some(true)
                                {
                                    continue;
                                }
                                if queue.len() < 8192 {
                                    queue.push_back((path_str, tag.to_string()));
                                }
                            }
                        }
                    }
                }
            },
            Config::default(),
        )
        .map_err(|e| PyRuntimeError::new_err(format!("Error iniciando notify watcher: {}", e)))?;

        let mut roots = Vec::new();
        for p_str in paths {
            let p = PathBuf::from(&p_str);
            if p.exists() && p.is_dir() {
                if rec_watcher.watch(&p, RecursiveMode::Recursive).is_ok() {
                    roots.push(p);
                }
            }
        }

        if let Ok(mut wr) = self.watched_roots.lock() {
            *wr = roots;
        }
        if let Ok(mut w) = self.watcher.lock() {
            *w = Some(rec_watcher);
        }
        Ok(())
    }

    pub fn poll_events(&self) -> Vec<(String, String)> {
        let mut out = Vec::new();
        if let Ok(mut queue) = self.events.lock() {
            while let Some(ev) = queue.pop_front() {
                out.push(ev);
            }
        }
        out
    }

    pub fn watched_count(&self) -> usize {
        self.watched_roots
            .lock()
            .map(|r| r.len())
            .unwrap_or(0)
    }

    pub fn stop(&self) -> PyResult<()> {
        if let Ok(mut w) = self.watcher.lock() {
            *w = None;
        }
        if let Ok(mut wr) = self.watched_roots.lock() {
            wr.clear();
        }
        if let Ok(mut q) = self.events.lock() {
            q.clear();
        }
        Ok(())
    }
}
