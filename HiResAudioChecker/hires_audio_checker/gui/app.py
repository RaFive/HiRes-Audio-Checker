import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any

from ..batch import BatchOutcome, BatchProgress, BatchRunner, find_audio_files
from ..constants import APP_NAME, APP_VERSION
from ..labels import FactorMark
from ..pipeline import AnalysisPipeline
from ..resources import ResourceManager
from .batch_window import BatchSummaryWindow
from .dialogs import show_limitations
from .panels import EMPTY_INFO_ROWS, FactorPanel, InfoPanel
from .plots import AnalysisPlots
from .theme import FONT_FAMILY, Color, apply_theme

AUDIO_FILE_PATTERN = "*.flac *.wav *.aiff *.aif *.ogg *.mp3 *.opus *.dsf *.dff"


def _plural(count: int, word: str) -> str:
    return f"{count} {word}{'' if count == 1 else 's'}"


class HiResAudioCheckerApp:
    def __init__(self, root: tk.Tk, pipeline: AnalysisPipeline | None = None) -> None:
        self.root = root
        self.pipeline = pipeline or AnalysisPipeline()
        self.root.title(APP_NAME)
        self.root.geometry("1200x770")
        self.root.minsize(1020, 670)
        self.root.configure(bg=Color.BACKGROUND)

        apply_theme()
        self._build_menu()
        self._build_toolbar()
        self._build_content()

    # ---- Layout -------------------------------------------------------------------

    def _build_menu(self) -> None:
        menu_style = {
            "bg": Color.SURFACE,
            "fg": Color.TEXT,
            "activebackground": Color.ACCENT,
            "activeforeground": Color.TEXT_STRONG,
            "borderwidth": 0,
        }
        menubar = tk.Menu(self.root, tearoff=0, **menu_style)

        self.file_menu = tk.Menu(menubar, tearoff=0, **menu_style)
        self.file_menu.add_command(label="Analyze File...", command=self._prompt_for_file)
        self.file_menu.add_command(label="Analyze Folder...", command=self._prompt_for_folder)
        self.file_menu.add_separator()
        self.file_menu.add_command(label="Quit", command=self.root.destroy)
        menubar.add_cascade(label="File", menu=self.file_menu)

        help_menu = tk.Menu(menubar, tearoff=0, **menu_style)
        help_menu.add_command(label="Known Limitations...", command=lambda: show_limitations(self.root))
        menubar.add_cascade(label="Help", menu=help_menu)

        self.root.config(menu=menubar)

    def _build_toolbar(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(16, 10))
        toolbar.pack(fill=tk.X)

        ttk.Label(toolbar, text=APP_NAME, style="Header.TLabel").pack(side=tk.LEFT)

        self.analyze_file_button = ttk.Button(
            toolbar,
            text="Analyze File...",
            style="Accent.TButton",
            command=self._prompt_for_file,
        )
        self.analyze_file_button.pack(side=tk.RIGHT)

        self.analyze_folder_button = ttk.Button(
            toolbar,
            text="Analyze Folder...",
            style="Subtle.TButton",
            command=self._prompt_for_folder,
        )
        self.analyze_folder_button.pack(side=tk.RIGHT, padx=(0, 8))

        self.status_label = ttk.Label(toolbar, text="", foreground=Color.TEXT_MUTED)
        self.status_label.pack(side=tk.RIGHT, padx=14)

    def _build_content(self) -> None:
        content = ttk.Frame(self.root, padding=(16, 4, 16, 14))
        content.pack(fill=tk.BOTH, expand=True)

        left_column = ttk.Frame(content, width=455)
        left_column.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 12))
        left_column.pack_propagate(False)

        self._build_verdict_card(left_column)
        self._build_info_card(left_column)

        right_column = ttk.Frame(content, style="Card.TFrame", padding=8)
        right_column.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.plots = AnalysisPlots(right_column)

    def _build_verdict_card(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill=tk.X, pady=(0, 10))

        ttk.Label(
            card,
            text="VERDICT & KEY FACTORS",
            style="Card.TLabel",
            foreground=Color.TEXT_MUTED,
            font=(FONT_FAMILY, 8, "bold"),
        ).pack(anchor=tk.W)

        self.verdict_badge = tk.Label(
            card,
            text="No File Selected",
            bg=Color.RAISED,
            fg=Color.TEXT_STRONG,
            font=(FONT_FAMILY, 13, "bold"),
            pady=7,
            padx=10,
        )
        self.verdict_badge.pack(fill=tk.X, pady=(6, 10))

        self.factor_panel = FactorPanel(card)
        self.factor_panel.pack(fill=tk.X)
        self.factor_panel.show(
            [(FactorMark.INFO, "Select an audio file or folder to check its authenticity.")]
        )

    def _build_info_card(self, parent: ttk.Frame) -> None:
        card = ttk.Frame(parent, style="Card.TFrame", padding=14)
        card.pack(fill=tk.BOTH, expand=True)

        ttk.Label(
            card,
            text="FILE INFORMATION",
            style="Card.TLabel",
            foreground=Color.TEXT_MUTED,
            font=(FONT_FAMILY, 8, "bold"),
        ).pack(anchor=tk.W, pady=(0, 6))

        self.info_panel = InfoPanel(card)
        self.info_panel.pack(fill=tk.BOTH, expand=True)
        self.info_panel.show(EMPTY_INFO_ROWS)

    # ---- File and folder selection --------------------------------------------------

    def _prompt_for_file(self) -> None:
        filepath = filedialog.askopenfilename(
            parent=self.root,
            title="Select Audio File",
            filetypes=[("Audio Files", AUDIO_FILE_PATTERN), ("All Files", "*.*")],
        )
        if filepath:
            self._analyze_single_file(filepath)

    def _prompt_for_folder(self) -> None:
        folder = filedialog.askdirectory(
            parent=self.root,
            title="Select Folder (Subfolders Included)",
        )
        if not folder:
            return

        files = find_audio_files(folder)
        if not files:
            messagebox.showinfo(
                "No Audio Files",
                "No supported audio files were found in that folder.",
                parent=self.root,
            )
            return

        workers, avail_mb = ResourceManager.plan_worker_count()
        self._set_actions_enabled(False)
        self.status_label.config(
            text=f"Adaptive mode: {_plural(workers, 'worker')} ({avail_mb / 1024:.1f} GB free RAM)",
            foreground=Color.PROGRESS,
        )
        self.verdict_badge.config(text="Analyzing folder...", bg=Color.BORDER)
        threading.Thread(
            target=self._batch_worker, args=(folder, files, workers, avail_mb), daemon=True
        ).start()

    # ---- Single file analysis -------------------------------------------------------

    def _analyze_single_file(self, filepath: str) -> None:
        self._set_actions_enabled(False)
        self.status_label.config(text=os.path.basename(filepath), foreground=Color.PROGRESS)
        self.verdict_badge.config(text="Analyzing...", bg=Color.BORDER)
        threading.Thread(target=self._single_file_worker, args=(filepath,), daemon=True).start()

    def _single_file_worker(self, filepath: str) -> None:
        try:
            result = self.pipeline.analyze_file(filepath, include_plot_data=True).to_dict()
            self.root.after(0, lambda: self._show_result(result))
        except Exception as exc:
            error_message = str(exc)
            self.root.after(0, lambda: self._show_error(error_message))
        finally:
            ResourceManager.release_memory()

    # ---- Folder analysis ------------------------------------------------------------

    def _batch_worker(self, folder: str, files: list[str], workers: int, avail_mb: float) -> None:
        ram_gb = avail_mb / 1024.0

        def on_progress(progress: BatchProgress) -> None:
            self.root.after(0, lambda p=progress: self._show_batch_progress(p, ram_gb))

        outcome = BatchRunner(self.pipeline).run(folder, files, workers, on_progress)
        self.root.after(0, lambda: self._show_batch_summary(folder, outcome))

    def _show_batch_progress(self, progress: BatchProgress, ram_gb: float) -> None:
        self.status_label.config(
            text=(
                f"Batch [{progress.completed}/{progress.total}] "
                f"({_plural(progress.workers, 'worker')} | {ram_gb:.1f} GB free RAM): {progress.filename}"
            ),
            foreground=Color.PROGRESS,
        )
        percent = int(progress.completed * 100 / progress.total)
        self.verdict_badge.config(text=f"Analyzing {progress.completed} / {progress.total} ({percent}%)")

    def _show_batch_summary(self, folder: str, outcome: BatchOutcome) -> None:
        self._set_actions_enabled(True)
        self.status_label.config(
            text=f"Folder analysis complete ({_plural(len(outcome.results), 'file')})",
            foreground=Color.SUCCESS,
        )
        if outcome.results:
            self._show_result(outcome.results[0])

        BatchSummaryWindow(
            self.root,
            folder,
            outcome.results,
            outcome.verdict_counts,
            on_show_result=self._show_result,
            on_reanalyze=self._analyze_single_file,
        )

    # ---- Showing results ------------------------------------------------------------

    def _show_result(self, result: dict[str, Any]) -> None:
        self.root.lift()
        self._set_actions_enabled(True)
        self.status_label.config(text=result["filename"], foreground=Color.SUCCESS)
        self.verdict_badge.config(text=result["verdict"], bg=result["badge_color"])

        self.factor_panel.show(result["factors"])
        if result["info_rows"]:
            self.info_panel.show(result["info_rows"])

        if result["is_analyzable_pcm"] and "freqs" in result:
            self.plots.show(result)
        else:
            self.plots.show_empty()

    def _show_error(self, message: str) -> None:
        self._set_actions_enabled(True)
        self.status_label.config(text="Failed to process file.", foreground=Color.ERROR)
        self.verdict_badge.config(text="Error", bg=Color.ERROR_BADGE)
        messagebox.showerror("Error", message, parent=self.root)

    def _set_actions_enabled(self, enabled: bool) -> None:
        state = tk.NORMAL if enabled else tk.DISABLED
        self.analyze_file_button.config(state=state)
        self.analyze_folder_button.config(state=state)
        self.file_menu.entryconfig(0, state=state)
        self.file_menu.entryconfig(1, state=state)
