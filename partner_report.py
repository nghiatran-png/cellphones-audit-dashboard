# -*- coding: utf-8 -*-
"""
partner_report.py  –  Báo cáo tháng cho đối tác CellphoneS (33 slide, cùng cấu trúc mẫu tháng trước) có so sánh với tháng trước.

Đặt cùng thư mục với app.py (repo cellphones-audit-dashboard). Không phụ thuộc Streamlit.

  1. load_audit(bytes)            : đọc file Excel / raw của THÁNG HIỆN TẠI (sheet Trade Audit, [Trade Audit (bóc hộp)], Trade Audit Plus, Mystery).
  2. compute_metrics(frames)      : tính chỉ số theo logic của báo cáo đối tác
                                      Trade  = Yes / (Yes + No), Result trống không tính mẫu số
                                      Plus   = SUM(Thực đạt) / SUM(Thang điểm)
                                      Mystery= trung bình cột Trả lời / Result, loại mục "Thông Tin Chung"
  3. parse_prev_ppt(bytes)        : đọc PPT báo cáo THÁNG TRƯỚC để lấy số so sánh.
  4. build_partner_ppt(cur, prev) : xuất PPT 33 slide: Tổng quan, Trend, Trade (10 slide), DTV, Bóc hộp (8), Plus (5), Mystery (3),
                                    Kế hoạch hành động, Cảm ơn.
"""
from __future__ import annotations

__version__ = "2.0 (33 slide)"

import io
import math
import re
import unicodedata

import numpy as np
import pandas as pd

BRAND, INK, MUTED, LIGHT, PINK, LINE = "E3131B", "18181B", "667085", "F3F4F6", "FFF0F1", "D9DDE3"
GREY_BAR, OK, WARN = "BFC5CF", "12B76A", "F79009"
GROUPS = ["CellphoneS", "DEMO", "Tủ máy", "Vách/đảo"]

PROV_NAME = {"BGI": "Bắc Giang", "LSO": "Lạng Sơn", "GLA": "Gia Lai", "BNI": "Bắc Ninh", "HNO": "Hà Nội", "DNA": "Đà Nẵng",
             "HTI": "Hà Tĩnh", "HDU": "Hải Dương", "HPH": "Hải Phòng", "HUE": "Huế", "NDI": "Nam Định", "NAN": "Nghệ An",
             "PTH": "Phú Thọ", "QBI": "Quảng Bình", "QNI": "Quảng Ninh", "TBI": "Thái Bình", "TNG": "Thái Nguyên",
             "NBI": "Ninh Bình", "THO": "Thanh Hóa", "VPH": "Vĩnh Phúc", "BDI": "Bình Định", "BPH": "Bình Phước",
             "BTH": "Bình Thuận", "DLA": "Đắk Lắk", "KHO": "Khánh Hoà", "LDO": "Lâm Đồng", "NTH": "Ninh Thuận",
             "QNG": "Quảng Ngãi", "TNI": "Tây Ninh", "BRI": "Bà Rịa Vũng Tàu", "BDU": "Bình Dương", "DON": "Đồng Nai",
             "HCM": "Hồ Chí Minh", "BTR": "Bến Tre", "TGI": "Tiền Giang", "TVI": "Trà Vinh", "AGI": "An Giang",
             "DTH": "Đồng Tháp", "LAN": "Long An", "BLI": "Bạc Liêu", "CMA": "Cà Mau", "CTH": "Cần Thơ", "KGI": "Kiên Giang",
             "STR": "Sóc Trăng", "VLO": "Vĩnh Long", "VTA": "Vũng Tàu"}
# Chỉ dùng khi không có thông tin Miền nào khác (file Excel kết quả audit chuẩn và danh sách cửa hàng của dashboard đã có Miền)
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
# 1. Đọc file Excel
# =====================================================================================================================
COLS = {"plan": {"plan", "ten plan"}, "round": {"cham"}, "system": {"he thong"}, "store": {"ma cua hang"},
        "province": {"tinh"}, "region": {"mien"}, "date": {"ngay thuc hien"}, "type": {"trade audit type"},
        "qc": {"qc status"}, "plan_status": {"status plan"},
        "category": {"category", "hang muc chi tiet"}, "sub": {"sub-category"}, "kpi": {"kpi"}, "result": {"result", "ket qua"},
        "msnv": {"msnv"}, "qcode": {"ma cau hoi"}, "scale": {"thang diem"}, "got": {"thuc dat"}, "answer": {"tra loi"},
        "a_now": {"tra loi ngay"}, "a_sub": {"tra loi phu", "tra loi phu (~3 min)"}, "a_doc": {"tra loi co tai lieu"},
        "a_view": {"co xem tai lieu"}, "item": {"hang muc"}, "mcode": {"ma hang muc"}, "qtext": {"cau hoi chinh"},
        "qsub": {"cau hoi phu"}, "qtype": {"loai cau hoi"}}
ALIAS = {a: k for k, v in COLS.items() for a in v}
ANS_COLS = ["a_now", "a_sub", "a_doc", "a_view"]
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
        return "DTV"
    if "cellphones" in n:
        return "CellphoneS"
    return str(t).strip() or "Khác"


def scenario_label(item, month_num) -> str:
    s = str(item).split("_")[-1].strip().lower().replace("iphone", "iPhone")
    return f"T{month_num} " + (s[:1].upper() + s[1:] if not s.startswith("iPhone") else s)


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


def _only_qc(df):
    if df is None or "qc" not in df.columns:
        return df, None
    keep = df["qc"].astype(str).str.strip().str.lower().isin(QC_OK)
    return df[keep], len(df)


def _std_geo(df: pd.DataFrame, warnings: list, regmap: dict | None = None) -> pd.DataFrame:
    df = df.copy()
    df["store"] = df["store"].astype(str).str.strip().str.upper()
    code = df["store"].str.split("-").str[1]
    if "province" not in df.columns:
        df["province"] = code.map(PROV_NAME).fillna("")
    reg = (df["region"] if "region" in df.columns else pd.Series(np.nan, index=df.index)).astype(str).str.strip()
    reg = reg.replace({"nan": np.nan, "": np.nan, "None": np.nan})
    known = reg.groupby(df["store"]).agg(lambda s: s.dropna().iloc[0] if s.notna().any() else np.nan)
    reg = reg.fillna(df["store"].map(known)).fillna(df["store"].map(regmap or {}))
    guess = reg.isna()
    if guess.any():
        warnings.append(f"{df.loc[guess, 'store'].nunique()} cửa hàng không có thông tin Miền trong file: tạm suy ra từ mã tỉnh.")
    df["region"] = reg.fillna(pd.Series(np.where(code.isin(NORTH), "Miền Bắc", "Miền Nam"), index=df.index))
    df["system"] = (df["system"] if "system" in df.columns else df["store"].str.split("-").str[0]).astype(str).str.strip().str.upper()
    return df


def _rate(y, n):
    return y / (y + n) if (y + n) else float("nan")


def _agg_yn(scored: pd.DataFrame, by) -> pd.DataFrame:
    g = scored.groupby(by)[["_y", "_n"]].sum().reset_index()
    g = g.rename(columns={"_y": "yes", "_n": "no"})
    g["n"] = g["yes"] + g["no"]
    g["rate"] = g["yes"] / g["n"].where(g["n"] > 0)
    return g


def _dict_rate(g: pd.DataFrame, key) -> dict:
    return {r[key]: {"yes": int(r["yes"]), "no": int(r["no"]), "rate": float(r["rate"])} for _, r in g.iterrows()}


