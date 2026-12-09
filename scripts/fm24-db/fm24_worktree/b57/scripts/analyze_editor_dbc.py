"""Probe DBC framing and compressed payloads from decrypted editor archives."""
import argparse
import hashlib
import io
import json
import re
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "editor_fmf"
GAME = Path(r"<steam-lib>/steamapps/common/Football Manager 2024")
EDITOR_DBC = OUT / "decrypted"
COMPS_DBC = GAME / "data" / "sicomps" / "comps.dbc"
PERMANENT_DBC = GAME / "data" / "database" / "db" / "2430" / "dbc" / "permanent"
sys.path.insert(0, str(ROOT / "tools" / "python"))
sys.stdout.reconfigure(encoding="utf-8")
import zstandard as zstd
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

DBC_MAGIC = b"cbd."
ZSTD_MAGIC = bytes.fromhex("28b52ffd")


def decompress_zstd(frame):
    if not frame.startswith(ZSTD_MAGIC):
        raise ValueError("missing Zstandard frame")
    declared = zstd.frame_content_size(frame)
    if declared not in (-1, zstd.CONTENTSIZE_UNKNOWN, zstd.CONTENTSIZE_ERROR):
        if declared > 256 * 1024 * 1024:
            raise ValueError(f"oversized Zstandard output: {declared}")
        return zstd.ZstdDecompressor().decompress(frame, max_output_size=declared)
    with zstd.ZstdDecompressor().stream_reader(io.BytesIO(frame), read_across_frames=False) as reader:
        return reader.read()


def inspect(path, output_root=None):
    raw = path.read_bytes()
    result = {"file": str(path), "file_size": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
              "header_hex": raw[:9].hex()}
    if len(raw) < 8 or raw[:2] not in (b"\x02\x01", b"\x03\x01") or raw[2:6] != DBC_MAGIC:
        result["error"] = "unrecognized DBC signature"
        return result
    result["tag"] = "cbd."
    result["header_major_minor"] = list(raw[:2])
    result["version"] = struct.unpack_from("<H", raw, 6)[0]
    result["mode"] = raw[8] if len(raw) >= 9 else None
    mode = result["mode"]
    plaintext = None
    payload = None
    try:
        if mode == 0:
            data = raw[9:]
            if data.startswith(ZSTD_MAGIC):
                result["compression"] = "zstd"
                result["frame_offset"] = 9
                result["frame_content_size"] = zstd.frame_content_size(data)
                payload = decompress_zstd(data)
            elif data.startswith(b"\x78"):
                result["compression"] = "zlib"
                payload = zlib.decompress(data)
            else:
                raise ValueError(f"unknown mode-0 payload prefix: {data[:8].hex()}")
        elif mode == 1:
            if len(raw) < 49:
                raise ValueError("truncated 40-byte crypto envelope")
            envelope = raw[9:49]
            key_len, iv_len = struct.unpack_from("<II", envelope)
            if (key_len, iv_len) != (16, 16):
                raise ValueError(f"unsupported key/IV lengths: {key_len}, {iv_len}")
            decryptor = Cipher(algorithms.AES(envelope[8:24]), modes.CTR(envelope[24:40])).decryptor()
            plaintext = decryptor.update(raw[49:]) + decryptor.finalize()
            result["encryption"] = "AES-128-CTR"
            result["crypto_envelope_hex"] = envelope.hex()
            if plaintext.startswith(ZSTD_MAGIC):
                result["compression"] = "zstd"
                result["frame_content_size"] = zstd.frame_content_size(plaintext)
                payload = decompress_zstd(plaintext)
            elif len(plaintext) >= 8 and plaintext[4:8] == ZSTD_MAGIC:
                result["compression"] = "u32-prefix + zstd"
                result["pre_frame_u32"] = struct.unpack_from("<I", plaintext)[0]
                payload = decompress_zstd(plaintext[4:])
            else:
                raise ValueError(f"decrypted payload is neither direct nor size-prefixed Zstandard: {plaintext[:12].hex()}")
        elif mode == 2 and raw[8:10] == b"\x02\x01" and raw[10:14] == b"fmf.":
            result["nested_container"] = "resource fmf."
            result["nested_container_offset"] = 8
            return result
        else:
            raise ValueError(f"unhandled DBC mode flag: {mode}")
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        return result

    result["payload_size"] = len(payload)
    result["payload_sha256"] = hashlib.sha256(payload).hexdigest()
    result["payload_prefix_hex"] = payload[:64].hex()
    result["payload_prefix_u32_le"] = struct.unpack_from("<I", payload)[0] if len(payload) >= 4 else None
    result["payload_suffix_hex"] = payload[-32:].hex()
    strings = [m.group().decode("ascii", "replace") for m in re.finditer(rb"[\x20-\x7e]{4,}", payload)]
    result["printable_ascii_count"] = len(strings)
    result["printable_ascii_examples"] = strings[:30]
    result["payload_magic_counts"] = {
        "zstd": payload.count(ZSTD_MAGIC),
        "utf8_xml": payload.count(b"<?xml"),
        "record": payload.count(b"<record"),
    }
    if output_root is not None:
        destination = output_root / path.name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(payload)
        result["expanded_output"] = str(destination)
    return result


def main():
    parser = argparse.ArgumentParser(description="Inspect DBC framing without modifying game files")
    parser.add_argument("--extract-expanded", action="store_true", help="write decompressed editor DBC payloads under dbc_expanded/")
    args = parser.parse_args()
    targets = sorted(EDITOR_DBC.rglob("*.dbc"))
    references = [COMPS_DBC, *sorted(PERMANENT_DBC.glob("*.dbc"))]
    records = []
    expanded = OUT / "dbc_expanded" if args.extract_expanded else None
    for path in targets + [p for p in references if p.exists()]:
        record = inspect(path, expanded if path in targets else None)
        records.append(record)
        print(f"{path.name}: size={record['file_size']} version={record.get('version')} mode={record.get('mode')} compression={record.get('compression', record.get('nested_container'))} payload={record.get('payload_size')} error={record.get('error')}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "dbc_probe.json").write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {OUT / 'dbc_probe.json'}")


if __name__ == "__main__":
    main()
