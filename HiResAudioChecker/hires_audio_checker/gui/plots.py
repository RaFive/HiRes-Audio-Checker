import tkinter as tk
from typing import Any

import numpy as np
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure
from matplotlib.gridspec import GridSpec
from scipy import signal

from .theme import Color

# (frequency in kHz, color, label) reference markers on the P90 chart
FREQUENCY_MARKERS = [
    (16.0, Color.ERROR, "16 kHz"),
    (20.0, Color.WARNING, "20 kHz"),
    (22.05, Color.SKY, "22.05 kHz"),
    (24.0, Color.VIOLET, "24 kHz"),
    (26.0, Color.PINK, "26 kHz"),
]


class AnalysisPlots:
    def __init__(self, parent: tk.Misc) -> None:
        self.figure = Figure(figsize=(7.0, 6.8), dpi=100, facecolor=Color.SURFACE)
        grid = GridSpec(3, 1, height_ratios=[2.2, 2.2, 1.1], figure=self.figure)
        self.spectrogram_axes = self.figure.add_subplot(grid[0])
        self.p90_axes = self.figure.add_subplot(grid[1])
        self.bits_axes = self.figure.add_subplot(grid[2])
        self._draw_empty()

        self.canvas = FigureCanvasTkAgg(self.figure, master=parent)
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)

    def show_empty(self) -> None:
        self._draw_empty()
        self.canvas.draw()

    def show(self, result: dict[str, Any]) -> None:
        sr = result["sample_rate"]
        nyquist_khz = result["nyquist"] / 1000.0
        self._draw_spectrogram(result["spec_segment"], sr, nyquist_khz)
        self._draw_p90_spectrum(result, sr, nyquist_khz)
        self._draw_bit_usage(result)
        self.figure.tight_layout(pad=1.4)
        self.canvas.draw()

    def _draw_empty(self) -> None:
        titles = [
            (self.spectrogram_axes, "Spectrogram"),
            (self.p90_axes, "90th Percentile Spectrum (P90 — Full Track)"),
            (self.bits_axes, "Bit Usage (MSB - LSB)"),
        ]
        for axes, title in titles:
            axes.clear()
            axes.set_facecolor(Color.BACKGROUND)
            axes.set_title(title, color=Color.TEXT, fontsize=9, fontweight="bold")
            axes.tick_params(colors=Color.TEXT_MUTED, labelsize=8)
            for spine in axes.spines.values():
                spine.set_color(Color.BORDER)
        self.figure.tight_layout(pad=1.5)

    def _draw_spectrogram(self, segment: np.ndarray, sr: int, nyquist_khz: float) -> None:
        axes = self.spectrogram_axes
        axes.clear()
        axes.set_facecolor(Color.BACKGROUND)
        freqs, times, power = signal.spectrogram(
            segment,
            fs=sr,
            window="hann",
            nperseg=2048,
            noverlap=1536,
        )
        power_db = 10.0 * np.log10(power + 1e-24)
        del power
        vmax = float(np.percentile(power_db, 99.5))
        vmin = max(vmax - 110.0, -140.0)

        axes.pcolormesh(
            times,
            freqs / 1000.0,
            power_db,
            shading="auto",
            cmap="inferno",
            vmin=vmin,
            vmax=vmax,
        )
        del power_db
        dur_sec = len(segment) / float(sr)
        axes.set_ylabel("Frequency (kHz)", color=Color.TEXT, fontsize=8)
        axes.set_title(
            f"Spectrogram (Peak-Energy Window, {dur_sec:.0f}s)",
            color=Color.TEXT_STRONG,
            fontsize=9,
            fontweight="bold",
        )
        axes.tick_params(colors=Color.TEXT_MUTED, labelsize=8)
        if nyquist_khz > 22.5:
            axes.axhline(
                22.05, color=Color.SKY, linestyle="--", linewidth=1.0, label="CD limit (22.05 kHz)"
            )
            axes.legend(loc="upper right", fontsize=7, facecolor=Color.SURFACE, labelcolor=Color.TEXT)

    def _draw_p90_spectrum(self, result: dict[str, Any], sr: int, nyquist_khz: float) -> None:
        axes = self.p90_axes
        axes.clear()
        axes.set_facecolor(Color.BACKGROUND)
        p90_db = result["p90_db"]
        axes.plot(result["freqs"] / 1000.0, p90_db, color=Color.SUCCESS, linewidth=1.0, label="P90 spectrum")

        for freq_khz, color, label in FREQUENCY_MARKERS:
            if freq_khz < nyquist_khz:
                axes.axvline(freq_khz, color=color, linestyle=":", linewidth=1.0, label=label)

        if result["cliff_freq"] is not None:
            cliff_khz = result["cliff_freq"] / 1000.0
            axes.axvline(
                cliff_khz,
                color=Color.CUTOFF,
                linestyle="-",
                linewidth=1.5,
                label=f"Cutoff ({cliff_khz:.2f} kHz)",
            )

        nperseg = 8192 if sr <= 48000 else 16384
        scale_offset = -72.6 if sr <= 48000 else -78.6
        y_min = max(-175.0, min(-145.0, float(np.min(p90_db)) - 5.0))
        y_max = max(0.0, result["peak_p90_db"] + 10.0)

        axes.set_xlim(0, nyquist_khz)
        axes.set_ylim(y_min, y_max)
        axes.set_xlabel("Frequency (kHz)", color=Color.TEXT, fontsize=8)
        axes.set_ylabel(
            f"Level (dBFS, offset {scale_offset:.1f} dB)\n(Hann FFT {nperseg})",
            color=Color.TEXT,
            fontsize=8,
        )
        axes.set_title(
            "90th Percentile Spectrum (P90 — Full Track)",
            color=Color.TEXT_STRONG,
            fontsize=9,
            fontweight="bold",
        )
        axes.grid(True, color=Color.GRID, linewidth=0.5)
        axes.tick_params(colors=Color.TEXT_MUTED, labelsize=8)
        axes.legend(loc="upper right", fontsize=7, facecolor=Color.SURFACE, labelcolor=Color.TEXT)

    def _draw_bit_usage(self, result: dict[str, Any]) -> None:
        axes = self.bits_axes
        axes.clear()
        axes.set_facecolor(Color.BACKGROUND)
        ratios = result["bit_ratios"]
        positions = np.arange(1, len(ratios) + 1)
        bar_colors = [Color.BAR_ACTIVE if r > 0.0001 else Color.BORDER for r in ratios]

        axes.bar(positions, ratios * 100.0, color=bar_colors, width=0.72)
        axes.axhline(50.0, color=Color.REFERENCE, linestyle="--", linewidth=0.8)
        axes.set_ylim(0, 105)
        axes.set_xlim(0.3, len(ratios) + 0.7)
        axes.set_xticks(positions)
        axes.set_xlabel("Bit Position (1 = MSB, right = LSB)", color=Color.TEXT, fontsize=8)
        axes.set_ylabel("Active (%)", color=Color.TEXT, fontsize=8)
        axes.set_title(
            f"Bit Usage ({result['active_bit_count']}/{result['reported_bits']}-bit Active)",
            color=Color.TEXT_STRONG,
            fontsize=9,
            fontweight="bold",
        )
        axes.tick_params(colors=Color.TEXT_MUTED, labelsize=7)