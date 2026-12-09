"""Inspect/extract FM24 editor-data AFE and installed resource-FMF archives.

Editor-data ``afe.`` members use a 40-byte AES-128-CTR envelope; unencrypted
resource ``fmf.`` members use block-Zstd and have no envelope. All outputs are
restricted to the workspace.
"""
import argparse
import hashlib
import io
import json
import struct
import sys
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
EDITOR_DATA = Path.home() / "Documents" / "Sports Interactive" / "Football Manager 2024" / "editor data"
OUT = ROOT / "reports" / "editor_fmf"
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from modding_read_fmf import DirectoryReader, read_blocks

try:
    from PIL import Image
except ImportError:  # JPEG signature checks still run without Pillow.
    Image = None

AFE_MAGIC = bytes.fromhex("02016166652e080000")
DIRECTORY_MAGIC = bytes.fromhex("0201666d662e080000")
ENVELOPE_SIZE = 40


def parse_archive(path):
    """Parse editor-data ``afe.`` archives and unencrypted resource ``fmf.`` archives.

    AFE entries carry the 40-byte AES envelope and opaque ciphertext. Resource
    FMF entries instead contain block-Zstd data and have no envelope; their
    bodies are read/decompressed only when extraction is requested.
    """
    length = path.stat().st_size
    with path.open("rb") as handle:
        header = handle.read(26)
        if len(header) != 26 or header[:9] not in (AFE_MAGIC, DIRECTORY_MAGIC):
            raise ValueError(f"unsupported afe./fmf. header: {header[:9].hex()}")
        container_magic = header[:9]
        container_tag = "afe." if container_magic == AFE_MAGIC else "fmf."
        toc_relative, base_relative = struct.unpack_from("<QQ", header, 9)
        toc = 9 + toc_relative
        data_base = 9 + base_relative
        if not (26 <= data_base <= toc < length):
            raise ValueError(f"invalid base/toc offsets: base={data_base}, toc={toc}, len={length}")
        handle.seek(toc)
        footer_header = handle.read(9)
        if footer_header != DIRECTORY_MAGIC:
            raise ValueError(f"expected trailing fmf. directory marker at {toc:#x}, got {footer_header.hex()}")
        directory_bytes = handle.read()
        if container_tag == "fmf.":
            # Installed resource archives use u32-length-prefixed Zstd blocks
            # for both members and their directory (without AES envelopes).
            directory = read_blocks(handle, toc + 9, length - toc - 9)
            directory_frame_size = len(directory_bytes)
        else:
            if not directory_bytes.startswith(bytes.fromhex("28b52ffd")):
                # ads.fmf is an AFE + block-Zstd variant; the census reader has
                # a dedicated path because its encrypted members are block-framed.
                raise ValueError("AFE block-Zstd variant requires the dedicated block reader")
            if zstd.frame_content_size(directory_bytes) not in (-1, zstd.CONTENTSIZE_UNKNOWN):
                raise ValueError("directory frame unexpectedly has a declared content size")
            with zstd.ZstdDecompressor().stream_reader(
                    io.BytesIO(directory_bytes), read_across_frames=False) as reader:
                directory = reader.read()
            directory_frame_size = len(directory_bytes)
        parsed = DirectoryReader(directory)
        parsed.directory()
        if parsed.pos != len(directory):
            raise ValueError(f"unparsed directory bytes: {len(directory) - parsed.pos}")
        entries = []
        intervals = []
        for entry in parsed.entries:
            record = dict(entry)
            start = data_base + entry["offset"]
            end = start + entry["packed_size"]
            if end > toc or end < start:
                raise ValueError(f"member exceeds data region: {entry['path']}")
            intervals.append((start, end, entry["path"]))
            if container_tag == "fmf.":
                record.update({
                    "absolute_offset": start,
                    "member_encoding": "unencrypted block-zstd",
                    "envelope_u32": None,
                })
                entries.append((record, None, b""))
                continue
            if entry["packed_size"] != entry["size"] + ENVELOPE_SIZE:
                raise ValueError(f"unexpected packed-size delta for {entry['path']}: {entry['packed_size'] - entry['size']}")
            handle.seek(start)
            envelope = handle.read(ENVELOPE_SIZE)
            if len(envelope) != ENVELOPE_SIZE:
                raise ValueError(f"truncated envelope for {entry['path']}")
            body = handle.read(entry["packed_size"] - ENVELOPE_SIZE)
            if len(body) != entry["size"]:
                raise ValueError(f"transformed body size mismatch for {entry['path']}")
            part_a, part_b = struct.unpack_from("<II", envelope, 0)
            record.update({
                "absolute_offset": start,
                "member_encoding": "AES-128-CTR",
                "envelope_u32": [part_a, part_b],
                "envelope_hex": envelope.hex(),
                "body_sha256": hashlib.sha256(body).hexdigest(),
                "body_prefix": body[:16].hex(),
                "body_suffix": body[-16:].hex(),
            })
            entries.append((record, envelope, body))
        for left, right in zip(sorted(intervals), sorted(intervals)[1:]):
            if left[1] > right[0]:
                raise ValueError(f"overlapping members: {left[2]} and {right[2]}")
        return {
            "file": str(path),
            "container_tag": container_tag,
            "file_size": length,
            "data_base": data_base,
            "toc_offset": toc,
            "directory_size": len(directory),
            "directory_frame_size": directory_frame_size,
            "entry_count": len(entries),
            "entries": entries,
        }


