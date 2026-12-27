use std::collections::HashMap;

use pyo3::prelude::*;
use rand::seq::SliceRandom;
use rand::thread_rng;

pub const GAIN_MIN: f64 = -24.0;
pub const GAIN_MAX: f64 = 12.0;

const FREQS_3: &[f64] = &[250.0, 1000.0, 4000.0];
const FREQS_5: &[f64] = &[63.0, 250.0, 1000.0, 4000.0, 16000.0];
const FREQS_10: &[f64] = &[
    31.0, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0,
];
const FREQS_15: &[f64] = &[
    25.0, 40.0, 63.0, 100.0, 160.0, 250.0, 400.0, 630.0, 1000.0, 1600.0, 2500.0, 4000.0, 6300.0,
    10000.0, 16000.0,
];
const FREQS_31: &[f64] = &[
    20.0, 25.0, 31.5, 40.0, 50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0,
    500.0, 630.0, 800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0,
    8000.0, 10000.0, 12500.0, 16000.0, 20000.0,
];

fn round2(val: f64) -> f64 {
    ((val * 100.0).round() / 100.0) + 0.0
}

pub fn clamp_gain(value: f64) -> f64 {
    value.clamp(GAIN_MIN, GAIN_MAX) + 0.0
}

pub fn freqs_for_mode(n_bands: usize) -> &'static [f64] {
    match n_bands {
        3 => FREQS_3,
        5 => FREQS_5,
        15 => FREQS_15,
        31 => FREQS_31,
        _ => FREQS_10,
    }
}

fn builtin_preset_10(name: &str) -> Option<[f64; 10]> {
    match name {
        "Plano" => Some([0.0; 10]),
        "Clásica" => Some([4.0, 2.0, 0.0, -1.0, -1.0, 1.0, 2.0, 3.0, 4.0, 5.0]),
        "Club" => Some([2.0, 2.0, 4.0, 4.0, 4.0, 2.0, 0.0, 0.0, 0.0, 0.0]),
        "Dance" => Some([6.0, 4.0, 0.0, -2.0, 0.0, 2.0, 4.0, 4.0, 4.0, 4.0]),
        "Bajo" => Some([6.0, 4.0, -2.0, -4.0, -2.0, 0.0, 2.0, 4.0, 4.0, 4.0]),
        "Jazz" => Some([3.0, 2.0, 0.0, 2.0, 3.0, 3.0, 2.0, 1.0, 2.0, 3.0]),
        "Metal" => Some([4.0, 2.0, -2.0, -4.0, -2.0, 0.0, 2.0, 4.0, 4.0, 4.0]),
        "Pop" => Some([-2.0, 0.0, 2.0, 4.0, 4.0, 2.0, 0.0, -1.0, -1.0, -1.0]),
        "Rock" => Some([4.0, 2.0, -4.0, -4.0, -2.0, 2.0, 4.0, 4.0, 4.0, 4.0]),
        "Voz" => Some([-2.0, -2.0, -2.0, -1.0, 2.0, 4.0, 4.0, 2.0, 0.0, -2.0]),
        _ => None,
    }
}

pub fn interpolate_gains(src_freqs: &[f64], src_gains: &[f64], dst_freqs: &[f64]) -> Vec<f64> {
    if src_freqs.is_empty() || src_gains.is_empty() || src_freqs.len() != src_gains.len() {
        return vec![0.0; dst_freqs.len()];
    }

    let last = src_freqs.len() - 1;
    let mut out = Vec::with_capacity(dst_freqs.len());

    for &f in dst_freqs {
        if f <= src_freqs[0] {
            out.push(src_gains[0]);
        } else if f >= src_freqs[last] {
            out.push(src_gains[last]);
        } else {
            let mut val = 0.0;
            for i in 0..last {
                if src_freqs[i] <= f && f <= src_freqs[i + 1] {
                    let denom = src_freqs[i + 1].ln() - src_freqs[i].ln();
                    let t = if denom.abs() > 1e-12 {
                        (f.ln() - src_freqs[i].ln()) / denom
                    } else {
                        0.0
                    };
                    val = src_gains[i] * (1.0 - t) + src_gains[i + 1] * t;
                    break;
                }
            }
            out.push(val);
        }
    }

    out
}

