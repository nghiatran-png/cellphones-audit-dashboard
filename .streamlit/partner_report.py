# -*- coding: utf-8 -*-
"""
partner_report.py  –  Báo cáo tháng cho đối tác CellphoneS, có so sánh với tháng trước.

Đặt cùng thư mục với app.py (repo cellphones-audit-dashboard). Không phụ thuộc Streamlit nên chạy được cả trong app lẫn script tự động.

Luồng:
  1. load_audit(bytes)            : đọc file Excel kết quả audit của THÁNG HIỆN TẠI (sheet Trade Audit, Trade Audit (bóc hộp),
                                    Trade Audit Plus, Mystery).
  2. compute_metrics(frames)      : tính các chỉ số theo đúng logic của báo cáo đối tác
                                      Trade  = Yes / (Yes + No), Result trống không tính mẫu số
                                      Plus   = SUM(Thực đạt) / SUM(Thang điểm)
                                      Mystery= trung bình cột Trả lời, loại mục "Thông Tin Chung"
  3. parse_prev_ppt(bytes)        : đọc file PPT báo cáo THÁNG TRƯỚC (mẫu đã gửi đối tác) lấy lại các chỉ số để so sánh.
  4. build_partner_ppt(cur, prev) : xuất file PPT 12 slide cùng kiểu trình bày với mẫu, có cột so sánh với tháng trước.
"""
from __future__ import annotations

import io
import math
import re
import unicodedata

import numpy as np
import pandas as pd

BRAND, INK, MUTED, LIGHT, PINK, LINE = "E3131B", "18181B", "667085", "F3F4F6", "FFF0F1", "D9DDE3"
GREY_BAR, OK, WARN = "BFC5CF", "12B76A", "F79009"

PROV_NAME = {"BGI": "Bắc Giang", "LSO": "Lạng Sơn", "GLA": "Gia Lai", "BNI": "Bắc Ninh", "HNO": "Hà Nội", "DNA": "Đà Nẵng",
             "HTI": "Hà Tĩnh", "HDU": "Hải Dương", "HPH": "Hải Phòng", "HUE": "Huế", "NDI": "Nam Định", "NAN": "Nghệ An",
             "PTH": "Phú Thọ", "QBI": "Quảng Bình", "QNI": "Quảng Ninh", "TBI": "Thái Bình", "TNG": "Thái Nguyên",
             "NBI": "Ninh Bình", "THO": "Thanh Hóa", "VPH": "Vĩnh Phúc", "BDI": "Bình Định", "BPH": "Bình Phước",
             "BTH": "Bình Thuận", "DLA": "Đắk Lắk", "KHO": "Khánh Hoà", "LDO": "Lâm Đồng", "NTH": "Ninh Thuận",
             "QNG": "Quảng Ngãi", "TNI": "Tây Ninh", "BRI": "Bà Rịa Vũng Tàu", "BDU": "Bình Dương", "DON": "Đồng Nai",
             "HCM": "Hồ Chí Minh", "BTR": "Bến Tre", "TGI": "Tiền Giang", "TVI": "Trà Vinh", "AGI": "An Giang",
             "DTH": "Đồng Tháp", "LAN": "Long An", "BLI": "Bạc Liêu", "CMA": "Cà Mau", "CTH": "Cần Thơ", "KGI": "Kiên Giang",
             "STR": "Sóc Trăng", "VLO": "Vĩnh Long", "VTA": "Vũng Tàu"}
# Chỉ dùng khi file thiếu cột "Miền" (file Excel kết quả audit chuẩn đã có cột này)
NORTH = {"BGI", "LSO", "BNI", "HNO", "HDU", "HPH", "NDI", "PTH", "QNI", "TBI", "TNG", "NBI", "VPH", "THO", "NAN", "HTI"}


def norm(v) -> str:
    try:
        if v is None or pd.isna(v):
            return ""
    except (TypeError, ValueError):
        pass
    s = str(v).replace("​", "").replace("\xa0", " ").strip().lower().replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip()


# =====================================================================================================================
# 1. Đọc file Excel kết quả audit
# =====================================================================================================================
COLS = {"plan": {"plan", "ten plan"}, "round": {"cham"}, "system": {"he thong"}, "store": {"ma cua hang"},
        "province": {"tinh"}, "region": {"mien"}, "date": {"ngay thuc hien"}, "type": {"trade audit type"},
        "qc": {"qc status"}, "plan_status": {"status plan"},
        "category": {"category", "hang muc chi tiet"}, "sub": {"sub-category"}, "kpi": {"kpi"}, "result": {"result", "ket qua"},
        "msnv": {"msnv"}, "qcode": {"ma cau hoi"}, "scale": {"thang diem"}, "got": {"thuc dat"}, "answer": {"tra loi"},
        "a_now": {"tra loi ngay"}, "a_sub": {"tra loi phu", "tra loi phu (~3 min)"}, "a_doc": {"tra loi co tai lieu"},
        "a_view": {"co xem tai lieu"}}
ANS_COLS = ["a_now", "a_sub", "a_doc", "a_view"]
ALIAS = {a: k for k, v in COLS.items() for a in v}
REQUIRED = {"trade": ["result", "store"], "trade_boc": ["result", "store"], "plus": ["scale", "got", "store"],
            "mystery": ["answer", "category", "store"]}


def sheet_kind(name: str):
    n = norm(name)
    if "mystery" in n:
        return "mystery"
    if "trade" in n and "plus" in n:
        return "plus"
    if "trade" in n and "boc hop" in n:
        return "trade_boc"
    if n in ("trade audit", "trade"):
        return "trade"
    return None


def load_audit(data: bytes) -> dict:
    """Đọc các sheet cần thiết. Trả về {'trade','trade_boc','plus','mystery','missing'}; 'missing' liệt kê cột thiếu."""
    xls = pd.ExcelFile(io.BytesIO(data))
    out, missing = {}, []
    for sh in xls.sheet_names:
        kind = sheet_kind(sh)
        if kind is None or kind in out:
            continue
        df = pd.read_excel(xls, sheet_name=sh, usecols=lambda c: norm(c) in ALIAS)
        ren, seen = {}, set()
        for c in df.columns:
            k = ALIAS[norm(c)]
            if k not in seen:
                ren[c], _ = k, seen.add(k)
        df = df[list(ren)].rename(columns=ren)
        if kind == "mystery" and "answer" not in df.columns and "result" in df.columns:  # raw dashboard: cột Result thay cho Trả lời
            df["answer"] = df["result"]
        lack = [c for c in REQUIRED[kind] if c not in df.columns]
        if lack:
            missing.append(f"Sheet '{sh}' thiếu cột: {', '.join(lack)}")
            continue
        out[kind] = df
    out["missing"] = missing
    return out


