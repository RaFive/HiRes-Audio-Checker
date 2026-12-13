import tkinter as tk
from tkinter import ttk

from .theme import FONT_FAMILY, Color

SECTIONS = [
    (
        "KNOWN LIMITATIONS OF PASSIVE FORENSIC SCREENING",
        [
            "1. Synth Band-Limiting: Electronic music rendered at 96 kHz using synthesizers "
            "limited to 22 kHz has a spectrum identical to a cleanly upsampled 44.1 kHz file.",
            "2. Analog Roll-Off: Vintage analog recordings may roll off naturally around 16 kHz.",
            "3. Transparent High-Bitrate Codecs: Very high-bitrate transcodes (e.g. AAC 320 kbps "
            "or transparent Opus) do not always leave detectable MDCT quantization holes.",
            "4. Ultrasonic Noise & DSD Shaping: Fake files injected with static ultrasonic noise "
            "above 26 kHz or DSD-derived noise shaping may not be reliably distinguished passively "
            "from an ADC noise floor without temporal envelope correlation checks.",
            "5. MDCT Phase-Grid Coverage & Resamplers: MDCT block alignment checks cover 32, 44.1, and 48 kHz; "
            "96/192 kHz files transcoded from lossy sources are screened via spectrum cliffs and interpolation periodicity "
            "(note: high-precision band-limited resamplers suppress interpolation periodicity and rely on spectrum cliffs).",
            "6. 24-Bit Gain / Dither Masking: 16-bit audio converted to 24-bit with added dither or gain "
            "adjustment populates all 24 active bits and will not trigger zero-padding flags.",
            "7. Calibration Corpus Scope: Decision thresholds were calibrated on a controlled 272-file corpus "
            "derived from 34 unique 44.1 kHz tracks; consequently, the >48 kHz decision path has not yet been "
            "validated against native 96/192 kHz studio masters.",
        ],
    ),
    (
        "CONFIDENCE DEFINITIONS (RULE-BASED TIERS)",
        [
            "Note: Confidence labels reflect rule-based heuristic tiers (not calibrated statistical probabilities) "
            "combining indicator strength and how many forensic checks apply to the container's sample rate/bit depth.",
            "• High: Two or more clear signs agree (e.g. MDCT holes plus a sharp cutoff, zero-padded "
            "24-bit samples, or >48 kHz audio with measurable content above 26 kHz).",
            "• Medium-High: One solid indicator (such as MDCT holes alone), or clean 24-bit audio at "
            "44.1/48 kHz where there is no >26 kHz band to check.",
            "• Medium: Only a sharp cutoff at or below 20.3 kHz with no MDCT or interpolation traces—"
            "could be a lossy transcode, or just a steep mastering low-pass.",
            "• Low-Medium: Audio above 48 kHz that rolls off smoothly before 26 kHz, or tracks with "
            "very little energy above 10 kHz (such as solo vocals).",
            "• Low: Uncommon PCM container format where standard CD or Hi-Res rules do not apply.",
        ],
    ),
]


def show_limitations(parent: tk.Misc) -> None:
    win = tk.Toplevel(parent)
    win.transient(parent.winfo_toplevel())
    win.title("Known Limitations & Confidence Guide")
    win.geometry("620x520")
    win.minsize(480, 380)
    win.configure(bg=Color.BACKGROUND)

    container = tk.Frame(win, bg=Color.SURFACE, padx=14, pady=12)
    container.pack(fill=tk.BOTH, expand=True, padx=12, pady=(12, 8))

    text_frame = tk.Frame(container, bg=Color.SURFACE)
    text_frame.pack(fill=tk.BOTH, expand=True)

    scrollbar = ttk.Scrollbar(text_frame, orient=tk.VERTICAL)
    scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

    text_widget = tk.Text(
        text_frame,
        wrap=tk.WORD,
        bg=Color.SURFACE,
        fg=Color.TEXT,
        relief=tk.FLAT,
        borderwidth=0,
        highlightthickness=0,
        font=(FONT_FAMILY, 9),
        yscrollcommand=scrollbar.set,
        padx=4,
        pady=4,
    )
    text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    scrollbar.config(command=text_widget.yview)

    text_widget.tag_configure(
        "heading",
        foreground=Color.TEXT_STRONG,
        font=(FONT_FAMILY, 10, "bold"),
        spacing1=4,
        spacing3=6,
    )
    text_widget.tag_configure(
        "body",
        foreground=Color.TEXT,
        font=(FONT_FAMILY, 9),
        lmargin1=4,
        lmargin2=14,
        spacing3=8,
    )

    for idx, (heading, items) in enumerate(SECTIONS):
        if idx > 0:
            text_widget.insert(tk.END, "\n")
        text_widget.insert(tk.END, f"{heading}\n", "heading")
        for item in items:
            text_widget.insert(tk.END, f"{item}\n", "body")

    text_widget.config(state=tk.DISABLED)

    btn_bar = tk.Frame(win, bg=Color.BACKGROUND)
    btn_bar.pack(fill=tk.X, padx=12, pady=(0, 12))

    btn_ok = tk.Button(
        btn_bar,
        text="OK",
        width=12,
        bg=Color.BAR_ACTIVE,
        fg=Color.TEXT_STRONG,
        activebackground=Color.INFO,
        activeforeground=Color.TEXT_STRONG,
        relief=tk.FLAT,
        font=(FONT_FAMILY, 9, "bold"),
        pady=5,
        cursor="hand2",
        command=win.destroy,
    )
    btn_ok.pack(side=tk.RIGHT)

    win.update_idletasks()
    win.deiconify()
    try:
        win.wait_visibility()
        win.grab_set()
    except tk.TclError:
        pass

    btn_ok.focus_set()
    win.bind("<Escape>", lambda _e: win.destroy())
    win.bind("<Return>", lambda _e: win.destroy())