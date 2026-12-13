import tkinter as tk

from ..labels import FactorMark, InfoLabel
from .dialogs import show_limitations
from .theme import FONT_FAMILY, MONO_FONT_FAMILY, Color

EMPTY_INFO_ROWS = [(label, "-") for label in InfoLabel.ORDER]

_MARK_COLORS = {
    FactorMark.POSITIVE: Color.SUCCESS,
    FactorMark.WARNING: Color.WARNING,
    FactorMark.NEGATIVE: Color.ERROR,
    FactorMark.INFO: Color.INFO,
}

_INFO_TOOLTIPS = {
    InfoLabel.BIT_DEPTH: (
        "Effective bit utilization across MSB-to-LSB. 'LSB X%' indicates the percentage of samples "
        "where the lowest active bit equals 1 (~50% for true dithered/recorded audio)."
    ),
    InfoLabel.CUTOFF: (
        "Sharp high-frequency drop-off (>= 24.0 dB within ~1.5 kHz, falling to the noise floor) "
        "measured at the half-drop point on the full-track P90 spectrum. Flagged at <= 20.30 kHz (44.1 kHz), "
        "<= 22.20 kHz (48 kHz), or <= 24.30 kHz (>48 kHz)."
    ),
    InfoLabel.MDCT: (
        "Percentage of near-zero MDCT coefficients in 10-20 kHz across phase-aligned window banks "
        "(AAC 2048-KBD, Vorbis/AAC 2048-Sine, MP3 1152-Sine) and segment consensus (out of 4) over the full track."
    ),
    InfoLabel.INTERPOLATION: (
        "Spectral periodicity ratio of the second-order time-domain difference (Hou et al., 2014; Xu & Xia, 2015) over the full track. "
        "Catches lower-order resampling filters; high-precision band-limited resamplers (e.g. SoX VHQ) are caught by the spectrum cliff detector."
    ),
    InfoLabel.ULTRASONIC: (
        "Mean signal energy above 26 kHz relative to the track peak and absolute dBFS noise floor "
        "(evaluated only on files with sample rate > 48 kHz)."
    ),
}


class _HoverTooltip:
    def __init__(self, widget: tk.Widget, text: str) -> None:
        self.widget = widget
        self.text = text
        self.tip_window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")
        widget.bind("<Destroy>", self._hide, add="+")

    def _show(self, _event: tk.Event) -> None:
        if self.tip_window is not None:
            return
        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        win = tk.Toplevel(self.widget)
        win.wm_overrideredirect(True)
        win.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(
            win,
            text=self.text,
            bg="#111318",
            fg=Color.TEXT,
            relief=tk.SOLID,
            borderwidth=1,
            font=(FONT_FAMILY, 8),
            wraplength=330,
            justify=tk.LEFT,
            padx=8,
            pady=5,
        )
        lbl.pack()
        self.tip_window = win

    def _hide(self, _event: tk.Event | None = None) -> None:
        if self.tip_window is not None:
            self.tip_window.destroy()
            self.tip_window = None


class FactorPanel(tk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bg=Color.SURFACE)

    def show(self, factors: list[tuple[str, str]]) -> None:
        for child in self.winfo_children():
            child.destroy()

        has_confidence = False
        for mark, text in factors:
            if text.startswith("Confidence:"):
                has_confidence = True

            row = tk.Frame(self, bg=Color.SURFACE)
            row.pack(fill=tk.X, pady=2)

            tk.Label(
                row,
                text=mark,
                bg=Color.SURFACE,
                fg=_MARK_COLORS.get(mark, Color.TEXT_MUTED),
                font=(MONO_FONT_FAMILY, 9, "bold"),
                width=4,
                anchor=tk.NW,
            ).pack(side=tk.LEFT)

            tk.Label(
                row,
                text=text,
                bg=Color.SURFACE,
                fg=Color.TEXT,
                font=(FONT_FAMILY, 9),
                wraplength=390,
                justify=tk.LEFT,
                anchor=tk.W,
            ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        if has_confidence:
            link_row = tk.Frame(self, bg=Color.SURFACE)
            link_row.pack(fill=tk.X, pady=(6, 0))

            link = tk.Label(
                link_row,
                text="View Known Limitations & Confidence Definitions...",
                bg=Color.SURFACE,
                fg=Color.INFO,
                font=(FONT_FAMILY, 8, "underline"),
                cursor="hand2",
                anchor=tk.W,
            )
            link.pack(side=tk.LEFT, padx=(30, 0))
            link.bind("<Button-1>", lambda _e: show_limitations(self.winfo_toplevel()))


class InfoPanel(tk.Frame):
    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bg=Color.SURFACE)

    def show(self, rows: list[tuple[str, str]]) -> None:
        for child in self.winfo_children():
            child.destroy()

        for idx, (name, value) in enumerate(rows):
            row = tk.Frame(self, bg=Color.SURFACE)
            row.pack(fill=tk.X)

            key_lbl = tk.Label(
                row,
                text=name,
                bg=Color.SURFACE,
                fg=Color.TEXT_MUTED,
                font=(FONT_FAMILY, 9),
                width=22,
                anchor=tk.W,
                pady=4,
            )
            key_lbl.pack(side=tk.LEFT, padx=(0, 8))

            val_lbl = tk.Label(
                row,
                text=value,
                bg=Color.SURFACE,
                fg=Color.TEXT_VALUE,
                font=(FONT_FAMILY, 9),
                wraplength=245,
                justify=tk.LEFT,
                anchor=tk.W,
                pady=4,
            )
            val_lbl.pack(side=tk.LEFT, fill=tk.X, expand=True)

            tip_text = _INFO_TOOLTIPS.get(name)
            if tip_text:
                _HoverTooltip(row, tip_text)
                _HoverTooltip(key_lbl, tip_text)
                _HoverTooltip(val_lbl, tip_text)

            if idx < len(rows) - 1:
                tk.Frame(self, bg=Color.DIVIDER, height=1).pack(fill=tk.X)