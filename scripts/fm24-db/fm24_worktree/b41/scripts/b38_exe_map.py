"""Build a string/RTTI -> subsystem -> anchor-function map for input/editor.exe.

Read-only static analysis (L3).  Three passes:

1. **String census** – printable runs are quality-filtered (disassembly letter
   soup, hex blobs and base64 runs are rejected) and classified by a keyword
   rule set into a named subsystem.
2. **RTTI census** – MSVC type descriptors in ``.sbss`` (``.?AV<CLASS>@<ns>@@``)
   are decoded into namespaces and class names.  Namespaces map onto the same
   subsystem keys, so the two independent signals can be compared.
3. **Anchor resolution** – for every quality-filtered string the ``RefIndex``
   (RIP-relative + absolute qword xrefs) resolves the *owning RUNTIME_FUNCTION*,
   i.e. the code that actually references the string.  Candidates are then
   re-validated by disassembling them: a function only becomes a subsystem anchor
   if that subsystem is its own dominant string class (purity >= 0.5), which
   rejects generic hubs such as the 35 KB property table.

A fourth pass maps the 113 embedded source paths (``..\\..\\code\\comp\\
fixture_rules.cpp``) to subsystems, and a fifth re-derives curated anchors from
earlier reports by their own string mix.

Outputs ``reports/editor_gen/editor_exe_map.json`` and prints a summary table.
Every number is reproducible from ``input/editor.exe`` alone; nothing here is an
L4 (real load) claim.
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.stdout.reconfigure(encoding="utf-8")

import b38_pe_common as C  # noqa: E402

# --------------------------------------------------------------------------
# Subsystem rules.  Order matters: the first rule whose keyword hits wins, so
# the most specific vocabularies are listed first.  ``rtti_ns`` lists the MSVC
# namespaces that belong to the same subsystem.
# --------------------------------------------------------------------------
RULES: list[dict] = [
    {
        "key": "container_afe_fmf",
        "title": "afe./fmf. 容器与压缩",
        "keywords": ["afe.", "fmf.", "compressed data", "not compressed", "checksum mismatch",
                     "unexpected end of", "zlib", "inflate", "deflate"],
        "rtti_ns": ["sicompression", "sicrypt"],
        "notes": "40 字节明文信封 + AES-128-CTR，密钥在文件里（AFE_FORMAT.md）",
    },
    {
        "key": "container_tadc_dat",
        "title": "tadc/.dat 容器与数据库表",
        "keywords": ["tadc", "server_db", "client_db", "table_", ".dat file", "row index",
                     "store_league_history"],
        "rtti_ns": ["db"],
        "notes": "游戏 .dat 无加密层（DBDAT_FORMAT.md）；db 命名空间是最大的业务命名空间",
    },
    {
        "key": "editor_persistence",
        "title": "编辑器存档/加载链（db_changes、editor data）",
        "keywords": ["db_changes", "editor data", "database changes", "unsaved changes",
                     "editor_audit", "audit trail", "audit", "database summary",
                     "save database", "load database"],
        "rtti_ns": ["editor", "editor_audit", "database_widgets", "COMP_EDITOR"],
        "notes": "property/lsop/olvl 信封即此处序列化",
    },
    {
        "key": "database_schema",
        "title": "数据库 schema / 字段与枚举校验",
        "keywords": ["enum_values", "PROP_ENUM_ID", "db_field", "schema", "invalid field",
                     "unknown field", "list_item", "min_value", "max_value", "field code"],
        "rtti_ns": ["sixml"],
        "notes": "XML schema 的 enum_values / list_item_fields 由这里消费（EXE_ENUMS.md）",
    },
    {
        "key": "comps_rule_groups",
        "title": "赛事与规则组（sicomps）",
        "keywords": ["sicomps", "rule group", "rule_group", "fixture", "stage", "league",
                     "cup", "division", "seeding", "promotion", "relegation", "promoted",
                     "relegated", "competition setup"],
        "rtti_ns": ["sicomps", "GAME_RULE_GROUP_MANAGER"],
        "notes": "体量最大的业务子系统；C++ 符号以 sicomps:: 出现（可用类名直接定位）",
    },
    {
        "key": "match_engine",
        "title": "比赛与球员/球队模型（simatch）",
        "keywords": ["match engine", "squad", "tactic", "formation", "player",
                     "players", "teams", "stadium", "season", "homegrown", "policy field"],
        "rtti_ns": ["simatch", "simatchshared"],
        "notes": "人员/球队实体层，与 sicomps 的赛制层相邻但不同层",
    },
    {
        "key": "translation_i18n",
        "title": "本地化与文本（sitranslation / ICU / .ltf）",
        "keywords": ["sitranslation", "translation", ".ltf", "language data", "icu", "locale",
                     "text database", "lang_db", "translations array"],
        "rtti_ns": ["sitranslation", "icu_65"],
        "notes": "icuuc65 的 51 个导入 + .ltf 语言包 + lang_db.dat",
    },
    {
        "key": "ui_toolkit",
        "title": "UI / 绘制（sitoolkit / bgfx / sifont）",
        "keywords": ["sitoolkit", "bgfx", "sifont", "renderer", "shader", "widget", "dialog",
                     "panel", "button", "icons"],
        "rtti_ns": ["sitoolkit", "bgfx", "bx", "sifont", "siguiapp", "sigraphics",
                    "VMENU_ITEM", "VMENU_ITEM_SOURCE", "VBUTTON", "VTEXT", "VPLAIN_BOX",
                    "SLIDER_BASE", "XPEAVUI_RENDERER"],
        "notes": "资源目录仅 38 项 → 界面主体运行时自绘",
    },
    {
        "key": "core_util",
        "title": "sicore 基础库（字符串/格式化/属性/断言）",
        "keywords": ["sicore", "formatter", "colour", "argument", "cxxopts",
                     "requires_argument", "PROPERTIED", "cannot be null", "not a key",
                     "out of range", "invalid iterator", "assert"],
        "rtti_ns": ["sicore", "cxxopts", "simath", "fmdate", "stdext", "chemistry",
                    "sibreakpad", "TABLE"],
        "notes": "被全部子系统共享的基础层（string/format/property/断言）",
    },
    {
        "key": "http_net_stack",
        "title": "HTTP/传输栈（libcurl / libuv）",
        "keywords": ["libcurl", "curl_", "curl", "socks", "proxy", "http/", "http response",
                     "response code", "connect timeout", "dns", "resolve host", "libuv",
                     "uv_"],
        "rtti_ns": [],
        "notes": "退出码/在线服务的底座；字符串量很大但与本项目业务无关",
    },
    {
        "key": "crypto",
        "title": "密码学与 TLS（OpenSSL / Crypto++ / libcurl）",
        "keywords": ["openssl", "ossl_", "cryptopp", "certificate", "cipher", "elliptic curve",
                     "pkcs", "bignum", "camellia", "asn1", "x509", "smime", "digest",
                     "hmac", "bio_", "pem ", "ocsp", "crl ", "tls", "ssl_", "ciphers"],
        "rtti_ns": ["CryptoPP"],
        "notes": "静态链入的第三方 crypto（afe. 的 AES-128-CTR 同处一条链）；含 OpenSSL/cURL 的 TLS 诊断",
    },
    {
        "key": "online_services",
        "title": "在线服务（EOS / Steam / sidistribution）",
        "keywords": ["eos sdk", "steam", "leaderboard", "user_account", "achievement",
                     "download_", "sidecar"],
        "rtti_ns": ["sidistribution", "sinetwork", "siweb", "siservices"],
        "notes": "EOSSDK 78 导入 + steam_api64 12 导入",
    },
    {
        "key": "audio",
        "title": "音频（OpenAL / siaudio）",
        "keywords": ["openal", "audio context", "sound", "music"],
        "rtti_ns": ["siaudio", "simovie"],
        "notes": "OpenAL32 25 导入",
    },
    {
        "key": "xml_parser",
        "title": "XML / 通用解析器",
        "keywords": ["xml_parser", "generic_parser", "parse error", "malformed",
                     "unexpected token", "xml editor"],
        "rtti_ns": [],
        "notes": "schema 与 basic comps 全部走这条链",
    },
    {
        "key": "validation",
        "title": "校验与修复（validate_* / 面板 / 检查）",
        "keywords": ["validation", "validate_", "validate", "repair", "cannot fix",
                     "LEAGUE_VALIDATION", "validator"],
        "rtti_ns": [],
        "notes": "VALIDATION_V4.md 的主链 0x1414e90b0 落在这里；注意大部分校验词汇入 sicomps",
    },
    {
        "key": "app_shell",
        "title": "应用外壳（siapplication / siinput / sianim）",
        "keywords": ["siapplication", "command line", "gamepad", "window handle"],
        "rtti_ns": ["siapplication", "siinput", "sianim", "fmgameextras", "simigration"],
        "notes": "启动/输入/迁移，编辑器与游戏共用",
    },
]
DEFAULT_KEY = "other"
DEFAULT_TITLE = "未归类（其余诊断串与业务串）"

# Generic diagnostics carry no subsystem vocabulary at all ('list cannot be null').
# They are separated from the residual so the residual stays meaningful.
GENERIC_DIAG_RE = re.compile(
    r"\b(?:cannot be null|not a key|out of range|assert(?:ion)?|invalid (?:argument|"
    r"iterator|pointer|cast|operation|index|size|length)|null pointer|not supported|"
    r"unsupported (?:type|operation|version)|must not be|should not be|is not valid|"
    r"unknown (?:type|error|value|option)|already exists|does not exist)\b", re.I)

# ---------------------------------------------------------------- filters ---
CLEAN_RE = re.compile(r"^[ -~]{5,200}$")
SOUP_RE = re.compile(r"^[auvwsthrxdpqbeoilmncfg]{5,}$", re.I)      # push/pop/rex letter soup
HEX_RE = re.compile(r"^(?:[0-9a-fA-F]{2}){4,}$")
B64_RE = re.compile(r"^[A-Za-z0-9+/]{24,}={0,2}$")
NOISE_RE = re.compile(r"^(?:[A-Za-z]:\\|\\\\|/[\w.]|https?://|%[0-9]*[sdifux]|\{[0-9]+\})", re.I)
WORDISH_RE = re.compile(r"\b[a-z]{3,}\b")
RTTI_RE = re.compile(r"^\.\?AV?([A-Za-z0-9_@?$<>]{1,120})@@$")
RTTI_NS_RE = re.compile(r"@([A-Za-z_][A-Za-z0-9_]{1,40})@@")


def _kw_matcher(kw: str):
    """Plain short words match on alphanumeric boundaries: '_' and '.' count as a
    boundary, so 'validate' hits 'validate_leagues' but 'league' does not hit
    'colleague'."""
    if re.fullmatch(r"[a-z0-9]+", kw) and len(kw) <= 10:
        return re.compile(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])")
    if "_" in kw or "." in kw:
        return re.compile(r"(?<![A-Za-z0-9_])" + re.escape(kw))
    return kw


_COMPILED: list[tuple[str, list]] = []


def _compiled_rules():
    if not _COMPILED:
        for rule in RULES:
            _COMPILED.append((rule["key"], [_kw_matcher(k) for k in rule["keywords"]]))
    return _COMPILED


def classify(text: str) -> str:
    low = text.lower()
    for key, mats in _compiled_rules():
        for m in mats:
            if m.search(low) if hasattr(m, "search") else (m in low):
                return key
    if GENERIC_DIAG_RE.search(text):
        return "generic_diagnostics"
    return DEFAULT_KEY


def string_quality(t: str) -> bool:
    """Reject raw code bytes that happen to be printable."""
    if not CLEAN_RE.match(t):
        return False
    if SOUP_RE.match(t) or HEX_RE.match(t) or B64_RE.match(t):
        return False
    if NOISE_RE.match(t):
        return False
    letters = sum(c.isalpha() for c in t)
    if letters / len(t) < 0.55:
        return False
    # repeated-char runs ('fffff.', '"ffff') and single-char dominance are code
    # immediates/displacements, not text
    if re.search(r"(.)\1{3,}", t):
        return False
    if collections.Counter(t).most_common(1)[0][1] / len(t) > 0.4:
        return False
    # vowels: real English/identifier tokens always carry some
    alpha = [c.lower() for c in t if c.isalpha()]
    if alpha and sum(c in "aeiouy" for c in alpha) / len(alpha) < 0.18:
        return False
    has_space = " " in t
    has_sep = bool(re.search(r"[._:/\-]", t))
    if not has_space and not has_sep:
        # single token: must look like an identifier/word, not random letters
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{5,}", t):
            return False
    return bool(WORDISH_RE.search(t) or re.search(r"\b[A-Z][a-z]{2,}\b", t)
                or any(WORDISH_RE.search(p) for p in re.split(r"[^A-Za-z]+", t)))


# ------------------------------------------------------------------ passes --
def collect_strings(pe: C.PeImage) -> tuple[list[dict], dict, list[dict]]:
    raw = C.strings(pe, min_len=4, utf16=False)
    rows, rtti = [], []
    dropped = collections.Counter()
    for s in raw:
        t = s["text"].strip()
        m = RTTI_RE.match(t)
        if m:
            rtti.append({"va": s["va"], "section": s["section"], "text": t,
                         "class": m.group(1)})
            continue
        if not string_quality(t):
            dropped["low_quality"] += 1
            continue
        rows.append({"va": s["va"], "section": s["section"], "text": t,
                     "subsystem": classify(t)})
    return rows, {"raw_runs": len(raw), "kept": len(rows), "rtti": len(rtti),
                  "dropped": dict(dropped)}, raw


def rtti_census(rtti: list[dict]) -> tuple[dict, dict]:
    """namespace -> [count, [sample classes]] plus namespace -> subsystem key."""
    ns_classes: dict[str, list[str]] = collections.defaultdict(list)
    for r in rtti:
        ns = RTTI_NS_RE.findall(r["text"])
        # outermost namespace is the *last* one before @@ in MSVC mangling order
        key = ns[-1] if ns else "(global)"
        ns_classes[key].append(r["class"])
    ns_to_subsystem = {}
    for rule in RULES:
        for ns in rule["rtti_ns"]:
            ns_to_subsystem[ns] = rule["key"]
    census = {}
    for ns, classes in sorted(ns_classes.items(), key=lambda kv: -len(kv[1])):
        census[ns] = {
            "classes": len(classes),
            "subsystem": ns_to_subsystem.get(ns, DEFAULT_KEY),
            "sample": sorted(set(c.split("@")[0] for c in classes))[:8],
        }
    return census, ns_to_subsystem


def pick_samples(rows: list[dict], cap: int = 40, full_below: int = 100) -> dict[str, list[dict]]:
    """Distinct texts per subsystem, diagnostic-looking first, .debug/.rdata before
    the code sections.  Small subsystems are resolved exhaustively.

    ``--resolve-all`` bypasses the cap: full resolution costs only ~3 s once the
    xref index is built, so the cap exists for quick iterations, not for accuracy.
    """
    order = {".debug": 0, ".rdata": 1, ".sbss": 2, ".bss": 3, ".reloc": 4}
    diag = re.compile(
        r"\b(?:could|not|cannot|failed|invalid|error|warning|unable|must|should|expected|"
        r"missing|unknown|found|file|folder|database|record|field|value|list|load|save|"
        r"create|delete|update|check|valid)\b", re.I)
    buckets: dict[str, dict[str, dict]] = collections.defaultdict(dict)
    for r in rows:
        b = buckets[r["subsystem"]]
        cur = b.get(r["text"])
        if cur is None or order.get(r["section"], 9) < order.get(cur["section"], 9):
            r = {**r, "diagnostic": bool(diag.search(r["text"]))}
            b[r["text"]] = r
    out = {}
    for key, uniq in buckets.items():
        cand = sorted(uniq.values(),
                      key=lambda r: (not r["diagnostic"], order.get(r["section"], 9),
                                     -len(r["text"])))
        n = len(cand) if (cap <= 0 or len(cand) <= full_below) else cap
        out[key] = cand[:n]
    return out


def resolve(samples: dict[str, list[dict]], pe: C.PeImage) -> dict:
    ri = C.RefIndex(pe)
    t0 = time.time()
    owners: dict[str, collections.Counter] = collections.defaultdict(collections.Counter)
    detail, unresolved = {}, 0
    for key, items in samples.items():
        detail[key] = []
        for s in items:
            hits = ri.find(s["va"])
            own = [h for h in hits if h["kind"] == "rip" and h.get("owner")]
            if not own:
                unresolved += 1
            starts = sorted({h["owner"]["start"] for h in own})
            for st in starts:
                owners[key][st] += 1
            detail[key].append({"va": hex(s["va"]), "section": s["section"],
                                "text": s["text"][:120],
                                "owners": [hex(x) for x in starts[:4]],
                                "owner_hits": len(own)})
    return {"owners": owners, "detail": detail,
            "unresolved": unresolved, "seconds": round(time.time() - t0, 1)}


def anchor_rows(counter: collections.Counter, pe: C.PeImage, all_strings: list[dict],
                key: str, top: int = 6, consider: int = 40,
                cache: dict | None = None) -> dict:
    """Rank anchor candidates for one subsystem, rejecting generic hubs.

    A big factory/table function references strings of every subsystem, so raw
    counts promote it everywhere (0x140f968a0 is top for three subsystems at once).
    For the strongest candidates the function body is disassembled and its own
    string mix classified; a candidate qualifies only if ``key`` is its dominant
    subsystem *and* its purity is >= 0.5.  Rejected hubs are still recorded.
    """
    uw = C.Unwind(pe)
    str_va = {s["va"]: s["text"].strip() for s in all_strings
              if CLEAN_RE.match(s["text"].strip())}
    cache = {} if cache is None else cache
    good, hubs = [], []
    for va, n in counter.most_common(consider):
        o = uw.owner(va)
        if not o:
            continue
        if o["start"] not in cache:
            cache[o["start"]] = function_strings(pe, o["start"], o["end"], str_va)
        info = cache[o["start"]]
        total = max(1, sum(info["subsystems"].values()))
        pure = info["subsystems"].get(key, 0) / total
        row = {"va": hex(va), "strings": n, "section": pe.section_name(va),
               "span": [hex(o["start"]), hex(o["end"])],
               "size": o["end"] - o["start"], "purity": round(pure, 2),
               "own_mix": info["subsystems"], "dominant": info["dominant"]}
        if info["dominant"] == key and pure >= 0.5:
            good.append(row)
            if len(good) >= top:
                break
        elif info["strings_found"] >= 3:
            hubs.append(row)
    return {"anchors": good, "hubs": hubs[:4]}


# ------------------------------------------------------------ reverse pass --
# Anchors already established by earlier reports (AFE_FORMAT.md, DBDAT_FORMAT.md,
# LSOP_SEMANTICS.md, EXE_ENUMS.md, VALIDATION_V4.md).  They are re-derived here
# from scratch: disassemble the function, collect the string VAs it references,
# and classify them.  That makes the subsystem assignment a property of the
# function itself rather than of a keyword table.
CURATED_ANCHORS: list[tuple[str, str]] = [
    ("0x144067a80", "afe. 容器读入口"),
    ("0x144068c00", "afe. 容器解/写入口"),
    ("0x14408e3b0", "afe. 容器写入口"),
    ("0x144049a20", "tadc 容器读取"),
    ("0x1407c5a20", "fmf./afe. 头部比较 + 构造"),
    ("0x141430ce0", "lsop 0-5 语义 switch"),
    ("0x1414e90b0", "校验/修复主链"),
    ("0x141758450", "LCG 随机 seed 载体"),
    ("0x1412162c0", "afe. 中间件壳"),
    ("0x1415f7f50", "参考实现 LCG"),
    ("0x14156c2c0", "枚举构建器调度链"),
    ("0x141cf5f10", "crrp 枚举构建器"),
    ("0x141cf6580", "afms/dfms 阵型枚举构建器"),
    ("0x141cac800", "枚举构建器公共前导"),
    ("0x1426bbc9e", "入口 dispatcher"),
    ("0x14022cc10", ".fmf 字符串引用函数"),
    ("0x140234290", ".fmf 字符串引用函数 2"),
]


def function_strings(pe: C.PeImage, start: int, end: int,
                     str_va: dict[int, str], max_bytes: int = 0x8000) -> dict:
    """Disassemble [start,end) and collect the strings it RIP-references.

    RIP targets that are *not* strings are classified too: a target inside
    .debug/.sbss/.rdata whose first qwords are image pointers is a jump/pointer
    table, which explains why switch-heavy functions reference no strings at all.
    """
    import capstone

    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    md.detail = True
    size = min(end - start, max_bytes)
    code = pe.read(start, size)
    found: list[tuple[int, str]] = []
    tables: list[int] = []
    other_targets: list[int] = []
    seen = set()
    for i in md.disasm(code, start):
        for op in i.operands:
            if op.type != capstone.x86.X86_OP_MEM or op.mem.base != capstone.x86.X86_REG_RIP:
                continue
            tgt = i.address + i.size + op.mem.disp
            if tgt in seen:
                continue
            seen.add(tgt)
            if tgt in str_va:
                found.append((tgt, str_va[tgt]))
                continue
            head = pe.read(tgt, 8)
            if len(head) == 8:
                q = int.from_bytes(head, "little")
                if pe.base <= q < pe.base + 0x5000000:
                    tables.append(tgt)
                    continue
            other_targets.append(tgt)
    keys = collections.Counter(classify(t) for _v, t in found)
    return {"strings_found": len(found),
            "subsystems": dict(keys.most_common()),
            "dominant": keys.most_common(1)[0][0] if keys else None,
            "pointer_tables": [hex(t) for t in tables[:6]],
            "other_rip_targets": [hex(t) for t in other_targets[:6]],
            "sample": [{"va": hex(v), "text": t[:100]} for v, t in found[:8]]}


# Directory prefix -> subsystem for the 112 embedded source paths (assert/file
# strings).  These are module provenance, the hardest evidence short of symbols.
SEP = chr(92)
PATH_DIRS: list[tuple[str, str]] = [
    ("services" + SEP + "leaderboards", "online_services"),
    ("services" + SEP + "distribution", "online_services"),
    ("services" + SEP + "store", "online_services"),
    ("services" + SEP + "achievements", "online_services"),
    ("services" + SEP + "audit", "online_services"),
    ("services" + SEP + "game_save", "online_services"),
    ("services" + SEP + "openal", "audio"),
    ("thirdparty" + SEP + "bgfx", "ui_toolkit"),
    ("generic" + SEP + "ui", "ui_toolkit"),
    ("generic" + SEP + "xml", "xml_parser"),
    ("generic" + SEP + "translation", "translation_i18n"),
    ("generic" + SEP + "application", "app_shell"),
    ("generic" + SEP + "threads", "app_shell"),
    ("generic" + SEP + "keyboard", "app_shell"),
    ("generic" + SEP + "touch", "app_shell"),
    ("generic" + SEP + "logging", "core_util"),
    ("generic" + SEP + "utilities", "core_util"),
    ("code" + SEP + "comp", "comps_rule_groups"),
    ("code" + SEP + "inter", "comps_rule_groups"),
    ("code" + SEP + "helpers", "comps_rule_groups"),
    ("code" + SEP + "transfer", "comps_rule_groups"),
    ("code" + SEP + "discipline", "comps_rule_groups"),
    ("code" + SEP + "files", "editor_persistence"),
]
PATH_FILE_OVERRIDES = {
    "player.cpp": "match_engine",
    "database_summary.cpp": "editor_persistence",
    "comp_editor.cpp": "editor_persistence",
}
PATH_RE = re.compile(r"^(?:\.\." + re.escape(SEP) + r")*" +
                     r"((?:[A-Za-z0-9_.\- ]+" + re.escape(SEP) + r")*" +
                     r"[A-Za-z0-9_.\- ]+\.(?:cpp|cc|cxx|hpp|inl|h))$")


def path_subsystem(path: str) -> str:
    name = path.rsplit(SEP, 1)[-1]
    if name in PATH_FILE_OVERRIDES:
        return PATH_FILE_OVERRIDES[name]
    for prefix, key in PATH_DIRS:
        if path.startswith(prefix):
            return key
    return DEFAULT_KEY


def source_path_census(pe: C.PeImage, all_strings: list[dict]) -> dict:
    """Embedded __FILE__/assert paths: module name -> subsystem + owning function."""
    ri = C.RefIndex(pe)
    rows = []
    for s in all_strings:
        m = PATH_RE.match(s["text"].strip())
        if not m:
            continue
        path = m.group(1)
        subsys = path_subsystem(path)
        hits = [h for h in ri.find(s["va"]) if h["kind"] == "rip" and h.get("owner")]
        rows.append({"path": path, "file": path.rsplit(SEP, 1)[-1],
                     "subsystem": subsys, "va": hex(s["va"]),
                     "owners": sorted({hex(h["owner"]["start"]) for h in hits})})
    by_key = collections.Counter(r["subsystem"] for r in rows)
    by_dir = collections.Counter(
        SEP.join(r["path"].split(SEP)[:-1]) or "(root)" for r in rows)
    return {"count": len(rows),
            "by_subsystem": dict(by_key.most_common()),
            "by_directory": dict(by_dir.most_common()),
            "modules": rows}


def residual_probe(pe: C.PeImage, counter: collections.Counter,
                   all_strings: list[dict], top: int = 20) -> list[dict]:
    """Label the residual's own anchor functions by disassembling them and
    classifying every string they reference.  This converts part of 'other' from
    'unclassified' into 'code region of subsystem X that happens to carry no
    keyword', which is the honest way to shrink the bucket."""
    uw = C.Unwind(pe)
    str_va = {s["va"]: s["text"].strip() for s in all_strings if CLEAN_RE.match(s["text"].strip())}
    out = []
    for va, n in counter.most_common(top):
        o = uw.owner(va)
        if not o:
            continue
        info = function_strings(pe, o["start"], o["end"], str_va)
        out.append({"va": hex(va), "residual_strings": n,
                    "span": [hex(o["start"]), hex(o["end"])],
                    "size": o["end"] - o["start"], **info})
    return out


