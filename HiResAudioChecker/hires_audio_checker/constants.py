APP_NAME = "Hi-Res Audio Checker"
APP_VERSION = "1.1"

LOSSY_FORMATS = {"MP3", "OGG", "OPUS", "AAC", "MP2"}
DSD_EXTENSIONS = {".dsf", ".dff", ".wsd"}
SUPPORTED_AUDIO_EXTENSIONS = {
    ".flac", ".wav", ".aiff", ".aif", ".ogg", ".mp3", ".opus", ".dsf", ".dff",
}

CSV_COLUMNS = [
    "filename",
    "verdict",
    "confidence",
    "hole_pct_2048kbd",
    "hole_pct_2048sine",
    "hole_pct_1152sine",
    "best_consensus",
    "best_contrast",
    "best_label",
    "hf_rel_peak",
    "hf_mean_db",
    "is_sparse_hf",
    "cliff_freq_khz",
    "cliff_drop_db",
    "deepest_drop_freq_khz",
    "cliff_detected",
    "interp_ratio",
    "interp_detected",
    "active_bits",
    "unique_levels",
    "mod256_ratio",
    "left_justify_shifted",
    "ext_26k_rel_peak",
    "ext_26k_abs",
    "is_ultrasonic_empty",
    "jeita_code",
    "sample_rate",
    "reported_bits",
    "duration_s",
    "ground_truth",
]
