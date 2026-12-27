//! Motor DSP de 64 bits para ecualización gráfica (3/5/10/15/31 bandas ISO),
//! ecualización paramétrica (PK, LSC, HSC con Fc, Gain, Q arbitrarios),
//! controles de tono (Bajo / Agudos), Auto-Headroom exacto por transferencia compleja
//! y síntesis de etapas nativas para `equalizer-nbands` + dinámica.

use std::f64::consts::PI;

pub const GAIN_MIN: f64 = -24.0;
pub const GAIN_MAX: f64 = 24.0;
const GST_STAGE_MAX_GAIN: f64 = 12.0;
const SAMPLE_RATE: f64 = 48_000.0;

pub const FREQS_3: &[f64] = &[250.0, 1000.0, 4000.0];
pub const FREQS_5: &[f64] = &[63.0, 250.0, 1000.0, 4000.0, 16000.0];
pub const FREQS_10: &[f64] = &[
    31.0, 63.0, 125.0, 250.0, 500.0, 1000.0, 2000.0, 4000.0, 8000.0, 16000.0,
];
pub const FREQS_15: &[f64] = &[
    25.0, 40.0, 63.0, 100.0, 160.0, 250.0, 400.0, 630.0, 1000.0, 1600.0, 2500.0, 4000.0, 6300.0,
    10000.0, 16000.0,
];
pub const FREQS_31: &[f64] = &[
    20.0, 25.0, 31.5, 40.0, 50.0, 63.0, 80.0, 100.0, 125.0, 160.0, 200.0, 250.0, 315.0, 400.0,
    500.0, 630.0, 800.0, 1000.0, 1250.0, 1600.0, 2000.0, 2500.0, 3150.0, 4000.0, 5000.0, 6300.0,
    8000.0, 10000.0, 12500.0, 16000.0, 20000.0,
];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum BiquadKind {
    Peak = 0,
    LowShelf = 1,
    HighShelf = 2,
}

impl BiquadKind {
    pub fn from_str(s: &str) -> Self {
        match s.trim().to_ascii_uppercase().as_str() {
            "LSC" | "LOWSHELF" | "LOW-SHELF" | "LOW_SHELF" => Self::LowShelf,
            "HSC" | "HIGHSHELF" | "HIGH-SHELF" | "HIGH_SHELF" => Self::HighShelf,
            _ => Self::Peak,
        }
    }

    pub fn as_code(self) -> i32 {
        self as i32
    }
}

#[derive(Debug, Clone)]
pub struct ParametricBand {
    pub enabled: bool,
    pub kind: BiquadKind,
    pub freq_hz: f64,
    pub gain_db: f64,
    pub q: f64,
}

#[derive(Debug, Clone, Copy)]
pub struct BiquadCoeffs {
    pub b0: f64,
    pub b1: f64,
    pub b2: f64,
    pub a1: f64,
    pub a2: f64,
}

impl BiquadCoeffs {
    pub fn identity() -> Self {
        Self {
            b0: 1.0,
            b1: 0.0,
            b2: 0.0,
            a1: 0.0,
            a2: 0.0,
        }
    }

