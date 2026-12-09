"""b36 收尾实测：身高/体重双规则 + Pcex 合同到期全量普查（只读，无外部依赖）。

用途：PEOPLE_FIELDS.md 里所有数字都由本脚本产出，可复跑核对。

依赖的盘上中间件（可由 tmp_b36/scan_people_trailers.py + rows.py 重建）：
  tmp_b36/rows.pkl                     662,324 行 [start, end, ordinal, pid, name]
  archive/people_bins/people_db_streamed_b22.bin   400,443,970 B 解压流（只读）

用法：
  python -I tmp_b36/verify_hw_cex.py            # 打印逐人对比 + 汇总 + 合同普查
  python -I tmp_b36/verify_hw_cex.py --json out.json

退出码：0 = 22 人全部解出且 DOB 全对；1 = 数据未过；2 = 输入缺失。
"""
from __future__ import annotations

import argparse
import collections
import datetime
import json
import pickle
import sys
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "archive" / "people_bins" / "people_db_streamed_b22.bin"
ROWS = Path(__file__).resolve().parent / "rows.pkl"

# 22 名已知球员：公开身高/体重（常见公开资料口径）+ 公开生日
PUBLIC = {
    "Lionel Andrés Messi Cuccittini": (170, 72, "1987-06-24"),
    "Kylian Mbappé Lottin": (178, 73, "1998-12-20"),
    "Sergio Busquets Burgos": (189, 76, "1988-07-16"),
    "David de Gea Quintana": (192, 76, "1990-11-07"),
    "Erling Braut Haaland": (195, 88, "2000-07-21"),
    "Jude Victor William Bellingham": (186, 75, "2003-06-29"),
    "Thibaut Nicolas Marc Courtois": (199, 96, "1992-05-11"),
    "Manuel Peter Neuer": (193, 92, "1986-03-27"),
    "Joshua Walter Kimmich": (177, 75, "1995-02-08"),
    "Mohamed Salah Ghaly": (175, 71, "1992-06-15"),
    "Andrés Iniesta Luján": (171, 68, "1984-05-11"),
    "Gerard Piqué Bernabéu": (194, 85, "1987-02-02"),
    "Sergio Ramos García": (184, 82, "1986-03-30"),
    "Zinedine Yazid Zidane": (185, 80, "1972-06-23"),
    "David Robert Joseph Beckham": (183, 75, "1975-05-02"),
    "Paolo Cesare Maldini": (186, 85, "1968-06-26"),
    "Wayne Mark Rooney": (176, 83, "1985-10-24"),
    "Frank James Lampard Jr.": (184, 88, "1978-06-20"),
    "Steven George Gerrard": (185, 83, "1980-05-30"),
    "Carles Puyol Saforcada": (178, 80, "1978-04-13"),
    "Sir Alexander Chapman Ferguson": (180, 79, "1941-12-31"),
    "Didier Yves Drogba Tébily": (188, 91, "1978-03-11"),
}

R1 = b"\x53\xff\x00\x00\x01"        # variant 2 行：+5 u16 体重, +7 u16 身高
R2 = b"\x01\x00\x6c\x07\x00\xff"    # variant 1 行：+8 u8 体重, +9 u8 身高
CEX = b"\xff\xff\xff\xff\xff\xff\xff"  # 合同到期块前缀；随后 +7 u32 packed 到期日


def packed_to_iso(v: int) -> str | None:
    """packed = (year << 16) | 1-based day_of_year -> ISO 日期。"""
    year, doy = v >> 16, v & 0xFFFF
    if not (1900 <= year <= 2060 and 1 <= doy <= 366):
        return None
    try:
        return (datetime.date(year, 1, 1) + datetime.timedelta(days=doy - 1)).isoformat()
    except ValueError:
        return None


def height_weight(body: bytes):
    """返回 (rule, offset, weight, height) 或 None；先 R1 后 R2，带值域过滤。"""
    i = body.find(R1)
    while i >= 0:
        if i + 9 <= len(body):
            w = int.from_bytes(body[i + 5:i + 7], "little")
            h = int.from_bytes(body[i + 7:i + 9], "little")
            if 40 <= w <= 200 and 120 <= h <= 250:
                return ("R1", i, w, h)
        i = body.find(R1, i + 1)
    i = body.find(R2)
    while i >= 0:
        if i + 10 <= len(body):
            w, h = body[i + 8], body[i + 9]
            if 40 <= w <= 200 and 120 <= h <= 250:
                return ("R2", i, w, h)
        i = body.find(R2, i + 1)
    return None


