import os
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Any, Callable

from ..batch import write_metrics_csv
from .theme import FONT_FAMILY, Color


class BatchSummaryWindow:
    def __init__(
        self,
        parent: tk.Misc,
        folder: str,
        results: list[dict[str, Any]],
        verdict_counts: dict[str, int],
        on_show_result: Callable[[dict[str, Any]], None],
        on_reanalyze: Callable[[str], None],
    ) -> None:
        self.folder = folder
        self.results = results
        self.on_show_result = on_show_result
        self.on_reanalyze = on_reanalyze

        self.window = tk.Toplevel(parent)
        self.window.transient(parent)
        self.window.title(f"Batch Summary — {os.path.basename(folder)}")
        self.window.geometry("880x510")
        self.window.configure(bg=Color.BACKGROUND)

        self._build_header(verdict_counts)
        self._build_table()

    def _build_header(self, verdict_counts: dict[str, int]) -> None:
        top_strip = tk.Frame(self.window, bg=Color.SURFACE)
        top_strip.pack(fill=tk.X, padx=12, pady=(12, 8))

        summary_line = "  |  ".join(f"{verdict}: {count}" for verdict, count in verdict_counts.items())
        tk.Label(
            top_strip,
            text=summary_line,
            bg=Color.SURFACE,
            fg=Color.SUCCESS,
            font=(FONT_FAMILY, 9, "bold"),
            pady=8,
            padx=12,
            anchor=tk.W,
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)

        ttk.Button(
            top_strip,
            text="Export CSV...",
            style="Accent.TButton",
            command=self._export_csv,
        ).pack(side=tk.RIGHT, padx=8, pady=4)

        tk.Label(
            self.window,
            text="Click a row to re-analyze the file and load its full charts into the main window.",
            bg=Color.BACKGROUND,
            fg=Color.TEXT_MUTED,
            font=(FONT_FAMILY, 8),
            anchor=tk.W,
        ).pack(fill=tk.X, padx=14, pady=(0, 4))

    def _build_table(self) -> None:
        columns = ("verdict", "conf", "cutoff", "mdct", "file")
        tree = ttk.Treeview(self.window, columns=columns, show="headings")
        tree.heading("verdict", text="Verdict")
        tree.heading("conf", text="Confidence")
        tree.heading("cutoff", text="Cutoff")
        tree.heading("mdct", text="MDCT Holes")
        tree.heading("file", text="Relative Path")

        tree.column("verdict", width=155, anchor=tk.W)
        tree.column("conf", width=120, anchor=tk.W)
        tree.column("cutoff", width=90, anchor=tk.CENTER)
        tree.column("mdct", width=90, anchor=tk.CENTER)
        tree.column("file", width=380, anchor=tk.W)

        self._result_by_row: dict[str, dict[str, Any]] = {}
        for idx, result in enumerate(self.results):
            row_id = f"row_{idx}"
            self._result_by_row[row_id] = result
            tree.insert(
                "",
                tk.END,
                iid=row_id,
                values=(
                    result["verdict"],
                    result["confidence"],
                    result["cutoff_summary"],
                    result["mdct_summary"],
                    result["filename"],
                ),
            )

        tree.bind("<<TreeviewSelect>>", lambda _event: self._on_row_selected(tree))
        tree.pack(fill=tk.BOTH, expand=True, padx=12, pady=(0, 12))

    def _on_row_selected(self, tree: ttk.Treeview) -> None:
        selection = tree.selection()
        if selection and selection[0] in self._result_by_row:
            chosen = self._result_by_row[selection[0]]
            if "freqs" in chosen:
                self.on_show_result(chosen)
            elif chosen.get("filepath"):
                self.on_reanalyze(chosen["filepath"])

    def _export_csv(self) -> None:
        default_name = f"calibration_{os.path.basename(self.folder)}.csv"
        save_path = filedialog.asksaveasfilename(
            parent=self.window,
            title="Save Calibration Telemetry (CSV)",
            initialfile=default_name,
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
        )
        if not save_path:
            return

        write_metrics_csv(save_path, self.results)
        messagebox.showinfo(
            "Export Complete",
            f"Saved {len(self.results)} metric rows to:\n{save_path}",
            parent=self.window,
        )
