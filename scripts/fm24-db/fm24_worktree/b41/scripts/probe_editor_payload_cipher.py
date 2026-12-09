"""Probe stream-like AES modes using the 32-byte per-member envelope as key/IV."""
from io import BytesIO
from pathlib import Path

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "reports" / "editor_fmf" / "raw" / "世界0.26.2" / "世界0.26.2" / "data update.jpg.cipher"
if not SAMPLE.exists():
    raise SystemExit(f"missing raw sample: {SAMPLE}; run modding_editor_fmf_crypto.py --dump-raw first")
raw = SAMPLE.read_bytes()
envelope, ciphertext = raw[:40], raw[40:]
key_a, key_b = envelope[8:24], envelope[24:40]
print("envelope", envelope.hex())
print("ciphertext prefix", ciphertext[:16].hex(), "length", len(ciphertext))
for key_name, key, iv_name, iv in (("keyA", key_a, "ivB", key_b), ("keyB", key_b, "ivA", key_a)):
    for mode_name, mode in (("CTR", modes.CTR(iv)), ("CFB128", modes.CFB(iv)),
                            ("CFB8", modes.CFB8(iv)), ("OFB", modes.OFB(iv))):
        try:
            decryptor = Cipher(algorithms.AES(key), mode).decryptor()
            plain = decryptor.update(ciphertext) + decryptor.finalize()
            decodable = False
            dimensions = None
            try:
                image = Image.open(BytesIO(plain))
                image.load()
                dimensions = image.size
                decodable = True
            except Exception:
                pass
            print(key_name, iv_name, mode_name, plain[:16].hex(),
                  "JPEG", plain.startswith(b"\xff\xd8"), "decoded", decodable,
                  "dimensions", dimensions, "hash", __import__("hashlib").sha256(plain).hexdigest())
        except Exception as exc:
            print(key_name, iv_name, mode_name, "ERROR", repr(exc))