pub fn get_eq_preset(
    name: &str,
    n_bands: usize,
    user_presets: Option<&HashMap<String, Vec<f64>>>,
) -> Vec<f64> {
    let dst_freqs = freqs_for_mode(n_bands);

    if let Some(custom_map) = user_presets {
        if let Some(stored) = custom_map.get(name) {
            if stored.len() == dst_freqs.len() {
                return stored.clone();
            }
            let src_freqs = match stored.len() {
                3 => FREQS_3,
                5 => FREQS_5,
                15 => FREQS_15,
                31 => FREQS_31,
                _ => FREQS_10,
            };
            let usable = &stored[..stored.len().min(src_freqs.len())];
            return interpolate_gains(&src_freqs[..usable.len()], usable, dst_freqs)
                .into_iter()
                .map(|g| round2(clamp_gain(g)))
                .collect();
        }
    }

    let gains_10 = builtin_preset_10(name).unwrap_or([0.0; 10]);
    if dst_freqs.len() == 10 {
        return gains_10.to_vec();
    }
    interpolate_gains(FREQS_10, &gains_10, dst_freqs)
        .into_iter()
        .map(round2)
        .collect()
}

pub fn gains_for_engine(ui_bands: &[f64], n_bands: usize) -> Vec<f64> {
    if n_bands == 10 && ui_bands.len() == 10 {
        return ui_bands.to_vec();
    }
    let src_freqs = freqs_for_mode(n_bands);
    let mut padded = ui_bands.to_vec();
    padded.resize(src_freqs.len(), 0.0);

    interpolate_gains(src_freqs, &padded, FREQS_10)
        .into_iter()
        .map(round2)
        .collect()
}

pub fn compute_engine_band_gains(
    eq_bands: &[f64],
    n_bands: usize,
    enabled: bool,
    preamp: f64,
) -> Vec<f64> {
    if !enabled {
        return vec![0.0; 10];
    }
    let engine_bands = gains_for_engine(eq_bands, n_bands);
    engine_bands
        .into_iter()
        .map(|val| clamp_gain(val + preamp))
        .collect()
}

// ─── AutoEQ Parametric EQ Parser ─────────────────────────────────────────────

#[derive(Debug, Clone, Copy)]
enum FilterKind {
    Pk,
    Lsc,
    Hsc,
}

fn eval_pk(f: f64, fc: f64, g: f64, q: f64) -> f64 {
    if fc <= 0.0 || q <= 0.0 || f <= 0.0 {
        return 0.0;
    }
    let ratio = f / fc - fc / f;
    g / (1.0 + (q * ratio).powi(2))
}

fn eval_lsc(f: f64, fc: f64, g: f64, q: f64) -> f64 {
    if fc <= 0.0 || f <= 0.0 {
        return 0.0;
    }
    let slope = q.max(0.5);
    g / (1.0 + (f / fc).powf(2.0 * slope))
}

fn eval_hsc(f: f64, fc: f64, g: f64, q: f64) -> f64 {
    if fc <= 0.0 || f <= 0.0 {
        return 0.0;
    }
    let slope = q.max(0.5);
    g / (1.0 + (fc / f).powf(2.0 * slope))
}

fn parse_preamp_line(line: &str) -> Option<f64> {
    let colon = line.find(':')?;
    if !line[..colon].trim().eq_ignore_ascii_case("preamp") {
        return None;
    }
    let rhs = line[colon + 1..].trim();
    let lower = rhs.to_ascii_lowercase();
    let num_part = lower.strip_suffix("db")?.trim();
    num_part.parse::<f64>().ok()
}

