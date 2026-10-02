"""Feature extraction: STFT/CWT spectrograms, classical MFCC + spectral stats."""
from __future__ import annotations

import numpy as np
import pywt
from scipy.fft import dct
from scipy.signal import stft as _stft


def stft_spectrogram(x: np.ndarray, sr: int, nperseg: int = 512, noverlap: int = 256, log: bool = True) -> np.ndarray:
    _, _, Z = _stft(x, fs=sr, nperseg=nperseg, noverlap=noverlap)
    mag = np.abs(Z).astype(np.float32, copy=False)
    return np.log1p(mag) if log else mag


def cwt_spectrogram(x: np.ndarray, sr: int, num_scales: int = 32, wavelet: str = "cmor1.5-1.0") -> np.ndarray:
    if x.size < 16:
        return np.zeros((num_scales, 1), dtype=np.float32)
    scales = np.geomspace(2.0, 64.0, num=num_scales)
    coefs, _ = pywt.cwt(x, scales, wavelet, sampling_period=1.0 / sr)
    return np.log1p(np.abs(coefs)).astype(np.float32, copy=False)


def _mel_filterbank(sr: int, n_fft: int, n_mels: int = 40, fmin: float = 50.0, fmax: float | None = None) -> np.ndarray:
    if fmax is None:
        fmax = sr / 2

    def hz_to_mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def mel_to_hz(m):
        return 700.0 * (10 ** (m / 2595.0) - 1.0)

    mel_pts = np.linspace(hz_to_mel(fmin), hz_to_mel(fmax), n_mels + 2)
    hz_pts = mel_to_hz(mel_pts)
    bin_pts = np.floor((n_fft + 1) * hz_pts / sr).astype(int)
    bin_pts = np.clip(bin_pts, 0, n_fft // 2)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for i in range(1, n_mels + 1):
        l, c, r = bin_pts[i - 1], bin_pts[i], bin_pts[i + 1]
        if c <= l:
            c = l + 1
        if r <= c:
            r = c + 1
        if r > n_fft // 2:
            r = n_fft // 2
        if c > r:
            continue
        fb[i - 1, l:c] = (np.arange(l, c) - l) / max(c - l, 1)
        fb[i - 1, c:r] = (r - np.arange(c, r)) / max(r - c, 1)
    return fb


def mfcc_features(
    x: np.ndarray,
    sr: int,
    n_mfcc: int = 13,
    nperseg: int = 512,
    noverlap: int = 256,
    n_mels: int = 40,
) -> np.ndarray:
    _, _, Z = _stft(x, fs=sr, nperseg=nperseg, noverlap=noverlap)
    power = np.abs(Z) ** 2
    fb = _mel_filterbank(sr, nperseg, n_mels=n_mels)
    mel = fb @ power
    log_mel = np.log(mel + 1e-8)
    mfcc = dct(log_mel, type=2, axis=0, norm="ortho")[:n_mfcc, :]
    return mfcc.astype(np.float32, copy=False)


def spectral_summary(x: np.ndarray, sr: int) -> np.ndarray:
    """Return scalar spectral stats per signal: centroid, bandwidth, rolloff85, ZCR, RMS."""
    _, _, Z = _stft(x, fs=sr, nperseg=512, noverlap=256)
    mag = np.abs(Z)
    if mag.shape[1] == 0:
        return np.zeros(5, dtype=np.float32)
    mag_sum = mag.sum(axis=0) + 1e-8
    freqs = np.linspace(0.0, sr / 2, mag.shape[0])[:, None]
    centroid_per_frame = (mag * freqs).sum(axis=0) / mag_sum
    centroid = float(centroid_per_frame.mean())
    var_per_frame = ((freqs - centroid_per_frame) ** 2 * mag).sum(axis=0) / mag_sum
    bandwidth = float(np.sqrt(var_per_frame).mean())
    cumsum = np.cumsum(mag, axis=0)
    total = cumsum[-1:, :] + 1e-8
    rolloff_bin = (cumsum >= 0.85 * total).argmax(axis=0)
    rolloff = float(freqs[rolloff_bin, 0].mean())
    zcr = float(np.mean(np.abs(np.diff(np.signbit(x).astype(int))) > 0))
    rms = float(np.sqrt(np.mean(x ** 2)))
    return np.array([centroid, bandwidth, rolloff, zcr, rms], dtype=np.float32)


def classical_features(x: np.ndarray, sr: int) -> np.ndarray:
    """Baseline feature vector: MFCC mean+std (per coefficient) + spectral summary."""
    mfcc = mfcc_features(x, sr)
    feats = np.concatenate([
        mfcc.mean(axis=1),
        mfcc.std(axis=1),
        spectral_summary(x, sr),
    ])
    feats = np.where(np.isfinite(feats), feats, 0.0)
    return feats.astype(np.float32, copy=False)


# ----------------------------------------------------------------------------
# Research-grade "fused" acoustic features (2026-05-16)
# ----------------------------------------------------------------------------

def _frame_stats(per_frame: np.ndarray) -> tuple[float, float, float, float]:
    """Return (mean, std, min, max) for an array of per-frame scalars; safe on empty."""
    if per_frame.size == 0:
        return 0.0, 0.0, 0.0, 0.0
    return (
        float(per_frame.mean()),
        float(per_frame.std()),
        float(per_frame.min()),
        float(per_frame.max()),
    )


def _band_energies(mag: np.ndarray, n_bands: int = 6) -> np.ndarray:
    """Per-frame log-energy ratios across ``n_bands`` equal-width frequency bands."""
    F, T = mag.shape
    if T == 0:
        return np.zeros(n_bands, dtype=np.float32)
    edges = np.linspace(0, F, n_bands + 1).astype(int)
    band_energy_per_frame = np.zeros((n_bands, T), dtype=np.float32)
    for b in range(n_bands):
        lo, hi = edges[b], max(edges[b + 1], edges[b] + 1)
        band_energy_per_frame[b] = (mag[lo:hi] ** 2).sum(axis=0)
    total = band_energy_per_frame.sum(axis=0) + 1e-8
    ratios = band_energy_per_frame / total
    return ratios.mean(axis=1).astype(np.float32, copy=False)


def fused_acoustic_features(x: np.ndarray, sr: int) -> np.ndarray:
    """Concatenated acoustic descriptor used by the research-grade primary path.

    Layout (48 scalars):
      - MFCC mean (13)
      - MFCC std  (13)
      - delta MFCC mean (1) and std (1)              [collapsed across coefficients]
      - spectral centroid mean / std                  (2)
      - spectral bandwidth mean / std                 (2)
      - spectral rolloff mean / std                   (2)
      - ZCR (1) + RMS (1)                              (2)
      - 6 band-energy ratios                           (6)
      - frequency-trajectory peak-bin std (1) and range (1)
      - frame-energy envelope mean / std / max / range (4)
    """
    from scipy.signal import stft as _stft

    EMPTY_DIM = 13 + 13 + 2 + 8 + 6 + 2 + 4
    if x.size == 0:
        return np.zeros(EMPTY_DIM, dtype=np.float32)
    _, _, Z = _stft(x, fs=sr, nperseg=512, noverlap=256)
    mag = np.abs(Z).astype(np.float32, copy=False)
    if mag.ndim < 2 or mag.shape[1] == 0:
        return np.zeros(EMPTY_DIM, dtype=np.float32)

    # MFCC + delta MFCC stats
    mfcc = mfcc_features(x, sr, n_mfcc=13)
    mfcc_mean = mfcc.mean(axis=1)
    mfcc_std = mfcc.std(axis=1)
    if mfcc.shape[1] > 1:
        delta = np.diff(mfcc, axis=1)
        delta_mean = float(delta.mean())
        delta_std = float(delta.std())
    else:
        delta_mean = 0.0
        delta_std = 0.0

    # Per-frame spectral statistics
    mag_sum = mag.sum(axis=0) + 1e-8
    freqs = np.linspace(0.0, sr / 2, mag.shape[0])
    centroid_pf = (mag * freqs[:, None]).sum(axis=0) / mag_sum
    var_pf = ((freqs[:, None] - centroid_pf[None, :]) ** 2 * mag).sum(axis=0) / mag_sum
    bandwidth_pf = np.sqrt(var_pf)
    cumsum = np.cumsum(mag, axis=0)
    total_per_frame = cumsum[-1:, :] + 1e-8
    rolloff_bin = (cumsum >= 0.85 * total_per_frame).argmax(axis=0)
    rolloff_pf = freqs[rolloff_bin]

    centroid_mean = float(centroid_pf.mean())
    centroid_std = float(centroid_pf.std())
    bandwidth_mean = float(bandwidth_pf.mean())
    bandwidth_std = float(bandwidth_pf.std())
    rolloff_mean = float(rolloff_pf.mean())
    rolloff_std = float(rolloff_pf.std())

    zcr = float(np.mean(np.abs(np.diff(np.signbit(x).astype(int))) > 0))
    rms = float(np.sqrt(np.mean(x ** 2)))

    # Band-energy ratios
    band_ratios = _band_energies(mag, n_bands=6)

    # Frequency trajectory (peak bin per frame)
    peak_bin = mag.argmax(axis=0).astype(np.float32)
    peak_bin_std = float(peak_bin.std())
    peak_bin_range = float(peak_bin.max() - peak_bin.min())

    # Frame-energy envelope
    frame_energy = (mag ** 2).sum(axis=0)
    fe_mean, fe_std, fe_min, fe_max = _frame_stats(frame_energy)
    fe_range = fe_max - fe_min

    feats = np.concatenate([
        mfcc_mean,                                                  # 13
        mfcc_std,                                                   # 13
        np.array([delta_mean, delta_std], dtype=np.float32),        # 2
        np.array([centroid_mean, centroid_std,                      # 2
                  bandwidth_mean, bandwidth_std,                    # 2
                  rolloff_mean, rolloff_std,                        # 2
                  zcr, rms], dtype=np.float32),                     # 2
        band_ratios,                                                # 6
        np.array([peak_bin_std, peak_bin_range], dtype=np.float32), # 2
        np.array([fe_mean, fe_std, fe_max, fe_range],               # 4
                 dtype=np.float32),
    ])
    feats = np.where(np.isfinite(feats), feats, 0.0)
    return feats.astype(np.float32, copy=False)


# ----------------------------------------------------------------------------
# Stronger acoustic features (Accuracy sprint 2026-05-17)
# ----------------------------------------------------------------------------

def _whistle_contour_features(mag: np.ndarray, freqs: np.ndarray) -> np.ndarray:
    """Track the per-frame dominant frequency and summarise the contour.

    Output (12 scalars):
      - dominant freq mean / std / min / max / range            (5)
      - slope (Δfreq/Δframe) mean / std / abs-mean              (3)
      - curvature (Δ²freq) mean / std                           (2)
      - turning-point count normalised by n_frames              (1)
      - frequency-trajectory continuity                          (1)
        = mean correlation of |Δfreq|<threshold across frames
    """
    if mag.shape[1] < 3:
        return np.zeros(12, dtype=np.float32)
    # Per-frame dominant frequency (peak bin).
    peak_bin = mag.argmax(axis=0)
    dom_f = freqs[peak_bin]
    dom_f_mean = float(dom_f.mean())
    dom_f_std = float(dom_f.std())
    dom_f_min = float(dom_f.min())
    dom_f_max = float(dom_f.max())
    dom_f_range = dom_f_max - dom_f_min

    slope = np.diff(dom_f)
    slope_mean = float(slope.mean())
    slope_std = float(slope.std())
    slope_abs_mean = float(np.abs(slope).mean())

    if slope.size >= 2:
        curv = np.diff(slope)
        curv_mean = float(curv.mean())
        curv_std = float(curv.std())
    else:
        curv_mean = 0.0
        curv_std = 0.0

    # Turning points: sign changes in slope.
    if slope.size >= 2:
        sign_changes = int(np.sum(np.diff(np.sign(slope + 1e-12)) != 0))
        turning_norm = sign_changes / float(slope.size)
    else:
        turning_norm = 0.0

    # Trajectory continuity: fraction of small slope-deltas.
    nyq = float(freqs.max()) if freqs.size > 0 else 1.0
    smooth_thresh = 0.02 * nyq
    if slope.size > 0:
        continuity = float(np.mean(np.abs(slope) < smooth_thresh))
    else:
        continuity = 0.0

    return np.array([
        dom_f_mean, dom_f_std, dom_f_min, dom_f_max, dom_f_range,
        slope_mean, slope_std, slope_abs_mean,
        curv_mean, curv_std,
        turning_norm, continuity,
    ], dtype=np.float32)


def _extended_band_features(mag: np.ndarray, sr: int) -> np.ndarray:
    """Coarse band-energy summary tuned for cetacean call ranges.

    Output (9 scalars):
      - low-band (0..1 kHz) energy ratio
      - mid-band (1..4 kHz) energy ratio
      - high-band (4 kHz..Nyquist) energy ratio
      - whistle-band (3..11 kHz) energy ratio
      - click-band proxy (8 kHz..Nyquist) energy ratio
      - low/mid energy ratio
      - mid/high energy ratio
      - whistle/click energy ratio
      - spectral flatness mean (across frames)
    """
    F, T = mag.shape
    if T == 0 or F == 0:
        return np.zeros(9, dtype=np.float32)
    nyq = sr / 2.0
    freqs = np.linspace(0.0, nyq, F)
    power = (mag ** 2).astype(np.float32, copy=False)
    total_per_frame = power.sum(axis=0) + 1e-8
    total_energy = float(power.sum()) + 1e-8

    def _band_ratio(lo: float, hi: float) -> float:
        mask = (freqs >= lo) & (freqs <= min(hi, nyq))
        return float(power[mask].sum() / total_energy)

    low_r = _band_ratio(0.0, 1000.0)
    mid_r = _band_ratio(1000.0, 4000.0)
    high_r = _band_ratio(4000.0, nyq)
    whistle_r = _band_ratio(3000.0, min(11000.0, nyq))
    click_r = _band_ratio(min(8000.0, nyq * 0.7), nyq)
    low_mid = low_r / (mid_r + 1e-8)
    mid_high = mid_r / (high_r + 1e-8)
    whistle_click = whistle_r / (click_r + 1e-8)

    # Spectral flatness per frame (geo-mean / arith-mean), averaged.
    log_power = np.log(power + 1e-10)
    geo_mean = np.exp(log_power.mean(axis=0))
    arith_mean = power.mean(axis=0) + 1e-10
    flatness = float(np.mean(geo_mean / arith_mean))

    return np.array([low_r, mid_r, high_r, whistle_r, click_r,
                     low_mid, mid_high, whistle_click, flatness],
                    dtype=np.float32)


def _temporal_modulation_features(x: np.ndarray, mag: np.ndarray, sr: int) -> np.ndarray:
    """Energy-envelope summary + onset-density proxy.

    Output (8 scalars):
      - envelope mean / std / max / dynamic-range (max-min)     (4)
      - onset density: fraction of frames whose energy exceeds
        the 75th percentile of the envelope                     (1)
      - short-burst count: zero-crossings of (envelope - mean)
        normalised by n_frames                                   (1)
      - envelope spectral centroid (modulation frequency proxy)  (1)
      - envelope autocorrelation lag-1                           (1)
    """
    if mag.shape[1] < 3:
        return np.zeros(8, dtype=np.float32)
    env = (mag ** 2).sum(axis=0)
    env_mean = float(env.mean())
    env_std = float(env.std())
    env_max = float(env.max())
    env_min = float(env.min())
    env_dyn = env_max - env_min

    threshold = float(np.quantile(env, 0.75))
    onset_density = float(np.mean(env > threshold))

    centered = env - env_mean
    short_bursts = int(np.sum(np.diff(np.sign(centered + 1e-12)) != 0))
    short_burst_norm = short_bursts / float(env.size)

    # Modulation-spectrum centroid (FFT of the envelope).
    env_centered = env - env_mean
    if env_centered.size >= 4:
        F_env = np.abs(np.fft.rfft(env_centered))
        if F_env.sum() > 1e-8:
            modf = np.arange(F_env.size, dtype=np.float32)
            mod_centroid = float((modf * F_env).sum() / (F_env.sum() + 1e-8))
        else:
            mod_centroid = 0.0
    else:
        mod_centroid = 0.0

    if env_centered.size >= 2 and env_centered.std() > 1e-8:
        ac_lag1 = float(np.corrcoef(env_centered[:-1], env_centered[1:])[0, 1])
    else:
        ac_lag1 = 0.0

    return np.array([env_mean, env_std, env_max, env_dyn,
                     onset_density, short_burst_norm,
                     mod_centroid, ac_lag1],
                    dtype=np.float32)


def _mfcc_delta_summary(mfcc: np.ndarray) -> np.ndarray:
    """Δ and ΔΔ MFCC summary: mean & std collapsed across coefficients.

    Output (4 scalars): Δ-mean, Δ-std, ΔΔ-mean, ΔΔ-std.
    """
    if mfcc.shape[1] < 3:
        return np.zeros(4, dtype=np.float32)
    delta = np.diff(mfcc, axis=1)
    delta2 = np.diff(delta, axis=1)
    return np.array([
        float(delta.mean()), float(delta.std()),
        float(delta2.mean()), float(delta2.std()),
    ], dtype=np.float32)


def stronger_acoustic_features(x: np.ndarray, sr: int) -> np.ndarray:
    """Richer acoustic descriptor for the accuracy-sprint primary path.

    Layout (64 scalars):
      - whistle-contour features                                12
      - extended band features                                  9
      - temporal modulation features                            8
      - MFCC Δ + ΔΔ summary                                     4
      - fused acoustic features (the 48-scalar block)       NO — done elsewhere
      - spectral summary (centroid / bandwidth / rolloff / ZCR / RMS) 5
      - MFCC mean + std                                         13 + 13 = 26 (full coefficients)
      Total: 12 + 9 + 8 + 4 + 5 + 26 = 64

    The function is finite, deterministic, and produces a fixed-shape
    vector. It is intended to be used *alongside* the template-match
    features in `_build_features_for_split`; the caller decides whether
    to enable it via `RunConfig.use_strong_features`.
    """
    from scipy.signal import stft as _stft

    EMPTY_DIM = 12 + 9 + 8 + 4 + 5 + 26
    if x.size == 0:
        return np.zeros(EMPTY_DIM, dtype=np.float32)
    _, _, Z = _stft(x, fs=sr, nperseg=512, noverlap=256)
    mag = np.abs(Z).astype(np.float32, copy=False)
    if mag.ndim < 2 or mag.shape[1] == 0:
        return np.zeros(EMPTY_DIM, dtype=np.float32)
    freqs = np.linspace(0.0, sr / 2.0, mag.shape[0])

    contour = _whistle_contour_features(mag, freqs)
    bands = _extended_band_features(mag, sr)
    temporal = _temporal_modulation_features(x, mag, sr)

    mfcc = mfcc_features(x, sr, n_mfcc=13)
    delta_summary = _mfcc_delta_summary(mfcc)

    spectral_block = spectral_summary(x, sr)  # 5

    mfcc_mean = mfcc.mean(axis=1)
    mfcc_std = mfcc.std(axis=1)

    out = np.concatenate([
        contour,                                              # 12
        bands,                                                # 9
        temporal,                                             # 8
        delta_summary,                                        # 4
        spectral_block,                                       # 5
        mfcc_mean,                                            # 13
        mfcc_std,                                             # 13
    ])
    out = np.where(np.isfinite(out), out, 0.0)
    return out.astype(np.float32, copy=False)
