from tkinter import ttk

FONT_FAMILY = "Segoe UI"
MONO_FONT_FAMILY = "Consolas"


class Color:
    # Backgrounds and surfaces
    BACKGROUND = "#16181d"
    SURFACE = "#1f232a"
    RAISED = "#282d37"
    BORDER = "#374151"
    DIVIDER = "#2a2f3a"
    GRID = "#2d333b"
    # Text
    TEXT = "#e5e7eb"
    TEXT_STRONG = "#ffffff"
    TEXT_MUTED = "#9ca3af"
    TEXT_VALUE = "#f3f4f6"
    TEXT_ON_RAISED = "#d1d5db"
    # Accents and status
    ACCENT = "#2563eb"
    ACCENT_ACTIVE = "#1d4ed8"
    SUCCESS = "#34d399"
    PROGRESS = "#60a5fa"
    ERROR = "#f87171"
    ERROR_BADGE = "#dc2626"
    WARNING = "#fbbf24"
    INFO = "#93c5fd"
    # Charts
    SKY = "#38bdf8"
    VIOLET = "#a78bfa"
    PINK = "#f472b6"
    CUTOFF = "#ef4444"
    BAR_ACTIVE = "#3b82f6"
    REFERENCE = "#6b7280"


def apply_theme() -> None:
    style = ttk.Style()
    style.theme_use("clam")
    style.configure("TFrame", background=Color.BACKGROUND)
    style.configure("Card.TFrame", background=Color.SURFACE, relief="flat")
    style.configure("TLabel", background=Color.BACKGROUND, foreground=Color.TEXT, font=(FONT_FAMILY, 9))
    style.configure("Card.TLabel", background=Color.SURFACE, foreground=Color.TEXT, font=(FONT_FAMILY, 9))
    style.configure(
        "Header.TLabel",
        background=Color.BACKGROUND,
        foreground=Color.TEXT_STRONG,
        font=(FONT_FAMILY, 14, "bold"),
    )
    style.configure(
        "Accent.TButton",
        background=Color.ACCENT,
        foreground=Color.TEXT_STRONG,
        font=(FONT_FAMILY, 9, "bold"),
        padding=(14, 7),
    )
    style.map("Accent.TButton", background=[("active", Color.ACCENT_ACTIVE)])

    style.configure(
        "Subtle.TButton",
        background=Color.RAISED,
        foreground=Color.TEXT_ON_RAISED,
        font=(FONT_FAMILY, 9),
        padding=(10, 7),
    )
    style.map("Subtle.TButton", background=[("active", Color.BORDER)])

    style.configure(
        "Treeview",
        background=Color.SURFACE,
        foreground=Color.TEXT,
        fieldbackground=Color.SURFACE,
        rowheight=24,
        font=(FONT_FAMILY, 9),
    )
    style.configure(
        "Treeview.Heading",
        background=Color.RAISED,
        foreground=Color.TEXT_STRONG,
        font=(FONT_FAMILY, 9, "bold"),
    )
    style.map("Treeview", background=[("selected", Color.ACCENT)])