def _trade_block(tr: pd.DataFrame) -> dict:
    scored = tr[tr["res"].isin(["yes", "no"])]
    y, n = int(scored["_y"].sum()), int(scored["_n"].sum())
    b = {"yes": y, "no": n, "blank": int(len(tr) - len(scored)), "rate": _rate(y, n), "checkpoints": y + n,
         "stores": int(tr["store"].nunique()), "visits": int(tr["plan"].nunique()) if "plan" in tr.columns else 0, "no_total": n}
    b["by_group"] = _dict_rate(_agg_yn(scored, "group"), "group")
    b["by_region"] = _dict_rate(_agg_yn(scored, "region"), "region")
    if "round" in scored.columns:
        b["by_round"] = _dict_rate(_agg_yn(scored, "round"), "round")
    if "kpi" in scored.columns:
        k = _agg_yn(scored, "kpi")
        b["kpi"] = k.sort_values("no", ascending=False).head(12).reset_index(drop=True)
    if "category" in scored.columns:
        c = _agg_yn(scored, "category")
        b["category"] = c[c["n"] >= 300].sort_values("rate", ascending=False).reset_index(drop=True)
    s = scored.groupby("store").agg(province=("province", "first"), region=("region", "first"), system=("system", "first"),
                                    yes=("_y", "sum"), no=("_n", "sum")).reset_index()
    s["graded"] = s["yes"] + s["no"]
    s["rate"] = s["yes"] / s["graded"]
    b["stores_tbl"] = s[s["graded"] >= 50].reset_index(drop=True)
    det = {}
    for g, sub in scored.groupby("group"):
        gy, gn = int(sub["_y"].sum()), int(sub["_n"].sum())
        d = {"yes": gy, "no": gn, "rate": _rate(gy, gn), "stores": int(sub["store"].nunique())}
        if "category" in sub.columns:
            c = _agg_yn(sub, "category")
            d["category"] = c[c["n"] >= 100].sort_values("rate").head(8).reset_index(drop=True)
        if "kpi" in sub.columns:
            d["kpi"] = _agg_yn(sub, "kpi").sort_values("no", ascending=False).head(8).reset_index(drop=True)
        det[g] = d
    b["group_detail"] = det
    return b


def compute_metrics(frames: dict, month: str | None = None, source: str = "", only_qc_done: bool = True,
                    region_map: dict | None = None) -> dict:
    """month dạng 'MM.YYYY' (bỏ trống thì suy ra từ tiền tố cột Plan, ví dụ 202611_...).
    only_qc_done=True: chỉ tính plan có QC Status = done.  region_map: {mã cửa hàng: Miền} khi file không có cột Miền."""
    warn = list(frames.get("missing", []))
    m = {"warnings": warn, "source": source, "only_qc_done": only_qc_done}
    regmap = {str(k).strip().upper(): v for k, v in (region_map or {}).items() if v}
    my0 = frames.get("mystery")
    if my0 is not None and "region" in my0.columns:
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
        tr["_y"], tr["_n"] = (tr["res"] == "yes").astype(int), (tr["res"] == "no").astype(int)
        tr["group"] = tr["type"].map(type_group) if "type" in tr.columns else "Khác"
        if "item" in tr.columns:  # raw dashboard: tên plan có đuôi _BÓC HỘP / _KHÔNG BÓC HỘP
            it = tr["item"].map(norm)
            tr["boc"] = it.str.contains("boc hop") & ~it.str.contains("khong boc hop")
        else:
            tr["boc"] = False
        if "trade_boc" in frames and "item" not in tr.columns:
            tr["boc"] = tr.index >= len(frames["trade"]) if "trade" in frames else True
        m["trade"] = _trade_block(tr)
        boc = tr[tr["boc"]]
        m["boc"] = _trade_block(boc) if len(boc) else None
        d = tr[tr["system"] == "DTV"]
        m["dtv"] = _trade_block(d) if len(d) else None
        if month is None and "plan" in tr.columns and tr["plan"].notna().any():
            mm = re.match(r"^(\d{4})(\d{2})_", str(tr["plan"].dropna().iloc[0]))
            month = f"{mm.group(2)}.{mm.group(1)}" if mm else None
    m["month"] = month or ""
    mnum = int(m["month"].split(".")[0]) if m["month"] else 0
    pl = frames.get("plus")
    if pl is not None:
        pl = _std_geo(pl, warn, regmap)
        pl["scale"] = pd.to_numeric(pl["scale"], errors="coerce")
        pl["got"] = pd.to_numeric(pl["got"], errors="coerce")
        if pl["got"].notna().sum() == 0 and any(c in pl.columns for c in ANS_COLS):
            ok = pd.Series(False, index=pl.index)
            for c in ANS_COLS:
                if c in pl.columns:
                    ok |= pl[c].map(_truthy)
            pl["got"] = pl["scale"].where(ok, 0)
            m["plus_estimated"] = True
            warn.append("Raw không có cột 'Thực đạt': điểm Plus tính ước lượng = thang điểm của các câu đã trả lời, "
                        "có thể lệch nhẹ so với điểm chính thức.")
        sc = pl[pl["scale"].fillna(0) > 0]
        sg, st_ = float(sc["got"].sum()), float(sc["scale"].sum())
        b = {"got": sg, "scale": st_, "rate": sg / st_ if st_ else float("nan"), "gap": st_ - sg, "rows": int(len(pl)),
             "plans": int(pl["plan"].nunique()) if "plan" in pl.columns else 0, "stores": int(pl["store"].nunique()),
             "people": int(pl["msnv"].nunique()) if "msnv" in pl.columns else 0}
        r = sc.groupby("region").agg(got=("got", "sum"), scale=("scale", "sum"))
        b["by_region"] = {k: {"rate": v.got / v.scale, "gap": v.scale - v.got} for k, v in r.iterrows()}
        if "qcode" in sc.columns:
            q = sc.groupby("qcode").agg(got=("got", "sum"), scale=("scale", "sum")).reset_index()
            q["gap"], q["rate"] = q["scale"] - q["got"], q["got"] / q["scale"]
            if "qtext" in pl.columns:
                tx = pl.dropna(subset=["qcode", "qtext"]).drop_duplicates("qcode").set_index("qcode")
                q["qtext"] = q["qcode"].map(tx["qtext"]).fillna("")
                q["qsub"] = q["qcode"].map(tx["qsub"]).fillna("") if "qsub" in tx.columns else ""
            else:
                q["qtext"], q["qsub"] = "", ""
            b["by_code"] = q.sort_values("gap", ascending=False).head(10).reset_index(drop=True)
        s = sc.groupby("store").agg(province=("province", "first"), region=("region", "first"), got=("got", "sum"),
                                    scale=("scale", "sum")).reset_index()
        s["rate"], s["gap"] = s["got"] / s["scale"], s["scale"] - s["got"]
        b["stores_tbl"] = s[s["scale"] >= 100].reset_index(drop=True)
        m["plus"] = b
    my = frames.get("mystery")
    if my is not None:
        my = _std_geo(my, warn, regmap)
        my["ans"] = pd.to_numeric(my["answer"], errors="coerce")
        word = my["answer"].astype(str).str.strip().str.lower().map(
            {"yes": 1, "no": 0, "true": 1, "false": 0, "đạt": 1, "dat": 1, "không đạt": 0, "khong dat": 0})
        my["ans"] = my["ans"].fillna(word)
        ttc = my["category"].map(norm) == "thong tin chung"
        v = my[~ttc & my["ans"].isin([0, 1])].copy()
        b = {"rate": float(v["ans"].mean()) if len(v) else float("nan"), "rows": int(len(v)), "fail": int((v["ans"] == 0).sum()),
             "ok": int((v["ans"] == 1).sum()), "stores": int(v["store"].nunique()), "excluded": int(ttc.sum()),
             "plans": int(v["plan"].nunique()) if "plan" in v.columns else 0}
        c = v.groupby("category")["ans"].agg(["mean", "size", lambda s: (s == 0).sum()]).reset_index()
        c.columns = ["category", "rate", "n", "fail"]
        b["by_category"] = c.sort_values("rate").reset_index(drop=True)
        if "item" in v.columns:
            sc_ = v.groupby(v["item"].map(lambda x: scenario_label(x, mnum)))["ans"].mean()
            b["by_scenario"] = {k: float(x) for k, x in sc_.items()}
        v["klabel"] = (v["mcode"].astype(str).str.strip() + "  " if "mcode" in v.columns else "") + \
            v["kpi"].astype(str).str.replace("⤷", "", regex=False).str.strip()
        k = v.groupby("klabel")["ans"].agg(["mean", "size", lambda s: (s == 0).sum()]).reset_index()
        k.columns = ["kpi", "rate", "n", "fail"]
        k["code"] = k["kpi"].str.split().str[0]
        b["kpi"] = k.sort_values("fail", ascending=False).head(10).reset_index(drop=True)
        m["mystery"] = b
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
    prev = {"month": "", "rates": {}, "trend": {}, "group": {}, "region": {}, "kpi": {}, "gcat": {}, "gkpi": {}, "boc_rate": None,
            "boc_group": {}, "boc_round": {}, "boc_region": {}, "plus_region": {}, "plus_code": {}, "mys_scn": {}, "mys_cat": {},
            "mys_kpi": {}, "dtv_group": {}, "found": []}
    mys_charts = 0
    for s in prs.slides:
        texts = [sh.text_frame.text.strip() for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
        for t in texts:
            mm = re.search(r"report\s*•\s*(\d{1,2})\.(\d{4})", t, re.I)
            if mm and not prev["month"]:
                prev["month"] = f"{int(mm.group(1)):02d}.{mm.group(2)}"
        kicker = next((t for t in texts if t.isupper() and len(t) < 45), "")
        sec = ("boc" if "BÓC" in kicker else "dtv" if "DTV" in kicker else "plus" if "PLUS" in kicker
               else "mystery" if "MYSTERY" in kicker else "trade" if "TRADE" in kicker else "")
        title = next((t for t in texts if len(t) > 12 and not t.isupper() and "report •" not in t), "")
        joined = " ".join(texts)
        gm = re.search(r"Hạng mục (.+?): tỷ lệ đạt", title)
        grp = gm.group(1).strip() if gm else None
        is_boc_title = "bóc hộp" in title.lower()
        if is_boc_title and sec == "trade":
            sec = "boc"
        mb = re.search(r"Bóc hộp tháng .+? đạt (\d+(?:\.\d+)?)%", title)
        if mb and prev["boc_rate"] is None:
            prev["boc_rate"] = float(mb.group(1)) / 100
        for sh in s.shapes:
            if getattr(sh, "has_table", False) and sh.has_table:
                rows = [[c.text.strip() for c in r.cells] for r in sh.table.rows]
                if not rows:
                    continue
                h0, h = norm(rows[0][0]), [norm(x) for x in rows[0]]
                if h0 == "kpi" and len(rows[0]) >= 4 and "mom" in h[3]:
                    for r in rows[1:]:
                        v = _pct(r[2])
                        if v is not None:
                            prev["rates"][_kpi_key(r[0])] = v
                    prev["found"].append("rates")
                elif h0 == "kpi" and len(rows[0]) == 3 and "khong dat" in h[1] and sec in ("trade", "boc"):
                    key = (sec, grp if grp else "_all")
                    if key not in prev["gkpi"] and (grp or "gay mat diem" in norm(joined)):
                        prev["gkpi"][key] = {r[0].replace("…", ""): (_num(r[1]), _pct(r[2])) for r in rows[1:]}
                        if not grp and sec == "trade":
                            prev["kpi"] = prev["gkpi"][key]
                        prev["found"].append("kpi")
                elif h0 == "vung" and len(rows[0]) >= 4:
                    tgt = {"trade": "region", "boc": "boc_region"}.get(sec)
                    if tgt and not prev[tgt]:
                        prev[tgt] = {r[0]: _pct(r[2]) for r in rows[1:] if _pct(r[2]) is not None}
                        prev["found"].append(tgt)
                elif h0 == "lan cham" and sec == "boc":
                    prev["boc_round"] = {r[0]: _pct(r[2]) for r in rows[1:] if _pct(r[2]) is not None}
                elif h0 == "code" and sec == "plus" and "chu de" in h[1] and not prev["plus_code"]:
                    prev["plus_code"] = {r[0]: (_pct(r[2]), _num(r[3])) for r in rows[1:]}
                    prev["found"].append("plus_code")
                elif h0 == "kpi" and sec == "mystery" and len(rows) > 1 and len(rows[1]) >= 3 and "|" in rows[1][2]:
                    for r in rows[1:]:  # mỗi ô dạng "33 lỗi | 73.6%": cột thứ 3 là tháng gần nhất = kỳ trước
                        code = r[0].split()[0] if r[0].split() else r[0]
                        a = [x.strip() for x in r[2].split("|")]
                        if len(a) >= 2:
                            prev["mys_kpi"][code] = (_num(a[0]), _pct(a[1]))
                    prev["found"].append("mys_kpi")
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch = sh.chart
                try:
                    cats, series = list(ch.plots[0].categories), list(ch.plots[0].series)
                except Exception:  # noqa: BLE001
                    continue
                vals = [{str(c): float(v) for c, v in zip(cats, se.values) if v is not None} for se in series]
                if ch.chart_type == 65 and len(series) >= 2 and not prev["trend"]:
                    labs = []
                    for c in cats:
                        try:
                            f = float(c)
                            labs.append(f"{int(f):02d}.{int(round((f - int(f)) * 10000))}")
                        except ValueError:
                            labs.append(str(c))
                    prev["trend"] = {"months": labs, "series": [[v for v in se.values] for se in series]}
                    prev["found"].append("trend")
                elif sec == "trade" and grp is None and "theo hang muc" in norm(joined) and not prev["group"] and len(series) == 1:
                    prev["group"] = vals[0]
                    prev["found"].append("group")
                elif sec in ("trade", "boc") and grp and len(series) == 1:
                    prev["gcat"][(sec, grp)] = vals[0]
                elif sec == "boc" and len(series) >= 2 and not prev["boc_group"]:
                    names = [norm(se.name) for se in series]
                    idx = next((i for i, nm in enumerate(names) if prev["month"] and nm.startswith(prev["month"][:2])), len(series) - 1)
                    prev["boc_group"] = vals[idx]
                    prev["found"].append("boc_group")
                elif sec == "dtv" and len(series) == 1 and not prev["dtv_group"]:
                    prev["dtv_group"] = vals[0]
                elif sec == "plus" and len(series) == 1 and "theo vung" in norm(joined) and not prev["plus_region"]:
                    prev["plus_region"] = vals[0]
                    prev["found"].append("plus_region")
                elif sec == "mystery" and len(series) == 1:
                    mys_charts += 1
                    if mys_charts == 1:
                        prev["mys_scn"] = vals[0]
                    elif mys_charts == 2:
                        prev["mys_cat"] = vals[0]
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
# 4. Xuất PPT 33 slide
# =====================================================================================================================
def _f(v, nd=1):
    return "—" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v * 100:.{nd}f}%"