fn parse_filter_line(line: &str) -> Option<(FilterKind, f64, f64, f64)> {
    let colon = line.find(':')?;
    let lhs = line[..colon].trim();
    let mut lhs_parts = lhs.split_whitespace();
    if !lhs_parts.next()?.eq_ignore_ascii_case("filter") {
        return None;
    }
    let _idx: u32 = lhs_parts.next()?.parse().ok()?;

    // Formato esperado: ON <PK|LSC|HSC> Fc <hz> Hz Gain <db> dB Q <q>
    let tokens: Vec<&str> = line[colon + 1..].split_whitespace().collect();
    if tokens.len() < 9 || !tokens[0].eq_ignore_ascii_case("on") {
        return None;
    }

    let kind = match tokens[1].to_ascii_uppercase().as_str() {
        "PK" => FilterKind::Pk,
        "LSC" => FilterKind::Lsc,
        "HSC" => FilterKind::Hsc,
        _ => return None,
    };

    let mut fc: Option<f64> = None;
    let mut gain: Option<f64> = None;
    let mut q_val: Option<f64> = None;

    let mut i = 2;
    while i < tokens.len() {
        let tok = tokens[i];
        if tok.eq_ignore_ascii_case("fc") && i + 1 < tokens.len() {
            let clean = tokens[i + 1].trim_end_matches(|c: char| c.is_alphabetic());
            fc = clean.parse::<f64>().ok();
            i += 2;
        } else if tok.eq_ignore_ascii_case("gain") && i + 1 < tokens.len() {
            let clean = tokens[i + 1].trim_end_matches(|c: char| c.is_alphabetic());
            gain = clean.parse::<f64>().ok();
            i += 2;
        } else if tok.eq_ignore_ascii_case("q") && i + 1 < tokens.len() {
            q_val = tokens[i + 1].parse::<f64>().ok();
            i += 2;
        } else {
            i += 1;
        }
    }

    Some((kind, fc?, gain?, q_val?))
}

pub fn parse_autoeq_parametric(text: &str, target_freqs: &[f64]) -> (Vec<f64>, f64) {
    let mut preamp_db = 0.0;
    let mut filters: Vec<(FilterKind, f64, f64, f64)> = Vec::new();

    for raw in text.lines() {
        let trimmed = raw.trim();
        if trimmed.is_empty() {
            continue;
        }
        if let Some(p) = parse_preamp_line(trimmed) {
            preamp_db = p;
            continue;
        }
        if let Some(flt) = parse_filter_line(trimmed) {
            filters.push(flt);
        }
    }

    let mut gains = Vec::with_capacity(target_freqs.len());
    for &f in target_freqs {
        let mut total = 0.0;
        for &(kind, fc, gain, q) in &filters {
            total += match kind {
                FilterKind::Pk => eval_pk(f, fc, gain, q),
                FilterKind::Lsc => eval_lsc(f, fc, gain, q),
                FilterKind::Hsc => eval_hsc(f, fc, gain, q),
            };
        }
        gains.push(round2(total));
    }

    (gains, preamp_db)
}

// ─── ReplayGain & Spectrum Parser ────────────────────────────────────────────

pub fn compute_replaygain_volume(
    base_volume: f64,
    mode: &str,
    track_gain: f64,
    album_gain: f64,
) -> f64 {
    let clamped_vol = base_volume.clamp(0.0, 1.0);
    let gain_db = match mode {
        "track" => track_gain,
        "album" => {
            if album_gain.abs() > 1e-9 {
                album_gain
            } else {
                track_gain
            }
        }
        _ => 0.0,
    };

    let factor = if gain_db.abs() > 1e-9 {
        10.0_f64.powf(gain_db / 20.0)
    } else {
        1.0
    };
    clamped_vol * factor
}

pub fn parse_spectrum_structure(struct_str: &str) -> Vec<f64> {
    let Some(mag_idx) = struct_str.find("magnitude=") else {
        return Vec::new();
    };
    let after = &struct_str[mag_idx + "magnitude=".len()..];

    if let Some(open_brace) = after.find('{') {
        if let Some(rel_close) = after[open_brace + 1..].find('}') {
            let inside = &after[open_brace + 1..open_brace + 1 + rel_close];
            let mut out = Vec::with_capacity(64);
            for part in inside.split(',') {
                let token = part
                    .trim()
                    .trim_start_matches("(float)")
                    .trim_start_matches("(double)")
                    .trim();
                if let Ok(v) = token.parse::<f64>() {
                    out.push(v);
                }
            }
            return out;
        }
    }

    if let Some(rest) = after.strip_prefix("(float)") {
        let num_str: String = rest
            .chars()
            .take_while(|c| c.is_ascii_digit() || *c == '-' || *c == '.')
            .collect();
        if let Ok(v) = num_str.parse::<f64>() {
            return vec![v];
        }
    }

    Vec::new()
}

// ─── Native Queue Manager ────────────────────────────────────────────────────

fn find_py_index(py: Python<'_>, list: &[PyObject], target: &Bound<'_, PyAny>) -> PyResult<Option<usize>> {
    for (idx, item) in list.iter().enumerate() {
        if item.bind(py).eq(target)? {
            return Ok(Some(idx));
        }
    }
    Ok(None)
}

