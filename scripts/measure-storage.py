"""Measure the entire checkout, including dependencies and build artifacts."""

import ctypes
import json
import os
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
BUDGET = 1_500_000_000


def main() -> None:
    allocated_size = None
    cluster_bytes = 1
    if os.name == "nt":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        allocated_size = kernel32.GetCompressedFileSizeW
        allocated_size.argtypes = [ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_ulong)]
        allocated_size.restype = ctypes.c_ulong
        sectors = ctypes.c_ulong()
        bytes_per_sector = ctypes.c_ulong()
        free_clusters = ctypes.c_ulong()
        total_clusters = ctypes.c_ulong()
        if not kernel32.GetDiskFreeSpaceW(
            ctypes.c_wchar_p(ROOT.anchor), ctypes.byref(sectors),
            ctypes.byref(bytes_per_sector), ctypes.byref(free_clusters),
            ctypes.byref(total_clusters),
        ):
            raise ctypes.WinError(ctypes.get_last_error())
        cluster_bytes = sectors.value * bytes_per_sector.value

    logical = allocated = count = 0
    groups = {}
    for directory, _, files in os.walk(ROOT):
        for name in files:
            path = Path(directory) / name
            size = path.stat().st_size
            disk_size = size
            if allocated_size is not None:
                high = ctypes.c_ulong()
                ctypes.set_last_error(0)
                low = allocated_size(str(path), ctypes.byref(high))
                if low == 0xFFFFFFFF and ctypes.get_last_error():
                    raise ctypes.WinError(ctypes.get_last_error())
                disk_size = (high.value << 32) | low
            logical += size
            allocated += ((disk_size + cluster_bytes - 1) // cluster_bytes) * cluster_bytes
            count += 1
            group = path.relative_to(ROOT).parts[0]
            groups[group] = groups.get(group, 0) + size
    disk = shutil.disk_usage(ROOT)
    result = {
        "root": str(ROOT), "files": count,
        "logical_bytes": logical, "cluster_rounded_file_bytes": allocated,
        "cluster_bytes": cluster_bytes,
        "budget_bytes": BUDGET, "within_budget": max(logical, allocated) <= BUDGET,
        "disk_total_bytes": disk.total, "disk_free_bytes": disk.free,
        "logical_bytes_by_root_entry": dict(sorted(groups.items())),
        "note": "Cluster-rounded file storage is a conservative estimate excluding directory/MFT metadata; disk free is volume-reported.",
    }
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result["within_budget"] else 1)


if __name__ == "__main__":
    main()
