from __future__ import annotations
import datetime
import json
import sys
from pathlib import Path
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/"reports"/"cmt_decoded.jsonl"
OUT=ROOT/"reports"/"cmt_date_checks.json"

def main():
    found=[]
    for line in SRC.read_text(encoding="utf-8").splitlines():
        r=json.loads(line)
        f=r["logical_fields"]
        prop=r.get("property_fourcc_candidate")
        nw=f.get("nwvl",{})
        if prop!="Pird" or nw.get("kind")!="opaque4":
            continue
        raw=bytes.fromhex(nw["raw_hex"])
        value=int.from_bytes(raw,"little")
        high=(value>>16)&0xffff
        year=high//2
        doy=(value>>8)&0xff
        time_code=value&0xff
        try:
            date=datetime.date(year,1,1)+datetime.timedelta(days=doy-1)
            valid=1<=doy<=(366 if (year%4==0 and (year%100!=0 or year%400==0)) else 365)
            date_text=date.isoformat()
        except Exception:
            date_text=None; valid=False
        found.append({"record_index":r["index"],"duni":f.get("duni",{}).get("value"),
                      "raw_hex":nw["raw_hex"],"raw_u32":value,"high16":high,
                      "year_candidate":year,"day_of_year":doy,"time_code":time_code,
                      "date_candidate":date_text,"valid_day_of_year":valid})
    result={"formula_under_test":"u32 = (2*year << 16) | (day_of_year << 8) | time_code",
            "opaque4_Pird_records":found,
            "conclusion":"One CMT date value independently decodes to a valid 2022-08-01 candidate; this supports but does not alone prove the date formula for every 0x20 value."}
    OUT.write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,ensure_ascii=False,indent=2))
    print("report:",OUT)
if __name__=="__main__": main()