def merge_frames(parts: list) -> dict:
    """Gộp nhiều file (ví dụ raw Lần 1 + raw Lần 2) thành một bộ dữ liệu."""
    out = {"missing": []}
    for p in parts:
        out["missing"] += p.get("missing", [])
        for k, v in p.items():
            if k != "missing":
                out[k] = pd.concat([out[k], v], ignore_index=True) if k in out else v
    return out


# =====================================================================================================================
# 2. Tính chỉ số tháng
# =====================================================================================================================
def type_group(t) -> str:
    n = norm(t)
    if "demo" in n:
        return "DEMO"
    if n.startswith("tu "):
        return "Tủ máy"
    if "vach" in n:
        return "Vách/đảo"
    if "dienthoaivui" in n:
        return "Dienthoaivui"
    if "cellphones" in n:
        return "CellphoneS"
    return str(t).strip() or "Khác"


def _std_geo(df: pd.DataFrame, warnings: list, regmap: dict | None = None) -> pd.DataFrame:
    df = df.copy()
    df["store"] = df["store"].astype(str).str.strip().str.upper()
    code = df["store"].str.split("-").str[1]
    if "province" not in df.columns:
        df["province"] = code.map(PROV_NAME).fillna("")
    reg = (df["region"] if "region" in df.columns else pd.Series(np.nan, index=df.index)).astype(str).str.strip()
    reg = reg.replace({"nan": np.nan, "": np.nan, "None": np.nan})
    known = reg.groupby(df["store"]).agg(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan)  # miền của cửa hàng lấy từ dòng khác
    reg = reg.fillna(df["store"].map(known)).fillna(df["store"].map(regmap or {}))
    guess = reg.isna()
    if guess.any():
        warnings.append(f"{df.loc[guess, 'store'].nunique()} cửa hàng không có thông tin Miền trong file: tạm suy ra từ mã tỉnh.")
    df["region"] = reg.fillna(pd.Series(np.where(code.isin(NORTH), "Miền Bắc", "Miền Nam"), index=df.index))
    df["system"] = (df["system"] if "system" in df.columns else df["store"].str.split("-").str[0]).astype(str).str.strip().str.upper()
    return df


def _yn(s: pd.Series):
    return (s == "yes").sum(), (s == "no").sum()


def _rate(y, n):
    return y / (y + n) if (y + n) else float("nan")


def _trade_block(tr: pd.DataFrame, total_rows: int, top_n=8) -> dict:
    y, n = _yn(tr["res"])
    scored = tr[tr["res"].isin(["yes", "no"])]
    b = {"yes": int(y), "no": int(n), "blank": int(total_rows - len(scored)), "rate": _rate(y, n), "checkpoints": int(y + n),
         "stores": int(tr["store"].nunique()), "visits": int(tr["plan"].nunique()) if "plan" in tr.columns else 0}
    g = scored.groupby("group")["res"].agg(yes=lambda s: (s == "yes").sum(), no=lambda s: (s == "no").sum())
    b["by_group"] = {k: {"yes": int(r.yes), "no": int(r.no), "rate": _rate(r.yes, r.no)} for k, r in g.iterrows()}
    g = scored.groupby("region")["res"].agg(yes=lambda s: (s == "yes").sum(), no=lambda s: (s == "no").sum())
    b["by_region"] = {k: {"yes": int(r.yes), "no": int(r.no), "rate": _rate(r.yes, r.no)} for k, r in g.iterrows()}
    if "kpi" in scored.columns:
        k = scored.groupby("kpi")["res"].agg(yes=lambda s: (s == "yes").sum(), no=lambda s: (s == "no").sum()).reset_index()
        k["rate"] = k["yes"] / (k["yes"] + k["no"])
        b["kpi"] = k.sort_values("no", ascending=False).head(top_n).reset_index(drop=True)
        b["no_total"] = int(n)
    if "category" in scored.columns:
        c = scored.groupby("category")["res"].agg(yes=lambda s: (s == "yes").sum(), no=lambda s: (s == "no").sum()).reset_index()
        c["n"] = c["yes"] + c["no"]
        c["rate"] = c["yes"] / c["n"]
        b["category"] = c[c["n"] >= 300].sort_values("rate", ascending=False).reset_index(drop=True)
    s = scored.groupby("store").agg(province=("province", "first"), region=("region", "first"), system=("system", "first"),
                                    yes=("res", lambda x: (x == "yes").sum()), no=("res", lambda x: (x == "no").sum())).reset_index()
    s["graded"] = s["yes"] + s["no"]
    s["rate"] = s["yes"] / s["graded"]
    b["stores_tbl"] = s[s["graded"] >= 50].reset_index(drop=True)
    return b


QC_OK = {"done", "pass", "passed", "approved", "approve", "ok", "completed"}


def _truthy(v) -> bool:
    try:
        if v is None or pd.isna(v):
            return False
    except (TypeError, ValueError):
        pass
    if isinstance(v, (bool, int, float, np.number)):
        return bool(v)
    return str(v).strip().lower() in {"true", "1", "yes", "y", "x", "co", "ok"}


def _only_qc(df: pd.DataFrame):
    """Giữ các dòng thuộc plan QC đã duyệt (nếu file có cột QC Status). Trả về (df, số dòng gốc)."""
    if df is None or "qc" not in df.columns:
        return df, None
    keep = df["qc"].astype(str).str.strip().str.lower().isin(QC_OK)
    return df[keep], len(df)