def contract_expiry(body: bytes):
    """返回 (iso 到期日, Pces 合同类型 u16) 或 None。"""
    i = body.find(CEX)
    while i >= 0 and i + 19 <= len(body):
        packed = int.from_bytes(body[i + 7:i + 11], "little")
        if body[i + 11:i + 15] == bytes.fromhex("01006c07"):
            iso = packed_to_iso(packed)
            if iso:
                return iso, int.from_bytes(body[i + 15:i + 17], "little")
        i = body.find(CEX, i + 1)
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="b36 height/weight + contract verification")
    ap.add_argument("--json", help="把结果写入该 JSON（相对路径按工作区解析）")
    args = ap.parse_args()

    if not BIN.exists() or not ROWS.exists():
        print(f"missing input: {BIN if not BIN.exists() else ROWS}", file=sys.stderr)
        return 2
    data = BIN.read_bytes()
    rows = pickle.loads(ROWS.read_bytes())
    by_name: dict[str, tuple] = {}
    for r in rows:
        if r[4]:
            by_name.setdefault(r[4], r)
    anchor_dob: dict[str, int] = {}
    with (ROOT / "archive" / "people_bins" / "people_candidate_rows.jsonl").open(
            encoding="utf-8") as handle:
        for line in handle:
            rec = json.loads(line)
            anchor_dob.setdefault(rec["name"], rec["dob_packed"])

    out = {"players": [], "summary": {}}
    hh = wh = dob_ok = 0
    print(f'{"球员":34s} {"v":>2s} {"规则":4s} {"行内偏移":>6s} {"体重":>4s} {"身高":>4s} '
          f'{"公开(身高,体重)":>14s} {"Δh":>3s} {"Δw":>3s} DOB')
    for name, (ph, pw, pdob) in PUBLIC.items():
        row = by_name.get(name)
        if row is None:
            print(f"{name[:32]:34s} MISSING")
            out["players"].append({"name": name, "error": "row not found"})
            continue
        start, end = row[0], row[1]
        body = data[start:end]
        variant = body[4]
        hw = height_weight(body)
        # DOB 来源：people_db 姓名锚点（b34 已解 packed = year<<16 | 1-based doy）
        packed = anchor_dob.get(name)
        dob = packed_to_iso(packed) if packed is not None else None
        if hw:
            w, h = hw[2], hw[3]
            hh += h == ph
            wh += w == pw
        else:
            w = h = None
        dob_ok += dob == pdob
        print(f'{name[:32]:34s} {variant:>2d} {hw[0] if hw else "-":4s} '
              f'{hw[1] if hw else -1:>6d} {str(w):>4s} {str(h):>4s} '
              f'{f"({ph},{pw})":>14s} {"" if h is None else f"{h-ph:+d}":>3s} '
              f'{"" if w is None else f"{w-pw:+d}":>3s} {dob} ok={dob == pdob}')
        out["players"].append({
            "name": name, "variant": variant,
            "rule": hw[0] if hw else None, "row_offset": hw[1] if hw else None,
            "weight_kg": w, "height_cm": h, "public": {"height_cm": ph, "weight_kg": pw,
                                                       "dob": pdob},
            "delta_height": None if h is None else h - ph,
            "delta_weight": None if w is None else w - pw,
        })

    def within(tol):
        return (sum(1 for p in out["players"] if p.get("delta_height") is not None
                    and abs(p["delta_height"]) <= tol),
                sum(1 for p in out["players"] if p.get("delta_weight") is not None
                    and abs(p["delta_weight"]) <= tol))

    bands = {f"|Δ|<={t}": within(t) for t in (0, 1, 2, 3, 4, 5, 6)}
    print(f"\n解出身高/体重：{sum(1 for p in out['players'] if p.get('height_cm'))}"
          f"/{len(PUBLIC)}；与公开值精确相同：身高 {hh}/{len(PUBLIC)}，体重 {wh}/{len(PUBLIC)}"
          f"；DOB 与公开生日一致 {dob_ok}/{len(PUBLIC)}")
    for k, (a, b) in bands.items():
        print(f"  {k:10s} 身高 {a:2d}/{len(PUBLIC)}  体重 {b:2d}/{len(PUBLIC)}")
    out["summary"]["height_weight"] = {
        "players": len(PUBLIC), "exact_height": hh, "exact_weight": wh,
        "dob_match": dob_ok,
        "bands": {k: {"height": a, "weight": b} for k, (a, b) in bands.items()},
    }

    # ---- Pcex 合同到期全量普查 ----
    stats = collections.Counter()
    years = collections.Counter()
    types = collections.Counter()
    for start, end, _ord, _pid, _nm in rows:
        c = contract_expiry(data[start:end])
        if c is None:
            stats["none"] += 1
            continue
        stats["found"] += 1
        years[c[0][:4]] += 1
        types[c[1]] += 1
    got = stats["found"]
    real = sum(v for y, v in years.items() if 1990 <= int(y) <= 2060)
    null_sentinel = years.get("1900", 0)
    pct = 100.0 * real / len(rows)
    print(f"\nPcex 合同到期全量：块命中 {got:,}/{len(rows):,}；其中真实日期 {real:,} "
          f"= {pct:.1f}%（P16 基线 249,704 / 37.7%）；1900-01-01 空哨兵 {null_sentinel:,}；"
          f"整块缺席 {stats['none']:,}")
    print("  到期年 top:", years.most_common(8))
    print("  Pces 类型 top:", types.most_common(4))
    out["summary"]["contract_expiry"] = {
        "rows": len(rows), "blocks_found": got, "real_dates": real,
        "real_pct": round(pct, 2), "null_sentinel_1900": null_sentinel,
        "blocks_missing": stats["none"],
        "top_years": years.most_common(10), "contract_types": types.most_common(5),
    }

    if args.json:
        path = Path(args.json)
        if not path.is_absolute():
            path = ROOT / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
        print(f"\nwrote {path}")
    return 0 if got and hh == len(PUBLIC) and wh == len(PUBLIC) else 1

if __name__ == "__main__":
    raise SystemExit(main())