def _n(x) -> str:
    return f"{int(round(x)):,}"


def _nd(x) -> str:  # dấu chấm phân cách nghìn (dùng ở phụ đề như mẫu)
    return f"{int(round(x)):,}".replace(",", ".")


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
    for k, v in (d or {}).items():
        b = norm(k)
        if b and (a == b or a.startswith(b[:22]) or b.startswith(a[:22])):
            return v
    return None


def _cmatch(name, d):
    a = norm(name)
    for k, v in (d or {}).items():
        if norm(k) == a:
            return v
    return None


class _Deck:
    def __init__(self, month: str):
        from pptx import Presentation
        from pptx.util import Inches
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = Inches(13.333), Inches(7.5)
        self.month, self.n = month, 0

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

    def _footer(self, sl, number=True):
        from pptx.enum.text import PP_ALIGN
        self.rect(sl, 0.27, 0, 0.04, 7.5, BRAND)
        self.text(sl, 0.38, 7.13, 3.4, 0.19, f"CellphoneS report • {self.month}", 8.2, False, MUTED)
        if number:
            self.text(sl, 12.29, 7.13, 0.58, 0.19, str(self.n), 8.2, False, MUTED, PP_ALIGN.RIGHT)

    def blank(self):
        return self.prs.slides.add_slide(self.prs.slide_layouts[6])

    def slide(self, kicker, title, sub=""):
        sl = self.blank()
        self.n += 1
        self.text(sl, 0.54, 0.27, 11.67, 0.25, kicker, 9.8, True, BRAND)
        self.text(sl, 0.54, 0.57, 12.19, 0.48, title, 18.7 if len(title) < 68 else (16 if len(title) < 90 else 14), True, INK)
        if sub:
            self.text(sl, 0.54, 1.05, 12.19, 0.29, sub, 10.5, False, MUTED)
        self.rect(sl, 0.54, 1.45, 12.19, 0.02, LINE)
        self._footer(sl)
        return sl

    def divider(self, title, sub):
        sl = self.blank()
        self.n += 1
        self.text(sl, 0.9, 2.3, 11, 0.3, "CELLPHONES REPORT", 12, True, BRAND)
        self.text(sl, 0.9, 2.75, 11, 0.9, title, 40, True, INK)
        self.text(sl, 0.9, 3.8, 11, 0.5, sub, 14, False, MUTED)
        self.text(sl, 0.9, 5.6, 4, 0.5, self.month, 24, True, BRAND)
        self._footer(sl)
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
        from pptx.util import Pt, Inches
        cd = CategoryChartData()
        cd.categories = [_short(c, 26) for c in cats]
        for nm, vals in series:
            cd.add_series(nm, [None if (v is None or (isinstance(v, float) and math.isnan(v))) else float(v) for v in vals])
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