def compute_metrics(frames: dict, month: str | None = None, source: str = "", only_qc_done: bool = True,
                    region_map: dict | None = None) -> dict:
    """month dạng 'MM.YYYY'. Bỏ trống thì suy ra từ tiền tố của cột Plan (ví dụ 202610_...).
    only_qc_done=True: chỉ tính các plan có QC Status = done (raw của dashboard còn cả plan chưa duyệt).
    region_map: {mã cửa hàng: 'Miền Bắc'/'Miền Nam'...} (lấy từ danh sách cửa hàng của dashboard) khi file raw không có cột Miền."""
    warn = list(frames.get("missing", []))
    m = {"warnings": warn, "source": source, "only_qc_done": only_qc_done}
    regmap = {str(k).strip().upper(): v for k, v in (region_map or {}).items() if v}
    my0 = frames.get("mystery")
    if my0 is not None and "region" in my0.columns:  # raw dashboard: sheet Mystery có cột Miền cho các cửa hàng Mystery
        t = my0[["store", "region"]].dropna()
        for k, v in zip(t["store"].astype(str).str.strip().str.upper(), t["region"].astype(str).str.strip()):
            regmap.setdefault(k, v)
    if only_qc_done:
        frames = dict(frames)
        cnt = {}
        for k in ("trade", "trade_boc", "plus", "mystery"):
            if k in frames:
                frames[k], n0 = _only_qc(frames[k])
                if n0 is not None:
                    cnt[k] = (len(frames[k]), n0)
        m["qc_filter"] = cnt
    parts = [frames[k] for k in ("trade", "trade_boc") if k in frames]
    if parts:
        tr = pd.concat(parts, ignore_index=True)
        key = [c for c in ("plan", "round", "store", "type", "category", "sub", "kpi") if c in tr.columns]
        n0 = len(tr)
        tr = tr.drop_duplicates(subset=key)
        if n0 - len(tr):
            warn.append(f"Đã loại {n0 - len(tr):,} dòng Trade trùng giữa sheet chính và sheet bóc hộp.")
        tr = _std_geo(tr, warn, regmap)
        tr["res"] = tr["result"].astype(str).str.strip().str.lower()
        tr["group"] = tr["type"].map(type_group) if "type" in tr.columns else "Khác"
        m["trade"] = _trade_block(tr, len(tr))
        d = tr[tr["system"] == "DTV"]
        m["dtv"] = _trade_block(d, len(d), top_n=6) if len(d) else None
        if month is None and "plan" in tr.columns:
            mm = re.match(r"^(\d{4})(\d{2})_", str(tr["plan"].dropna().iloc[0])) if tr["plan"].notna().any() else None
            month = f"{mm.group(2)}.{mm.group(1)}" if mm else None
    pl = frames.get("plus")
    if pl is not None:
        pl = _std_geo(pl, warn, regmap)
        pl["scale"] = pd.to_numeric(pl["scale"], errors="coerce")
        pl["got"] = pd.to_numeric(pl["got"], errors="coerce")
        if pl["got"].notna().sum() == 0 and any(c in pl.columns for c in ANS_COLS):
            # raw dashboard không có cột 'Thực đạt': ước tính = thang điểm của câu đã được trả lời (cùng cách tính của tab Trả bài Plus)
            ok = pd.Series(False, index=pl.index)
            for c in ANS_COLS:
                if c in pl.columns:
                    ok |= pl[c].map(_truthy)
            pl["got"] = pl["scale"].where(ok, 0)
            m["plus_estimated"] = True
            warn.append("Raw không có cột 'Thực đạt': điểm Plus tính ước lượng = thang điểm của các câu đã trả lời, có thể lệch nhẹ so với điểm chính thức.")
        sc = pl[pl["scale"].fillna(0) > 0]
        sg, st_ = float(sc["got"].sum()), float(sc["scale"].sum())
        b = {"got": sg, "scale": st_, "rate": sg / st_ if st_ else float("nan"), "gap": st_ - sg,
             "plans": int(pl["plan"].nunique()) if "plan" in pl.columns else 0, "stores": int(pl["store"].nunique()),
             "people": int(pl["msnv"].nunique()) if "msnv" in pl.columns else 0}
        r = sc.groupby("region").agg(got=("got", "sum"), scale=("scale", "sum"))
        b["by_region"] = {k: {"rate": v.got / v.scale, "gap": v.scale - v.got} for k, v in r.iterrows()}
        if "qcode" in sc.columns:
            q = sc.groupby("qcode").agg(got=("got", "sum"), scale=("scale", "sum")).reset_index()
            q["gap"], q["rate"] = q["scale"] - q["got"], q["got"] / q["scale"]
            b["by_code"] = q.sort_values("gap", ascending=False).head(8).reset_index(drop=True)
        m["plus"] = b
    my = frames.get("mystery")
    if my is not None:
        my = _std_geo(my, warn, regmap)
        my["ans"] = pd.to_numeric(my["answer"], errors="coerce")
        word = my["answer"].astype(str).str.strip().str.lower().map(
            {"yes": 1, "no": 0, "true": 1, "false": 0, "đạt": 1, "dat": 1, "không đạt": 0, "khong dat": 0})
        my["ans"] = my["ans"].fillna(word)
        v = my[(my["category"].map(norm) != "thong tin chung") & my["ans"].isin([0, 1])]
        rate = float(v["ans"].mean()) if len(v) else float("nan")
        b = {"rate": rate, "rows": int(len(v)), "fail": int((v["ans"] == 0).sum()), "stores": int(v["store"].nunique()),
             "plans": int(v["plan"].nunique()) if "plan" in v.columns else 0}
        c = v.groupby("category")["ans"].agg(["mean", "size", lambda s: (s == 0).sum()]).reset_index()
        c.columns = ["category", "rate", "n", "fail"]
        b["by_category"] = c.sort_values("rate").reset_index(drop=True)
        if "kpi" in v.columns:
            k = v.groupby("kpi")["ans"].agg(["mean", "size", lambda s: (s == 0).sum()]).reset_index()
            k.columns = ["kpi", "rate", "n", "fail"]
            b["kpi"] = k.sort_values("fail", ascending=False).head(6).reset_index(drop=True)
        m["mystery"] = b
    m["month"] = month or ""
    m["warnings"] = list(dict.fromkeys(warn))
    return m


# =====================================================================================================================
# 3. Đọc PPT báo cáo tháng trước
# =====================================================================================================================
def _pct(s):
    mm = re.search(r"(-?\d+(?:[.,]\d+)?)\s*%", str(s))
    return float(mm.group(1).replace(",", ".")) / 100 if mm else None


def _num(s):
    mm = re.search(r"-?[\d.,]+", str(s))
    if not mm:
        return None
    t = mm.group(0).replace(",", "")
    try:
        return float(t)
    except ValueError:
        return None


def _kpi_key(name) -> str:
    n = norm(name)
    for k, kw in (("dtv", "dtv"), ("plus", "plus"), ("mystery", "mystery"), ("trade", "trade")):
        if kw in n:
            return k
    return n


