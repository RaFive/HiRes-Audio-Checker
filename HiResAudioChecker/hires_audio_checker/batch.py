import csv
import os
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait
from dataclasses import dataclass
from typing import Any, Callable

from .constants import CSV_COLUMNS, SUPPORTED_AUDIO_EXTENSIONS
from .labels import BadgeColor, FactorMark, Verdict
from .pipeline import AnalysisPipeline, analyze_for_batch
from .resources import ResourceManager


@dataclass(frozen=True)
class BatchProgress:
    completed: int
    total: int
    filename: str
    workers: int


@dataclass
class BatchOutcome:
    results: list[dict[str, Any]]
    verdict_counts: dict[str, int]


def find_audio_files(folder: str) -> list[str]:
    files = []
    for root_dir, _, filenames in os.walk(folder):
        for name in filenames:
            if os.path.splitext(name)[1].lower() in SUPPORTED_AUDIO_EXTENSIONS:
                files.append(os.path.join(root_dir, name))
    files.sort(key=lambda path: os.path.relpath(path, folder).lower())
    return files


def build_error_result(filepath: str, relative_name: str, error: Exception) -> dict[str, Any]:
    message = str(error)
    return {
        "filepath": filepath,
        "filename": relative_name,
        "is_analyzable_pcm": False,
        "verdict": Verdict.ERROR,
        "confidence": "-",
        "cutoff_summary": "-",
        "mdct_summary": message,
        "badge_color": BadgeColor.FAIL,
        "factors": [(FactorMark.NEGATIVE, message)],
        "info_rows": [],
        "metrics": {
            "filename": relative_name,
            "verdict": Verdict.ERROR,
            "confidence": "-",
            "ground_truth": "",
        },
    }


def write_metrics_csv(path: str, results: list[dict[str, Any]]) -> None:
    with open(path, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for result in results:
            row = {column: "" for column in CSV_COLUMNS}
            row.update(result.get("metrics", {}))
            writer.writerow(row)


class BatchRunner:
    def __init__(self, pipeline: AnalysisPipeline) -> None:
        self.pipeline = pipeline

    def run(
        self,
        folder: str,
        files: list[str],
        workers: int,
        on_progress: Callable[[BatchProgress], None],
    ) -> BatchOutcome:
        total = len(files)
        ordered: list[dict[str, Any] | None] = [None] * total
        verdict_counts: dict[str, int] = {}

        def record(index: int, filepath: str, completed: int, result: dict[str, Any]) -> None:
            ordered[index] = result
            verdict = result["verdict"]
            verdict_counts[verdict] = verdict_counts.get(verdict, 0) + 1
            on_progress(BatchProgress(completed, total, os.path.basename(filepath), workers))

        if workers <= 1:
            self._run_sequential(folder, files, record)
        else:
            self._run_parallel(folder, files, workers, record)

        ResourceManager.release_memory()
        return BatchOutcome([r for r in ordered if r is not None], verdict_counts)

    def _run_sequential(self, folder: str, files: list[str], record: Callable) -> None:
        completed = 0
        for index, filepath in enumerate(files):
            relative_name = os.path.relpath(filepath, folder)
            try:
                result = self._with_relative_name(self.pipeline.analyze_batch_item(filepath), relative_name)
            except Exception as exc:
                result = build_error_result(filepath, relative_name, exc)
            completed += 1
            record(index, filepath, completed, result)

    def _run_parallel(self, folder: str, files: list[str], workers: int, record: Callable) -> None:
        max_in_flight = workers * 2
        file_iter = iter(enumerate(files))
        in_flight: dict[Any, tuple[int, str]] = {}
        completed = 0

        with ProcessPoolExecutor(max_workers=workers) as executor:

            def submit_next() -> bool:
                try:
                    index, filepath = next(file_iter)
                except StopIteration:
                    return False
                in_flight[executor.submit(analyze_for_batch, filepath)] = (index, filepath)
                return True

            for _ in range(max_in_flight):
                if not submit_next():
                    break

            while in_flight:
                done, _ = wait(in_flight.keys(), return_when=FIRST_COMPLETED)
                for future in done:
                    index, filepath = in_flight.pop(future)
                    submit_next()
                    relative_name = os.path.relpath(filepath, folder)
                    completed += 1
                    try:
                        result = self._with_relative_name(future.result(), relative_name)
                    except Exception as exc:
                        result = build_error_result(filepath, relative_name, exc)
                    record(index, filepath, completed, result)

    @staticmethod
    def _with_relative_name(result: dict[str, Any], relative_name: str) -> dict[str, Any]:
        result["metrics"]["filename"] = relative_name
        result["filename"] = relative_name
        return result