def decrypt_body(envelope, body):
    """AES-128-CTR using the clear per-entry key and IV in the 32-byte header."""
    if envelope is None:
        raise ValueError("unencrypted resource-FMF member has no AES envelope; use block-Zstd decoding")
    key_length, iv_length = struct.unpack_from("<II", envelope)
    if (key_length, iv_length) != (16, 16):
        raise ValueError(f"unsupported cipher key/IV lengths: {key_length}, {iv_length}")
    key, iv = envelope[8:24], envelope[24:40]
    decryptor = Cipher(algorithms.AES(key), modes.CTR(iv)).decryptor()
    return decryptor.update(body) + decryptor.finalize()


def verify_plaintext(path, plaintext):
    if PurePosixPath(path).suffix.lower() == ".jpg":
        if not plaintext.startswith(b"\xff\xd8"):
            raise ValueError(f"decrypted JPEG has invalid signature: {plaintext[:8].hex()}")
        if Image is not None:
            with Image.open(io.BytesIO(plaintext)) as image:
                image.load()


def safe_destination(root, relative):
    destination = (root / PurePosixPath(relative)).resolve()
    if not destination.is_relative_to(root.resolve()):
        raise ValueError(f"unsafe archive path: {relative}")
    return destination


def read_resource_member(path, record):
    with path.open("rb") as handle:
        return read_blocks(handle, int(record["absolute_offset"]),
                           int(record["packed_size"]), int(record["size"]))


def read_packed_member(path, record):
    with path.open("rb") as handle:
        handle.seek(int(record["absolute_offset"]))
        packed = handle.read(int(record["packed_size"]))
    if len(packed) != int(record["packed_size"]):
        raise ValueError(f"truncated packed member: {record['path']}")
    return packed


def main():
    parser = argparse.ArgumentParser(description="Inspect FM24 editor-data afe. and resource fmf. containers")
    parser.add_argument("inputs", nargs="*", help=".fmf files; default scans the user editor-data folder")
    parser.add_argument("--dump-raw", action="store_true", help="write encrypted AFE members or packed resource members under workspace raw/")
    parser.add_argument("--extract", action="store_true", help="decrypt AFE members or decompress resource members into the workspace")
    args = parser.parse_args()
    targets = [Path(name) for name in args.inputs] or sorted(EDITOR_DATA.glob("*.fmf"))
    OUT.mkdir(parents=True, exist_ok=True)
    summary = []
    failed = False
    for path in targets:
        try:
            info = parse_archive(path)
            entry_summaries = []
            for record, envelope, body in info["entries"]:
                if args.dump_raw:
                    if envelope is None:
                        raw_root = OUT / "raw_resources" / path.stem
                        raw_suffix = ".packed"
                        raw_bytes = read_packed_member(path, record)
                    else:
                        raw_root = OUT / "raw" / path.stem
                        raw_suffix = ".cipher"
                        raw_bytes = envelope + body
                    destination = safe_destination(raw_root, record["path"] + raw_suffix)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(raw_bytes)
                    record["raw_output"] = str(destination)
                if args.extract:
                    if envelope is None:
                        plaintext = read_resource_member(path, record)
                        destination_root = OUT / "resources" / path.stem
                        output_hash_key = "decoded_sha256"
                    else:
                        plaintext = decrypt_body(envelope, body)
                        destination_root = OUT / "decrypted" / path.stem
                        output_hash_key = "decrypted_sha256"
                    verify_plaintext(record["path"], plaintext)
                    record[output_hash_key] = hashlib.sha256(plaintext).hexdigest()
                    destination = safe_destination(destination_root, record["path"])
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(plaintext)
                    record["output"] = str(destination)
                entry_summaries.append({key: value for key, value in record.items()})
            result = {key: value for key, value in info.items() if key != "entries"}
            result["entries"] = entry_summaries
            summary.append(result)
            print(f"[ok] {path.name}: {info['entry_count']} entries; base={info['data_base']} toc={info['toc_offset']}")
            for record, envelope, _ in info["entries"]:
                if envelope is None:
                    print(f"  {record['path']}: packed={record['packed_size']} size={record['size']} encoding={record['member_encoding']}")
                else:
                    print(f"  {record['path']}: packed={record['packed_size']} size={record['size']} envelope={record['envelope_u32']}")
        except Exception as exc:
            failed = True
            summary.append({"file": str(path), "error": f"{type(exc).__name__}: {exc}"})
            print(f"[fail] {path.name}: {exc}")
    index_path = OUT / "index.json"
    merged: dict = {}
    if index_path.exists():
        try:
            for entry in json.loads(index_path.read_text(encoding="utf-8")):
                if isinstance(entry, dict) and entry.get("file"):
                    merged[entry["file"]] = entry
        except Exception as exc:
            print(f"[warn] 既有 index.json 读取失败，按全新索引处理: {exc}")
    for entry in summary:
        if entry.get("file"):
            merged[entry["file"]] = entry
    index_path.write_text(json.dumps(list(merged.values()), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[done] -> {index_path}（合并既有条目，共 {len(merged)} 个档案）")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
