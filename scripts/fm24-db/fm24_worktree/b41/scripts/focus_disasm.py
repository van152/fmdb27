"""PE unwind-table lookup used by ida_focus.py in this workspace."""
from __future__ import annotations

import bisect
import struct
from pathlib import Path

import pefile

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PE = ROOT / "input" / "fm.exe"


def _load_pe(pe_path: Path):
    pe = pefile.PE(str(pe_path), fast_load=True)
    image_base = pe.OPTIONAL_HEADER.ImageBase
    directory = pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    records = sorted(struct.iter_unpack("<III", pe.get_data(directory.VirtualAddress, directory.Size)))
    return image_base, records


IMAGE_BASE, RECORDS = _load_pe(DEFAULT_PE)
STARTS = [record[0] for record in RECORDS]


def set_pe(pe_path) -> None:
    """Point the unwind-table lookup at another input binary (e.g. input/editor.exe).

    Default stays input/fm.exe so existing importers keep their behavior.
    """
    global IMAGE_BASE, RECORDS, STARTS
    path = Path(pe_path)
    if not path.is_absolute():
        path = ROOT / path
    IMAGE_BASE, RECORDS = _load_pe(path)
    STARTS = [record[0] for record in RECORDS]


def owner(va: int):
    """Return the PE RuntimeFunction triple covering a VA, or None."""
    rva = va - IMAGE_BASE
    index = bisect.bisect_right(STARTS, rva) - 1
    if index >= 0:
        record = RECORDS[index]
        if record[0] <= rva < record[1]:
            return record
    return None
