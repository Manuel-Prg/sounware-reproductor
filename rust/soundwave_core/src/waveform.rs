use std::fs::File;
use std::io::ErrorKind;
use std::path::Path;

use symphonia::core::audio::SampleBuffer;
use symphonia::core::codecs::{DecoderOptions, CODEC_TYPE_NULL};
use symphonia::core::errors::Error as SymphoniaError;
use symphonia::core::formats::FormatOptions;
use symphonia::core::io::MediaSourceStream;
use symphonia::core::meta::MetadataOptions;
use symphonia::core::probe::Hint;

const MINI_BLOCK_FRAMES: usize = 512;

pub fn generate_waveform_data(path: &Path, num_points: usize) -> Vec<f64> {
    if num_points == 0 || !path.exists() {
        return Vec::new();
    }

    let file = match File::open(path) {
        Ok(f) => f,
        Err(_) => return Vec::new(),
    };

    let mss = MediaSourceStream::new(Box::new(file), Default::default());
    let mut hint = Hint::new();
    if let Some(ext) = path.extension().and_then(|e| e.to_str()) {
        hint.with_extension(ext);
    }

    let probed = match symphonia::default::get_probe().format(
        &hint,
        mss,
        &FormatOptions::default(),
        &MetadataOptions::default(),
    ) {
        Ok(p) => p,
        Err(_) => return Vec::new(),
    };

    let mut format = probed.format;
    let track = match format
        .tracks()
        .iter()
        .find(|t| t.codec_params.codec != CODEC_TYPE_NULL)
    {
        Some(t) => t,
        None => return Vec::new(),
    };

    let track_id = track.id;
    let mut decoder = match symphonia::default::get_codecs()
        .make(&track.codec_params, &DecoderOptions::default())
    {
        Ok(d) => d,
        Err(_) => return Vec::new(),
    };

    // Guardamos solo picos por sub-bloque de 512 frames (~80 KB para una pista de 4 min)
    let mut block_peaks: Vec<f32> = Vec::with_capacity(4096);
    let mut current_peak: f32 = 0.0;
    let mut current_frames: usize = 0;
    let mut sample_buf: Option<SampleBuffer<f32>> = None;

    loop {
        let packet = match format.next_packet() {
            Ok(packet) => packet,
            Err(SymphoniaError::IoError(err)) if err.kind() == ErrorKind::UnexpectedEof => break,
            Err(SymphoniaError::ResetRequired) => {
                decoder.reset();
                continue;
            }
            Err(_) => break,
        };

        if packet.track_id() != track_id {
            continue;
        }

        match decoder.decode(&packet) {
            Ok(audio_buf) => {
                let frames = audio_buf.frames();
                if frames == 0 {
                    continue;
                }
                let spec = *audio_buf.spec();
                let capacity = audio_buf.capacity() as u64;

                let required_samples = audio_buf.capacity() * spec.channels.count();
                let needs_realloc = sample_buf
                    .as_ref()
                    .map_or(true, |b| b.capacity() < required_samples);
                if needs_realloc {
                    sample_buf = Some(SampleBuffer::<f32>::new(capacity, spec));
                }
                let buf = sample_buf.as_mut().unwrap();

                buf.copy_interleaved_ref(audio_buf);
                let channels = spec.channels.count().max(1);
                let samples = buf.samples();

                for frame_chunk in samples.chunks_exact(channels) {
                    let mono: f32 = frame_chunk.iter().copied().sum::<f32>() / (channels as f32);
                    let amp = mono.abs();
                    if amp > current_peak {
                        current_peak = amp;
                    }
                    current_frames += 1;
                    if current_frames >= MINI_BLOCK_FRAMES {
                        block_peaks.push(current_peak);
                        current_peak = 0.0;
                        current_frames = 0;
                    }
                }
            }
            Err(SymphoniaError::DecodeError(_)) => continue,
            Err(_) => break,
        }
    }

    if current_frames > 0 {
        block_peaks.push(current_peak);
    }

    if block_peaks.is_empty() {
        return Vec::new();
    }

    let total_blocks = block_peaks.len();
    let mut waveform = Vec::with_capacity(num_points);

    for i in 0..num_points {
        let start = i * total_blocks / num_points;
        let mut end = (i + 1) * total_blocks / num_points;
        if end <= start {
            end = (start + 1).min(total_blocks);
        }
        if start >= total_blocks {
            waveform.push(0.0);
            continue;
        }
        let peak = block_peaks[start..end]
            .iter()
            .copied()
            .fold(0.0_f32, f32::max);
        waveform.push(peak as f64);
    }

    let max_val = waveform.iter().copied().fold(0.0_f64, f64::max);
    if max_val > 0.0 {
        for val in &mut waveform {
            *val /= max_val;
        }
    } else {
        waveform.fill(0.0);
    }

    waveform
}
