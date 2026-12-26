use std::collections::HashMap;
use std::fs;
use std::path::Path;

use image::imageops::FilterType;

const DEFAULT_RGB: (u8, u8, u8) = (29, 185, 84);
const MIN_FILE_SIZE: u64 = 100;
const MAX_FILE_SIZE: u64 = 50 * 1024 * 1024;

pub fn rgb_to_hex(r: u8, g: u8, b: u8) -> String {
    format!("#{:02x}{:02x}{:02x}", r, g, b)
}

pub fn luminance(r: u8, g: u8, b: u8) -> f64 {
    0.299 * (r as f64) + 0.587 * (g as f64) + 0.114 * (b as f64)
}

pub fn is_light_color(r: u8, g: u8, b: u8) -> bool {
    luminance(r, g, b) > 128.0
}

pub fn extract_dominant_colors(
    image_path: &Path,
    num_colors: usize,
    sample_size: u32,
) -> Vec<(u8, u8, u8)> {
    if num_colors == 0 || sample_size == 0 || !image_path.exists() {
        return vec![DEFAULT_RGB];
    }

    let meta = match fs::metadata(image_path) {
        Ok(m) => m,
        Err(_) => return vec![DEFAULT_RGB],
    };
    if meta.len() < MIN_FILE_SIZE || meta.len() > MAX_FILE_SIZE {
        return vec![DEFAULT_RGB];
    }

    let img = match image::open(image_path) {
        Ok(i) => i,
        Err(_) => return vec![DEFAULT_RGB],
    };

    if img.width() == 0 || img.height() == 0 {
        return vec![DEFAULT_RGB];
    }

    let scaled = img
        .resize_exact(sample_size, sample_size, FilterType::Triangle)
        .to_rgb8();

    let mut color_weights: HashMap<(u8, u8, u8), f64> = HashMap::new();

    for pixel in scaled.pixels() {
        let [r, g, b] = pixel.0;
        let rq = (r / 16) * 16;
        let gq = (g / 16) * 16;
        let bq = (b / 16) * 16;

        let max_c = r.max(g).max(b);
        let min_c = r.min(g).min(b);
        let vibrancy = (max_c - min_c) as f64;

        let weight = if max_c < 45 || min_c > 210 {
            0.1
        } else {
            vibrancy + 1.0
        };

        *color_weights.entry((rq, gq, bq)).or_insert(0.0) += weight;
    }

    if color_weights.is_empty() {
        return vec![DEFAULT_RGB];
    }

    let mut ranked: Vec<((u8, u8, u8), f64)> = color_weights.into_iter().collect();
    ranked.sort_by(|a, b| {
        b.1.partial_cmp(&a.1)
            .unwrap_or(std::cmp::Ordering::Equal)
            .then_with(|| a.0.cmp(&b.0))
    });

    ranked
        .into_iter()
        .take(num_colors)
        .map(|(rgb, _)| rgb)
        .collect()
}

pub fn get_theme_colors_from_art(art_path: Option<&Path>) -> (String, String, String) {
    let mut bg_hex = "#1DB954".to_string();
    let mut accent_hex = "#1ED760".to_string();
    let mut fg_hex = "#000000".to_string();

    let path = match art_path {
        Some(p) if p.exists() => p,
        _ => return (bg_hex, accent_hex, fg_hex),
    };

    let colors = extract_dominant_colors(path, 3, 64);
    if let Some(&(r, g, b)) = colors.first() {
        bg_hex = rgb_to_hex(r, g, b);
        fg_hex = if is_light_color(r, g, b) {
            "#000000".to_string()
        } else {
            "#ffffff".to_string()
        };

        let mut accent_rgb: Option<(u8, u8, u8)> = None;
        for &(cr, cg, cb) in colors.iter().skip(1) {
            let dist = (r as i32 - cr as i32).abs()
                + (g as i32 - cg as i32).abs()
                + (b as i32 - cb as i32).abs();
            if dist > 60 {
                accent_rgb = Some((cr, cg, cb));
                break;
            }
        }

        if accent_rgb.is_none() && colors.len() >= 2 {
            accent_rgb = Some(colors[1]);
        }

        let (mut ar, mut ag, mut ab) = accent_rgb.unwrap_or((
            r.saturating_add(40),
            g.saturating_add(40),
            b.saturating_add(40),
        ));

        if luminance(ar, ag, ab) > 210.0 {
            ar = ((ar as f64) * 0.75) as u8;
            ag = ((ag as f64) * 0.75) as u8;
            ab = ((ab as f64) * 0.75) as u8;
        }

        accent_hex = rgb_to_hex(ar, ag, ab);
    }

    (bg_hex, accent_hex, fg_hex)
}