def reverse_pass(pe: C.PeImage, all_strings: list[dict]) -> list[dict]:
    """Uses *all* printable runs (not only the quality-filtered set) so an anchor
    is not reported as string-less just because its strings were filtered out."""
    uw = C.Unwind(pe)
    str_va = {s["va"]: s["text"].strip() for s in all_strings if CLEAN_RE.match(s["text"].strip())}
    out = []
    for va_s, role in CURATED_ANCHORS:
        va = int(va_s, 16)
        o = uw.owner(va)
        if not o:
            out.append({"va": va_s, "role": role, "span": None,
                        "note": "no RUNTIME_FUNCTION (trampoline / entry shim)"})
            continue
        info = function_strings(pe, o["start"], o["end"], str_va)
        out.append({"va": va_s, "role": role,
                    "span": [hex(o["start"]), hex(o["end"])],
                    "size": o["end"] - o["start"], **info})
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pe", default=str(ROOT / "input" / "editor.exe"))
    ap.add_argument("--out", default=str(ROOT / "reports" / "editor_gen" / "editor_exe_map.json"))
    ap.add_argument("--per-subsystem", type=int, default=40,
                    help="sampling cap for subsystems with more than 100 distinct strings; "
                         "0 = resolve every string (adds seconds, recommended for reports)")
    ap.add_argument("--resolve-all", action="store_true",
                    help="same as --per-subsystem 0")
    args = ap.parse_args()

    t0 = time.time()
    pe = C.PeImage(args.pe)
    rows, census, raw = collect_strings(pe)
    rtti = [{"va": s["va"], "section": s["section"], "text": s["text"].strip(),
             "class": RTTI_RE.match(s["text"].strip()).group(1)}
            for s in raw if RTTI_RE.match(s["text"].strip())]
    ns_census, _ = rtti_census(rtti)
    print(f"[strings] raw={census['raw_runs']} kept={census['kept']} "
          f"rtti={census['rtti']} ({time.time() - t0:.1f}s)")

    samples = pick_samples(rows, 0 if args.resolve_all else args.per_subsystem)
    res = resolve(samples, pe)
    print(f"[refs] sampled={sum(len(v) for v in samples.values())} "
          f"strings without owner={res['unresolved']} ({res['seconds']}s)")

    by_key = collections.Counter(r["subsystem"] for r in rows)
    rtti_by_key = collections.Counter(v["subsystem"] for v in ns_census.values()
                                      if v["subsystem"] != DEFAULT_KEY)
    titles = {r["key"]: r["title"] for r in RULES}
    titles[DEFAULT_KEY] = DEFAULT_TITLE
    titles["generic_diagnostics"] = "无子系统词汇的通用诊断串（断言/参数检查）"
    notes = {r["key"]: r["notes"] for r in RULES}

    subsystems = []
    anchor_cache: dict = {}
    for key, n in by_key.most_common():
        if key == DEFAULT_KEY:
            continue
        ar = anchor_rows(res["owners"][key], pe, raw, key, cache=anchor_cache)
        ns_here = {ns: v for ns, v in ns_census.items() if v["subsystem"] == key}
        subsystems.append({
            "key": key,
            "title": titles.get(key, key),
            "note": notes.get(key),
            "strings": n,
            "rtti_classes": sum(v["classes"] for v in ns_here.values()),
            "rtti_namespaces": {ns: v["classes"] for ns, v in ns_here.items()},
            "sample": res["detail"].get(key, [])[:12],
            "anchors": ar["anchors"],
            "hubs_rejected": ar["hubs"],
            "anchor_functions": len(res["owners"][key]),
        })
    other = by_key[DEFAULT_KEY]
    other_ar = anchor_rows(res["owners"][DEFAULT_KEY], pe, raw, DEFAULT_KEY,
                           cache=anchor_cache)
    other_anchors = other_ar["anchors"]
    resid = residual_probe(pe, res["owners"][DEFAULT_KEY], raw)
    paths = source_path_census(pe, raw)
    print(f"\n[paths] {paths['count']} embedded source paths -> "
          f"{paths['by_subsystem']}")
    print("\n[residual] top 'other' anchors re-labelled by their own string mix")
    for r in resid:
        print(f"  {r['va']:12s} {str(r.get('dominant')):20s} residual={r['residual_strings']:2d} "
              f"all_strings={r.get('strings_found', 0):3d}  {r.get('subsystems')}")
    rev = reverse_pass(pe, raw)
    print("\n[reverse] curated anchors -> dominant subsystem from their own strings")
    for r in rev:
        dom = r.get("dominant")
        extra = ""
        if r.get("pointer_tables"):
            extra = f" +{len(r['pointer_tables'])} ptr-table(s)"
        print(f"  {r['va']:12s} {str(dom):22s} "
              f"strings={r.get('strings_found', 0):3d}{extra:22s} {r['role']}")

    doc = {
        "generated_by": "scripts/b38_exe_map.py",
        "file": str(Path(args.pe)),
        "sha256": __import__("hashlib").sha256(pe.data).hexdigest(),
        "resolve_mode": "all" if args.resolve_all else f"cap={args.per_subsystem}",
        "evidence_level": "L3 (static string + RTTI clustering, no real load)",
        "method": {
            "strings": "printable ASCII runs >= 4 chars, then a quality filter that rejects "
                       "disassembly letter soup / hex / base64 / single-char dominance / "
                       "too-few vowels / path prefixes",
            "classify": "first matching keyword rule; rules ordered most-specific first, "
                        "short plain keywords matched on word boundaries",
            "rtti": "MSVC type descriptors `.?AV<CLASS>@<ns>@@` in .sbss; outermost namespace "
                    "counted independently of the keyword rules as a second signal",
            "anchors": "RefIndex RIP-relative + qword xrefs -> owning RUNTIME_FUNCTION; candidates "
                       "ranked by number of distinct strings reaching them, then re-validated by "
                       "disassembling the function and requiring the subsystem to be its own "
                       "dominant string class with purity >= 0.5 (rejects generic hubs)",
            "reverse": "curated anchors from earlier reports are re-derived: their own function "
                       "body is disassembled and the strings it RIP-references are classified, "
                       "so the subsystem label is a property of the function, not of a keyword list",
            "source_paths": "112 embedded `..\\\\code\\\\comp\\\\fixture_rules.cpp` style paths are "
                            "mapped by directory prefix to a subsystem and resolved to their "
                            "owning function: module provenance rather than vocabulary guesswork",
            "limit": "residual 'other' still holds ~15k low-signal strings; anchors are the "
                     "functions that reference an assigned string and pass the purity check, "
                     "not the complete function list of a subsystem",
        },
        "census": census,
        "subsystem_count": len(subsystems),
        "subsystems": subsystems,
        "rtti_namespaces": ns_census,
        "curated_anchors": rev,
        "residual_anchors": resid,
        "source_paths": paths,
        "other": {"strings": other, "anchors": other_anchors},
    }
    Path(args.out).write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")

    print(f"\n{'subsystem':26s} {'strings':>8s} {'rtti':>6s} {'funcs':>6s} {'anchors':>7s}  top anchor (purity)")
    for s in subsystems:
        top = (f"{s['anchors'][0]['va']} ({s['anchors'][0]['purity']})"
               if s["anchors"] else "-")
        print(f"{s['key']:26s} {s['strings']:8d} {s['rtti_classes']:6d} "
              f"{s['anchor_functions']:6d} {len(s['anchors']):7d}  {top}")
    print(f"{'other(residual)':26s} {other:8d} {'-':>6s} "
          f"{len(res['owners'][DEFAULT_KEY]):6d} {len(other_anchors):7d}  "
          f"{(other_anchors[0]['va'] if other_anchors else '-')}")
    print(f"\nwrote {args.out}  ({time.time() - t0:.1f}s total)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
