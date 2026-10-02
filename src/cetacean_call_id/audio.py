"""Audio decode, resample, denoise, normalize, pad/truncate."""
from __future__ import annotations

from math import gcd
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly, stft, istft


TARGET_SR_HZ = 22050
CLIP_SECONDS = 4.0


def load_audio_mono(path: str | Path) -> tuple[np.ndarray, int]:
    """Return (mono_float32_audio, sample_rate_hz)."""
    x, sr = sf.read(str(path), dtype="float32", always_2d=False)
    if x.ndim > 1:
        x = x.mean(axis=1)
    return x.astype(np.float32, copy=False), int(sr)


def resample(x: np.ndarray, src_sr: int, target_sr: int = TARGET_SR_HZ) -> np.ndarray:
    if src_sr == target_sr:
        return x.astype(np.float32, copy=False)
    g = gcd(src_sr, target_sr)
    up = target_sr // g
    down = src_sr // g
    return resample_poly(x, up, down).astype(np.float32, copy=False)


def normalize_peak(x: np.ndarray, eps: float = 1e-9) -> np.ndarray:
    peak = float(np.max(np.abs(x))) + eps
    if peak < 1e-6:
        return x.astype(np.float32, copy=False)
    return (x / peak).astype(np.float32, copy=False)


def pad_or_truncate(x: np.ndarray, length_samples: int) -> np.ndarray:
    n = int(x.shape[0])
    if n >= length_samples:
        return x[:length_samples].astype(np.float32, copy=False)
    pad = np.zeros(length_samples - n, dtype=np.float32)
    return np.concatenate([x, pad]).astype(np.float32, copy=False)


def light_denoise(x: np.ndarray, sr: int) -> np.ndarray:
    """Spectral subtraction using the lowest-energy frames as a noise estimate."""
    if x.size < 256:
        return x
    f, t, Z = stft(x, fs=sr, nperseg=512, noverlap=256)
    mag = np.abs(Z)
    phase = np.angle(Z)
    if mag.shape[1] >= 4:
        frame_energy = mag.sum(axis=0)
        idx = np.argsort(frame_energy)[: max(2, mag.shape[1] // 8)]
        noise = mag[:, idx].mean(axis=1, keepdims=True)
    else:
        noise = mag.min(axis=1, keepdims=True)
    mag_clean = np.maximum(mag - noise, 0.0)
    Z_clean = mag_clean * np.exp(1j * phase)
    _, x_clean = istft(Z_clean, fs=sr, nperseg=512, noverlap=256)
    n = min(len(x), len(x_clean))
    return x_clean[:n].astype(np.float32, copy=False)


def prep(
    x: np.ndarray,
    src_sr: int,
    *,
    target_sr: int = TARGET_SR_HZ,
    clip_seconds: float = CLIP_SECONDS,
    denoise: bool = True,
) -> tuple[np.ndarray, int]:
    """Resample → (optional) denoise → peak-normalize → pad/truncate."""
    x = resample(x, src_sr, target_sr)
    if denoise:
        x = light_denoise(x, target_sr)
    x = normalize_peak(x)
    x = pad_or_truncate(x, int(round(target_sr * clip_seconds)))
    return x, target_sr


def load_and_prep(
    path: str | Path,
    *,
    target_sr: int = TARGET_SR_HZ,
    clip_seconds: float = CLIP_SECONDS,
    denoise: bool = True,
) -> np.ndarray:
    x, sr = load_audio_mono(path)
    x, _ = prep(x, sr, target_sr=target_sr, clip_seconds=clip_seconds, denoise=denoise)
    return x


# ----------------------------------------------------------------------------
# Training-fold augmentation (Accuracy sprint 2026-05-17).
# These functions MUST only be called on training samples; the caller is
# responsible for excluding the validation/test fold.
# ----------------------------------------------------------------------------

def augment_time_shift(x: np.ndarray, shift_samples: int) -> np.ndarray:
    """Circular shift along time. Negative = left, positive = right."""
    if x.size == 0 or shift_samples == 0:
        return x.astype(np.float32, copy=False)
    return np.roll(x, int(shift_samples)).astype(np.float32, copy=False)


def augment_amplitude_scale(x: np.ndarray, scale: float) -> np.ndarray:
    return (x * float(scale)).astype(np.float32, copy=False)


def augment_add_noise(x: np.ndarray, snr_db: float, rng: np.random.Generator) -> np.ndarray:
    """Add Gaussian noise at the requested signal-to-noise ratio (dB)."""
    if x.size == 0:
        return x
    sig_power = float(np.mean(x ** 2)) + 1e-12
    snr_linear = 10.0 ** (snr_db / 10.0)
    noise_power = sig_power / snr_linear
    noise = rng.standard_normal(x.shape).astype(np.float32) * np.sqrt(noise_power)
    return (x + noise).astype(np.float32, copy=False)


def make_train_augmentations(
    x: np.ndarray,
    sr: int,
    *,
    seed: int = 20260515,
    n_extra: int = 2,
    shift_fraction: float = 0.05,
    amp_lo: float = 0.8,
    amp_hi: float = 1.1,
    snr_db: float = 20.0,
) -> list[np.ndarray]:
    """Return ``n_extra`` augmented copies of ``x`` (does NOT include the original).

    Deterministic given (seed, n_extra). The caller must ensure ``x`` belongs
    to the training fold; this function does not look at any split metadata.
    """
    if n_extra <= 0 or x.size == 0:
        return []
    rng = np.random.default_rng(seed)
    shift_bound = max(1, int(shift_fraction * x.size))
    out: list[np.ndarray] = []
    for _ in range(int(n_extra)):
        shift = int(rng.integers(-shift_bound, shift_bound + 1))
        amp = float(rng.uniform(amp_lo, amp_hi))
        snr = float(rng.uniform(snr_db - 4.0, snr_db + 4.0))
        y = augment_time_shift(x, shift)
        y = augment_amplitude_scale(y, amp)
        y = augment_add_noise(y, snr, rng)
        # Re-normalise to peak 1.0 so amplitude scaling does not compound with
        # downstream peak normalisation in `prep`.
        peak = float(np.max(np.abs(y))) + 1e-9
        if peak > 1.0:
            y = (y / peak).astype(np.float32, copy=False)
        out.append(y.astype(np.float32, copy=False))
    return out