#[pyclass]
pub struct RustQueueManager {
    queue: Vec<PyObject>,
    original_queue: Vec<PyObject>,
    current_index: isize,
    repeat_mode: String,
    shuffle: bool,
}

#[pymethods]
impl RustQueueManager {
    #[new]
    pub fn new() -> Self {
        Self {
            queue: Vec::new(),
            original_queue: Vec::new(),
            current_index: -1,
            repeat_mode: "none".to_string(),
            shuffle: false,
        }
    }

    #[getter]
    pub fn get_queue(&self, py: Python<'_>) -> Vec<PyObject> {
        self.queue.iter().map(|o| o.clone_ref(py)).collect()
    }

    #[getter]
    pub fn get_original_queue(&self, py: Python<'_>) -> Vec<PyObject> {
        self.original_queue.iter().map(|o| o.clone_ref(py)).collect()
    }

    #[getter]
    pub fn get_current_index(&self) -> isize {
        self.current_index
    }

    #[setter]
    pub fn set_current_index(&mut self, index: isize) {
        self.current_index = index;
    }

    #[getter]
    pub fn get_repeat_mode(&self) -> String {
        self.repeat_mode.clone()
    }

    #[setter]
    pub fn set_repeat_mode(&mut self, mode: &str) {
        self.repeat_mode = mode.to_string();
    }

    #[getter]
    pub fn get_shuffle(&self) -> bool {
        self.shuffle
    }

    #[setter]
    pub fn set_shuffle(&mut self, enabled: bool) {
        self.shuffle = enabled;
    }

    pub fn get_current_song(&self, py: Python<'_>) -> Option<PyObject> {
        if self.current_index >= 0 && (self.current_index as usize) < self.queue.len() {
            Some(self.queue[self.current_index as usize].clone_ref(py))
        } else {
            None
        }
    }

    #[pyo3(signature = (songs, start_index = 0))]
    pub fn set_queue(
        &mut self,
        py: Python<'_>,
        songs: Vec<PyObject>,
        start_index: isize,
    ) -> Option<PyObject> {
        self.original_queue = songs.iter().map(|o| o.clone_ref(py)).collect();

        if self.shuffle {
            let mut shuffled = songs;
            if !shuffled.is_empty() && start_index >= 0 && (start_index as usize) < shuffled.len() {
                let current_song = shuffled.remove(start_index as usize);
                let mut rng = thread_rng();
                shuffled.shuffle(&mut rng);
                shuffled.insert(0, current_song);
                self.queue = shuffled;
                self.current_index = 0;
            } else {
                let is_empty = shuffled.is_empty();
                self.queue = shuffled;
                self.current_index = if is_empty { -1 } else { start_index };
            }
        } else {
            let is_empty = songs.is_empty();
            self.queue = songs;
            self.current_index = if is_empty { -1 } else { start_index };
        }

        self.get_current_song(py)
    }

    pub fn play_index(&mut self, py: Python<'_>, index: isize) -> Option<PyObject> {
        if index >= 0 && (index as usize) < self.queue.len() {
            self.current_index = index;
            Some(self.queue[index as usize].clone_ref(py))
        } else {
            None
        }
    }

    pub fn add_to_queue(&mut self, py: Python<'_>, song: PyObject) {
        self.original_queue.push(song.clone_ref(py));
        self.queue.push(song);
        if self.current_index < 0 {
            self.current_index = 0;
        }
    }

    #[pyo3(signature = (song, current_song = None))]
    pub fn play_next(
        &mut self,
        py: Python<'_>,
        song: PyObject,
        current_song: Option<PyObject>,
    ) -> PyResult<()> {
        if self.queue.is_empty() {
            self.add_to_queue(py, song);
            return Ok(());
        }

        let insert_idx = ((self.current_index + 1).max(0) as usize).min(self.queue.len());
        self.queue.insert(insert_idx, song.clone_ref(py));

        if let Some(ref cur) = current_song {
            if let Some(orig_pos) = find_py_index(py, &self.original_queue, cur.bind(py))? {
                let orig_insert = (orig_pos + 1).min(self.original_queue.len());
                self.original_queue.insert(orig_insert, song);
                return Ok(());
            }
        }

        let fallback_idx = insert_idx.min(self.original_queue.len());
        self.original_queue.insert(fallback_idx, song);
        Ok(())
    }