def build_partner_ppt(cur: dict, prev: dict | None = None, month: str | None = None) -> bytes:
    prev = prev or {}
    month = month or cur.get("month") or ""
    pm = prev.get("month", "")
    try:
        PL = f"T{int(pm.split('.')[0])}"
        PN = int(pm.split(".")[0])
    except (ValueError, IndexError):
        PL, PN = "kỳ trước", 0
    try:
        CN = int(month.split(".")[0])
    except (ValueError, IndexError):
        CN = 0
    nxt = f"tháng {CN % 12 + 1}" if CN else "tháng sau"
    D = _Deck(month)
    tr, boc, dtv, pl, my = cur.get("trade"), cur.get("boc"), cur.get("dtv"), cur.get("plus"), cur.get("mystery")
    pr = prev.get("rates", {})
    rate = {"trade": tr["rate"] if tr else None, "plus": pl["rate"] if pl else None,
            "mystery": my["rate"] if my else None, "dtv": dtv["rate"] if dtv else None}
    dmom = {k: _mom(rate[k], pr.get(k)) for k in rate}

    # ---- 1. Bìa
    sl = D.blank()
    D.rect(sl, 0.27, 0, 0.04, 7.5, BRAND)
    D.text(sl, 0.9, 2.4, 11, 0.9, "CellphoneS", 44, True, INK)
    D.text(sl, 0.9, 3.4, 11, 0.6, f"Báo cáo kết quả audit tháng {month}", 24, True, BRAND)
    D.text(sl, 0.9, 4.1, 11, 0.4, "Trade • Plus • Mystery • DTV" + (f" • so sánh với tháng {pm}" if pm else ""), 12, False, MUTED)
    D.text(sl, 0.9, 6.7, 11, 0.3, "NEXUS Digital", 11, True, MUTED)

    # ---- 2. Tổng quan tháng
    sl = D.slide("BÁO CÁO CELLPHONES", f"Tổng quan tháng {month}", f"Dữ liệu dịch vụ tháng {month} • Trade Audit • Plus • Mystery" + (" • DTV" if dtv else ""))
    items = [("Cửa hàng Trade", _n(tr["stores"]) if tr else "—", f"{_n(tr['checkpoints'])} checkpoints" if tr else ""),
             ("Trade Plus", _n(pl["stores"]) if pl else "—", f"{_n(pl['plans'])} lượt đánh giá" if pl else ""),
             ("Mystery CPS", _n(my["stores"]) if my else "—", f"{_n(my['stores'])} cửa hàng • {_n(my['rows'])} tiêu chí" if my else ""),
             ("Tỷ lệ đạt Trade", _f(rate["trade"]), _mom_txt(dmom["trade"], PL)),
             ("Mystery", _f(rate["mystery"]), _mom_txt(dmom["mystery"], PL))]
    for i, (a, b, c) in enumerate(items):
        D.card(sl, 0.54 + i * 2.49, 1.81, 2.29, a, b, c)
    D.box(sl, 0.54, 3.54, 5.83, 1.35, "Logic đọc báo cáo",
          "Trade: Đạt/(Đạt+Không đạt), dòng trống không tính. Plus: điểm thực đạt/tổng thang điểm. "
          "Mystery: loại toàn bộ dòng Thông Tin Chung khỏi mẫu số.")
    D.box(sl, 6.61, 3.54, 5.99, 1.35, "Dữ liệu thực hiện",
          f"Nguồn chính thức: {cur.get('source') or 'dữ liệu tháng ' + month}. "
          + (f"Nguồn so sánh: báo cáo tháng {pm}. Hai kỳ dùng cùng công thức tính." if pm else "Chưa nạp báo cáo tháng trước nên chưa có cột so sánh.")
          + (" Chỉ tính plan QC đã duyệt." if cur.get("only_qc_done") else ""), pink=True)

    # ---- 3. Tổng quan kết quả
    names = {"trade": "Trade", "plus": "Plus", "mystery": "Mystery", "dtv": "DTV"}
    dm = {k: v for k, v in dmom.items() if v is not None}
    head = (", ".join(f"{names[k]} {dm[k]:+.1f}" for k in ("trade", "plus", "mystery", "dtv") if k in dm) + f" điểm % so với {PL}") if dm else f"Kết quả tháng {month}"
    sl = D.slide("TỔNG QUAN KẾT QUẢ", head, f"Các nội dung cần ưu tiên trong {nxt}")
    cards = [("Trade Audit", "trade", f"{_n(tr['stores'])} cửa hàng" if tr else ""), ("Trade Audit Plus", "plus", f"{_n(pl['plans'])} lượt" if pl else ""),
             ("Mystery CPS", "mystery", f"{_n(my['plans'])} kịch bản" if my else ""),
             ("Trade Audit DTV", "dtv", f"{_n(dtv['stores'])} cửa hàng" if dtv else "raw tháng này không có plan DTV")]
    for i, (a, k, s_) in enumerate(cards):
        D.card(sl, 0.54 + i * 3.1, 1.81, 2.85, a, _f(rate[k]), " • ".join(x for x in (s_, _mom_txt(dmom[k], PL) if dmom[k] is not None else "") if x))
    b1, b2 = [], []
    if tr:
        reg = sorted(tr["by_region"].items(), key=lambda kv: -kv[1]["rate"])
        b1.append(f"• Trade đạt {_f(tr['rate'])}, {_eval(dmom['trade']).lower()} so với {PL}.")
        if len(reg) >= 2:
            b1.append(f"• {reg[0][0]} đạt {_f(reg[0][1]['rate'])}, cao hơn {reg[-1][0]} {(reg[0][1]['rate'] - reg[-1][1]['rate']) * 100:.1f} điểm %.")
        if tr.get("kpi") is not None and len(tr["kpi"]) >= 2:
            k = tr["kpi"].head(2)
            b1.append("• " + " và ".join(_short(x, 30) for x in k["kpi"]) + " tiếp tục là hai lỗi lớn nhất.")
    if pl:
        top = pl["by_code"].iloc[0] if "by_code" in pl and len(pl["by_code"]) else None
        b2.append(f"• Plus {'tăng' if (dmom['plus'] or 0) >= 0 else 'giảm'} {_f(pl['rate'])}" + (f"; nhóm {top.qcode} hụt {top.gap:,.1f} điểm." if top is not None else "."))
    if my:
        b2.append(f"• Mystery còn {_f(my['rate'])}; có {_n(my['fail'])} tiêu chí không đạt.")
    D.box(sl, 0.54, 3.5, 5.95, 2.2, "Trade Audit", b1 or ["Chưa có dữ liệu Trade."])
    D.box(sl, 6.65, 3.5, 5.95, 2.2, "Plus và Mystery", b2 or ["Chưa có dữ liệu."], pink=True)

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

    # ---- helpers dùng chung
    def ranking(kicker, d, title, sub, note, ori, tone="Cần ưu tiên"):
        sl_ = D.slide(kicker, title, sub)
        t = pd.DataFrame({"#": range(1, len(d) + 1), "Mã cửa hàng": d["store"].values, "Tỉnh": d["province"].values, "Miền": d["region"].values,
                          "HT": d["system"].values, "Đạt": d["yes"].astype(int).values, "Không đạt": d["no"].astype(int).values,
                          "Tỷ lệ đạt": [_f(x) for x in d["rate"]], "Đã chấm": d["graded"].astype(int).values})
        D.table(sl_, t, 0.54, 1.75, 12.06, [0.45, 2.9, 1.5, 1.3, 0.8, 0.9, 1.1, 1.3, 1.81], 9.5, 0.34)
        D.box(sl_, 0.54, 5.85, 5.83, 1.0, "Nhận xét" if tone == "Nhận xét" else tone, note)
        D.box(sl_, 6.61, 5.85, 5.99, 1.0, f"Định hướng {nxt}", ori, pink=True)

    def hm_slide(scope, g, blk, prev_rate, scope_txt):
        """Slide một hạng mục: 3 thẻ, biểu đồ theo nhóm trưng bày, bảng tiêu chí lỗi nhiều nhất, nhận xét, định hướng."""
        det = (blk or {}).get("group_detail", {}).get(g)
        if not det:
            return
        d = _mom(det["rate"], prev_rate)
        sl_ = D.slide("TRADE AUDIT", f"Hạng mục {g}: tỷ lệ đạt {_f(det['rate'])}" + (" (bóc hộp)" if scope == "boc" else ""), scope_txt)
        D.card(sl_, 0.54, 1.72, 2.6, "Tỷ lệ đạt", _f(det["rate"]), _mom_txt(d, PL))
        D.card(sl_, 3.28, 1.72, 2.08, "Đạt", _n(det["yes"]))
        D.card(sl_, 5.52, 1.72, 2.08, "Không đạt", _n(det["no"]))
        D.text(sl_, 0.54, 2.97, 5.8, 0.25, "Tỷ lệ theo nhóm trưng bày", 10.5, True, INK)
        cat = det.get("category")
        low_name = ""
        if cat is not None and len(cat):
            pg = prev.get("gcat", {}).get((scope, g), {})
            ser = [(month, list(cat["rate"]))]
            cols = [BRAND]
            if pg:
                ser.append((pm or "Kỳ trước", [_cmatch(c, pg) for c in cat["category"]]))
                cols.append(GREY_BAR)
            D.chart(sl_, "BAR_CLUSTERED", list(cat["category"]), ser, 0.52, 3.25, 5.83, 2.65, cols, maxv=1.0, minv=0)
            low_name = f"Nhóm thấp nhất: {cat.iloc[0].category} ({_f(cat.iloc[0].rate)}). "
        D.text(sl_, 6.93, 2.97, 5.7, 0.25, "Tiêu chí có số lỗi nhiều nhất", 10.5, True, INK)
        kp = det.get("kpi")
        pk = prev.get("gkpi", {}).get((scope, g), {})
        top_err = ""
        if kp is not None and len(kp):
            rows = []
            for r in kp.itertuples():
                p = _kmatch(r.kpi, pk)
                rows.append({"KPI": _short(r.kpi, 30), "Không đạt": _n(r.no), "Tỷ lệ đạt": _f(r.rate),
                             pm or "Kỳ trước": _f(p[1]) if p else "—"})
            D.table(sl_, pd.DataFrame(rows), 6.93, 3.25, 5.68, [2.5, 0.95, 1.1, 1.13], 9, 0.29)
            top_err = f"Lỗi nhiều nhất: {kp.iloc[0].kpi} ({_n(kp.iloc[0].no)} lỗi)."
        D.box(sl_, 0.54, 6.0, 5.83, 1.0, "Nhận xét", f"{low_name}{top_err}".strip())
        D.box(sl_, 6.61, 6.0, 5.99, 1.0, f"Định hướng {nxt}",
              f"Ưu tiên xử lý {kp.iloc[0].kpi if kp is not None and len(kp) else 'các tiêu chí lỗi nhiều nhất'} và kiểm tra lại các cửa hàng dưới mức trung bình.", pink=True)

    # ======== PHẦN TRADE ========
    if tr:
        D.divider("Trade Audit", f"Kết quả thực hiện tháng {month}")
        # 6. Tổng quan Trade
        sl = D.slide("TRADE AUDIT", f"Tổng quan Trade Audit: {_f(tr['rate'])} trên {_n(tr['checkpoints'])} checkpoints",
                     f"{_n(tr['stores'])} cửa hàng • {_nd(tr['yes'])} Đạt / {_nd(tr['no'])} Không đạt • {_nd(tr['blank'])} dòng trống")
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt chung", _f(tr["rate"]), _mom_txt(dmom["trade"], PL)), ("Đạt", _n(tr["yes"]), ""),
                                         ("Không đạt", _n(tr["no"]), ""), ("Dòng trống", _n(tr["blank"]), "không tính mẫu số")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        D.text(sl, 0.54, 2.97, 5.6, 0.25, "Tỷ lệ đạt theo hạng mục", 10.5, True, INK)
        gs = sorted(tr["by_group"].items(), key=lambda kv: -kv[1]["rate"])
        pg = prev.get("group", {})
        ser, cols = [(month, [v["rate"] for _, v in gs])], [BRAND]
        if pg:
            ser.append((pm or "Kỳ trước", [next((x for k2, x in pg.items() if norm(k2).startswith(norm(k)[:5])), None) for k, _ in gs]))
            cols.append(GREY_BAR)
        D.chart(sl, "BAR_CLUSTERED", [k for k, _ in gs], ser, 0.52, 3.25, 5.83, 3.0, cols, maxv=1.0, minv=0)
        rg = pd.DataFrame([{"Vùng": k, pm or "Kỳ trước": _f(prev.get("region", {}).get(k)), month: _f(v["rate"]),
                            "MoM": ("—" if prev.get("region", {}).get(k) is None else f"{(v['rate'] - prev['region'][k]) * 100:+.1f} điểm %"),
                            "Không đạt": _n(v["no"])} for k, v in sorted(tr["by_region"].items())])
        D.table(sl, rg, 6.93, 3.28, 5.68, [1.2, 0.9, 0.9, 1.5, 1.18], 9.5, 0.32)
        reg = sorted(tr["by_region"].items(), key=lambda kv: -kv[1]["rate"])
        note = f"{reg[0][0]} đạt {_f(reg[0][1]['rate'])}, cao hơn {reg[-1][0]} {(reg[0][1]['rate'] - reg[-1][1]['rate']) * 100:.1f} điểm %. " if len(reg) >= 2 else ""
        note += f"{gs[-1][0]} vẫn thấp nhất ở mức {_f(gs[-1][1]['rate'])}." if gs else ""
        D.box(sl, 6.93, 5.0 + 0.32 * max(0, len(rg) - 2), 5.68, 1.2, "Nhận xét", note)
        # 7. Nhóm sản phẩm
        if tr.get("category") is not None and len(tr["category"]) >= 6:
            c = tr["category"]
            sl = D.slide("TRADE AUDIT", "Nhóm sản phẩm tỷ lệ đạt cao và nhóm cần ưu tiên", "Chỉ hiển thị nhóm có từ 300 kết quả Yes/No")
            top, bot = c.head(6), c.tail(6).sort_values("rate")
            D.text(sl, 0.54, 1.7, 5.8, 0.25, "6 nhóm có tỷ lệ cao nhất", 10.5, True, INK)
            D.chart(sl, "BAR_CLUSTERED", list(top["category"]), [("Tỷ lệ", list(top["rate"]))], 0.5, 2.0, 5.9, 3.0, [OK], legend=False, maxv=1.0, minv=0)
            D.text(sl, 6.8, 1.7, 5.8, 0.25, "6 nhóm cần ưu tiên", 10.5, True, INK)
            D.chart(sl, "BAR_CLUSTERED", list(bot["category"]), [("Tỷ lệ", list(bot["rate"]))], 6.75, 2.0, 5.9, 3.0, [BRAND], legend=False, maxv=1.0, minv=0)
            D.box(sl, 0.54, 5.2, 5.83, 1.5, "Nhận xét", f"Nhóm có kết quả tốt nhất: {top.iloc[0].category} {_f(top.iloc[0].rate)}. Thấp nhất: {bot.iloc[0].category} {_f(bot.iloc[0].rate)}.")
            D.box(sl, 6.61, 5.2, 5.99, 1.5, f"Định hướng {nxt}", f"Ưu tiên {', '.join(bot.head(3)['category'])}. Kiểm tra đúng sản phẩm và đủ số lượng trước giờ mở cửa.", pink=True)
        # 8. Lỗi tập trung
        if tr.get("kpi") is not None and len(tr["kpi"]) >= 2:
            k = tr["kpi"].head(8)
            top2 = k.head(2)["no"].sum() / tr["no_total"] if tr["no_total"] else 0
            sl = D.slide("TRADE AUDIT", f"Lỗi tập trung ở {_short(k.iloc[0].kpi, 30)} và {_short(k.iloc[1].kpi, 30)}", f"Hai tiêu chí chiếm {top2 * 100:.1f}% tổng lỗi Trade")
            D.text(sl, 0.54, 1.7, 5.8, 0.25, "Tỷ lệ đạt theo nhóm lỗi", 10.5, True, INK)
            k5 = k.head(5)
            D.chart(sl, "BAR_CLUSTERED", list(k5["kpi"]), [("Tỷ lệ đạt", list(k5["rate"]))], 0.5, 2.0, 5.9, 3.2, [BRAND], legend=False, maxv=1.0, minv=0)
            pk = prev.get("kpi", {})
            rows = []
            for r in k.itertuples():
                p = _kmatch(r.kpi, pk)
                rows.append({"KPI": _short(r.kpi, 34), "Không đạt": _n(r.no), "Tỷ lệ đạt": _f(r.rate), pm or "Kỳ trước": _f(p[1]) if p else "—",
                             "MoM": "—" if not p or p[1] is None else f"{(r.rate - p[1]) * 100:+.1f}"})
            D.text(sl, 6.7, 1.7, 5.9, 0.25, "Tiêu chí gây mất điểm nhiều nhất", 10.5, True, INK)
            D.table(sl, pd.DataFrame(rows), 6.7, 2.0, 5.9, [2.3, 0.85, 0.9, 0.9, 0.95], 9, 0.33)
            D.box(sl, 0.54, 5.45, 5.83, 1.3, "Nhận xét", f"{k.iloc[0].kpi} ghi nhận {_n(k.iloc[0].no)} lỗi; {k.iloc[1].kpi} ghi nhận {_n(k.iloc[1].no)} lỗi. Hai nhóm này chiếm {top2 * 100:.0f}% tổng lỗi.")
            D.box(sl, 6.61, 5.45, 5.99, 1.3, f"Định hướng {nxt}", "Rà planogram, số lượng trưng bày và mã sản phẩm tại các cửa hàng có tỷ lệ dưới mức trung bình.", pink=True)
        # 9-10. Top / bottom cửa hàng
        if len(tr["stores_tbl"]):
            s = tr["stores_tbl"].sort_values("rate", ascending=False)
            hi = s.head(10)
            ranking("TRADE AUDIT", hi, "10 cửa hàng có tỷ lệ đạt cao nhất", "Xếp theo Đạt/(Đạt+Không đạt) trên toàn bộ lần chấm",
                    f"Dẫn đầu: {hi.iloc[0].store} đạt {_f(hi.iloc[0].rate)} trên {int(hi.iloc[0].graded)} checkpoint.",
                    "Dùng các cửa hàng dẫn đầu làm mẫu đối chiếu hình ảnh và cách đóng lỗi cho nhóm còn lại.", "Nhận xét")
            lo = s.tail(10).sort_values("rate")
            ranking("TRADE AUDIT", lo, "10 cửa hàng có tỷ lệ đạt thấp nhất", "Danh sách ưu tiên tái kiểm tra",
                    f"Thấp nhất: {lo.iloc[0].store} đạt {_f(lo.iloc[0].rate)}.",
                    "Kiểm tra lại nhóm cửa hàng dưới 60%, tập trung đúng sản phẩm, đủ số lượng và thứ tự giá.", "Nhận xét")
        # 11-14. Hạng mục
        subs = {"CellphoneS": f"Nhóm CellphoneS trong dữ liệu tháng {CN}", "DEMO": f"Nhóm máy trải nghiệm tháng {CN}",
                "Tủ máy": "Gộp Tủ máy, Tủ máy cũ và Tủ linh kiện", "Vách/đảo": "Nhóm trưng bày Vách/đảo"}
        for g in GROUPS:
            hm_slide("main", g, tr, prev.get("group", {}).get(next((k for k in prev.get("group", {}) if norm(k).startswith(norm(g)[:5])), ""), None), subs[g])

    # ======== DTV ========
    if dtv:
        sl = D.slide("DTV TRADE AUDIT", f"DTV: tỷ lệ đạt {_f(dtv['rate'])} tại {_n(dtv['stores'])} cửa hàng",
                     f"{_n(dtv['stores'])} cửa hàng • {_nd(dtv['yes'])} Đạt / {_nd(dtv['no'])} Không đạt • {_nd(dtv['checkpoints'])} kết quả")
        for i, (a, v, s_) in enumerate([("Tỷ lệ đạt DTV", _f(dtv["rate"]), _mom_txt(dmom["dtv"], PL)), ("Đạt", _n(dtv["yes"]), ""), ("Không đạt", _n(dtv["no"]), "")]):
            D.card(sl, 0.54 + i * 2.5, 1.72, 2.3, a, v, s_)
        gs = sorted(dtv["by_group"].items(), key=lambda kv: -kv[1]["rate"])
        D.text(sl, 0.54, 2.97, 5.6, 0.25, "Tỷ lệ đạt theo hạng mục", 10.5, True, INK)
        D.chart(sl, "BAR_CLUSTERED", [k for k, _ in gs], [("Tỷ lệ", [v["rate"] for _, v in gs])], 0.52, 3.25, 5.83, 3.0, [BRAND], legend=False, maxv=1.0, minv=0)
        if dtv.get("kpi") is not None and len(dtv["kpi"]):
            kk = dtv["kpi"].head(5)
            D.table(sl, pd.DataFrame({"Tiêu chí": [_short(x, 30) for x in kk["kpi"]], "Không đạt": [_n(x) for x in kk["no"]],
                                      "Tỷ lệ đạt": [_f(x) for x in kk["rate"]],
                                      "Tỷ trọng lỗi": [_f(x / dtv["no"]) if dtv["no"] else "—" for x in kk["no"]]}), 6.93, 3.28, 5.68, [2.5, 0.95, 1.1, 1.13], 9, 0.34)
        D.box(sl, 6.93, 5.55, 5.68, 1.3, f"Định hướng {nxt}", f"DTV {'tăng' if (dmom['dtv'] or 0) >= 0 else 'giảm'} {abs(dmom['dtv'] or 0):.1f} điểm % so với {PL}. Tiếp tục xử lý các lỗi lớn nhất.", pink=True)

    # ======== BÓC HỘP ========
    if boc:
        nb = boc["stores"]
        D.divider("Trade Audit (Bóc hộp)", f"Scope mở rộng • {nb} cửa hàng • {len(boc.get('by_round', {})) or 2} lần chấm")
        pb = prev.get("boc_rate")
        db = _mom(boc["rate"], pb)
        sl = D.slide("TRADE AUDIT (BÓC HỘP)", f"Bóc hộp tháng {CN} đạt {_f(boc['rate'])}" + (f", {_eval(db).lower()} so với tháng {PN}" if db is not None else ""),
                     f"{month}: {nb} cửa hàng · {_nd(boc['yes'])} Đạt / {_nd(boc['no'])} Không đạt" + (f"  |  {pm}: {_f(pb)}" if pb else ""))
        D.card(sl, 0.54, 1.72, 2.9, f"Tháng {CN}", _f(boc["rate"]), "" if db is None else f"{'Tăng' if db >= 0 else 'Giảm'} {abs(db):.2f} điểm % so với tháng {PN}")
        D.card(sl, 3.6, 1.72, 2.4, f"Tháng {PN}" if PN else "Kỳ trước", _f(pb))
        D.card(sl, 6.16, 1.72, 2.4, "Quy mô", f"{nb} CH")
        D.text(sl, 0.54, 2.97, 6.5, 0.25, f"Tuân thủ theo nhóm hạng mục: tháng {PN} và tháng {CN}", 10.5, True, INK)
        gs = [(g, v["rate"]) for g, v in boc["by_group"].items() if g in GROUPS]
        gs = sorted(gs, key=lambda kv: GROUPS.index(kv[0]))
        pg = prev.get("boc_group", {})
        ser, cols = [(month, [v for _, v in gs])], [BRAND]
        if pg:
            ser.append((pm or "Kỳ trước", [next((x for k2, x in pg.items() if norm(k2).startswith(norm(g)[:5])), None) for g, _ in gs]))
            cols.append(GREY_BAR)
        D.chart(sl, "BAR_CLUSTERED", [g for g, _ in gs], ser, 0.52, 3.25, 6.3, 2.7, cols, maxv=1.0, minv=0)
        br = boc.get("by_round", {})
        prd = prev.get("boc_round", {})
        rows = [{"Lần chấm": r, pm or "Kỳ trước": _f(prd.get(r)), month: _f(v["rate"]),
                 "Chênh lệch": "—" if prd.get(r) is None else f"{(v['rate'] - prd[r]) * 100:+.1f} điểm %"} for r, v in sorted(br.items())]
        if rows:
            D.table(sl, pd.DataFrame(rows), 7.2, 3.28, 5.4, [1.3, 1.2, 1.2, 1.7], 9.5, 0.34)
        cmt = []
        if gs and pg:
            ch_ = [(g, _mom(v, next((x for k2, x in pg.items() if norm(k2).startswith(norm(g)[:5])), None))) for g, v in gs]
            cmt = [f"{g} {'tăng' if d_ >= 0 else 'giảm'} {abs(d_):.1f} điểm %" for g, d_ in ch_ if d_ is not None]
        D.box(sl, 0.54, 6.0, 5.83, 1.0, "Nhận xét", ("; ".join(cmt) + ".") if cmt else f"Bóc hộp đạt {_f(boc['rate'])} trên {nb} cửa hàng.")
        lr = [v["rate"] for r, v in sorted(br.items())]
        D.box(sl, 6.61, 6.0, 5.99, 1.0, f"Định hướng {nxt}",
              "Ưu tiên đóng lỗi nhóm thấp nhất." + (f" Lần 2 {'thấp hơn' if lr[1] < lr[0] else 'cao hơn'} Lần 1 {abs(lr[1] - lr[0]) * 100:.1f} điểm %." if len(lr) >= 2 else ""), pink=True)
        if len(boc["stores_tbl"]):
            s = boc["stores_tbl"].sort_values("rate", ascending=False)
            hi = s.head(10)
            ranking("TRADE AUDIT (BÓC HỘP)", hi, f"Chi tiết {nb} cửa hàng bóc hộp — nhóm cao nhất", "Xếp theo tỷ lệ đạt của hai lần chấm",
                    f"{hi.iloc[0].store} đạt {_f(hi.iloc[0].rate)} trên {int(hi.iloc[0].graded)} checkpoint.",
                    "Dùng nhóm dẫn đầu làm mẫu thực hành đóng lỗi giữa hai lần chấm.", "Nhận xét")
            lo = s.tail(10).sort_values("rate")
            ranking("TRADE AUDIT (BÓC HỘP)", lo, f"Chi tiết {nb} cửa hàng bóc hộp — nhóm thấp nhất", "Xếp theo tỷ lệ đạt của hai lần chấm",
                    f"{lo.iloc[0].store} đạt {_f(lo.iloc[0].rate)} trên {int(lo.iloc[0].graded)} checkpoint.",
                    "Tái kiểm tra nhóm thấp nhất, ưu tiên đúng sản phẩm, đủ số lượng và thứ tự giá.", "Cần ưu tiên")
        pbg = prev.get("boc_group", {})
        for g in GROUPS:
            hm_slide("boc", g, boc, next((x for k2, x in pbg.items() if norm(k2).startswith(norm(g)[:5])), None), f"{nb} cửa hàng bóc hộp")

    # ======== PLUS ========
    if pl:
        D.divider("Trade Audit Plus", f"Mức độ nắm chương trình và vận hành tháng {month}")
        sl = D.slide("TRADE AUDIT PLUS", f"Trade Audit Plus đạt {_f(pl['rate'])}" + (f"; {'tăng' if dmom['plus'] >= 0 else 'giảm'} {abs(dmom['plus']):.1f} điểm % so với {PN:02d}" if dmom["plus"] is not None else ""),
                     f"{_n(pl['stores'])} cửa hàng • {_n(pl['plans'])} lượt đánh giá • {_nd(pl['rows'])} dòng dữ liệu")
        D.card(sl, 0.54, 1.72, 2.3, "Cửa hàng", _n(pl["stores"]))
        D.card(sl, 3.0, 1.72, 2.3, "Lượt đánh giá", _n(pl["plans"]), f"{_n(pl['people'])} MSNV duy nhất")
        D.card(sl, 5.46, 1.72, 2.6, "Điểm chung", _f(pl["rate"]), _mom_txt(dmom["plus"], PL))
        D.text(sl, 0.54, 2.97, 5.8, 0.25, "Điểm theo vùng", 10.5, True, INK)
        rg = sorted(pl["by_region"].items(), key=lambda kv: -kv[1]["rate"])
        pr_ = prev.get("plus_region", {})
        ser, cols = [(month, [v["rate"] for _, v in rg])], [BRAND]
        if pr_:
            ser.append((pm or "Kỳ trước", [_cmatch(k, pr_) for k, _ in rg]))
            cols.append(GREY_BAR)
        D.chart(sl, "BAR_CLUSTERED", [k for k, _ in rg], ser, 0.52, 3.25, 5.83, 2.55, cols, maxv=1.0, minv=0.5)
        D.text(sl, 6.93, 2.97, 5.8, 0.25, "Chủ đề mất điểm nhất", 10.5, True, INK)
        bc = pl.get("by_code")
        pcode = prev.get("plus_code", {})
        if bc is not None and len(bc):
            q = bc.head(6)
            D.table(sl, pd.DataFrame({"Code": q["qcode"], "Chủ đề": [_short(x, 34) for x in q["qtext"]], "Tỷ lệ đạt": [_f(x) for x in q["rate"]],
                                      "Điểm hụt": [f"{x:,.1f}" for x in q["gap"]]}), 6.93, 3.25, 5.68, [0.8, 2.78, 1.0, 1.1], 9, 0.3)
        full = pl["stores_tbl"]
        n100 = int((full.sort_values("rate", ascending=False).head(10)["rate"] >= 0.9995).sum()) if len(full) else 0
        D.box(sl, 0.54, 5.95, 5.83, 1.05, "Nhận xét",
              (f"Điểm chung {('tăng' if dmom['plus'] >= 0 else 'giảm')} {abs(dmom['plus']):.1f} điểm %. " if dmom["plus"] is not None else "")
              + (f"{bc.iloc[0].qcode} đạt {_f(bc.iloc[0].rate)} và hụt {bc.iloc[0].gap:,.1f} điểm." if bc is not None and len(bc) else ""))
        D.box(sl, 6.61, 5.95, 5.99, 1.05, "Lưu ý vận hành",
              f"Có {n100} cửa hàng trong Top 10 đạt 100%. Cần rà lại quy trình tại cửa hàng có điểm thấp bất thường.", pink=True)
        # câu hỏi mất điểm
        if bc is not None and len(bc):
            sl = D.slide("TRADE AUDIT PLUS", "Câu hỏi và chủ đề mất điểm nhiều nhất", f"Các câu hỏi mất điểm nhiều nhất trong tháng {CN}")
            q = bc.head(7)
            D.text(sl, 0.54, 1.7, 6.4, 0.25, "Câu hỏi", 10.5, True, INK)
            D.table(sl, pd.DataFrame({"Code": q["qcode"], "Câu hỏi": [_short(f"{a} – {b}" if b else a, 52) for a, b in zip(q["qtext"], q["qsub"])],
                                      "Tỷ lệ đạt": [_f(x) for x in q["rate"]], "Điểm hụt": [f"{x:,.1f}" for x in q["gap"]]}),
                    0.54, 2.0, 7.2, [0.8, 4.2, 1.0, 1.2], 9, 0.34)
            D.text(sl, 8.0, 1.7, 4.6, 0.25, "Điểm hụt theo code", 10.5, True, INK)
            D.chart(sl, "BAR_CLUSTERED", list(q["qcode"]), [("Điểm hụt", list(q["gap"]))], 7.95, 2.0, 4.7, 3.0, [BRAND], fmt="#,##0", legend=False)
            D.box(sl, 0.54, 5.45, 5.83, 1.3, "Nhận xét", f"Hai nhóm hụt nhiều nhất là {q.iloc[0].qcode} ({q.iloc[0].gap:,.1f} điểm)" + (f" và {q.iloc[1].qcode} ({q.iloc[1].gap:,.1f} điểm)." if len(q) > 1 else "."))
            D.box(sl, 6.61, 5.45, 5.99, 1.3, f"Định hướng {nxt}", f"Ôn lại nội dung {', '.join(q.head(3)['qcode'])} tại nhóm cửa hàng điểm thấp.", pink=True)
        # top / bottom Plus
        st_ = pl["stores_tbl"].sort_values("rate", ascending=False)

        def plus_rank(d, title, sub, note, ori, tone):
            sl_ = D.slide("TRADE AUDIT PLUS", title, sub)
            t = pd.DataFrame({"#": range(1, len(d) + 1), "Mã cửa hàng": d["store"].values, "Tỉnh": d["province"].values, "Miền": d["region"].values,
                              "Điểm": [f"{x:,.1f}" for x in d["got"]], "Tỷ lệ đạt": [_f(x) for x in d["rate"]], "Điểm hụt": [f"{x:,.1f}" for x in d["gap"]]})
            D.table(sl_, t, 0.54, 1.75, 12.06, [0.5, 3.3, 1.9, 1.6, 1.5, 1.6, 1.66], 9.5, 0.34)
            D.box(sl_, 0.54, 5.85, 5.83, 1.0, tone, note)
            D.box(sl_, 6.61, 5.85, 5.99, 1.0, f"Định hướng {nxt}", ori, pink=True)

        if len(st_) >= 10:
            hi = st_.head(10)
            plus_rank(hi, "10 cửa hàng có điểm cao nhất", "Nhóm có kết quả tốt nhất", f"{hi.iloc[0].store} đạt {_f(hi.iloc[0].rate)}, hụt {hi.iloc[0].gap:.1f} điểm.",
                      "Chia sẻ cách phổ biến nội dung đầu ca từ nhóm cửa hàng đạt điểm cao.", "Nhận xét")
            lo = st_.tail(10).sort_values("rate")
            plus_rank(lo, "10 cửa hàng có điểm thấp nhất", f"Nhóm cần tái đào tạo trong {nxt}", f"{lo.iloc[0].store} đạt {_f(lo.iloc[0].rate)}, hụt {lo.iloc[0].gap:.1f} điểm.",
                      "Đào tạo lại đúng nội dung bị mất điểm tại từng cửa hàng, không ôn lại dàn trải.", "Cần ưu tiên")

    # ======== MYSTERY ========
    if my:
        D.divider("Mystery", f"Chất lượng tư vấn tại cửa hàng tháng {month}")
        sl = D.slide("MYSTERY", f"Mystery CPS đạt {_f(my['rate'])} trên {_n(my['plans'])} kịch bản",
                     f"{_n(my['stores'])} cửa hàng • {_nd(my['rows'])} tiêu chí hợp lệ • loại {_nd(my['excluded'])} dòng Thông Tin Chung")
        D.card(sl, 0.54, 1.72, 2.6, "Tỷ lệ đạt Mystery", _f(my["rate"]), _mom_txt(dmom["mystery"], PL))
        D.card(sl, 3.28, 1.72, 2.08, "Đạt", _n(my["ok"]))
        D.card(sl, 5.52, 1.72, 2.08, "Không đạt", _n(my["fail"]))
        D.text(sl, 0.54, 2.97, 5.8, 0.25, "Điểm theo kịch bản", 10.5, True, INK)
        sc_ = dict(my.get("by_scenario", {}))
        for k, v in prev.get("mys_scn", {}).items():
            sc_.setdefault(k, v)
        sc_ = dict(sorted(sc_.items(), key=lambda kv: kv[1]))
        if sc_:
            D.chart(sl, "BAR_CLUSTERED", list(sc_), [("Tỷ lệ", list(sc_.values()))], 0.52, 3.25, 5.83, 2.5, [BRAND], legend=False, maxv=1.0, minv=0.5)
        D.text(sl, 6.93, 2.97, 5.8, 0.25, "Điểm theo nhóm nội dung", 10.5, True, INK)
        bc = my["by_category"]
        pcat = prev.get("mys_cat", {})
        ser, cols = [(month, list(bc["rate"]))], [BRAND]
        if pcat:
            ser.append((pm or "Kỳ trước", [next((x for k2, x in pcat.items() if norm(k2)[:8] == norm(c)[:8]), None) for c in bc["category"]]))
            cols.append(GREY_BAR)
        D.chart(sl, "BAR_CLUSTERED", list(bc["category"]), ser, 6.9, 3.25, 5.7, 2.5, cols, maxv=1.0, minv=0.5)
        D.box(sl, 0.54, 5.95, 12.06, 1.05, f"Định hướng {nxt}",
              "Tập trung " + ", ".join(_short(x, 40) for x in my["kpi"].head(3)["kpi"]) + "." if len(my["kpi"]) else "Tập trung các nhóm tiêu chí điểm thấp.", pink=True)
        if len(my["kpi"]):
            k = my["kpi"].head(10)
            pk = prev.get("mys_kpi", {})
            rows = []
            for r in k.itertuples():
                p = pk.get(r.code)
                rows.append({"KPI": _short(r.kpi, 36), f"{PL} lỗi": "—" if not p else _n(p[0]), f"{PL} %": "—" if not p else _f(p[1]),
                             f"T{CN} lỗi": _n(r.fail), f"T{CN} %": _f(r.rate),
                             "Thay đổi lỗi": "—" if not p or p[0] is None else f"{int(r.fail - p[0]):+d}",
                             "Thay đổi %": "—" if not p or p[1] is None else f"{(r.rate - p[1]) * 100:+.1f} đ%"})
            sl = D.slide("MYSTERY", f"Mystery {'giảm' if (dmom['mystery'] or 0) < 0 else 'tăng'} {abs(dmom['mystery'] or 0):.1f} điểm %" + (f" so với {PL}" if pm else "") + ", các tiêu chí lỗi nhiều nhất",
                         f"{pm}: {_f(pr.get('mystery'))}  |  {month}: {_f(my['rate'])} trên {_n(my['plans'])} kịch bản")
            D.table(sl, pd.DataFrame(rows), 0.54, 1.75, 12.06, [3.9, 1.2, 1.1, 1.2, 1.1, 1.8, 1.76], 9, 0.33)
            ch_ = [r for r in rows if r["Thay đổi lỗi"] != "—"]
            D.box(sl, 0.54, 5.6, 5.83, 1.3, "Nhận xét",
                  f"Tiêu chí lỗi nhiều nhất: {k.iloc[0].kpi} ({_n(k.iloc[0].fail)} lỗi)." + (" Có " + str(len(ch_)) + " tiêu chí so sánh được với kỳ trước." if ch_ else ""))
            D.box(sl, 6.61, 5.6, 5.99, 1.3, f"Định hướng {nxt}", "Cần đối chiếu phạm vi kịch bản với kỳ trước trước khi so sánh. Ưu tiên các tiêu chí có lỗi tăng.", pink=True)

    # ======== KẾ HOẠCH HÀNH ĐỘNG ========
    sl = D.slide("KẾ HOẠCH HÀNH ĐỘNG", f"Kế hoạch hành động {nxt}", "Trọng tâm: giảm lỗi trưng bày, giữ kết quả Plus và cải thiện Mystery")
    acts = []
    if tr and tr.get("kpi") is not None and len(tr["kpi"]) >= 2:
        k = tr["kpi"]
        acts.append(("Trade Audit", f"{_n(k.iloc[0].no)} lỗi {k.iloc[0].kpi} và {_n(k.iloc[1].no)} lỗi {k.iloc[1].kpi}. Rà planogram và số lượng trưng bày đầu ca."))
    if tr:
        gd = tr["group_detail"]
        low = min((g for g in GROUPS if g in gd), key=lambda g: gd[g]["rate"], default=None)
        acts.append(("Hạng mục thấp nhất & Bóc hộp", (f"{low} đạt {_f(gd[low]['rate'])}. " if low else "") + (f"Bóc hộp đạt {_f(boc['rate'])}. Theo dõi đóng lỗi giữa hai lần chấm." if boc else "")))
    if pl:
        acts.append(("Trade Audit Plus", f"Đạt {_f(pl['rate'])}" + (f", {'tăng' if dmom['plus'] >= 0 else 'giảm'} {abs(dmom['plus']):.1f} điểm %" if dmom["plus"] is not None else "") + ". Tập trung " + (", ".join(pl["by_code"].head(2)["qcode"]) if "by_code" in pl and len(pl["by_code"]) else "các code hụt điểm") + " và nhóm cửa hàng điểm thấp."))
    if my:
        acts.append(("Mystery", f"Đạt {_f(my['rate'])}. Xử lý " + (", ".join(_short(x, 30) for x in my["kpi"].head(2)["kpi"]) if len(my["kpi"]) else "các tiêu chí lỗi nhiều nhất") + "."))
    acts.append(("DTV", (f"Đạt {_f(dtv['rate'])}. Tiếp tục xử lý đúng sản phẩm và thứ tự giá." if dtv else "Tháng này không có plan DTV trong dữ liệu; giữ theo dõi khi có kế hoạch mới.")))
    for i, (t_, d_) in enumerate(acts[:5]):
        y = 1.75 + i * 1.02
        D.rect(sl, 0.54, y, 12.06, 0.9, LIGHT, True)
        D.text(sl, 0.75, y + 0.2, 0.7, 0.5, f"{i + 1:02d}", 24, True, BRAND)
        D.text(sl, 1.6, y + 0.1, 10.7, 0.3, t_, 12, True, INK)
        D.text(sl, 1.6, y + 0.42, 10.7, 0.45, d_, 10, False, MUTED)

    # ======== CẢM ƠN ========
    sl = D.blank()
    D.n += 1
    D.text(sl, 0.9, 2.9, 11, 0.9, "Trân trọng cảm ơn", 40, True, INK)
    D.text(sl, 0.9, 4.0, 11, 0.4, f"Dữ liệu dịch vụ {month} • NEXUS Digital", 14, False, MUTED)
    D._footer(sl)

    buf = io.BytesIO()
    D.prs.save(buf)
    return buf.getvalue()
