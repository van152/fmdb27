"""FM27 player-record fragments with explicitly evidenced field boundaries."""
import struct
RECORD_SIZE = 0x3C8
TRAINING_ACCUMULATOR_OFFSET = 0x1F4
TRAINING_ACCUMULATOR_SIZE = 9
MARKET_VALUE_OFFSET = 0x234


def parse_record(data):
    """Parse known bytes only; market-value semantic type is intentionally raw u32.

    The distinct offsets prevent interpreting the nine signed training bytes as
    market value. Caller must supply a complete 0x3C8 record.
    """
    if len(data) != RECORD_SIZE:
        raise ValueError(f"expected exactly {RECORD_SIZE:#x} bytes")
    training = struct.unpack_from('<9b', data, TRAINING_ACCUMULATOR_OFFSET)
    market_raw = struct.unpack_from('<I', data, MARKET_VALUE_OFFSET)[0]
    return {"training_accumulators_s8": training,
            "market_value_raw_u32": market_raw,
            "market_value_offset": MARKET_VALUE_OFFSET}
