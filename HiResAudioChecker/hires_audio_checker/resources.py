import ctypes
import gc
import os
import sys


class ResourceManager:
    @staticmethod
    def get_available_ram_mb() -> float:
        # psutil is the accurate source on every OS (sysctl on macOS, GlobalMemoryStatusEx
        # on Windows); the fallbacks below only run if psutil is not installed.
        try:
            import psutil

            return float(psutil.virtual_memory().available) / (1024.0 * 1024.0)
        except Exception:
            pass

        if sys.platform.startswith("linux"):
            try:
                with open("/proc/meminfo", encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("MemAvailable:"):
                            kb = float(line.split()[1])
                            return kb / 1024.0
            except OSError:
                pass

        try:
            page_size = os.sysconf("SC_PAGE_SIZE")
            avail_pages = os.sysconf("SC_AVPHYS_PAGES")
            if page_size > 0 and avail_pages > 0:
                return float(page_size * avail_pages) / (1024.0 * 1024.0)
        except (ValueError, AttributeError, OSError):
            pass

        return 4096.0

    @classmethod
    def plan_worker_count(
        cls,
        file_count: int = 1,
        per_worker_mb: float = 350.0,
        reserve_mb: float = 1024.0,
        max_workers: int | None = None,
        **kwargs: int,
    ) -> int:
        for alt_key in ("num_files", "total_files", "count", "n_files"):
            if alt_key in kwargs:
                file_count = kwargs[alt_key]
                break

        if file_count <= 1:
            return 1
        avail_mb = cls.get_available_ram_mb()
        usable_mb = max(per_worker_mb, avail_mb - reserve_mb)
        mem_cap = max(1, int(usable_mb // per_worker_mb))
        cpu_cap = max(1, (os.cpu_count() or 2) - 1)
        limit = min(file_count, mem_cap, cpu_cap)
        if max_workers is not None:
            limit = min(limit, max(1, max_workers))
        return max(1, limit)

    @staticmethod
    def release_memory() -> None:
        gc.collect()
        if sys.platform.startswith("linux"):
            try:
                ctypes.CDLL("libc.so.6").malloc_trim(0)
            except Exception:
                pass