def parse_prev_ppt(data: bytes) -> dict:
    """Lấy lại chỉ số từ PPT báo cáo tháng trước (đúng mẫu NEXUS_CellphoneS_Monthly_Audit_Report_MM_YYYY)."""
    from pptx import Presentation

    prs = Presentation(io.BytesIO(data))
    prev = {"month": "", "rates": {}, "trend": {}, "group": {}, "region": {}, "kpi": {}, "plus_region": {}, "plus_code": {},
            "mystery_cat": {}, "dtv_region": {}, "found": []}
    for s in prs.slides:
        texts = [sh.text_frame.text.strip() for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        for t in texts:
            mm = re.search(r"report\s*•\s*(\d{1,2})\.(\d{4})", t, re.I)
            if mm and not prev["month"]:
                prev["month"] = f"{int(mm.group(1)):02d}.{mm.group(2)}"
        kicker = next((t for t in texts if t.isupper() and len(t) < 40), "")
        sec = ("dtv" if "DTV" in kicker else "plus" if "PLUS" in kicker else "mystery" if "MYSTERY" in kicker
               else "trade" if "TRADE" in kicker else "")
        joined = " ".join(texts)
        for sh in s.shapes:
            if getattr(sh, "has_table", False) and sh.has_table:
                rows = [[c.text.strip() for c in r.cells] for r in sh.table.rows]
                if not rows:
                    continue
                h0 = norm(rows[0][0])
                if h0 == "kpi" and len(rows[0]) >= 4 and "mom" in norm(rows[0][3]):  # bảng xu hướng: KPI | tháng-1 | tháng | MoM
                    for r in rows[1:]:
                        v = _pct(r[2])
                        if v is not None:
                            prev["rates"][_kpi_key(r[0])] = v
                    prev["found"].append("rates")
                elif h0 == "kpi" and len(rows[0]) == 3 and "khong dat" in norm(rows[0][1]) and sec == "trade" \
                        and "gay mat diem" in norm(joined) and not prev["kpi"]:
                    for r in rows[1:]:
                        prev["kpi"][r[0].replace("…", "")] = (_num(r[1]), _pct(r[2]))
                    prev["found"].append("kpi")
                elif h0 == "vung" and len(rows[0]) >= 4:
                    tgt = {"trade": "region", "dtv": "dtv_region", "plus": "plus_region"}.get(sec)
                    if tgt and not prev[tgt]:
                        for r in rows[1:]:
                            v = _pct(r[2])
                            if v is not None:
                                prev[tgt][r[0]] = v
                        prev["found"].append(tgt)
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch = sh.chart
                try:
                    cats, series = list(ch.plots[0].categories), list(ch.plots[0].series)
                except Exception:  # noqa: BLE001
                    continue
                if ch.chart_type == 65 and len(series) >= 2 and not prev["trend"]:  # LINE_MARKERS: xu hướng nhiều tháng
                    labs = []
                    for c in cats:
                        try:
                            f = float(c)
                            labs.append(f"{int(f):02d}.{int(round((f - int(f)) * 10000))}")
                        except ValueError:
                            labs.append(str(c))
                    prev["trend"] = {"months": labs, "series": [[v for v in se.values] for se in series]}
                    prev["found"].append("trend")
                elif sec == "trade" and "theo hang muc" in norm(joined) and not prev["group"] and len(series) == 1:
                    prev["group"] = {str(c): float(v) for c, v in zip(cats, series[0].values) if v is not None}
                    prev["found"].append("group")
    # gắn chuỗi xu hướng với từng KPI bằng cách khớp giá trị cuối chuỗi với giá trị tháng ở bảng
    tr = prev.pop("trend", {})
    prev["trend"] = {}
    if tr:
        used = set()
        for k, v in prev["rates"].items():
            best = None
            for i, se in enumerate(tr["series"]):
                last = next((x for x in reversed(se) if x is not None), None)
                if i not in used and last is not None and abs(last - v) < 0.0015 and (best is None or abs(last - v) < best[0]):
                    best = (abs(last - v), i)
            if best:
                used.add(best[1])
                prev["trend"][k] = dict(zip(tr["months"], tr["series"][best[1]]))
    return prev


# =====================================================================================================================
# 4. Xuất PPT 12 slide, kiểu trình bày theo mẫu báo cáo đối tác
# =====================================================================================================================
def _f(v, nd=1):
    return "—" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v * 100:.{nd}f}%"


def _mom(c, p):
    if c is None or p is None or (isinstance(c, float) and math.isnan(c)):
        return None
    return (c - p) * 100


def _mom_txt(d, label="T"):
    return "chưa có kỳ trước" if d is None else f"so với {label}: {d:+.1f} điểm %"


def _eval(d, tol=0.5):
    return "—" if d is None else ("Ổn định" if abs(d) < tol else ("Cải thiện" if d > 0 else "Giảm"))


def _short(s, n=34):
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def _kmatch(name, d):
    """Tìm tiêu chí tương ứng ở tháng trước (PPT cũ có thể bị cắt ngắn bằng …)."""
    a = norm(name)
    for k, v in d.items():
        b = norm(k)
        if b and (a == b or a.startswith(b[:22]) or b.startswith(a[:22])):
            return v
    return None


class _Deck:
    def __init__(self, month: str):
        from pptx import Presentation
        from pptx.util import Inches
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.month, self.n = month, 0

    # -- primitives
    def _rgb(self, h):
        from pptx.dml.color import RGBColor
        return RGBColor.from_string(h)

    def text(self, sl, x, y, w, h, s, size=9.8, bold=False, color=INK, align=None):
        from pptx.util import Inches, Pt
        from pptx.enum.text import PP_ALIGN
        tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        for i, ln in enumerate(s if isinstance(s, list) else [s]):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align or PP_ALIGN.LEFT
            r = p.add_run()
            r.text = str(ln)
            r.font.size, r.font.bold, r.font.name = Pt(size), bold, "Arial"
            r.font.color.rgb = self._rgb(color)
        return tb

    def rect(self, sl, x, y, w, h, fill, rounded=False):
        from pptx.util import Inches
        from pptx.enum.shapes import MSO_SHAPE
        shp = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        if rounded:
            shp.adjustments[0] = 0.06
        shp.fill.solid()
        shp.fill.fore_color.rgb = self._rgb(fill)
        shp.line.fill.background()
        shp.shadow.inherit = False
        return shp

    def slide(self, kicker, title, sub=""):
        sl = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.n += 1
        self.rect(sl, 0.27, 0, 0.04, 7.5, BRAND)
        self.text(sl, 0.54, 0.27, 11.67, 0.25, kicker, 9.8, True, BRAND)
        self.text(sl, 0.54, 0.57, 12.19, 0.48, title, 18.7 if len(title) < 70 else 16, True, INK)
        if sub:
            self.text(sl, 0.54, 1.05, 12.19, 0.29, sub, 10.5, False, MUTED)
        self.rect(sl, 0.54, 1.45, 12.19, 0.02, LINE)
        from pptx.enum.text import PP_ALIGN
        self.text(sl, 0.38, 7.13, 3.4, 0.19, f"CellphoneS report • {self.month}", 8.2, False, MUTED)
        self.text(sl, 12.29, 7.13, 0.58, 0.19, str(self.n), 8.2, False, MUTED, PP_ALIGN.RIGHT)
        return sl

    def card(self, sl, x, y, w, label, value, sub=""):
        self.rect(sl, x, y, w, 0.05, BRAND)
        self.text(sl, x, y + 0.13, w, 0.24, label, 9.8, False, MUTED)
        self.text(sl, x, y + 0.41, w, 0.46, value, 22.5, True, INK)
        if sub:
            self.text(sl, x, y + 0.88, w, 0.29, sub, 9.0, False, MUTED)

    def box(self, sl, x, y, w, h, title, body, pink=False):
        self.rect(sl, x, y, w, h, PINK if pink else LIGHT, True)
        self.text(sl, x + 0.17, y + 0.11, w - 0.34, 0.23, title, 9.8, True, BRAND)
        self.text(sl, x + 0.17, y + 0.38, w - 0.34, h - 0.45, body, 9.8, False, INK)

    def table(self, sl, df, x, y, w, col_w=None, size=9, row_h=0.28):
        from pptx.util import Inches, Pt
        from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
        rows, cols = len(df) + 1, len(df.columns)
        shp = sl.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(row_h * rows))
        tb = shp.table
        cw = col_w or [w / cols] * cols
        for j, c in enumerate(cw):
            tb.columns[j].width = Inches(c)
        for i in range(rows):
            tb.rows[i].height = Inches(row_h)
            for j, col in enumerate(df.columns):
                cell = tb.cell(i, j)
                v = col if i == 0 else df.iloc[i - 1, j]
                cell.text = ""
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.LEFT if j == 0 or (i and isinstance(v, str) and not re.match(r"^[+\-−]?[\d.,]+", v)) else PP_ALIGN.RIGHT
                r = p.add_run()
                r.text = str(v)
                r.font.size, r.font.name, r.font.bold = Pt(size), "Arial", i == 0
                r.font.color.rgb = self._rgb("FFFFFF" if i == 0 else INK)
                cell.margin_left = cell.margin_right = Inches(0.06)
                cell.margin_top = cell.margin_bottom = Inches(0.02)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = self._rgb(INK if i == 0 else ("FFFFFF" if i % 2 else LIGHT))

    def chart(self, sl, kind, cats, series, x, y, w, h, colors, fmt="0.0%", legend=True, maxv=None, minv=None):
        from pptx.chart.data import CategoryChartData
        from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION, XL_LABEL_POSITION
        from pptx.util import Pt
        cd = CategoryChartData()
        cd.categories = [_short(c, 26) for c in cats]
        for nm, vals in series:
            cd.add_series(nm, [None if (v is None or (isinstance(v, float) and math.isnan(v))) else float(v) for v in vals])
        from pptx.util import Inches
        gf = sl.shapes.add_chart(getattr(XL_CHART_TYPE, kind), Inches(x), Inches(y), Inches(w), Inches(h), cd)
        ch = gf.chart
        ch.font.size, ch.font.name = Pt(9), "Arial"
        ch.font.color.rgb = self._rgb(MUTED)
        ch.has_title = False
        ch.has_legend = legend and len(series) > 1
        if ch.has_legend:
            ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
        plot = ch.plots[0]
        if kind.startswith("BAR") or kind.startswith("COLUMN"):
            plot.gap_width = 60
        plot.has_data_labels = True
        dl = plot.data_labels
        dl.number_format, dl.number_format_is_linked = fmt, False
        dl.font.size = Pt(8.5)
        if kind != "LINE_MARKERS":
            dl.position = XL_LABEL_POSITION.OUTSIDE_END
        for s, c in zip(plot.series, colors):
            if kind == "LINE_MARKERS":
                s.format.line.color.rgb = self._rgb(c)
                s.format.line.width = Pt(2.25)
                s.smooth = False
                s.marker.format.fill.solid()
                s.marker.format.fill.fore_color.rgb = self._rgb(c)
            else:
                s.format.fill.solid()
                s.format.fill.fore_color.rgb = self._rgb(c)
        va = ch.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = self._rgb(LINE)
        va.tick_labels.number_format, va.tick_labels.number_format_is_linked = fmt, False
        if maxv is not None:
            va.maximum_scale = maxv
        if minv is not None:
            va.minimum_scale = minv
        if kind.startswith("BAR"):
            ch.category_axis.reverse_order = True
        return gf