    /// Robert Bristow-Johnson (RBJ) Audio EQ Cookbook 64-bit coefficients.
    pub fn design(kind: BiquadKind, freq_hz: f64, gain_db: f64, q: f64, fs: f64) -> Self {
        if gain_db.abs() < 1e-6 {
            return Self::identity();
        }
        let fc = freq_hz.clamp(16.0, fs * 0.48);
        let q_safe = q.clamp(0.1, 24.0);
        let a = 10.0_f64.powf(gain_db / 40.0);
        let w0 = 2.0 * PI * fc / fs;
        let cos_w0 = w0.cos();
        let sin_w0 = w0.sin();

        match kind {
            BiquadKind::Peak => {
                let alpha = sin_w0 / (2.0 * q_safe);
                let b0 = 1.0 + alpha * a;
                let b1 = -2.0 * cos_w0;
                let b2 = 1.0 - alpha * a;
                let a0 = 1.0 + alpha / a;
                let a1 = -2.0 * cos_w0;
                let a2 = 1.0 - alpha / a;
                Self {
                    b0: b0 / a0,
                    b1: b1 / a0,
                    b2: b2 / a0,
                    a1: a1 / a0,
                    a2: a2 / a0,
                }
            }
            BiquadKind::LowShelf => {
                let alpha = sin_w0 / 2.0 * ((a + 1.0 / a) * (1.0 / q_safe - 1.0) + 2.0).max(0.01).sqrt();
                let two_sqrt_a_alpha = 2.0 * a.sqrt() * alpha;
                let b0 = a * ((a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha);
                let b1 = 2.0 * a * ((a - 1.0) - (a + 1.0) * cos_w0);
                let b2 = a * ((a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha);
                let a0 = (a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha;
                let a1 = -2.0 * ((a - 1.0) + (a + 1.0) * cos_w0);
                let a2 = (a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha;
                Self {
                    b0: b0 / a0,
                    b1: b1 / a0,
                    b2: b2 / a0,
                    a1: a1 / a0,
                    a2: a2 / a0,
                }
            }
            BiquadKind::HighShelf => {
                let alpha = sin_w0 / 2.0 * ((a + 1.0 / a) * (1.0 / q_safe - 1.0) + 2.0).max(0.01).sqrt();
                let two_sqrt_a_alpha = 2.0 * a.sqrt() * alpha;
                let b0 = a * ((a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha);
                let b1 = -2.0 * a * ((a - 1.0) + (a + 1.0) * cos_w0);
                let b2 = a * ((a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha);
                let a0 = (a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha;
                let a1 = 2.0 * ((a - 1.0) - (a + 1.0) * cos_w0);
                let a2 = (a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha;
                Self {
                    b0: b0 / a0,
                    b1: b1 / a0,
                    b2: b2 / a0,
                    a1: a1 / a0,
                    a2: a2 / a0,
                }
            }
        }
    }

    /// Magnitud compleja `|H(e^{jw})|` evaluada exactamente en `freq_hz`.
    #[inline]
    pub fn magnitude_at(&self, freq_hz: f64, fs: f64) -> f64 {
        let w = 2.0 * PI * freq_hz.clamp(10.0, fs * 0.495) / fs;
        let z1_re = w.cos();
        let z1_im = -w.sin();
        let z2_re = (2.0 * w).cos();
        let z2_im = -(2.0 * w).sin();

        let num_re = self.b0 + self.b1 * z1_re + self.b2 * z2_re;
        let num_im = self.b1 * z1_im + self.b2 * z2_im;

        let den_re = 1.0 + self.a1 * z1_re + self.a2 * z2_re;
        let den_im = self.a1 * z1_im + self.a2 * z2_im;

        let num_mag2 = num_re * num_re + num_im * num_im;
        let den_mag2 = (den_re * den_re + den_im * den_im).max(1e-18);
        (num_mag2 / den_mag2).sqrt()
    }
}

pub fn freqs_for_graphic_mode(n_bands: usize) -> &'static [f64] {
    match n_bands {
        3 => FREQS_3,
        5 => FREQS_5,
        15 => FREQS_15,
        31 => FREQS_31,
        _ => FREQS_10,
    }
}

/// Factor Q óptimo para cada densidad ISO de ecualizador gráfico
/// (evita valles excesivos o solapamiento exagerado entre bandas adyacentes).
pub fn default_q_for_graphic_mode(n_bands: usize) -> f64 {
    match n_bands {
        3 => 0.75,
        5 => 1.00,
        10 => 1.41, // 1 octava
        15 => 2.14, // 2/3 octava
        31 => 4.31, // 1/3 octava estándar ISO
        _ => 1.41,
    }
}

/// Convierte factor Q y frecuencia central a ancho de banda en Hz para `equalizer-nbands`.
pub fn q_to_bandwidth_hz(freq_hz: f64, q: f64) -> f64 {
    let q_safe = q.clamp(0.1, 24.0);
    (freq_hz / q_safe).clamp(5.0, 24_000.0)
}

#[derive(Debug, Clone)]
pub struct GstEqStage {
    pub freq_hz: f64,
    pub bandwidth_hz: f64,
    pub gain_db: f64,
    pub band_type: i32,
}

#[derive(Debug, Clone)]
pub struct DspSnapshot {
    pub stages: Vec<GstEqStage>,
    pub effective_preamp_db: f64,
    pub headroom_reduction_db: f64,
    pub linear_preamp: f64,
    pub balance: f64,
    pub peak_limiter_enabled: bool,
    pub compressor_threshold: f64,
    pub compressor_ratio: f64,
    pub curve_points: Vec<(f64, f64)>,
    pub node_points: Vec<(f64, f64)>,
}

pub fn build_active_filter_bank(
    eq_mode: &str,
    graphic_n_bands: usize,
    graphic_gains: &[f64],
    parametric_bands: &[ParametricBand],
    bass_db: f64,
    treble_db: f64,
) -> (Vec<ParametricBand>, Vec<f64>) {
    let mut filters: Vec<ParametricBand> = Vec::new();
    let mut node_freqs: Vec<f64> = Vec::new();

    if eq_mode.eq_ignore_ascii_case("parametric") {
        for b in parametric_bands {
            let fc = b.freq_hz.clamp(10.0, 22_000.0);
            if b.enabled {
                node_freqs.push(fc);
            }
            filters.push(ParametricBand {
                enabled: b.enabled,
                kind: b.kind,
                freq_hz: fc,
                gain_db: b.gain_db.clamp(GAIN_MIN, GAIN_MAX),
                q: b.q.clamp(0.05, 30.0),
            });
        }
    } else {
        let freqs = freqs_for_graphic_mode(graphic_n_bands);
        let q = default_q_for_graphic_mode(graphic_n_bands);
        for (i, &fc) in freqs.iter().enumerate() {
            let g = graphic_gains.get(i).copied().unwrap_or(0.0).clamp(GAIN_MIN, GAIN_MAX);
            node_freqs.push(fc);
            filters.push(ParametricBand {
                enabled: true,
                kind: BiquadKind::Peak,
                freq_hz: fc,
                gain_db: g,
                q,
            });
        }
    }

    // Controles dedicados de Tono (Bajo @ 95 Hz low-shelf y Agudos @ 8500 Hz high-shelf)
    let bass_clamped = bass_db.clamp(-12.0, 12.0);
    if bass_clamped.abs() >= 0.05 {
        filters.push(ParametricBand {
            enabled: true,
            kind: BiquadKind::LowShelf,
            freq_hz: 95.0,
            gain_db: bass_clamped,
            q: 0.707,
        });
    }

    let treble_clamped = treble_db.clamp(-12.0, 12.0);
    if treble_clamped.abs() >= 0.05 {
        filters.push(ParametricBand {
            enabled: true,
            kind: BiquadKind::HighShelf,
            freq_hz: 8500.0,
            gain_db: treble_clamped,
            q: 0.707,
        });
    }

    (filters, node_freqs)
}

pub fn cascade_gain_db_at(biquads: &[BiquadCoeffs], freq_hz: f64) -> f64 {
    let mut mag = 1.0_f64;
    for bq in biquads {
        mag *= bq.magnitude_at(freq_hz, SAMPLE_RATE);
    }
    20.0 * mag.max(1e-9).log10()
}

pub fn synthesize_dsp_snapshot(
    enabled: bool,
    eq_mode: &str,
    graphic_n_bands: usize,
    graphic_gains: &[f64],
    parametric_bands: &[ParametricBand],
    preamp_db: f64,
    bass_db: f64,
    treble_db: f64,
    balance: f64,
    auto_headroom: bool,
    peak_limiter: bool,
    compressor: bool,
    curve_samples: usize,
) -> DspSnapshot {
    let (filters, node_freqs) = build_active_filter_bank(
        eq_mode,
        graphic_n_bands,
        graphic_gains,
        parametric_bands,
        bass_db,
        treble_db,
    );

    let active_biquads: Vec<BiquadCoeffs> = if enabled {
        filters
            .iter()
            .filter(|f| f.enabled && f.gain_db.abs() >= 0.01)
            .map(|f| BiquadCoeffs::design(f.kind, f.freq_hz, f.gain_db, f.q, SAMPLE_RATE))
            .collect()
    } else {
        Vec::new()
    };

    // Muestreo logarítmico 20 Hz .. 20 kHz para curva acústica real y cálculo de Auto-Headroom
    let n_pts = curve_samples.clamp(64, 512);
    let mut raw_curve: Vec<(f64, f64)> = Vec::with_capacity(n_pts + 1);
    let mut max_boost_db = 0.0_f64;

    for k in 0..=n_pts {
        let t = (k as f64) / (n_pts as f64);
        let freq = 20.0 * (1000.0_f64).powf(t); // 20 * (20000/20)^t
        let db = if enabled {
            cascade_gain_db_at(&active_biquads, freq)
        } else {
            0.0
        };
        if db > max_boost_db {
            max_boost_db = db;
        }
        raw_curve.push((freq, db));
    }

    let clamped_preamp = preamp_db.clamp(GAIN_MIN, GAIN_MAX);
    let headroom_reduction_db = if enabled && auto_headroom {
        let raw_peak = max_boost_db + clamped_preamp.max(0.0);
        let safety = if peak_limiter { 0.5 } else { 0.2 };
        if raw_peak > 0.0 {
            raw_peak + safety
        } else {
            0.0
        }
    } else {
        0.0
    };

    let effective_preamp_db = if enabled {
        (clamped_preamp - headroom_reduction_db).clamp(-36.0, 15.0)
    } else {
        0.0
    };

    let linear_preamp = if enabled {
        let ceiling_offset = if peak_limiter && effective_preamp_db > -0.5 && max_boost_db > 0.1 {
            0.0
        } else {
            0.0
        };
        10.0_f64.powf((effective_preamp_db + ceiling_offset) / 20.0)
    } else {
        1.0
    };

    // La curva muestra la respuesta acústica real de los filtros centrada en 0 dB
    // (sin hundir toda la gráfica por la atenuación del Auto-Headroom)
    let curve_points: Vec<(f64, f64)> = raw_curve;

    let node_points: Vec<(f64, f64)> = node_freqs
        .into_iter()
        .map(|fc| {
            let g = if enabled {
                cascade_gain_db_at(&active_biquads, fc)
            } else {
                0.0
            };
            (fc, g)
        })
        .collect();

    // Construir etapas para `equalizer-nbands` (si una banda supera +12 dB, se divide en 2 etapas en cascada)
    let mut stages: Vec<GstEqStage> = Vec::new();
    if enabled {
        for f in filters.iter().filter(|f| f.enabled) {
            let bw = q_to_bandwidth_hz(f.freq_hz, f.q);
            if f.gain_db > GST_STAGE_MAX_GAIN {
                let half = (f.gain_db * 0.5).clamp(GAIN_MIN, GST_STAGE_MAX_GAIN);
                stages.push(GstEqStage {
                    freq_hz: f.freq_hz,
                    bandwidth_hz: bw,
                    gain_db: half,
                    band_type: f.kind.as_code(),
                });
                stages.push(GstEqStage {
                    freq_hz: f.freq_hz,
                    bandwidth_hz: bw,
                    gain_db: half,
                    band_type: f.kind.as_code(),
                });
            } else {
                stages.push(GstEqStage {
                    freq_hz: f.freq_hz,
                    bandwidth_hz: bw,
                    gain_db: f.gain_db.clamp(GAIN_MIN, GST_STAGE_MAX_GAIN),
                    band_type: f.kind.as_code(),
                });
            }
        }
    }

    if stages.is_empty() {
        stages.push(GstEqStage {
            freq_hz: 1000.0,
            bandwidth_hz: 700.0,
            gain_db: 0.0,
            band_type: BiquadKind::Peak.as_code(),
        });
    }

    let (compressor_threshold, compressor_ratio) = if enabled && compressor {
        (0.25, 0.35) // -12 dBFS soft-knee ~2.85:1 compression
    } else {
        (1.0, 1.0) // bypass transparente
    };

    DspSnapshot {
        stages,
        effective_preamp_db,
        headroom_reduction_db,
        linear_preamp,
        balance: if enabled { balance.clamp(-1.0, 1.0) } else { 0.0 },
        peak_limiter_enabled: enabled && peak_limiter,
        compressor_threshold,
        compressor_ratio,
        curve_points,
        node_points,
    }
}

/// Extrae la lista exacta de filtros paramétricos `(kind, freq_hz, gain_db, q)` y `preamp_db`
/// desde un archivo `ParametricEq.txt` de AutoEQ sin perder precisión.
pub fn extract_autoeq_parametric_filters(text: &str) -> (Vec<(String, f64, f64, f64)>, f64) {
    let mut preamp_db = 0.0;
    let mut out: Vec<(String, f64, f64, f64)> = Vec::new();

    for raw in text.lines() {
        let line = raw.trim();
        if line.is_empty() {
            continue;
        }
        if let Some(colon) = line.find(':') {
            let lhs = line[..colon].trim();
            let rhs = line[colon + 1..].trim();

            if lhs.eq_ignore_ascii_case("preamp") {
                if let Some(num) = rhs.to_ascii_lowercase().strip_suffix("db") {
                    if let Ok(p) = num.trim().replace(',', ".").parse::<f64>() {
                        preamp_db = p;
                    }
                }
                continue;
            }

            let mut lhs_parts = lhs.split_whitespace();
            if lhs_parts
                .next()
                .map(|w| w.eq_ignore_ascii_case("filter"))
                .unwrap_or(false)
            {
                let tokens: Vec<&str> = rhs.split_whitespace().collect();
                if tokens.len() >= 9 && tokens[0].eq_ignore_ascii_case("on") {
                    let kind_str = match tokens[1].to_ascii_uppercase().as_str() {
                        "LSC" => "LSC",
                        "HSC" => "HSC",
                        _ => "PK",
                    };
                    let mut fc = None;
                    let mut gain = None;
                    let mut q_val = None;
                    let mut i = 2;
                    while i < tokens.len() {
                        if tokens[i].eq_ignore_ascii_case("fc") && i + 1 < tokens.len() {
                            fc = tokens[i + 1]
                                .trim_end_matches(|c: char| c.is_alphabetic())
                                .parse::<f64>()
                                .ok();
                            i += 2;
                        } else if tokens[i].eq_ignore_ascii_case("gain") && i + 1 < tokens.len() {
                            gain = tokens[i + 1]
                                .trim_end_matches(|c: char| c.is_alphabetic())
                                .parse::<f64>()
                                .ok();
                            i += 2;
                        } else if tokens[i].eq_ignore_ascii_case("q") && i + 1 < tokens.len() {
                            q_val = tokens[i + 1].parse::<f64>().ok();
                            i += 2;
                        } else {
                            i += 1;
                        }
                    }
                    if let (Some(f), Some(g), Some(q)) = (fc, gain, q_val) {
                        out.push((kind_str.to_string(), f, g, q));
                    }
                }
            }
        } else {
            // Soporte adicional para tablas copiadas directamente desde autoeq.app:
            // Ej: "Low shelf   105   0.70   -0.4" o "Peaking 146 0.42 -5.2"
            let lower = line.to_ascii_lowercase();
            let (kind_opt, rest) = if let Some(r) = lower.strip_prefix("low shelf") {
                (Some("LSC"), &line[line.len() - r.len()..])
            } else if let Some(r) = lower.strip_prefix("low-shelf") {
                (Some("LSC"), &line[line.len() - r.len()..])
            } else if let Some(r) = lower.strip_prefix("high shelf") {
                (Some("HSC"), &line[line.len() - r.len()..])
            } else if let Some(r) = lower.strip_prefix("high-shelf") {
                (Some("HSC"), &line[line.len() - r.len()..])
            } else if let Some(r) = lower.strip_prefix("peaking") {
                (Some("PK"), &line[line.len() - r.len()..])
            } else if let Some(r) = lower.strip_prefix("peak") {
                (Some("PK"), &line[line.len() - r.len()..])
            } else {
                (None, "")
            };

            if let Some(k_code) = kind_opt {
                let nums: Vec<f64> = rest
                    .split_whitespace()
                    .filter_map(|tok| {
                        tok.trim_end_matches(|c: char| c.is_alphabetic())
                            .replace(',', ".")
                            .parse::<f64>()
                            .ok()
                    })
                    .collect();
                if nums.len() >= 3 {
                    // Orden autoeq.app table: Frequency (Hz) | Q | Gain (dB)
                    out.push((k_code.to_string(), nums[0], nums[2], nums[1]));
                }
            }
        }
    }

    (out, preamp_db)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_biquad_peak_and_auto_headroom() {
        let snap = synthesize_dsp_snapshot(
            true,
            "graphic",
            31,
            &[
                6.0, 4.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
            ],
            &[],
            0.0,
            3.0,
            2.0,
            -0.25,
            true,
            true,
            true,
            128,
        );
        // 31 bandas gráficas + 2 shelves de tono = 33 etapas biquad reales
        assert_eq!(snap.stages.len(), 33);
        assert!(snap.headroom_reduction_db > 6.0);
        assert!(snap.effective_preamp_db < -6.0);
        assert!(snap.linear_preamp < 0.6);
        assert_eq!(snap.peak_limiter_enabled, true);
        assert!((snap.balance - (-0.25)).abs() < 1e-6);
    }

    #[test]
    fn test_parametric_autoeq_extraction() {
        let txt = "Preamp: -6.2 dB\nFilter 1: ON LSC Fc 105 Hz Gain 5.8 dB Q 0.71\nFilter 2: ON PK Fc 3450 Hz Gain -4.1 dB Q 2.35";
        let (filters, preamp) = extract_autoeq_parametric_filters(txt);
        assert_eq!(filters.len(), 2);
        assert_eq!(filters[0].0, "LSC");
        assert!((filters[1].1 - 3450.0).abs() < 1e-6);
        assert!((preamp - (-6.2)).abs() < 1e-6);
    }
}