    #[pyo3(signature = (songs, current_song = None))]
    pub fn reorder_queue(
        &mut self,
        py: Python<'_>,
        songs: Vec<PyObject>,
        current_song: Option<PyObject>,
    ) -> PyResult<()> {
        if !self.shuffle {
            self.original_queue = songs.iter().map(|o| o.clone_ref(py)).collect();
        }
        self.queue = songs;

        if let Some(ref cur) = current_song {
            if let Some(pos) = find_py_index(py, &self.queue, cur.bind(py))? {
                self.current_index = pos as isize;
                return Ok(());
            }
        }
        self.current_index = -1;
        Ok(())
    }

    pub fn remove_from_queue(&mut self, py: Python<'_>, index: isize) -> PyResult<()> {
        if index >= 0 && (index as usize) < self.queue.len() {
            let u_idx = index as usize;
            let removed = self.queue.remove(u_idx);
            if let Some(orig_pos) = find_py_index(py, &self.original_queue, removed.bind(py))? {
                self.original_queue.remove(orig_pos);
            }
            if index <= self.current_index {
                self.current_index = (self.current_index - 1).max(-1);
            }
        }
        Ok(())
    }

    pub fn clear_queue(&mut self) {
        self.queue.clear();
        self.original_queue.clear();
        self.current_index = -1;
    }

    #[pyo3(signature = (current_song = None))]
    pub fn toggle_shuffle(
        &mut self,
        py: Python<'_>,
        current_song: Option<PyObject>,
    ) -> PyResult<()> {
        self.shuffle = !self.shuffle;
        if self.queue.is_empty() {
            return Ok(());
        }

        if self.shuffle {
            if self.original_queue.is_empty() {
                self.original_queue = self.queue.iter().map(|o| o.clone_ref(py)).collect();
            }
            let mut shuffled: Vec<PyObject> = self.queue.iter().map(|o| o.clone_ref(py)).collect();
            let mut rng = thread_rng();

            if let Some(ref cur) = current_song {
                if let Some(pos) = find_py_index(py, &shuffled, cur.bind(py))? {
                    let pinned = shuffled.remove(pos);
                    shuffled.shuffle(&mut rng);
                    shuffled.insert(0, pinned);
                    self.current_index = 0;
                    self.queue = shuffled;
                    return Ok(());
                }
            }

            shuffled.shuffle(&mut rng);
            self.current_index = if shuffled.is_empty() { -1 } else { 0 };
            self.queue = shuffled;
        } else if !self.original_queue.is_empty() {
            self.queue = self.original_queue.iter().map(|o| o.clone_ref(py)).collect();
            if let Some(ref cur) = current_song {
                if let Some(pos) = find_py_index(py, &self.queue, cur.bind(py))? {
                    self.current_index = pos as isize;
                    return Ok(());
                }
            }
            self.current_index = 0;
        }
        Ok(())
    }

    pub fn get_next_index(&self) -> isize {
        if self.queue.is_empty() {
            return -1;
        }
        let next_idx = self.current_index + 1;
        if next_idx >= self.queue.len() as isize {
            if self.repeat_mode == "all" {
                0
            } else {
                -1
            }
        } else {
            next_idx
        }
    }

    pub fn get_previous_index(&self) -> isize {
        if self.queue.is_empty() {
            return -1;
        }
        let prev_idx = self.current_index - 1;
        if prev_idx < 0 {
            if self.repeat_mode == "all" {
                (self.queue.len() as isize) - 1
            } else {
                0
            }
        } else {
            prev_idx
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_autoeq_parser() {
        let sample = "Preamp: -5.4 dB\nFilter 1: ON LSC Fc 105 Hz Gain 5.5 dB Q 0.70\nFilter 2: ON PK Fc 3200 Hz Gain -3.2 dB Q 2.1";
        let (gains, preamp) = parse_autoeq_parametric(sample, FREQS_10);
        assert!((preamp - (-5.4)).abs() < 1e-6);
        assert_eq!(gains.len(), 10);
        assert!(gains[0] > 3.0);
    }

    #[test]
    fn test_spectrum_parser() {
        let s = "spectrum, magnitude=(float){ -12.5, -30.0, -75.0 };";
        assert_eq!(parse_spectrum_structure(s), vec![-12.5, -30.0, -75.0]);
    }
}