def _next_month(month: str) -> str:
    try:
        mm, yy = month.split(".")
        n = int(mm) % 12 + 1
        return f"tháng {n}"
    except ValueError:
        return "tháng sau"


def build_partner_ppt(cur: dict, prev: dict | None = None, month: str | None = None) -> bytes:
    prev = prev or {}
    month = month or cur.get("month") or ""
    pm = prev.get("month", "")
    try:
        PL = f"T{int(pm.split('.')[0])}"
    except (ValueError, IndexError):
        PL = "kỳ trước"
    nxt = _next_month(month)
    D = _Deck(month)
    tr, dtv, pl, my = cur.get("trade"), cur.get("dtv"), cur.get("plus"), cur.get("mystery")
    pr = prev.get("rates", {})
    rate = {"trade": tr["rate"] if tr else None, "plus": pl["rate"] if pl else None, "mystery": my["rate"] if my else None,
            "dtv": dtv["rate"] if dtv else None}
    dmom = {k: _mom(rate[k], pr.get(k)) for k in rate}
    from pptx.util import Inches

    # ---- 1. Bìa
    sl = D.prs.slides.add_slide(D.prs.slide_layouts[6])
    D.n += 1
    D.rect(sl, 0, 0, 13.333, 7.5, "FFFFFF")
    D.rect(sl, 0.27, 0, 0.04, 7.5, BRAND)
    D.text(sl, 0.9, 2.4, 11, 0.9, "CellphoneS", 44, True, INK)
    D.text(sl, 0.9, 3.4, 11, 0.6, f"Báo cáo kết quả audit tháng {month}", 24, True, BRAND)
    D.text(sl, 0.9, 4.1, 11, 0.4, "Trade Audit • Trade Audit Plus • Mystery • DTV" + (f" • so sánh với tháng {pm}" if pm else ""), 12, False, MUTED)
    D.text(sl, 0.9, 6.7, 11, 0.3, "NEXUS Digital", 11, True, MUTED)

    # ---- 2. Tổng quan tháng
    sl = D.slide("BÁO CÁO CELLPHONES", f"Tổng quan tháng {month}", f"Dữ liệu dịch vụ tháng {month} • Trade Audit • Plus • Mystery • DTV")
    cw = 2.29
    items = [("Cửa hàng Trade", f"{tr['stores']:,}" if tr else "—", f"{tr['checkpoints']:,} checkpoints" if tr else ""),
             ("Trade Plus", f"{pl['stores']:,}" if pl else "—", f"{pl['plans']:,} lượt đánh giá" if pl else ""),
             ("Mystery CPS", f"{my['stores']:,}" if my else "—", f"{my['stores']:,} cửa hàng • {my['rows']:,} tiêu chí" if my else ""),
             ("Tỷ lệ đạt Trade", _f(rate["trade"]), _mom_txt(dmom["trade"], PL)),
             ("Mystery", _f(rate["mystery"]), _mom_txt(dmom["mystery"], PL))]
    for i, (a, b, c) in enumerate(items):
        D.card(sl, 0.54 + i * 2.49, 1.81, cw, a, b, c)
    D.box(sl, 0.54, 3.54, 5.83, 1.35, "Logic đọc báo cáo",
          "Trade: Đạt/(Đạt+Không đạt), dòng trống không tính. Plus: điểm thực đạt/tổng thang điểm. "
          "Mystery: loại toàn bộ dòng Thông Tin Chung khỏi mẫu số.")
    D.box(sl, 6.61, 3.54, 5.99, 1.35, "Dữ liệu thực hiện",
          f"Nguồn chính thức: {cur.get('source') or 'file kết quả audit tháng ' + month}. "
          + (f"Nguồn so sánh: báo cáo tháng {pm}. Hai kỳ dùng cùng công thức tính." if pm else "Chưa nạp báo cáo tháng trước nên chưa có cột so sánh."), pink=True)

    # ---- 3. Tổng quan kết quả
    def comp(k):
        return rate[k]
    best = max((k for k in dmom if dmom[k] is not None), key=lambda k: dmom[k], default=None)
    worst = min((k for k in dmom if dmom[k] is not None), key=lambda k: dmom[k], default=None)
    names = {"trade": "Trade", "plus": "Plus", "mystery": "Mystery", "dtv": "DTV"}
    head = (f"{names[best]} tăng nhiều nhất ({dmom[best]:+.1f} điểm %), {names[worst]} thay đổi {dmom[worst]:+.1f} điểm % so với {PL}"
            if best else "Kết quả tháng " + month)
    sl = D.slide("TỔNG QUAN KẾT QUẢ", head, f"Các nội dung cần ưu tiên trong {nxt}")
    cards = [("Trade Audit", rate["trade"], f"{tr['stores']:,} cửa hàng" if tr else "", "trade"),
             ("Trade Audit Plus", rate["plus"], f"{pl['plans']:,} lượt" if pl else "", "plus"),
             ("Mystery CPS", rate["mystery"], f"{my['plans']:,} kịch bản" if my else "", "mystery"),
             ("Trade Audit DTV", rate["dtv"], f"{dtv['stores']:,} cửa hàng" if dtv else "raw tháng này không có plan DTV", "dtv")]
    for i, (a, v, s_, k) in enumerate(cards):
        D.card(sl, 0.54 + i * 3.1, 1.81, 2.85, a, _f(v), " • ".join(x for x in (s_, _mom_txt(dmom[k], PL) if dmom[k] is not None else "") if x))
    b1 = []
    if tr:
        reg = sorted(tr["by_region"].items(), key=lambda kv: -kv[1]["rate"])
        b1.append(f"• Trade đạt {_f(tr['rate'])}, {_eval(dmom['trade']).lower()} so với {PL}.")
        if len(reg) >= 2:
            b1.append(f"• {reg[0][0]} đạt {_f(reg[0][1]['rate'])}, cao hơn {reg[-1][0]} {(reg[0][1]['rate'] - reg[-1][1]['rate']) * 100:.1f} điểm %.")
        if tr.get("kpi") is not None and len(tr["kpi"]):
            k = tr["kpi"].head(2)
            b1.append("• Lỗi lớn nhất: " + "; ".join(f"{_short(r.kpi, 40)} ({int(r.no):,} lỗi)" for r in k.itertuples()) + ".")
    b2 = []
    if pl:
        gap = pl["by_code"].iloc[0] if "by_code" in pl and len(pl["by_code"]) else None
        b2.append(f"• Plus {_f(pl['rate'])} ({_mom_txt(dmom['plus'], PL)})" + (f"; nhóm {gap.qcode} hụt {gap.gap:,.1f} điểm." if gap is not None else "."))
    if my:
        b2.append(f"• Mystery {_f(my['rate'])}; có {my['fail']:,} tiêu chí không đạt trên {my['rows']:,} tiêu chí.")
    if dtv:
        b2.append(f"• DTV {_f(dtv['rate'])} trên {dtv['stores']:,} cửa hàng ({_mom_txt(dmom['dtv'], PL)}).")
    D.box(sl, 0.54, 3.5, 5.95, 2.2, "Trade Audit", b1 or ["Chưa có dữ liệu Trade."])
    D.box(sl, 6.65, 3.5, 5.95, 2.2, "Plus, Mystery và DTV", b2 or ["Chưa có dữ liệu."], pink=True)

    # ---- 4. Trend view
    hist = {}
    for k in ("trade", "plus", "mystery", "dtv"):
        h = dict(prev.get("trend", {}).get(k, {}))
        if rate[k] is not None and not math.isnan(rate[k]):
            h[month] = rate[k]
        hist[k] = h
    sl = D.slide("TREND VIEW", f"Xu hướng kết quả đến tháng {month}", "Theo dõi Trade Audit, Trade Audit Plus, Mystery CPS và DTV qua các tháng")
    lab = [("trade", "Trade Audit"), ("plus", "Trade Plus"), ("mystery", "Mystery CPS"), ("dtv", "DTV Trade")]
    tbl = pd.DataFrame({"KPI": [b for _, b in lab], pm or "Tháng trước": [_f(pr.get(a)) for a, _ in lab], month: [_f(rate[a]) for a, _ in lab],
                        "MoM": [("—" if dmom[a] is None else f"{dmom[a]:+.1f} điểm %") for a, _ in lab],
                        "Đánh giá": [_eval(dmom[a]) for a, _ in lab]})
    D.table(sl, tbl, 0.54, 1.82, 6.25, [1.45, 1.0, 1.0, 1.3, 1.5], 9.5, 0.4)
    ch = [(b, dmom[a] if dmom[a] is not None else 0) for a, b in lab]
    D.chart(sl, "BAR_CLUSTERED", [c[0] for c in ch], [("MoM (điểm %)", [c[1] for c in ch])], 7.2, 1.7, 5.4, 2.8, [BRAND], fmt='+0.0;-0.0;0.0', legend=False)
    months = sorted({m_ for h in hist.values() for m_ in h}, key=lambda s: (s.split(".")[-1], s.split(".")[0]))
    if len(months) >= 2:
        D.chart(sl, "LINE_MARKERS", months, [(b, [hist[a].get(m_) for m_ in months]) for a, b in lab], 0.54, 4.45, 7.6, 2.55,
                [BRAND, INK, "2E90FA", WARN], fmt="0%", minv=0.4, maxv=1.0)
    trend_note = ", ".join(f"{b} {dmom[a]:+.1f}" for a, b in lab if dmom[a] is not None)
    D.box(sl, 8.4, 4.6, 4.2, 1.15, "Nhận xét", f"Biến động so với {PL} (điểm %): {trend_note}." if trend_note else "Chưa có số liệu kỳ trước để so sánh.")
    if tr and tr.get("kpi") is not None and len(tr["kpi"]):
        D.box(sl, 8.4, 5.85, 4.2, 1.1, f"Định hướng {nxt}", f"Ưu tiên xử lý lỗi {_short(tr['kpi'].iloc[0].kpi, 45)} và nhóm cửa hàng dưới 60%.", pink=True)

    # ---- 5. Trade overview
    if tr:
        sl = D.slide("TRADE AUDIT", f"Tổng quan Trade Audit: {_f(tr['rate'])} trên {tr['checkpoints']:,} checkpoints",
                     f"{tr['stores']:,} cửa hàng • {tr['yes']:,} Đạt / {tr['no']:,} Không đạt • {tr['blank']:,} dòng trống")
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt chung", _f(tr["rate"]), _mom_txt(dmom["trade"], PL)), ("Đạt", f"{tr['yes']:,}", ""),
                                         ("Không đạt", f"{tr['no']:,}", ""), ("Dòng trống", f"{tr['blank']:,}", "không tính mẫu số")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        D.text(sl, 0.54, 2.97, 5.6, 0.25, "Tỷ lệ đạt theo hạng mục", 10.5, True, INK)
        gs = sorted(tr["by_group"].items(), key=lambda kv: -kv[1]["rate"])
        pg = prev.get("group", {})
        ser = [(month, [v["rate"] for _, v in gs])]
        cols = [BRAND]
        if pg:
            ser.append((pm or "Kỳ trước", [next((x for k2, x in pg.items() if norm(k2).startswith(norm(k)[:5])), None) for k, _ in gs]))
            cols.append(GREY_BAR)
        D.chart(sl, "BAR_CLUSTERED", [k for k, _ in gs], ser, 0.52, 3.25, 5.83, 3.0, cols, maxv=1.0, minv=0)
        rg = pd.DataFrame([{"Vùng": k, pm or "Kỳ trước": _f(prev.get("region", {}).get(k)), month: _f(v["rate"]),
                            "MoM": ("—" if prev.get("region", {}).get(k) is None else f"{(v['rate'] - prev['region'][k]) * 100:+.1f} điểm %"),
                            "Không đạt": f"{v['no']:,}"} for k, v in sorted(tr["by_region"].items())])
        D.table(sl, rg, 6.93, 3.28, 5.68, [1.2, 0.9, 0.9, 1.5, 1.18], 9.5, 0.32)
        reg = sorted(tr["by_region"].items(), key=lambda kv: -kv[1]["rate"])
        note = ""
        if len(reg) >= 2:
            note = f"{reg[0][0]} đạt {_f(reg[0][1]['rate'])}, cao hơn {reg[-1][0]} {(reg[0][1]['rate'] - reg[-1][1]['rate']) * 100:.1f} điểm %. "
        note += f"{gs[-1][0]} vẫn thấp nhất ở mức {_f(gs[-1][1]['rate'])}." if gs else ""
        D.box(sl, 6.93, 4.95, 5.68, 1.2, "Nhận xét", note)

    # ---- 6. Nhóm sản phẩm
    if tr and tr.get("category") is not None and len(tr["category"]) >= 6:
        c = tr["category"]
        sl = D.slide("TRADE AUDIT", "Nhóm sản phẩm tỷ lệ đạt cao và nhóm cần ưu tiên", "Chỉ hiển thị nhóm có từ 300 kết quả Yes/No")
        D.text(sl, 0.54, 1.7, 5.8, 0.25, "6 nhóm có tỷ lệ cao nhất", 10.5, True, INK)
        top = c.head(6)
        D.chart(sl, "BAR_CLUSTERED", list(top["category"]), [("Tỷ lệ", list(top["rate"]))], 0.5, 2.0, 5.9, 3.0, [OK], legend=False, maxv=1.0, minv=0)
        D.text(sl, 6.8, 1.7, 5.8, 0.25, "6 nhóm cần ưu tiên", 10.5, True, INK)
        bot = c.tail(6).sort_values("rate")
        D.chart(sl, "BAR_CLUSTERED", list(bot["category"]), [("Tỷ lệ", list(bot["rate"]))], 6.75, 2.0, 5.9, 3.0, [BRAND], legend=False, maxv=1.0, minv=0)
        D.box(sl, 0.54, 5.2, 5.83, 1.5, "Nhận xét", f"Nhóm tốt nhất: {top.iloc[0].category} {_f(top.iloc[0].rate)}. Thấp nhất: {bot.iloc[0].category} {_f(bot.iloc[0].rate)}.")
        D.box(sl, 6.61, 5.2, 5.99, 1.5, f"Định hướng {nxt}", f"Ưu tiên {', '.join(bot.head(3)['category'])}. Kiểm tra đúng sản phẩm và đủ số lượng trước giờ mở cửa.", pink=True)

    # ---- 7. Lỗi nhiều nhất
    if tr and tr.get("kpi") is not None and len(tr["kpi"]):
        k = tr["kpi"].head(8)
        tot_no = tr["no_total"]
        top2 = k.head(2)["no"].sum() / tot_no if tot_no else 0
        sl = D.slide("TRADE AUDIT", f"Lỗi tập trung ở {_short(k.iloc[0].kpi, 30)} và {_short(k.iloc[1].kpi, 30)}" if len(k) > 1 else "Tiêu chí gây mất điểm nhiều nhất",
                     f"Hai tiêu chí chiếm {top2 * 100:.1f}% tổng lỗi Trade")
        D.text(sl, 0.54, 1.7, 5.8, 0.25, "Tỷ lệ đạt theo tiêu chí lỗi nhiều nhất", 10.5, True, INK)
        k5 = k.head(5)
        D.chart(sl, "BAR_CLUSTERED", list(k5["kpi"]), [("Tỷ lệ đạt", list(k5["rate"]))], 0.5, 2.0, 5.9, 3.2, [BRAND], legend=False, maxv=1.0, minv=0)
        pk = prev.get("kpi", {})
        rows = []
        for r in k.itertuples():
            p = _kmatch(r.kpi, pk)
            rows.append({"KPI": _short(r.kpi, 34), "Không đạt": f"{int(r.no):,}", "Tỷ lệ đạt": _f(r.rate),
                         pm or "Kỳ trước": _f(p[1]) if p else "—", "MoM": "—" if not p or p[1] is None else f"{(r.rate - p[1]) * 100:+.1f}"})
        D.table(sl, pd.DataFrame(rows), 6.7, 1.82, 5.9, [2.3, 0.85, 0.9, 0.9, 0.95], 9, 0.33)
        D.box(sl, 0.54, 5.45, 5.83, 1.3, "Nhận xét", f"{k.iloc[0].kpi} ghi nhận {int(k.iloc[0].no):,} lỗi" + (f"; {k.iloc[1].kpi} ghi nhận {int(k.iloc[1].no):,} lỗi." if len(k) > 1 else "."))
        D.box(sl, 6.61, 5.45, 5.99, 1.3, f"Định hướng {nxt}", "Rà planogram, số lượng trưng bày và mã sản phẩm tại các cửa hàng có tỷ lệ dưới mức trung bình.", pink=True)

    # ---- 8 & 9. Top / bottom cửa hàng
    if tr and len(tr["stores_tbl"]):
        s = tr["stores_tbl"].sort_values("rate", ascending=False)

        def ranking(d, title, sub, note, ori):
            sl_ = D.slide("TRADE AUDIT", title, sub)
            t = pd.DataFrame({"#": range(1, len(d) + 1), "Mã cửa hàng": d["store"].values, "Tỉnh": d["province"].values, "Miền": d["region"].values,
                              "HT": d["system"].values, "Đạt": d["yes"].astype(int).values, "Không đạt": d["no"].astype(int).values,
                              "Tỷ lệ đạt": [_f(x) for x in d["rate"]], "Đã chấm": d["graded"].astype(int).values})
            D.table(sl_, t, 0.54, 1.75, 12.06, [0.45, 2.9, 1.5, 1.3, 0.8, 0.9, 1.1, 1.3, 1.81], 9.5, 0.34)
            D.box(sl_, 0.54, 5.85, 5.83, 1.0, "Nhận xét", note)
            D.box(sl_, 6.61, 5.85, 5.99, 1.0, f"Định hướng {nxt}", ori, pink=True)

        hi = s.head(10)
        ranking(hi, "10 cửa hàng có tỷ lệ đạt cao nhất", "Xếp theo Đạt/(Đạt+Không đạt) trên toàn bộ lần chấm",
                f"Dẫn đầu: {hi.iloc[0].store} đạt {_f(hi.iloc[0].rate)} trên {int(hi.iloc[0].graded)} checkpoint.",
                "Dùng các cửa hàng dẫn đầu làm mẫu đối chiếu hình ảnh và cách đóng lỗi cho nhóm còn lại.")
        lo = s.tail(10).sort_values("rate")
        ranking(lo, "10 cửa hàng có tỷ lệ đạt thấp nhất", "Danh sách ưu tiên tái kiểm tra",
                f"Thấp nhất: {lo.iloc[0].store} đạt {_f(lo.iloc[0].rate)}.",
                "Kiểm tra lại nhóm cửa hàng dưới 60%, tập trung các tiêu chí lỗi nhiều nhất.")

    # ---- 10. DTV
    if dtv:
        sl = D.slide("DTV TRADE AUDIT", f"DTV Trade Audit: {_f(dtv['rate'])} trên {dtv['stores']:,} cửa hàng", _mom_txt(dmom["dtv"], PL))
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt", _f(dtv["rate"]), _mom_txt(dmom["dtv"], PL)), ("Cửa hàng DTV", f"{dtv['stores']:,}", ""),
                                         ("Đạt", f"{dtv['yes']:,}", ""), ("Không đạt", f"{dtv['no']:,}", "")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        gs = sorted(dtv["by_group"].items(), key=lambda kv: -kv[1]["rate"])
        D.text(sl, 0.54, 2.97, 5.6, 0.25, "Tỷ lệ đạt theo hạng mục", 10.5, True, INK)
        D.chart(sl, "BAR_CLUSTERED", [k for k, _ in gs], [("Tỷ lệ", [v["rate"] for _, v in gs])], 0.52, 3.25, 5.83, 3.0, [BRAND], legend=False, maxv=1.0, minv=0)
        if dtv.get("kpi") is not None and len(dtv["kpi"]):
            kk = dtv["kpi"].head(6)
            D.table(sl, pd.DataFrame({"KPI": [_short(x, 34) for x in kk["kpi"]], "Không đạt": [f"{int(x):,}" for x in kk["no"]],
                                      "Tỷ lệ đạt": [_f(x) for x in kk["rate"]]}), 6.93, 3.28, 5.68, [3.2, 1.2, 1.28], 9.5, 0.34)
        D.box(sl, 6.93, 5.8, 5.68, 1.0, "Nhận xét", f"DTV {_f(dtv['rate'])}, {'thấp hơn' if (rate['trade'] or 0) > dtv['rate'] else 'cao hơn'} Trade chung {abs((rate['trade'] - dtv['rate']) * 100):.1f} điểm %.")

    # ---- 11. Plus
    if pl:
        sl = D.slide("TRADE AUDIT PLUS", f"Trade Audit Plus: {_f(pl['rate'])} điểm thực đạt / thang điểm", f"{pl['plans']:,} lượt • {pl['stores']:,} cửa hàng • {_mom_txt(dmom['plus'], PL)}")
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt", _f(pl["rate"]), _mom_txt(dmom["plus"], PL)), ("Điểm thực đạt", f"{pl['got']:,.0f}", ""),
                                         ("Tổng thang điểm", f"{pl['scale']:,.0f}", ""), ("Điểm hụt", f"{pl['gap']:,.0f}", "")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        if "by_code" in pl and len(pl["by_code"]):
            q = pl["by_code"].head(6)
            D.text(sl, 0.54, 2.97, 5.6, 0.25, "Nhóm câu hỏi hụt điểm nhiều nhất", 10.5, True, INK)
            D.chart(sl, "BAR_CLUSTERED", list(q["qcode"]), [("Điểm hụt", list(q["gap"]))], 0.52, 3.25, 5.83, 3.0, [BRAND], fmt="#,##0", legend=False)
        pr_ = prev.get("plus_region", {})
        rg = pd.DataFrame([{"Vùng": k, pm or "Kỳ trước": _f(pr_.get(k)), month: _f(v["rate"]),
                            "MoM": "—" if pr_.get(k) is None else f"{(v['rate'] - pr_[k]) * 100:+.1f} điểm %"} for k, v in sorted(pl["by_region"].items())])
        if len(rg):
            D.table(sl, rg, 6.93, 3.28, 5.68, [1.4, 1.2, 1.2, 1.88], 9.5, 0.34)
        if "by_code" in pl and len(pl["by_code"]):
            D.box(sl, 6.93, 4.95, 5.68, 1.3, "Nhận xét", f"Nhóm {pl['by_code'].iloc[0].qcode} hụt nhiều nhất: {pl['by_code'].iloc[0].gap:,.1f} điểm.")

    # ---- 12. Mystery
    if my:
        sl = D.slide("MYSTERY", f"Mystery CPS: {_f(my['rate'])} trên {my['rows']:,} tiêu chí", f"{my['stores']:,} cửa hàng • {_mom_txt(dmom['mystery'], PL)}")
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt", _f(my["rate"]), _mom_txt(dmom["mystery"], PL)), ("Cửa hàng", f"{my['stores']:,}", ""),
                                         ("Tiêu chí chấm", f"{my['rows']:,}", "đã loại Thông Tin Chung"), ("Không đạt", f"{my['fail']:,}", "")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        c = my["by_category"].head(8)
        D.text(sl, 0.54, 2.97, 5.6, 0.25, "Nhóm tiêu chí thấp nhất", 10.5, True, INK)
        D.chart(sl, "BAR_CLUSTERED", list(c["category"]), [("Tỷ lệ", list(c["rate"]))], 0.52, 3.25, 5.83, 3.3, [BRAND], legend=False, maxv=1.0, minv=0)
        if "kpi" in my and len(my["kpi"]):
            kk = my["kpi"]
            D.table(sl, pd.DataFrame({"Tiêu chí": [_short(x, 36) for x in kk["kpi"]], "Không đạt": [f"{int(x):,}" for x in kk["fail"]],
                                      "Tỷ lệ đạt": [_f(x) for x in kk["rate"]]}), 6.93, 3.28, 5.68, [3.3, 1.1, 1.28], 9.5, 0.34)
        D.box(sl, 6.93, 5.8, 5.68, 1.0, "Nhận xét", f"Nhóm thấp nhất: {c.iloc[0].category} ({_f(c.iloc[0].rate)}). Cần đối chiếu phạm vi kịch bản với {PL} trước khi so sánh.")

    buf = io.BytesIO()
    D.prs.save(buf)
    return buf.getvalue()
