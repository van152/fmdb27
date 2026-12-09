import sys, struct, collections
sys.path.insert(0,'<work-root>/fm24/tools/python')
from pathlib import Path
ROOT = Path(r"<work-root>/fm24")
P = ROOT/"archive/people_bins/people_db_streamed_b22.bin"
B = ROOT/"archive/people_bins/basic_people_db.uncompressed.bin"
raw = P.read_bytes()
print("people size", len(raw))
basic = B.read_bytes()
print("basic size", len(basic))
# basic walk
count = struct.unpack_from("<I", basic, 0)[0]
print("basic count", count)
