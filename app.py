import base64
import copy
import gzip
import hashlib
import hmac
import html
import io
import json
import math
import numbers
import re
import secrets
import smtplib
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from email.message import EmailMessage
import unicodedata
from pathlib import Path

import numpy as np
import openpyxl
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="CellphoneS Audit Platform", page_icon="📱",
                   layout="wide", initial_sidebar_state="auto")

APP_VERSION = "8.1.1"
CPS_ITEMS = ["Demo", "Tủ máy", "Vách/Đảo", "CellphoneS"]
DTV_ITEMS = ["Trade Audit DTV"]
PLUS_ITEMS = [f"Plus {i}" for i in range(1, 6)]

_ver = tuple(int(p) for p in st.__version__.split(".")[:2] if p.isdigit())
STRETCH = {"width": "stretch"} if _ver >= (1, 50) else {"use_container_width": True}

STATUS_LABEL = {"DONE": "✅ Đã up – QC đã duyệt", "REJECT": "❌ Đã up – QC trả về", "WAIT_QC": "🕓 Đã up – chờ QC",
                "NOT_FIELD": "⏳ Chưa up", "NONE": "— Chưa có plan"}
STATUS_COLOR = {STATUS_LABEL["DONE"]: "#12b76a", STATUS_LABEL["WAIT_QC"]: "#f79009", STATUS_LABEL["REJECT"]: "#f04438",
                STATUS_LABEL["NOT_FIELD"]: "#98a2b3", STATUS_LABEL["NONE"]: "#d0d5dd"}
REASON = {"WAIT_QC": "đã Field xong, chờ QC duyệt", "NOT_FIELD": "Field chưa hoàn thành", "NONE": "chưa có plan"}

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
:root{--brand:#d70018;--brand2:#9b0012;--line:#e4e7ec;--ink:#101828;--muted:#667085;--bg:#f4f5f7;
--ok:#12b76a;--warn:#f79009;--bad:#f04438}
.stApp{background:var(--bg)}
.stApp,.stApp p,.stApp label,.stApp h1,.stApp h2,.stApp h3,.stApp h4,.stApp button,.stApp input,.stApp textarea,
[data-testid="stMetric"] *{font-family:'Inter','Segoe UI',Arial,sans-serif}
.block-container{max-width:1680px;padding-top:2.2rem;padding-bottom:3rem}
#MainMenu,footer,.stAppDeployButton,[data-testid="stDeployButton"]{visibility:hidden;display:none}
header[data-testid="stHeader"]{background:transparent}
.hero{display:flex;justify-content:space-between;align-items:center;gap:16px;flex-wrap:wrap;padding:22px 28px;border-radius:18px;color:#fff;
background:radial-gradient(1200px 300px at 90% -40%,rgba(255,255,255,.18),transparent),linear-gradient(135deg,var(--brand),var(--brand2));
box-shadow:0 14px 32px rgba(215,0,24,.18);margin-bottom:18px}
.hero-title{font-size:26px;font-weight:800;letter-spacing:-.3px}.hero-sub{font-size:13px;opacity:.88;margin-top:4px}
.chips{display:flex;gap:8px;flex-wrap:wrap}
.chip{display:inline-block;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:600;background:rgba(255,255,255,.16);color:#fff;white-space:nowrap}
.chip.dark{background:#f2f4f7;color:#344054;border:1px solid var(--line)}
.chip.ok{background:#ecfdf3;color:#067647;border:1px solid #abefc6}
.chip.warn{background:#fffaeb;color:#b54708;border:1px solid #fedf89}
.sec{margin:26px 0 10px}.sec .t{font-size:17px;font-weight:700;color:var(--ink)}.sec .s{font-size:12.5px;color:var(--muted);margin-top:2px}
.kpi-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px;margin-bottom:6px}
.kpi{background:#fff;border:1px solid var(--line);border-radius:14px;padding:16px 18px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
.kpi .kl{font-size:12px;font-weight:600;color:var(--muted);text-transform:uppercase;letter-spacing:.4px}
.kpi .kv{font-size:30px;font-weight:800;color:var(--ink);line-height:1.15;margin-top:6px}
.kpi .ks{font-size:12px;color:var(--muted);margin-top:2px}
.kpi.bad .kv{color:var(--bad)}
.kbar,.mbar{height:7px;background:#eaecf0;border-radius:99px;overflow:hidden;margin-top:10px}
.kbar span,.mbar span{display:block;height:100%;border-radius:99px}
.kpct{font-size:12px;font-weight:700;margin-top:6px}
.lead-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:14px}
.lcard{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 20px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
.lname{font-size:15px;font-weight:700;color:var(--ink)}
.lpct{font-size:40px;font-weight:800;line-height:1.1;margin-top:8px}.lsub{font-size:12px;color:var(--muted);margin-bottom:10px}
.mrow{display:grid;grid-template-columns:62px 1fr 64px;align-items:center;gap:8px;margin-top:8px;font-size:12.5px}
.mrow .mn{color:#475467;font-weight:600}.mrow .mv{text-align:right;color:var(--ink);font-weight:600}
.mrow .mbar{margin-top:0}
div[data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-left:4px solid var(--brand);border-radius:12px;padding:14px 16px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
div[data-testid="stMetricLabel"]{color:var(--muted)!important;font-weight:600}
div[data-testid="stMetricValue"]{font-weight:800;color:var(--ink)}
.stTabs [data-baseweb="tab-list"],.stTabs [role="tablist"]{gap:2px;background:transparent;border-bottom:1px solid var(--line);padding:0;flex-wrap:wrap}
.stTabs [data-baseweb="tab"],.stTabs [role="tab"]{height:46px;padding:0 16px;font-weight:600;color:#475467;background:transparent;border-radius:8px 8px 0 0}
.stTabs [data-baseweb="tab"]:hover,.stTabs [role="tab"]:hover{background:#fff;color:var(--ink)}
.stTabs [aria-selected="true"]{color:var(--brand)!important;border-bottom:3px solid var(--brand)}
.stTabs [data-baseweb="tab-highlight"]{background-color:var(--brand);height:3px}
.stTabs [data-baseweb="tab-border"]{background-color:var(--line)}
div[data-testid="stDataFrame"]{border:1px solid var(--line);border-radius:12px;overflow:hidden;background:#fff}
div[data-testid="stPlotlyChart"]{background:#fff;border:1px solid var(--line);border-radius:14px;padding:6px 6px 0;box-shadow:0 1px 2px rgba(16,24,40,.05);overflow:hidden}
.stDownloadButton button{border-radius:10px;border:1px solid var(--brand);color:var(--brand);font-weight:600;background:#fff}
.stDownloadButton button:hover{background:var(--brand);color:#fff;border-color:var(--brand)}
section[data-testid="stSidebar"]{background:#fff;border-right:1px solid var(--line)}
.brand{display:flex;align-items:center;gap:12px;margin:4px 0 14px}
.logo{width:40px;height:40px;border-radius:11px;background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff;font-weight:800;font-size:20px;display:flex;align-items:center;justify-content:center}
.bn{font-weight:800;color:var(--ink);font-size:15px;line-height:1.1}.bs{font-size:11.5px;color:var(--muted)}
.sbt{font-size:11px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.8px;margin:14px 0 6px}
.welcome{background:#fff;border:1px dashed #d0d5dd;border-radius:18px;padding:34px 38px;max-width:760px;margin:30px auto}
.welcome .wt{font-size:22px;font-weight:800;color:var(--ink)}.welcome .ws{color:var(--muted);margin:6px 0 16px}
.welcome ol{color:#344054;line-height:1.9;margin:0;padding-left:20px}
.st-key-bell_alert,.st-key-bell_ok{position:fixed;top:10px;right:96px;z-index:1000;width:auto!important}
.st-key-bell_alert button,.st-key-bell_ok button{border-radius:999px;font-weight:800;padding:6px 16px;box-shadow:0 6px 18px rgba(16,24,40,.18)}
.st-key-bell_alert button{background:#d92d20;color:#fff;border:2px solid #fff;animation:ring 1.6s infinite}
.st-key-bell_alert button:hover{background:#b42318;color:#fff;border-color:#fff}
.st-key-bell_ok button{background:#fff;color:#475467;border:1px solid var(--line)}
section[data-testid="stSidebar"] .chip{white-space:normal;line-height:1.35}
[data-testid="stForm"]{border:0!important;padding:0!important}
.st-key-bell_warn{position:fixed;top:10px;right:96px;z-index:1000;width:auto!important}
.st-key-bell_warn button{border-radius:999px;font-weight:800;padding:6px 16px;box-shadow:0 6px 18px rgba(16,24,40,.18);background:#f79009;color:#fff;border:2px solid #fff}
.st-key-bell_warn button:hover{background:#dc6803;color:#fff;border-color:#fff}
.kpi-row.compact{grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.fbanner{background:#fff;border:1px solid var(--line);border-radius:16px;padding:18px 22px;margin-bottom:14px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
.fbanner .ft{font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:.5px}
.fbanner .fv{font-size:40px;font-weight:800;color:var(--ink);line-height:1.15;margin:4px 0 2px}
.fbanner .fv span{font-size:16px;font-weight:600;color:var(--muted)}
.fbanner .fm{font-size:14px;color:#344054;margin-top:10px;font-weight:600}
.sgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(290px,1fr));gap:12px;margin:10px 0}
.scard{background:#fff;border:1px solid var(--line);border-left:5px solid #98a2b3;border-radius:12px;padding:14px 16px;box-shadow:0 1px 2px rgba(16,24,40,.05)}
.scard.ok{border-left-color:var(--ok)}.scard.bad{border-left-color:var(--bad)}.scard.warn{border-left-color:var(--warn)}
.shead{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
.scode{font-weight:800;color:var(--ink);font-size:14px;word-break:break-all}
.sbadge{font-size:12px;font-weight:700;padding:3px 10px;border-radius:99px;background:#f2f4f7;color:#475467;white-space:nowrap}
.sbadge.ok{background:#ecfdf3;color:#067647}.sbadge.bad{background:#fef3f2;color:#b42318}.sbadge.warn{background:#fffaeb;color:#b54708}
.saddr{font-size:12px;color:var(--muted);margin-top:4px}
.schips{display:flex;flex-wrap:wrap;gap:6px;margin-top:10px}
.sc{font-size:12px;font-weight:600;padding:4px 9px;border-radius:8px;background:#f2f4f7;color:#475467}
.sc.ok{background:#ecfdf3;color:#067647}.sc.bad{background:#fef3f2;color:#b42318}.sc.warn{background:#fffaeb;color:#b54708}
.splus{font-size:12px;color:#475467;margin-top:8px}
.smiss{font-size:12.5px;color:#b42318;margin-top:8px;font-weight:600}.smiss.ok{color:#067647}
.sother{font-size:12px;color:var(--muted);margin-top:6px}
.lg-title{font-size:22px;font-weight:800;color:var(--ink);margin:8px 0 2px}
.lg-sub{font-size:13px;color:var(--muted);margin-bottom:12px}
@keyframes ring{0%,100%{box-shadow:0 0 0 0 rgba(217,45,32,.55)}50%{box-shadow:0 0 0 12px rgba(217,45,32,0)}}
</style>
""", unsafe_allow_html=True)


# =====================================================================
# Helpers
# =====================================================================
def norm(v):
    if pd.isna(v):
        return ""
    s = str(v).replace("\u200b", "").replace("\ufeff", "").replace("\xa0", " ").strip().lower()
    s = s.replace("đ", "d")
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", s).strip()


def norm_code(v):
    return "" if pd.isna(v) else re.sub(r"\s+", "", str(v)).upper()


def digits(v):
    return "" if pd.isna(v) else re.sub(r"\D", "", str(v)).lstrip("0")


def rounded_score(v):
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(f) else int(math.floor(f + 0.5))


def eval_pct(p, thr):
    r = rounded_score(p)
    if r is None:
        return "CHƯA CÓ ĐIỂM"
    return "ĐẠT" if r >= thr else f"CHƯA ĐẠT (<{thr}%) – TRẢ BÀI ĐỢT 2"


LEAD_KEYS = {"canh": "Ngô Tuấn Cảnh", "nam": "Vũ Hoài Nam", "nghia": "Trần Trung Nghĩa",
             "tien": "Đỗ Quang Tiến", "huy": "Giang Văn Huy"}


def canon_leader(v):
    s = norm(v)
    if not s or s == "nan":
        return ""
    return LEAD_KEYS.get(s.split()[-1], str(v).strip())


DONE_QC = {"done", "pass", "passed", "approved", "approve", "ok", "dat", "qc done", "completed",
           "hoan thanh", "da duyet"}
DONE_FIELD = {"done", "hoan thanh", "completed", "complete", "finished"}


def classify_qc(v):
    s = norm(v)
    if not s or s in {"nan", "none"}:
        return "NONE"
    if any(k in s for k in ["rework", "ycbs", "yeu cau bo sung", "bo sung", "thieu"]):
        return "REWORK"
    if any(k in s for k in ["reject", "refus", "fail", "khong dat", "invalid", "tu choi"]):
        return "REJECT"
    if "pending_review" in s or "pending review" in s:
        return "PENDING_REVIEW"
    if any(k in s for k in ["pending", "cho duyet", "waiting"]):
        return "PENDING"
    return "DONE" if s in DONE_QC else "UNKNOWN"


QC_LABEL = {"DONE": "Đã duyệt", "REJECT": "Từ chối", "REWORK": "Yêu cầu bổ sung", "PENDING": "Chờ duyệt",
            "PENDING_REVIEW": "Chờ duyệt", "NONE": "Chưa QC", "UNKNOWN": "Khác"}


def text_filter(df, cols, q):
    q = norm(q)
    if not q or df is None or df.empty:
        return df
    mask = pd.Series(False, index=df.index)
    for c in cols:
        if c in df.columns:
            mask |= df[c].apply(norm).str.contains(q, regex=False)
    return df[mask]


def pct(a, b):
    return round(100 * a / b, 1) if b else np.nan


def _cell_style(v):
    if not isinstance(v, str):
        return ""
    if v.startswith("✅") or v == "ĐẠT":
        return "background-color:#ecfdf3;color:#067647;font-weight:600"
    if v.startswith("❌") or v.startswith("CHƯA ĐẠT") or v.startswith("🚨") or v.startswith("⏰"):
        return "background-color:#fef3f2;color:#b42318;font-weight:600"
    if v.startswith("🕓"):
        return "background-color:#fffaeb;color:#b54708;font-weight:600"
    if v.startswith("⏳") or v.startswith("— Chưa"):
        return "background-color:#f2f4f7;color:#475467"
    return ""


def show_df(df, height=None, **kw):
    args = {"hide_index": True, **STRETCH, **kw}
    if height:
        args["height"] = height
    data = df
    try:
        if 0 < len(df) <= 2000 and any(df[c].dtype == object or str(df[c].dtype).startswith("str") for c in df.columns):
            sty = df.style
            data = (sty.map if hasattr(sty, "map") else sty.applymap)(_cell_style)
    except Exception:
        data = df
    try:
        st.dataframe(data, **args)
    except Exception:  # Styler lỗi -> hiện bảng thường
        st.dataframe(df, **args)


PALETTE = ["#2e90fa", "#7a5af8", "#f79009", "#06aed4", "#12b76a", "#ee46bc", "#667085", "#d70018"]
px.defaults.template = "plotly_white"
px.defaults.color_discrete_sequence = PALETTE


SERIES_COLORS = {
    "Bị từ chối": "#f04438", "Hoàn thành (Field + QC)": "#12b76a", "Hoàn thành": "#12b76a", "Hoàn tất": "#12b76a",
    "Field xong": "#2e90fa", "Field đã up": "#2e90fa", "QC duyệt xong": "#7a5af8", "Tổng plan": "#98a2b3", "Giao": "#98a2b3",
    "Đã đủ": "#12b76a", "Chưa đủ": "#f04438", "Tổng": "#98a2b3",
    "Đã duyệt": "#12b76a", "Từ chối": "#f04438", "Chưa chấm": "#f79009",
    "CPS (cửa hàng)": "#b2ddff", "CPS hoàn thành": "#2e90fa", "DTV (cửa hàng)": "#d9d6fe", "DTV hoàn thành": "#7a5af8",
    "Mystery (giao)": "#fedf89", "Mystery hoàn tất": "#f79009",
    "% CPS": "#2e90fa", "% DTV": "#7a5af8", "% Mystery": "#f79009", "% Plus": "#06aed4",
    "% KPI tổng (CPS+DTV+Mystery)": "#d70018", **STATUS_COLOR,
}


def _wrap_label(v):
    if isinstance(v, str) and len(v.split()) >= 3 and "<br>" not in v:
        w = v.split()
        return " ".join(w[:2]) + "<br>" + " ".join(w[2:])
    return v


def show_chart(fig):
    fig.update_layout(
        font=dict(family="Inter, Segoe UI, Arial, sans-serif", size=13, color="#344054"),
        title=dict(font=dict(size=15, color="#101828"), x=0.01, xanchor="left"),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5, title_text=""),
        margin=dict(l=16, r=16, t=56, b=76))
    fig.update_xaxes(showgrid=False, linecolor="#d0d5dd", title_text=None, tickangle=0)
    fig.update_yaxes(gridcolor="#eaecf0", zeroline=False)
    for tr in fig.data:
        if tr.type == "bar":
            if tr.name in SERIES_COLORS:
                tr.marker.color = SERIES_COLORS[tr.name]
            if tr.x is not None and len(tr.x) and isinstance(tr.x[0], str):
                tr.x = [_wrap_label(v) for v in tr.x]
    st.plotly_chart(fig, **STRETCH)


def tone(p):
    if p is None or pd.isna(p):
        return "#98a2b3"
    return "#12b76a" if p >= 80 else "#f79009" if p >= 50 else "#f04438"


def section(title, sub=""):
    st.markdown(f'<div class="sec"><div class="t">{title}</div>' + (f'<div class="s">{sub}</div>' if sub else "") +
                '</div>', unsafe_allow_html=True)


def kpi_card(label, value, sub="", p=None, bad=False):
    bar = ""
    if p is not None and not pd.isna(p):
        c = tone(p)
        bar = (f'<div class="kbar"><span style="width:{min(max(p, 0), 100)}%;background:{c}"></span></div>'
               f'<div class="kpct" style="color:{c}">{p:.0f}%</div>')
    return (f'<div class="kpi{" bad" if bad else ""}"><div class="kl">{html.escape(str(label))}</div>'
            f'<div class="kv">{value}</div><div class="ks">{html.escape(str(sub))}</div>{bar}</div>')


def lead_cards(ls, kpi_label="CPS + DTV + Mystery"):
    cards = []
    for _, r in ls.iterrows():
        overall = r["% KPI tổng (CPS+DTV+Mystery)"]
        c = tone(overall)
        rows = ""
        for name, done, tot, p in [("CPS", r["CPS hoàn thành"], r["CPS (cửa hàng)"], r["% CPS"]),
                                   ("DTV", r["DTV hoàn thành"], r["DTV (cửa hàng)"], r["% DTV"]),
                                   ("Mystery", r["Mystery hoàn tất"], r["Mystery (giao)"], r["% Mystery"]),
                                   ("Plus", r["Plus hoàn thành"], r["Plus (plan)"], r["% Plus"])]:
            if not tot:
                if name != "DTV" or "DTV" not in kpi_label:  # Lần 2 không có DTV: không hiện dòng này
                    continue
                rows += ('<div class="mrow"><span class="mn">DTV</span><div class="mbar"><span style="width:0%"></span></div>'
                         '<span class="mv">0/0</span></div>')
                continue
            rows += (f'<div class="mrow"><span class="mn">{name}</span><div class="mbar"><span style="width:{min(max(p, 0), 100):.0f}%;'
                     f'background:{tone(p)}"></span></div><span class="mv">{int(done)}/{int(tot)}</span></div>')
        big = "—" if pd.isna(overall) else f"{overall:.0f}%"
        cards.append(f'<div class="lcard"><div class="lname">{html.escape(str(r["Lead"]))}</div>'
                     f'<div class="lpct" style="color:{c}">{big}</div><div class="lsub">KPI tổng ({kpi_label})</div>{rows}</div>')
    st.markdown('<div class="lead-grid">' + "".join(cards) + "</div>", unsafe_allow_html=True)


def chip(text, kind="dark"):
    return f'<span class="chip {kind}">{html.escape(str(text))}</span>'


def welcome(label):
    st.markdown(f"""<div class="welcome"><div class="wt">Chưa có dữ liệu {label}</div>
<div class="ws">Nạp file raw data để bắt đầu theo dõi tiến độ.</div>
<ol><li>Mở thanh bên trái (biểu tượng ›› ở góc trên nếu đang ẩn).</li>
<li>Ở mục <b>Dữ liệu</b>, chọn file Excel xuất từ hệ thống audit cho {label}.</li>
<li>App tự lưu file, lần sau mở lại sẽ thấy ngay dữ liệu.</li></ol></div>""", unsafe_allow_html=True)


def bar_chart(df, x, ys, title, barmode="group", **kw):
    fig = px.bar(df, x=x, y=ys, barmode=barmode, title=title, text_auto=True, **kw)
    fig.update_traces(textangle=0)
    fig.update_yaxes(title_text="Số lượng")
    show_chart(fig)


def pie_chart(names, values, title, colors=None):
    fig = px.pie(names=names, values=values, title=title, hole=0.45,
                 color=names, color_discrete_map=colors or {})
    fig.update_traces(texttemplate="%{value}<br>%{percent:.0%}", textposition="inside")
    fig.update_layout(height=380)
    show_chart(fig)


PCT_CFG = lambda cols: {c: st.column_config.ProgressColumn(c, min_value=0, max_value=100, format="%.0f%%")
                        for c in cols}


# =====================================================================
# Store master (Mã cửa hàng -> địa chỉ, Lead, cờ Mystery / L2)
# =====================================================================
def find_file(name):
    """Tìm file dữ liệu cạnh app.py (hoặc thư mục con) để không bị lệch vị trí khi upload GitHub."""
    base = Path(__file__).parent
    for p in (base / name, Path.cwd() / name):
        if p.exists():
            return p
    stem, ext = name.rsplit(".", 1)
    try:
        hits = [h for h in base.rglob(f"{stem}*.{ext}") if ".git" not in h.parts and "data" not in h.parts]
        return sorted(hits, key=lambda h: len(h.parts))[0] if hits else None
    except OSError:
        return None


DATA_DIR = Path(__file__).parent / "data"
STORE_FILE = find_file("store_master.csv")
_EMBEDDED_STORES = """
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
gU5+AAA=
"""
STORE_COLS = ["Mã cửa hàng", "Hệ thống", "Miền", "Địa chỉ cửa hàng", "Lead", "Mystery", "L2"]


def _empty_stores():
    return pd.DataFrame(columns=STORE_COLS)


@st.cache_data(show_spinner=False)
def parse_store_master(file_bytes, name=""):
    try:
        if str(name).lower().endswith((".xlsx", ".xls")):
            raw = pd.read_excel(io.BytesIO(file_bytes), header=None, dtype=str)
        else:
            raw = pd.read_csv(io.BytesIO(file_bytes), header=None, dtype=str)
    except Exception:
        return _empty_stores()
    hdr = next((i for i in range(min(10, len(raw)))
                if {"don vi", "ma cua hang"} & {norm(c) for c in raw.iloc[i]}), None)
    if hdr is None:
        return _empty_stores()
    cols = [norm(c) for c in raw.iloc[hdr]]
    seen, uniq = {}, []
    for c in cols:
        seen[c] = seen.get(c, 0) + 1
        uniq.append(c if seen[c] == 1 else f"{c}__{seen[c]}")
    raw.columns = uniq
    raw = raw.iloc[hdr + 1:]

    def pick(pred):
        return next((c for c in raw.columns if c and pred(c)), None)

    c_code = pick(lambda c: c in ("don vi", "ma cua hang"))
    if c_code is None:
        return _empty_stores()
    c_addr = pick(lambda c: c.startswith("dia chi"))
    c_lead = pick(lambda c: c == "lead")
    c_sys = pick(lambda c: c == "he thong")
    c_reg = pick(lambda c: c == "mien")
    c_mys = pick(lambda c: c == "mystery")
    c_l2 = pick(lambda c: c == "l2")

    def col(c, default=""):
        return raw[c].fillna("").astype(str).str.strip() if c else default

    out = pd.DataFrame({
        "Mã cửa hàng": raw[c_code].apply(norm_code),
        "Hệ thống": col(c_sys).astype(str).str.upper() if c_sys else "",
        "Miền": col(c_reg), "Địa chỉ cửa hàng": col(c_addr),
        "Lead": col(c_lead).apply(canon_leader) if c_lead else "",
        "Mystery": col(c_mys) if c_mys else np.nan,
        "L2": col(c_l2) if c_l2 else np.nan,
    })
    out = out[out["Mã cửa hàng"].ne("")].drop_duplicates("Mã cửa hàng").reset_index(drop=True)
    miss_sys = out["Hệ thống"].eq("")
    out.loc[miss_sys, "Hệ thống"] = out.loc[miss_sys, "Mã cửa hàng"].str.split("-").str[0]
    return out


def store_signature():
    """Đổi khi store_master.csv được cập nhật -> cache tự làm mới."""
    try:
        stt = STORE_FILE.stat()
        return f"{APP_VERSION}-{stt.st_mtime_ns}-{stt.st_size}"
    except (OSError, AttributeError):
        return f"{APP_VERSION}-missing"


@st.cache_data(show_spinner=False)
def load_default_stores(sig=""):
    """Ưu tiên store_master.csv trên GitHub (nếu đủ cột Mystery/L2); không có hoặc là bản cũ thì dùng bản tích hợp sẵn."""
    df = _empty_stores()
    if STORE_FILE is not None and STORE_FILE.exists():
        df = parse_store_master(STORE_FILE.read_bytes(), STORE_FILE.name)
        if not df.empty and bool((df["Mystery"] == "Có").any()):
            return df, f"file {STORE_FILE.name}"
    emb = parse_store_master(gzip.decompress(base64.b64decode("".join(_EMBEDDED_STORES.split()))), "store_master.csv")
    return emb, "bản tích hợp sẵn"


def merge_flags(stores, default):
    """Bảng nạp thủ công thiếu cờ Mystery / L2 -> lấy từ bảng mặc định."""
    s = stores.copy()
    flags = default.set_index("Mã cửa hàng")[["Mystery", "L2"]] if not default.empty else None
    for c in ["Mystery", "L2"]:
        if s[c].isna().all():
            s[c] = s["Mã cửa hàng"].map(flags[c]) if flags is not None else "Không"
        s[c] = s[c].fillna("Không")
    return s


# =====================================================================
# Raw data loading
# =====================================================================
BASE_COLS = ["Tên Plan", "Chấm", "Hệ thống", "Mã cửa hàng", "Tên Leader", "Tên nhân viên thực hiện",
             "Ngày update", "Status Plan", "QC Status", "Ngày thực hiện", "Hạng mục", "QC note", "Tên Auditor", "QC Manager Check"]
PLUS_COLS = BASE_COLS + ["MSNV", "Mã câu hỏi", "Câu trả lời", "Trả lời ngay", "Trả lời Phụ",
                         "Trả lời có tài liệu", "Có xem tài liệu", "Thang điểm", "Thực đạt"]
USECOLS = {"Mystery Audit": BASE_COLS, "Trade Audit": BASE_COLS, "Trade Audit Plus": PLUS_COLS}


def canon_sheet(name):
    n = norm(name)
    if "mystery" in n:
        return "Mystery Audit"
    if "trade" in n and "plus" in n:
        return "Trade Audit Plus"
    return "Trade Audit" if "trade" in n else None


NOTE_WORDS = ("note", "ghi chu", "ly do", "nhan xet", "feedback", "comment", "reject")


def is_note_col(name):
    """Cột có vẻ chứa ghi chú / lý do (để không bỏ sót ghi chú QC nằm ở cột tên khác)."""
    n = norm(name)
    return n != "qc note" and "khong co diem" not in n and any(w in n for w in NOTE_WORDS)


@st.cache_data(show_spinner="Đang đọc file Excel...", max_entries=3)
def load_report(file_bytes, ver=""):
    xls = pd.ExcelFile(io.BytesIO(file_bytes))
    out = {}
    for s in xls.sheet_names:
        key = canon_sheet(s)
        if key is None or key in out:
            continue
        want = {norm(c): c for c in USECOLS[key]}
        df = pd.read_excel(xls, sheet_name=s, usecols=lambda c, w=want: norm(c) in w or is_note_col(c))
        df.columns = [want.get(norm(c), c) for c in df.columns]
        out[key] = df
    return out


def round_number(v):
    m = re.search(r"(\d+)", norm(v))
    return int(m.group(1)) if m else None


def filter_round(df, label):
    if df is None or df.empty or "Chấm" not in df.columns:
        return pd.DataFrame()
    return df[df["Chấm"].apply(round_number).eq(round_number(label))].copy()


def available_rounds(sheets):
    vals = set()
    for df in sheets.values():
        if "Chấm" in df.columns:
            vals |= {str(v) for v in df["Chấm"].dropna().unique()}
    return sorted(vals)


def join_notes(s):
    seen = []
    for v in s.astype(str):
        v = v.strip()
        if v and norm(v) not in {"nan", "none"} and v not in seen:
            seen.append(v)
    return " | ".join(seen)[:400]


def _notes_by_plan(x, col):
    nn = x[x[col].notna() & x[col].astype(str).str.strip().ne("")]
    if nn.empty:
        return pd.Series(dtype=str)
    return nn.groupby("Tên Plan")[col].agg(join_notes)


def plan_level(df):
    """1 dòng / plan (dòng mới nhất) + gộp ghi chú QC của plan (cột 'QC note'; nếu trống thì lấy cột ghi chú khác)."""
    if df is None or df.empty or "Tên Plan" not in df.columns:
        return pd.DataFrame()
    x = df[df["Tên Plan"].notna()].copy()
    x["Tên Plan"] = x["Tên Plan"].astype(str).str.strip()
    x = x[x["Tên Plan"].ne("")]
    performed = (x["Ngày thực hiện"].notna().groupby(x["Tên Plan"]).any()
                 if "Ngày thực hiện" in x.columns else pd.Series(dtype=bool))
    th_date = (pd.to_datetime(x["Ngày thực hiện"], errors="coerce", dayfirst=True).groupby(x["Tên Plan"]).max()
               if "Ngày thực hiện" in x.columns else pd.Series(dtype="datetime64[ns]"))
    notes = _notes_by_plan(x, "QC note") if "QC note" in x.columns else pd.Series(dtype=str)
    others = {c: _notes_by_plan(x, c) for c in x.columns if c != "QC note" and is_note_col(c)}
    if "Ngày update" in x.columns:
        x["_dt"] = pd.to_datetime(x["Ngày update"], errors="coerce", dayfirst=True)
        x = x.sort_values("_dt", na_position="first", kind="stable").drop(columns="_dt")
    x = x.drop_duplicates("Tên Plan", keep="last").reset_index(drop=True)
    final = x["Tên Plan"].map(notes).fillna("")
    for c, ser in others.items():  # ghi chú từ cột khác, gắn tên cột để biết nguồn
        extra = x["Tên Plan"].map(ser).fillna("")
        final = final.where(final.ne("") | extra.eq(""), "[" + c + "] " + extra)
    x["Ghi chú QC"] = final
    x["Đã thực hiện"] = x["Tên Plan"].map(performed.to_dict()).fillna(False).astype(bool)
    x["Ngày TH"] = pd.to_datetime(x["Tên Plan"].map(th_date.to_dict()), errors="coerce")
    return x


# =====================================================================
# Plan table (một bảng thống nhất: Trade / Plus / Mystery)
# =====================================================================
def system_of(code, ht, plan="", kw="CAMPUS"):
    h = norm(ht).upper()
    key = norm(kw).upper() or "CAMPUS"
    if key in f"{code} {h} {norm(plan).upper()}":
        return "CAMPUS"
    if code.startswith("DTV") or h == "DTV":
        return "DTV"
    if code.startswith("CPS") or h == "CPS":
        return "CPS"
    return h or "KHÁC"


def mystery_scn(plan):
    t = norm(plan)
    if "macbook" in t or "ipad" in t:
        return "MACBOOK-IPAD"
    if "iphone cu" in t or "likenew" in t:
        return "IPHONE CŨ"
    if "iphone 17" in t or "17 pro max" in t:
        return "IPHONE 17 PRO MAX"
    if "android" in t:
        return "ANDROID"
    if "laptop" in t:
        return "LAPTOP"
    return "Chưa rõ"


def classify_item(kind, plan, hm):
    hm_s = "" if pd.isna(hm) else str(hm).strip()
    text = norm(f"{hm_s} {plan}")
    if kind == "Plus":
        # số Plus lấy từ TÊN PLAN (…_Trade Audit Plus 3). Cột Hạng mục thật ghi "Plus 10/2026" nên không dùng trước.
        nums = re.findall(r"plus\s*(\d+)(?!\d|/)", norm(plan)) or re.findall(r"plus\s*(\d+)(?!\d|/)", norm(hm_s))
        return f"Plus {nums[-1]}" if nums else "Plus ?"
    if kind == "Mystery":
        return hm_s if hm_s else mystery_scn(plan)
    if "dtv" in text:
        return "Trade Audit DTV"
    if "demo" in text:
        return "Demo"
    if re.search(r"tu may|tumay|\btu\b", text):
        return "Tủ máy"
    if re.search(r"vach|\bdao\b", text):
        return "Vách/Đảo"
    if "cellphones" in text:
        return "CellphoneS"
    return hm_s or "Trade khác"


P_COLS = ["Nghiệp vụ", "Tên Plan", "store", "Hệ thống", "Hạng mục", "Lead", "Địa chỉ", "QC", "Field done", "Đã up",
          "QC done", "Hoàn thành", "Bị từ chối", "_st", "Ghi chú QC", "Ngày update", "Field name",
          "lead_raw", "status_raw", "auditor", "QM", "Chờ QM", "th_date"]


def build_plans(sheets, label, stores, campus_kw="CAMPUS"):
    lead_map = stores.set_index("Mã cửa hàng")["Lead"].to_dict() if not stores.empty else {}
    addr_map = stores.set_index("Mã cửa hàng")["Địa chỉ cửa hàng"].to_dict() if not stores.empty else {}
    frames = []
    for key, kind in [("Trade Audit", "Trade"), ("Trade Audit Plus", "Plus"), ("Mystery Audit", "Mystery")]:
        df = sheets.get(key)
        if df is None or df.empty:
            continue
        if kind != "Mystery":  # Mystery là luồng riêng, không lọc theo L1/L2
            df = filter_round(df, label)
        p = plan_level(df)
        if p.empty:
            continue

        def g(c, p=p):
            return p[c] if c in p.columns else pd.Series("", index=p.index)

        out = pd.DataFrame({
            "Nghiệp vụ": kind, "Tên Plan": p["Tên Plan"],
            "store": g("Mã cửa hàng").apply(norm_code),
            "lead_raw": g("Tên Leader").apply(canon_leader),
            "status_raw": g("Status Plan"),
            "performed": g("Đã thực hiện").astype(bool) if "Đã thực hiện" in p.columns else False,
            "auditor": g("Tên Auditor").fillna("").astype(str).str.strip(),
            "qm_raw": g("QC Manager Check"),
            "th_date": pd.to_datetime(g("Ngày TH"), errors="coerce") if "Ngày TH" in p.columns else pd.NaT,
            "Ghi chú QC": g("Ghi chú QC").fillna(""),
            "Ngày update": pd.to_datetime(g("Ngày update"), errors="coerce", dayfirst=True),
            "Field name": g("Tên nhân viên thực hiện"),
            "QC": g("QC Status").apply(classify_qc),
        })
        out["Hệ thống"] = [system_of(c, h, pl, campus_kw) for c, h, pl in zip(out["store"], g("Hệ thống"), out["Tên Plan"])]
        out["Hạng mục"] = [classify_item(kind, pl, hm) for pl, hm in zip(out["Tên Plan"], g("Hạng mục"))]
        frames.append(out)
    if not frames:
        return pd.DataFrame(columns=P_COLS)
    P = pd.concat(frames, ignore_index=True)
    # Field xong khi: Status Plan = done, hoặc dạng n/n (5/5); riêng Plus, Status Plan chỉ là tiến độ "k/5"
    # nên Field xong khi plan đã có ngày thực hiện (đã được chấm).
    st_norm = P["status_raw"].apply(norm)
    frac = st_norm.str.extract(r"^(\d+)\s*/\s*(\d+)$")
    # "Đã up" = Field đã upload plan ít nhất một lần (có ngày thực hiện, hoặc status done, hoặc đã vào quy trình QC).
    # Plan bị QC trả về (status quay lại in_process) VẪN tính là đã up; kết quả QC chỉ phản ánh ở chỉ số chất lượng.
    P["Đã up"] = (st_norm.isin(DONE_FIELD) | (frac[0].notna() & frac[0].eq(frac[1])) | P["performed"].astype(bool)
                  | P["QC"].isin(["DONE", "REJECT", "REWORK", "PENDING_REVIEW"]))
    P["Field done"] = P["Đã up"]
    P["QC done"] = P["QC"].eq("DONE")
    P["Hoàn thành"] = P["Field done"] & P["QC done"]
    P["Bị từ chối"] = P["QC"].isin(["REJECT", "REWORK"])
    P["QM"] = P["qm_raw"].apply(classify_qc)
    P["Chờ QM"] = P["QC done"] & P["QM"].isin(["PENDING", "PENDING_REVIEW", "NONE"])  # QC viên đã duyệt, Manager chưa duyệt
    P["_st"] = np.select([P["Hoàn thành"], P["Bị từ chối"], P["Field done"]],
                         ["DONE", "REJECT", "WAIT_QC"], "NOT_FIELD")
    lead = P["store"].map(lead_map)
    P["Lead"] = lead.where(lead.notna() & lead.ne(""), P["lead_raw"]).replace("", "Chưa gán")
    P["Địa chỉ"] = P["store"].map(addr_map).fillna("")
    return P


def build_interviews(sheets, label, stores, default_max):
    plus = filter_round(sheets.get("Trade Audit Plus", pd.DataFrame()), label)
    if plus.empty or not {"Mã câu hỏi", "Tên Plan"}.issubset(plus.columns):
        return pd.DataFrame()
    x = plus[plus["Tên Plan"].notna()].copy()
    x["Tên Plan"] = x["Tên Plan"].astype(str).str.strip()
    plan = x["Tên Plan"]

    def boolish(v):
        if pd.isna(v):
            return False
        if isinstance(v, (bool, numbers.Number)):
            return bool(v)
        return norm(v) in {"true", "1", "yes", "y", "x", "co", "ok"}

    answered = pd.Series(False, index=x.index)
    for c in ["Trả lời ngay", "Trả lời Phụ", "Trả lời có tài liệu", "Có xem tài liệu"]:
        if c in x.columns:
            answered = answered | x[c].apply(boolish)
    pts = pd.to_numeric(x["Thang điểm"], errors="coerce").fillna(0) if "Thang điểm" in x.columns else None
    thuc = pd.to_numeric(x["Thực đạt"], errors="coerce") if "Thực đạt" in x.columns else None
    if thuc is not None and thuc.notna().any():
        score = thuc.groupby(plan).sum(min_count=1)
    elif pts is not None:
        score = pts.where(answered, 0).groupby(plan).sum()
    else:
        score = pd.Series(dtype=float)
    maxs = pts.groupby(plan).sum() if pts is not None else pd.Series(dtype=float)

    tt1 = x[x["Mã câu hỏi"].astype(str).str.strip().str.upper().eq("TT1")].copy()
    if tt1.empty:
        return pd.DataFrame()

    def col(n):
        return tt1[n].fillna("").astype(str).str.strip() if n in tt1.columns else ""

    lead_map = stores.set_index("Mã cửa hàng")["Lead"].to_dict() if not stores.empty else {}
    out = pd.DataFrame({
        "plan_name": tt1["Tên Plan"],
        "store_code": tt1["Mã cửa hàng"].apply(norm_code) if "Mã cửa hàng" in tt1.columns else "",
        "lead_raw": tt1["Tên Leader"].apply(canon_leader) if "Tên Leader" in tt1.columns else "",
        "field_name": col("Tên nhân viên thực hiện"), "employee_id": col("MSNV"),
        "employee_name": col("Câu trả lời"),
        "qc_status": tt1["QC Status"].apply(classify_qc) if "QC Status" in tt1.columns else "NONE",
        "updated_at": pd.to_datetime(tt1["Ngày update"], errors="coerce", dayfirst=True)
        if "Ngày update" in tt1.columns else pd.NaT,
    })
    # Field xong: Status Plan = done / n/n, hoặc plan đã có ngày thực hiện (Plus chỉ ghi tiến độ dạng "k/5")
    st_n = tt1["Status Plan"].apply(norm) if "Status Plan" in tt1.columns else pd.Series("", index=tt1.index)
    fr = st_n.str.extract(r"^(\d+)\s*/\s*(\d+)$")
    performed = tt1["Ngày thực hiện"].notna() if "Ngày thực hiện" in tt1.columns else pd.Series(False, index=tt1.index)
    out["field_done"] = (st_n.isin(DONE_FIELD) | (fr[0].notna() & fr[0].eq(fr[1])) | performed).values
    out["plus_item"] = [classify_item("Plus", pl, "") for pl in out["plan_name"]]
    lead = out["store_code"].map(lead_map)
    out["Lead"] = lead.where(lead.notna() & lead.ne(""), out["lead_raw"]).replace("", "Chưa gán")
    out["score"] = out["plan_name"].map(score)
    mx = out["plan_name"].map(maxs)
    out["max_score"] = mx.where(mx.notna() & (mx > 0), float(default_max))
    out["pct"] = out["score"] / out["max_score"] * 100
    out = out[out["employee_name"].apply(norm).ne("")]
    out = out.sort_values("updated_at", na_position="first", kind="stable")
    return out.drop_duplicates("plan_name", keep="last").reset_index(drop=True)


@st.cache_data(show_spinner="Đang tính toán...", max_entries=6)
def compute_all(file_bytes, label, stores, default_max, campus_kw, ver):
    sheets = load_report(file_bytes, ver)
    return {"P": build_plans(sheets, label, stores, campus_kw),
            "IV": build_interviews(sheets, label, stores, default_max),
            "rounds": available_rounds(sheets), "sheets": list(sheets)}


# =====================================================================
# Analytics
# =====================================================================
def pick_best(df):
    """Mỗi (cửa hàng, hạng mục) chỉ lấy 1 plan: ưu tiên đã hoàn thành, sau đó mới nhất."""
    if df.empty:
        return df
    d = df.copy()
    d["_dt"] = pd.to_datetime(d["Ngày update"], errors="coerce")
    d = d.sort_values(["Hoàn thành", "_dt"], na_position="first", kind="stable")
    return d.drop_duplicates(["store", "Hạng mục"], keep="last")


def store_matrix(P, stores, system, items, only_l2=False):
    base_cols = ["Lead", "Mã cửa hàng", "Địa chỉ cửa hàng"] + items + \
                ["Số HM đạt", "Thiếu hạng mục", "Ghi chú", "_done"]
    s = stores[stores["Hệ thống"] == system] if not stores.empty else stores
    if only_l2 and not s.empty and (s["L2"] == "Có").any():
        s = s[s["L2"] == "Có"]
    t = P[(P["Nghiệp vụ"] == "Trade") & (P["Hệ thống"] == system)]
    best = pick_best(t)
    key = best.set_index(["store", "Hạng mục"]) if not best.empty else None
    st_map = key["_st"].to_dict() if key is not None else {}
    note_map = key["Ghi chú QC"].to_dict() if key is not None else {}
    known = set(stores["Mã cửa hàng"]) if not stores.empty else set()
    info = stores.set_index("Mã cửa hàng") if not stores.empty else None
    lead_raw = t.drop_duplicates("store").set_index("store")["Lead"].to_dict()
    # Lần 2: ngoài danh sách Lần 2 trong Excel, vẫn hiện cửa hàng nào có plan trong raw của đợt này
    codes = list(s["Mã cửa hàng"]) + sorted(set(t["store"]) - set(s["Mã cửa hàng"]))
    rows = []
    for code in codes:
        in_m = info is not None and code in info.index
        row = {"Lead": info.at[code, "Lead"] if in_m else lead_raw.get(code, "Chưa gán"),
               "Mã cửa hàng": code, "Địa chỉ cửa hàng": info.at[code, "Địa chỉ cửa hàng"] if in_m else ""}
        missing, notes = [], []
        for it in items:
            stt = st_map.get((code, it), "NONE")
            row[it] = STATUS_LABEL[stt]
            if stt != "DONE":
                missing.append(it)
                if stt == "REJECT":
                    notes.append(f"{it}: bị từ chối – {note_map.get((code, it), '') or 'chưa có ghi chú QC'}")
                else:
                    notes.append(f"{it}: {REASON[stt]}")
        row["Số HM đạt"] = f"{len(items) - len(missing)}/{len(items)}"
        row["Thiếu hạng mục"] = ", ".join(missing)
        row["Ghi chú"] = " | ".join(notes)
        row["_done"] = not missing
        rows.append(row)
    return pd.DataFrame(rows, columns=base_cols) if rows else pd.DataFrame(columns=base_cols)


def _group_matrix(t, codes, info, label_fn=None):
    """Tổng hợp theo cửa hàng cho Mystery / CAMPUS."""
    agg = {}
    for code, g in t.groupby("store"):
        rej = g[g["Bị từ chối"]]
        agg[code] = {
            "plans": len(g), "done": int(g["Hoàn thành"].sum()), "field": int(g["Field done"].sum()),
            "rej": len(rej), "lead": g["Lead"].iloc[0],
            "note": " | ".join(f"{r['Hạng mục']}: {r['Ghi chú QC'] or 'chưa có ghi chú QC'}"
                               for _, r in rej.iterrows()),
        }
    rows = []
    for code in codes:
        a = agg.get(code, {"plans": 0, "done": 0, "field": 0, "rej": 0, "note": "", "lead": ""})
        in_m = info is not None and code in info.index
        lead = info.at[code, "Lead"] if in_m else (a["lead"] or "Chưa gán")
        if a["plans"] == 0:
            stt, note = "— Chưa có plan", "Chưa có plan trong raw data"
        elif a["done"] == a["plans"]:
            stt, note = "✅ Hoàn tất", ""
        elif a["rej"] > 0:
            stt, note = "❌ Có plan bị từ chối", a["note"]
        else:
            stt, note = "🕓 Đang thực hiện", f"{a['plans'] - a['done']}/{a['plans']} plan chưa xong (Field xong {a['field']}/{a['plans']})"
        rows.append({"Lead": lead, "Mã cửa hàng": code,
                     "Địa chỉ cửa hàng": info.at[code, "Địa chỉ cửa hàng"] if in_m else "",
                     "Số plan": a["plans"], "Plan hoàn thành": a["done"], "Plan bị từ chối": a["rej"],
                     "Trạng thái": stt, "Ghi chú": note, "_done": stt == "✅ Hoàn tất"})
    cols = ["Lead", "Mã cửa hàng", "Địa chỉ cửa hàng", "Số plan", "Plan hoàn thành", "Plan bị từ chối",
            "Trạng thái", "Ghi chú", "_done"]
    return pd.DataFrame(rows, columns=cols)


def mystery_matrix(P, stores):
    t = P[(P["Nghiệp vụ"] == "Mystery") & (P["Hệ thống"] != "CAMPUS")]
    has_flag = (not stores.empty) and bool((stores["Mystery"] == "Có").any())
    info = stores.set_index("Mã cửa hàng") if not stores.empty else None
    if has_flag:
        tgt = list(stores.loc[stores["Mystery"] == "Có", "Mã cửa hàng"])
        extra = sorted(set(t["store"]) - set(tgt))
        codes = tgt + extra
    else:  # chưa có cờ Mystery -> coi mọi cửa hàng có plan Mystery là cửa hàng được giao
        extra, codes = [], sorted(set(t["store"]))
    m = _group_matrix(t, codes, info)
    m["Ngoài DS giao"] = m["Mã cửa hàng"].isin(extra)
    return m


def campus_matrix(P):
    t = P[P["Hệ thống"] == "CAMPUS"]
    return _group_matrix(t, sorted(t["store"].unique()), None)


def lead_summary(P, stores, cps_m, dtv_m, my_m):
    names = (set(stores["Lead"]) if not stores.empty else set()) | set(cps_m["Lead"]) | \
        set(dtv_m["Lead"]) | set(my_m["Lead"]) | set(P["Lead"])
    leads = sorted(l for l in names if l)
    plus = P[P["Nghiệp vụ"] == "Plus"]
    rows = []
    for ld in leads:
        c, d, m, p = (cps_m[cps_m["Lead"] == ld], dtv_m[dtv_m["Lead"] == ld],
                      my_m[(my_m["Lead"] == ld) & ~my_m["Ngoài DS giao"]], plus[plus["Lead"] == ld])
        cd, dd, md, pd_ = int(c["_done"].sum()), int(d["_done"].sum()), int(m["_done"].sum()), int(p["Hoàn thành"].sum())
        tot, tdone = len(c) + len(d) + len(m), cd + dd + md
        rows.append({"Lead": ld, "CPS (cửa hàng)": len(c), "CPS hoàn thành": cd, "% CPS": pct(cd, len(c)),
                     "DTV (cửa hàng)": len(d), "DTV hoàn thành": dd, "% DTV": pct(dd, len(d)),
                     "Mystery (giao)": len(m), "Mystery hoàn tất": md, "% Mystery": pct(md, len(m)),
                     "Plus (plan)": len(p), "Plus hoàn thành": pd_, "% Plus": pct(pd_, len(p)),
                     "% KPI tổng (CPS+DTV+Mystery)": pct(tdone, tot)})
    return pd.DataFrame(rows)


def to_excel_multi(sheets):
    """Xuất nhiều sheet cùng định dạng (tiêu đề đỏ, tự giãn cột, ngắt dòng cho cột dài, lọc, cố định dòng đầu)."""
    out = io.BytesIO()
    with pd.ExcelWriter(out, engine="xlsxwriter") as w:
        wb = w.book
        hf = wb.add_format({"bold": True, "font_color": "white", "bg_color": "#D70018", "border": 1,
                            "align": "center", "valign": "vcenter", "text_wrap": True})
        ok = wb.add_format({"bg_color": "#D1E7DD", "font_color": "#0F5132", "bold": True})
        bad = wb.add_format({"bg_color": "#F8D7DA", "font_color": "#842029", "bold": True})
        wrap = wb.add_format({"text_wrap": True, "valign": "top"})
        for name, df in sheets.items():
            nm = str(name)[:31]
            d = df[[c for c in df.columns if not str(c).startswith("_")]]
            d.to_excel(w, index=False, sheet_name=nm)
            ws = w.sheets[nm]
            for i, n in enumerate(d.columns):
                ws.write(0, i, n, hf)
                body = int(d[n].astype(str).str.len().fillna(0).quantile(.90)) + 2 if len(d) else 12
                ws.set_column(i, i, min(max(len(str(n)) + 2, body), 60), wrap if body > 45 else None)
            last = max(len(d), 1)
            for cand in ["Kết luận", "Đánh giá", "Kết quả L2"]:
                if cand in d.columns:
                    c = d.columns.get_loc(cand)
                    ws.conditional_format(1, c, last, c, {"type": "cell", "criteria": "==", "value": '"ĐẠT"', "format": ok})
                    ws.conditional_format(1, c, last, c, {"type": "text", "criteria": "begins with", "value": "CHƯA ĐẠT", "format": bad})
            ws.freeze_panes(1, 0)
            ws.autofilter(0, 0, len(d), max(len(d.columns) - 1, 0))
    return out.getvalue()


def to_excel(df, sheet):
    return to_excel_multi({sheet: df})


def dl_button(df, sheet, fname, key):
    st.download_button(f"📥 Xuất Excel – {sheet}", data=to_excel(df, sheet), file_name=fname, key=key,
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# =====================================================================
# Danh sách nhân sự -> kiểm tra đối tượng phỏng vấn Plus
# =====================================================================
STAFF_FILE = find_file("nhan_su.csv")
STAFF_COLS = ["id", "name", "pos", "store", "status"]
DEFAULT_ALLOWED = "bán hàng, trưởng cửa hàng, quản lý cửa hàng, trợ lý cửa hàng, aio"


def norm_id(v):
    return "" if pd.isna(v) else re.sub(r"[^A-Z0-9]", "", str(v).upper())


def _pick_col(cols, names):
    return next((c for c in cols if norm(c) in names), None)


@st.cache_data(show_spinner="Đang đọc danh sách nhân sự...", max_entries=3)
def parse_staff(file_bytes, name=""):
    empty = pd.DataFrame(columns=STAFF_COLS)
    try:
        if str(name).lower().endswith((".xlsx", ".xls")):
            xls = pd.ExcelFile(io.BytesIO(file_bytes))
            sheets = sorted([s for s in xls.sheet_names if "nhan su" in norm(s)], key=lambda s: "danh sach" not in norm(s))
            raws = [pd.read_excel(xls, sheet_name=s, dtype=str) for s in sheets]
        else:
            raws = [pd.read_csv(io.BytesIO(file_bytes), dtype=str)]
    except Exception:
        return empty
    frames = []
    for r in raws:
        c_id = _pick_col(r.columns, {"ma nhan vien", "id nhan vien"})
        c_pos = _pick_col(r.columns, {"vi tri cong viec"})
        if c_id is None or c_pos is None:
            continue
        c_st = _pick_col(r.columns, {"don vi cong tac", "ma cua hang"})
        c_sta = _pick_col(r.columns, {"trang thai lam viec", "trang thai cong viec"})
        c_nm = _pick_col(r.columns, {"ho va ten", "ho ten", "ho va ten nhan vien", "ten nhan vien", "ho ten nhan vien", "nhan vien"})

        def col(c, r=r):
            return r[c].fillna("").astype(str).str.strip() if c else ""

        frames.append(pd.DataFrame({"id": r[c_id].apply(norm_id), "name": col(c_nm), "pos": col(c_pos), "store": col(c_st), "status": col(c_sta)}))
    if not frames:
        return empty
    d = pd.concat(frames, ignore_index=True)
    d = d[d["id"] != ""].replace("", np.nan)
    return d.groupby("id", as_index=False).first().fillna("")


def staff_signature():
    try:
        stt = STAFF_FILE.stat()
        return f"{APP_VERSION}-{stt.st_mtime_ns}-{stt.st_size}"
    except (OSError, AttributeError):
        return f"{APP_VERSION}-missing"


@st.cache_data(show_spinner=False)
def load_default_staff(sig=""):
    if STAFF_FILE is None or not STAFF_FILE.exists():
        return pd.DataFrame(columns=STAFF_COLS)
    return parse_staff(STAFF_FILE.read_bytes(), STAFF_FILE.name)


NAME_OK, NAME_PART, NAME_BAD = "✅ Tên khớp MSNV", "⚠️ Tên ghi thiếu / khác một phần", "🚨 Tên KHÔNG khớp MSNV"


def name_match(a, b):
    """So tên ghi trong bài Plus (a) với tên theo MSNV trong danh sách nhân sự (b), không phân biệt dấu / hoa thường."""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return ""
    if na == nb:
        return NAME_OK
    ta, tb = na.split(), nb.split()
    if ta[-1] == tb[-1] and (set(ta) <= set(tb) or set(tb) <= set(ta)):
        return NAME_PART  # ví dụ ghi "Văn Lợi" hoặc thiếu họ
    return NAME_BAD


def check_audience(IV, staff, allowed_kw):
    """Gắn cờ bài Plus sai đối tượng (MSNV không thuộc vị trí được phép phỏng vấn)
    và kiểm tra TÊN ghi trong bài có khớp với tên của MSNV theo danh sách tra cứu nhân sự không."""
    if IV is None or IV.empty:
        return IV
    d = IV.copy()
    d["Vị trí (nhân sự)"], d["Trạng thái làm việc"] = "", ""
    d["Kiểm tra đối tượng"], d["Sai đối tượng"] = "Chưa kiểm tra", False
    d["Tên theo nhân sự"], d["Kiểm tra tên – MSNV"], d["Lệch tên/MSNV"], d["MSNV gợi ý theo tên"] = "", "Chưa kiểm tra", False, ""
    kws = [norm(k) for k in str(allowed_kw).split(",") if norm(k)]
    if staff is None or staff.empty or not kws:
        return d
    if "name" not in staff.columns:
        staff = staff.assign(name="")
    sm = staff.set_index("id")
    key = d["employee_id"].apply(norm_id)
    pos, stat = key.map(sm["pos"]), key.map(sm["status"])
    miss = pos.isna() & key.ne("")
    if miss.any():  # MSNV trong bài không có tiền tố chữ -> so khớp theo phần số (chỉ khi duy nhất)
        sdg = staff.assign(dg=staff["id"].str.replace(r"\D", "", regex=True).str.lstrip("0"))
        uniq = sdg[~sdg["dg"].duplicated(keep=False) & sdg["dg"].ne("")].set_index("dg")
        dk = key.str.replace(r"\D", "", regex=True).str.lstrip("0")
        pos = pos.where(~miss, dk.map(uniq["pos"]))
        stat = stat.where(~miss, dk.map(uniq["status"]))
        sname_fb = dk.map(uniq["name"])
    else:
        sname_fb = pd.Series(np.nan, index=d.index)
    sname = key.map(sm["name"])
    sname = sname.where(sname.notna(), sname_fb).fillna("")
    known = pos.notna()
    ok = pos.apply(lambda p: isinstance(p, str) and any(k in norm(p) for k in kws))
    reason = pd.Series(np.select(
        [key.eq(""), ~known, known & pos.astype(str).str.strip().eq(""), ~ok],
        ["Bài thiếu MSNV", "MSNV không có trong danh sách nhân sự", "Danh sách nhân sự chưa ghi vị trí",
         "Vị trí không thuộc đối tượng phỏng vấn"], ""), index=d.index)
    d["Vị trí (nhân sự)"], d["Trạng thái làm việc"] = pos.fillna(""), stat.fillna("")
    d["Sai đối tượng"] = reason.ne("")
    d["Kiểm tra đối tượng"] = np.where(d["Sai đối tượng"], "🚨 SAI ĐỐI TƯỢNG – " + reason, "✅ Đúng đối tượng")
    # --- tên trong bài so với tên theo MSNV ---
    has_names = staff["name"].astype(str).str.strip().ne("").any()
    res = [name_match(e, n) for e, n in zip(d["employee_name"], sname)]
    d["Tên theo nhân sự"] = sname
    d["Kiểm tra tên – MSNV"] = [r if r else ("Bài thiếu MSNV" if k == "" else "MSNV không có trong danh sách nhân sự" if not kn
                                             else "Danh sách nhân sự chưa có cột họ tên" if not has_names else "Danh sách chưa ghi tên MSNV này")
                                for r, k, kn in zip(res, key, known)]
    d["Lệch tên/MSNV"] = [r == NAME_BAD for r in res]
    if has_names:  # gợi ý MSNV đúng theo tên ghi trong bài (khi tên lệch hoặc MSNV không có trong danh sách)
        byname = staff[staff["name"].astype(str).str.strip().ne("")].groupby(staff["name"].map(norm))["id"].agg(list)
        need = d["Lệch tên/MSNV"] | (~known & key.ne(""))
        d["MSNV gợi ý theo tên"] = [", ".join(byname.get(norm(e), [])[:3]) if nd else "" for e, nd in zip(d["employee_name"], need)]
    return d


def name_table(x):
    return pd.DataFrame({
        "Lead": x["Lead"], "Mã cửa hàng": x["store_code"], "Plus": x["plus_item"], "MSNV trong bài": x["employee_id"],
        "Tên ghi trong bài": x["employee_name"], "Tên theo danh sách nhân sự (của MSNV này)": x["Tên theo nhân sự"],
        "Kết quả": x["Kiểm tra tên – MSNV"], "MSNV gợi ý theo tên": x["MSNV gợi ý theo tên"], "Người chấm (Field)": x["field_name"]})


def alert_table(alerts):
    return pd.DataFrame({
        "Lead": alerts["Lead"], "Nhân viên (trong bài)": alerts["employee_name"], "MSNV": alerts["employee_id"],
        "Mã cửa hàng": alerts["store_code"], "Plus": alerts["plus_item"],
        "Vị trí (theo danh sách nhân sự)": alerts["Vị trí (nhân sự)"].replace("", "— không có trong danh sách —"),
        "Trạng thái làm việc": alerts["Trạng thái làm việc"],
        "Lý do": alerts["Kiểm tra đối tượng"].str.replace("🚨 SAI ĐỐI TƯỢNG – ", "", regex=False)})


_dialog = getattr(st, "dialog", None) or getattr(st, "experimental_dialog", None)


def low_table(low):
    return pd.DataFrame({
        "Lead": low["Lead"], "Nhân viên được phỏng vấn": low["employee_name"], "MSNV": low["employee_id"],
        "Mã cửa hàng": low["store_code"], "Plus": low["plus_item"], "% điểm": low["pct"].round(1),
        "Người chấm (Field)": low["field_name"]}).sort_values("% điểm")


def names_bad(IVc):
    if IVc is None or IVc.empty or "Lệch tên/MSNV" not in IVc.columns:
        return pd.DataFrame()
    return IVc[IVc["Lệch tên/MSNV"].astype(bool)]


def split_notices(IVc):
    """Tách thông báo: bài sai đối tượng và nhân viên phỏng vấn dưới ngưỡng cần follow."""
    if IVc is None or IVc.empty:
        e = pd.DataFrame()
        return e, e
    wrong = IVc[IVc["Sai đối tượng"].astype(bool)] if "Sai đối tượng" in IVc.columns else IVc.iloc[0:0]
    low = IVc[IVc["pct"].apply(lambda v: eval_pct(v, THR)).str.startswith("CHƯA ĐẠT")]
    return wrong, low


def _notices_body(wrong, low, over, unres, resets, gap=None, namebad=None):
    gap = gap if gap is not None else pd.DataFrame()
    namebad = namebad if namebad is not None else pd.DataFrame()
    gviol = gap[gap["Tình trạng"] == GAP_VIOL] if len(gap) else gap
    gwait = gap[gap["Tình trạng"] == GAP_WAIT] if len(gap) else gap
    parts = []
    if len(gviol) or len(gwait):
        nv_, nw_ = (gviol["Mã cửa hàng"].nunique() if len(gviol) else 0), (gwait["Mã cửa hàng"].nunique() if len(gwait) else 0)
        parts.append((f"⏱️ Khoảng cách {GAP_DAYS} ngày L1–L2 ({nv_ + nw_})", "gap"))
    if len(resets):
        parts.append((f"🔑 Yêu cầu mật khẩu ({len(resets)})", "reset"))
    if len(unres):
        parts.append((f"🧭 Chưa rõ Lead ({len(unres)})", "unres"))
    if len(over):
        parts.append((f"⏰ Quá hạn bổ sung ({len(over)})", "over"))
    if len(namebad):
        parts.append((f"🪪 Tên ≠ MSNV ({len(namebad)})", "name"))
    if len(wrong):
        parts.append((f"🚨 Sai đối tượng ({len(wrong)})", "wrong"))
    if len(low):
        parts.append((f"⚠️ Dưới {THR}% ({len(low)})", "low"))
    if not parts:
        return
    e2m = name_email_map() if AUTH_ON else {}
    for tb, (_, kind) in zip(st.tabs([p[0] for p in parts]), parts):
        with tb:
            if kind == "reset":
                st.error(f"🔑 {len(resets)} người dùng đang chờ cấp mã kích hoạt / đặt lại mật khẩu.")
                reset_requests_ui("dlg")
            elif kind == "unres":
                st.error(f"🧭 {len(unres)} cửa hàng chưa xác định rõ Lead. Chọn đúng Lead (tên và email) rồi lưu để cửa hàng "
                         "hiện đủ ở dashboard của Lead đó.")
                assign_unresolved_ui(unres, "dlg")
            elif kind == "over":
                st.error(f"⏰ {len(over)} plan bị từ chối quá {OVERDUE_DAYS} ngày chưa bổ sung (tính từ ngày update trong raw). "
                         "Field cần bổ sung ngay, Lead follow; Quản trị theo dõi để xử lý khấu trừ phí dịch vụ.")
                t = overdue_table(over, e2m)
                show_df(t, height=min(60 + 36 * len(t), 320), column_config={"Lý do từ chối": st.column_config.TextColumn(width="large")})
                dl_button(t, "Qua_han_bo_sung", f"Plan_qua_han_bo_sung_{stamp()}.xlsx", "dl_over_dialog")
            elif kind == "gap":
                st.markdown(f"**Quy định:** Trade Audit và Trade Audit Plus của cùng cửa hàng, Field chỉ được up **Lần 2 sau Lần 1 "
                            f"ít nhất {GAP_DAYS} ngày** (tính theo ngày thực hiện).")
                if len(gviol):
                    st.error(f"🚨 {gviol['Mã cửa hàng'].nunique()} cửa hàng đã up Lần 2 khi chưa đủ {GAP_DAYS} ngày. Kiểm tra và xử lý với Field.")
                    cv = ["Lead", "Mã cửa hàng", "Nghiệp vụ", "Ngày up cuối Lần 1", "Ngày up đầu Lần 2", "Khoảng cách (ngày)", "Thiếu (ngày)",
                          "Người thực hiện Lần 2", "Plan Lần 2 up quá sớm"]
                    show_df(gviol[cv], height=min(60 + 36 * len(gviol), 280))
                if len(gwait):
                    st.warning(f"⏳ {gwait['Mã cửa hàng'].nunique()} cửa hàng CHƯA được up Lần 2. Không up trước ngày ghi ở cột "
                               "'Được up Lần 2 từ ngày'.")
                    cw = ["Lead", "Mã cửa hàng", "Nghiệp vụ", "Ngày up cuối Lần 1", "Được up Lần 2 từ ngày", "Người thực hiện Lần 1"]
                    show_df(gwait[cw], height=min(60 + 36 * len(gwait), 280))
                dl_button(gap_view(pd.concat([gviol, gwait])), "Khoang_cach_L1_L2", f"Khoang_cach_{GAP_DAYS}_ngay_L1_L2_{stamp()}.xlsx", "dl_gap_dialog")
                st.caption("Xem đầy đủ ở tab '⏱️ Khoảng cách L1–L2'.")
            elif kind == "name":
                st.error(f"🪪 {len(namebad)} bài Plus có TÊN nhân viên ghi trong bài KHÔNG khớp với tên của MSNV theo danh sách tra cứu nhân sự. "
                         "Field kiểm tra lại MSNV / tên đã điền trên hệ thống.")
                t = name_table(namebad)
                show_df(t, height=min(60 + 36 * len(t), 320))
                dl_button(t, "Ten_khong_khop_MSNV", f"Plus_ten_khong_khop_MSNV_{stamp()}.xlsx", "dl_name_dialog")
            elif kind == "wrong":
                st.error(f"🚨 {len(wrong)} bài Plus phỏng vấn SAI ĐỐI TƯỢNG. Chỉ nhận bài của nhân viên bán hàng, "
                         "trưởng/quản lý cửa hàng, trợ lý cửa hàng và các vị trí AIO.")
                t = alert_table(wrong)
                show_df(t, height=min(60 + 36 * len(t), 300))
                dl_button(t, "Sai_doi_tuong", "Bai_Plus_sai_doi_tuong.xlsx", "dl_alert_dialog")
            else:
                st.warning(f"⚠️ {len(low)} nhân viên phỏng vấn dưới {THR}% điểm: cần follow và trả bài ở kỳ tiếp theo.")
                t2 = low_table(low)
                show_df(t2, height=min(60 + 36 * len(t2), 300),
                        column_config={"% điểm": st.column_config.NumberColumn(format="%.1f%%")})
                dl_button(t2, "Duoi_nguong_can_follow", "Nhan_vien_duoi_nguong_can_follow.xlsx", "dl_low_dialog")


show_notices = _dialog("🔔 Thông báo cần xử lý", width="large")(_notices_body) if _dialog else None


def bell(wrong, low, over, unres, resets, tag, gap=None, namebad=None):
    """Chuông thông báo (góc trên bên phải). Đỏ nhấp nháy khi có việc khẩn (chưa rõ Lead, quá hạn bổ sung, sai đối tượng),
    cam khi chỉ có nhân viên dưới ngưỡng cần follow. Mỗi người chỉ thấy phần liên quan; admin thấy toàn bộ.
    Tự bật popup 1 lần khi có thông báo mới."""
    gap = gap if gap is not None else pd.DataFrame()
    nst = (lambda k: int(gap.loc[gap["Tình trạng"] == k, "Mã cửa hàng"].nunique()) if len(gap) else 0)
    namebad = namebad if namebad is not None else pd.DataFrame()
    n = {"reset": len(resets), "unres": len(unres), "over": len(over), "gap": nst(GAP_VIOL), "gapw": nst(GAP_WAIT),
         "name": len(namebad), "wrong": len(wrong), "low": len(low)}
    total = sum(n.values())
    txt = {"reset": f"{n['reset']} yêu cầu mật khẩu", "unres": f"{n['unres']} chưa rõ Lead", "over": f"{n['over']} quá hạn bổ sung",
           "gap": f"{n['gap']} chưa đủ {GAP_DAYS} ngày L1–L2", "gapw": f"{n['gapw']} chưa đến ngày up L2",
           "name": f"{n['name']} tên ≠ MSNV", "wrong": f"{n['wrong']} sai đối tượng", "low": f"{n['low']} dưới {THR}%"}
    parts = [txt[k] for k in ("reset", "unres", "over", "gap", "gapw", "name", "wrong", "low") if n[k]]
    label = "🔔 Không có thông báo" if not total else ("🔔 " + " · ".join(parts) if len(parts) <= 2 else f"🔔 {total} thông báo")
    urgent = n["reset"] or n["unres"] or n["over"] or n["gap"] or n["name"] or n["wrong"]
    clicked = st.button(label, key="bell_alert" if urgent else "bell_warn" if (n["low"] or n["gapw"]) else "bell_ok",
                        help="; ".join(parts) if parts else "Không có thông báo")
    sig = f"{tag}|{n['reset']}|{n['unres']}|{n['over']}|{n['gap']}|{n['gapw']}|{n['name']}|{n['wrong']}|{n['low']}"
    auto = total > 0 and st.session_state.get("bell_seen") != sig
    if auto:
        st.session_state["bell_seen"] = sig
    if total and (clicked or auto):
        if show_notices:
            show_notices(wrong, low, over, unres, resets, gap, namebad)
        else:
            _notices_body(wrong, low, over, unres, resets, gap, namebad)


# =====================================================================
# Đăng nhập và phân quyền (admin / lead / field)
# =====================================================================
_EMBEDDED_USERS = """
H4sIAEC62moC/62b24qc2XXH7/MU9QCfwz4f7jI9ChaMpq2JG5G7sI/qzoxaZkYdEPSNMSEXxuDgixBCYA6EMCaDHccmWLrwRSt+
j36T/FZ16dhfdSvBo9Ghq3ZVrb33Wv/D2rvGo3Ly2fL548/G0k+++NFn5enfnJZHY/lslL7Mk/FZ3/78xfJF+ezJcly+OF5Ke3Ly
d+PPSn90crpc/fnJ2eWzb043Tz6/fP7TTWdQfVw+78uy6JFTVGU2HVyNWUUVfeipzFKLqa4ss8zk9RiuVK3DVC1612xQ1rvQXXUu
2cjAmpuJuvmkcp92dGuDtnnavOg/k1AfffoXD2Umf94eP7qK/fDhxW83R8T1b6ebDyW64/d8qKRch/cxFOVMbjpFo3zOSZsSTOtx
6c6Z1IKeKY86ejNjpGZ9tl1ZrWqKdnaTh3Z15tBnjCUWq3UfPiU/dHoZ8pN3Q37x88vn/7T55KycPtwcnVw++8Ppez4UTIixmx4U
y1qGSWF0XUcp1fac8lxiMy716KOfygSvda5Th1J7621qF2bJkd8plGZbNyUGP7WxbcwadM39Zcj13ZAf/M+3m7uPL7482RyWRzf+
ZLS2KvviShqmRauS8bHG7nNIOYax+NKtcSyVU8E6Ym/aqzTGNL0T/0ghpzlScWq6pFlRG4vurnSWOJAmxHjcHpl3Izz6/PLZv59u
jj4/Y70OHx6/+La892M9KYmnGGWy9ZOtzMY0Rz66qvzoi69+xOFr8orPminZlPWwTDSM2XiE0EgVX1XIQ+XURp2juVgV85pJEfPB
nZPT4zeC3tbccu/il5ujY6mmw4eXz3/WNnfOnl78cnXz9ww9P7j4j9Pjjbzgp2R18ErKrA5lrJ7DuEziJq3JGLa7tqVnx/xmCy2O
mUtgYiXzK7oSQjAzltLNnLrFVrIamh1hAtVSmrrUWpjK3R8dPz59aK5P5vLZVyebBy9+crq5e3L5/Cfr07g2aLZuS5nTJ1LWK1un
q9RfY0eM0TEsU5XcfU/ZRUoWPEhmOHYseDOtBjg6Y7012aQxbR9J21ZM8cVnZZuOhHx0+PDs6Ti9HvOLn198+Xjz12cXX59u7vzx
15fPvzp9uF6NK+MigdeefAo2gWcVuDCh6NCsmiaMuIw0t1OJw8UhqeG1DT3oXGwOVSDSppKCSbn1MZqmCKp2PCCZb7on8vtHx4+v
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
lAzpZ/7ZGOu6idubTlHu5El74n8Bi+PVlAY6AAA=
"""

USERS_FILE = find_file("users.csv")
USERS_LIVE = DATA_DIR / "users_live.csv"  # bản chỉnh sửa của Admin trên máy chủ (ưu tiên hơn users.csv)
PBKDF2_ITER = 200_000
ROLE_LABEL = {"admin": "Quản trị", "lead": "Lead", "field": "Field"}
USER_COLS = ["email", "role", "display_name", "lead", "field_names", "salt", "hash", "key", "active"]


def hash_pw(pw, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", str(pw).encode(), bytes.fromhex(salt_hex), PBKDF2_ITER).hex()


def users_source():
    """Ưu tiên: bản Admin chỉnh sửa trên máy chủ > users.csv trên GitHub > bản tích hợp sẵn trong app (None)."""
    if USERS_LIVE.exists():
        return USERS_LIVE
    return USERS_FILE if (USERS_FILE is not None and USERS_FILE.exists()) else None


def users_signature():
    try:
        p = users_source()
        if p is None:
            return f"{APP_VERSION}-embedded"
        stt = p.stat()
        return f"{APP_VERSION}-{p.name}-{stt.st_mtime_ns}-{stt.st_size}"
    except OSError:
        return f"{APP_VERSION}-missing"


@st.cache_data(show_spinner=False)
def load_users(sig=""):
    p = users_source()
    raw = p.read_bytes() if p is not None else gzip.decompress(base64.b64decode("".join(_EMBEDDED_USERS.split())))
    d = pd.read_csv(io.BytesIO(raw), dtype=str).fillna("")
    if "active" not in d.columns:
        d["active"] = "1"
    d["active"] = d["active"].replace("", "1")  # mặc định: đang hoạt động
    d["key"] = d["email"].str.strip().str.lower()
    return d


@st.cache_resource
def _login_fails():
    return {}


def verify_login(email, pw):
    """Trả về (user, thông báo lỗi). Khóa 15 phút sau 5 lần sai; so sánh hằng thời gian."""
    users = load_users(users_signature())
    key = str(email).strip().lower()
    fails = _login_fails()
    n, ts = fails.get(key, (0, 0.0))
    if n >= 5 and time.time() - ts < 900:
        return None, "Tài khoản tạm khóa 15 phút do nhập sai nhiều lần."
    row = users[users["key"] == key]
    found = len(row) > 0
    salt = row.iloc[0]["salt"] if found else "00" * 16
    expect = row.iloc[0]["hash"] if found else "0" * 64
    ok = hmac.compare_digest(hash_pw(pw, salt), expect) and found
    if ok:
        fails.pop(key, None)
        r = row.iloc[0]
        if str(r.get("active", "1")) == "0":
            return None, "Tài khoản đã bị khóa. Liên hệ quản trị dashboard."
        return {k: r[k] for k in ("email", "role", "display_name", "lead", "field_names")}, ""
    if len(fails) > 2000:
        fails.clear()
    fails[key] = ((n + 1) if time.time() - ts < 900 else 1, time.time())
    return None, "Sai tài khoản hoặc mật khẩu."


# =====================================================================
# Lưu trữ bền vững trên GitHub (repo Private riêng).
# Streamlit Cloud xóa thư mục data/ mỗi lần app khởi động lại (ngủ, commit code, reboot) -> mật khẩu đã đổi, yêu cầu,
# kỳ lương... bị mất. Khi có Secrets [github_store], mỗi lần ghi file app tự đẩy bản sao lên repo dữ liệu và khi khởi động
# lại thì tự tải về. Dùng repo RIÊNG để việc lưu không làm app khởi động lại.
# =====================================================================
GH_FILES = {"users_live.csv", "login_log.json", "reset_requests.json", "requests.json", "reject_history.json",
            "store_lead_override.csv", "salary_periods.json", "salary_config.json", "salary_roster.csv", ".emergency_done",
            "report_config.json", "metrics_history.json", "raw_l1.xlsx", "raw_l2.xlsx", "nhan_su_upload.xlsx", "nhan_su_upload.xls", "nhan_su_upload.csv", "prev_month_report.pptx", "report_month.xlsx"}
GH_MIN_GAP = {"login_log.json": 600}
PAYROLL_RAW_PREFIX = "payroll_raw_"   # raw cả tháng nạp riêng cho từng kỳ lương: payroll_raw_2026-10_1.xlsx


def gh_tracked(name):
    return name in GH_FILES or str(name).startswith(PAYROLL_RAW_PREFIX)  # nhật ký đăng nhập: gom lại, tối đa 10 phút lưu 1 lần
GH_MAX_BYTES = 90 * 1024 * 1024       # giới hạn của GitHub cho 1 file qua API


def gh_cfg():
    try:
        c = st.secrets.get("github_store", None)
        c = dict(c) if c else None
    except Exception:  # noqa: BLE001
        return None
    if not c or not c.get("token") or not c.get("repo"):
        return None
    c.setdefault("branch", "main")
    return c


GH = gh_cfg()


def app_cfg():
    try:
        c = st.secrets.get("app", None)
        return dict(c) if c else {}
    except Exception:  # noqa: BLE001
        return {}


_APP = app_cfg()
MODE = "payroll" if str(_APP.get("mode", "")).strip().lower() in ("payroll", "luong", "lương") else "dashboard"
PAYROLL_URL = str(_APP.get("payroll_url", "") or "").strip()      # khai báo ở app dashboard khi đã có app tính lương riêng
DASHBOARD_URL = str(_APP.get("dashboard_url", "") or "").strip()  # khai báo ở app tính lương để dẫn về dashboard
SALARY_FILES = {"salary_periods.json", "salary_config.json", "salary_roster.csv"}


def gh_owned(name):
    """Mỗi loại dữ liệu chỉ do MỘT app ghi: app tính lương ghi kỳ lương; dashboard ghi phần còn lại
    (và cả kỳ lương nếu chưa có app tính lương riêng). App kia chỉ đọc và tự cập nhật."""
    sal = name in SALARY_FILES or str(name).startswith(PAYROLL_RAW_PREFIX)
    if MODE == "payroll":
        return sal
    return not (PAYROLL_URL and sal)


def _gh_req(cfg, method, name, body=None, accept="application/vnd.github+json", timeout=120):
    url = f"https://api.github.com/repos/{cfg['repo']}/contents/{urllib.parse.quote(name)}"
    if method == "GET":
        url += f"?ref={urllib.parse.quote(cfg['branch'])}"
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method, headers={
        "Authorization": f"Bearer {cfg['token']}", "Accept": accept, "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "cellphones-audit-dashboard", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:  # noqa: BLE001
        return 0, str(e).encode()


@st.cache_resource
def _gh_state():
    return {"lock": threading.Lock(), "pending": {}, "last": {}, "sha": {}, "hash": {}, "err": "", "ok_at": "", "thread": None,
            "restored": False, "restore_msg": ""}


def _gh_sha(cfg, S, name):
    if name in S["sha"]:
        return S["sha"][name]
    code, body = _gh_req(cfg, "GET", name)
    if code == 200:
        S["sha"][name] = json.loads(body).get("sha")
        return S["sha"][name]
    return None


def _gh_push(cfg, S, name, data):
    """Đẩy (hoặc xóa khi data=None) một file lên repo dữ liệu. Trả về thông báo lỗi ('' nếu thành công)."""
    for attempt in range(2):
        sha = _gh_sha(cfg, S, name)
        if data is None:
            if not sha:
                return ""
            code, body = _gh_req(cfg, "DELETE", name, {"message": f"Xóa {name}", "sha": sha, "branch": cfg["branch"]})
            if code in (200, 404):
                S["sha"].pop(name, None)
                return ""
        else:
            if len(data) > GH_MAX_BYTES:
                return f"{name} lớn hơn {GH_MAX_BYTES // 1024 // 1024}MB nên không lưu được lên GitHub (sau khi app khởi động lại cần nạp lại)."
            payload = {"message": f"Cập nhật {name}", "content": base64.b64encode(data).decode(), "branch": cfg["branch"]}
            if sha:
                payload["sha"] = sha
            code, body = _gh_req(cfg, "PUT", name, payload, timeout=600)
            if code in (200, 201):
                S["sha"][name] = json.loads(body)["content"]["sha"]
                return ""
        if code in (409, 422) and attempt == 0:  # sha cũ -> lấy lại rồi thử lần nữa
            S["sha"].pop(name, None)
            continue
        msg = body.decode("utf-8", "ignore")[:200]
        if code in (401, 403):
            return f"GitHub từ chối quyền ghi ({code}): kiểm tra token trong Secrets [github_store] còn hạn và có quyền Contents: Read and write."
        if code == 404:
            return "Không tìm thấy repo dữ liệu: kiểm tra 'repo' trong Secrets [github_store] (dạng tên-tài-khoản/tên-repo)."
        return f"Lỗi lưu {name} lên GitHub ({code}): {msg}"
    return f"Lỗi lưu {name} lên GitHub."


def _gh_worker(cfg, S, data_dir):
    while True:
        time.sleep(3)
        with S["lock"]:
            items = list(S["pending"].items())
        for name, ver in items:
            if time.time() - S["last"].get(name, 0) < GH_MIN_GAP.get(name, 2):
                continue
            p = S.get("data_dir", data_dir) / name
            try:
                data = p.read_bytes() if p.exists() else None
                h = hashlib.sha1(data).hexdigest() if data is not None else "deleted"
                err = "" if S["hash"].get(name) == h else _gh_push(cfg, S, name, data)
                if not err:
                    S["hash"][name] = h
            except Exception as e:  # noqa: BLE001
                err = f"Lỗi lưu {name}: {e}"
            S["last"][name] = time.time()
            with S["lock"]:
                if S["pending"].get(name) == ver:  # trong lúc đẩy không có bản mới hơn
                    S["pending"].pop(name, None)
                S["err"] = err or ("" if S["err"].startswith(f"Lỗi lưu {name}") or name in S["err"] else S["err"])
                if not err:
                    S["ok_at"] = _now_iso()


def persist(path):
    """Gọi sau mỗi lần ghi / xóa file dữ liệu: đưa vào hàng đợi lưu lên GitHub (chạy nền, không làm chậm màn hình)."""
    if not GH:
        return
    name = Path(path).name
    if not gh_tracked(name) or not gh_owned(name):
        return
    S = _gh_state()
    with S["lock"]:
        S["data_dir"] = DATA_DIR
        S["pending"][name] = time.time()
        if S["thread"] is None or not S["thread"].is_alive():
            S["thread"] = threading.Thread(target=_gh_worker, args=(dict(GH), S, DATA_DIR), daemon=True)
            S["thread"].start()


def gh_restore():
    """Lần chạy đầu tiên sau khi app khởi động: tải dữ liệu đã lưu trên GitHub về thư mục data/."""
    if not GH:
        return
    S = _gh_state()
    with S["lock"]:
        if S["restored"]:
            return
        S["restored"] = True
    code, body = _gh_req(GH, "GET", "")
    if code == 404 or (code == 200 and body.strip() in (b"[]", b"")):
        S["restore_msg"] = "Repo dữ liệu còn trống: dữ liệu sẽ được lưu từ lần ghi đầu tiên."
        return
    if code != 200:
        S["err"] = f"Không đọc được repo dữ liệu GitHub ({code}). Kiểm tra Secrets [github_store]."
        return
    items = [it for it in json.loads(body) if isinstance(it, dict) and it.get("type") == "file" and gh_tracked(it.get("name"))
             and not (MODE != "payroll" and PAYROLL_URL and str(it.get("name")).startswith(PAYROLL_RAW_PREFIX))]
    DATA_DIR.mkdir(exist_ok=True)
    n = 0
    with st.spinner("Đang tải dữ liệu đã lưu (tài khoản, mật khẩu, kỳ lương, raw…) từ GitHub..."):
        for it in items:
            S["sha"][it["name"]] = it.get("sha")
            p = DATA_DIR / it["name"]
            if p.exists():
                continue
            c2, raw = _gh_req(GH, "GET", it["name"], accept="application/vnd.github.raw", timeout=600)
            if c2 == 200:
                S["hash"][it["name"]] = hashlib.sha1(raw).hexdigest()
                tmp = p.with_suffix(p.suffix + ".dl")
                tmp.write_bytes(raw)
                tmp.replace(p)
                n += 1
            else:
                S["err"] = f"Không tải được {it['name']} từ GitHub ({c2})."
    S["restore_msg"] = f"Đã khôi phục {n} file từ GitHub lúc {_now_iso()}."


def gh_sync(every=60):
    """Tải về các file do app KIA ghi khi trên GitHub có bản mới (tối đa mỗi `every` giây một lần)."""
    if not GH:
        return
    S = _gh_state()
    if time.time() - S.get("sync_at", 0) < every:
        return
    S["sync_at"] = time.time()
    code, body = _gh_req(GH, "GET", "", timeout=30)
    if code != 200:
        return
    try:
        items = json.loads(body)
    except Exception:  # noqa: BLE001
        return
    for it in items:
        nm = it.get("name") if isinstance(it, dict) else None
        if not gh_tracked(nm) or gh_owned(nm) or it.get("type") != "file" or str(nm).startswith(PAYROLL_RAW_PREFIX):
            continue
        p = DATA_DIR / nm
        if S["sha"].get(nm) == it.get("sha") and p.exists():
            continue
        c2, raw = _gh_req(GH, "GET", nm, accept="application/vnd.github.raw", timeout=600)
        if c2 == 200:
            DATA_DIR.mkdir(exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".dl")
            tmp.write_bytes(raw)
            tmp.replace(p)
            S["sha"][nm], S["hash"][nm] = it.get("sha"), hashlib.sha1(raw).hexdigest()
    if MODE == "payroll":  # file do dashboard xóa (ví dụ danh sách nhân sự cũ) -> xóa bản cục bộ
        names = {it.get("name") for it in items if isinstance(it, dict)}
        for nm in GH_FILES - SALARY_FILES:
            if nm not in names and nm in S["sha"] and (DATA_DIR / nm).exists():
                (DATA_DIR / nm).unlink(missing_ok=True)
                S["sha"].pop(nm, None)


def gh_status():
    """(loại chip, nội dung) để hiện trạng thái lưu trữ ở thanh bên cho Quản trị."""
    if not GH:
        return "warn", "⚠️ Chưa bật lưu trữ GitHub: mật khẩu đã đổi và dữ liệu sẽ mất khi app khởi động lại"
    S = _gh_state()
    if S["err"]:
        return "warn", "⚠️ Lưu trữ GitHub: " + S["err"]
    if S["pending"]:
        return "dark", f"💾 Đang lưu {len(S['pending'])} file lên GitHub…"
    return "ok", "💾 Đã lưu trên GitHub" + (f" · {fmt_ts(S['ok_at'])}" if S["ok_at"] else "")


LOGIN_FILE = DATA_DIR / "login_log.json"
ONLINE_MIN = 15  # coi là "đang online" nếu có hoạt động trong ngần này phút


@st.cache_resource
def _log_lock():
    return threading.RLock()


def _now_iso():
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").isoformat(timespec="seconds")


def load_login_log():
    try:
        return json.loads(LOGIN_FILE.read_text("utf-8")) if LOGIN_FILE.exists() else {"users": {}, "events": []}
    except Exception:  # noqa: BLE001
        return {"users": {}, "events": []}


def _save_login_log(d):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = LOGIN_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
    tmp.replace(LOGIN_FILE)
    persist(LOGIN_FILE)


def record_login(email, role=""):
    """Ghi nhận một lần đăng nhập thành công."""
    now, key = _now_iso(), str(email).strip().lower()
    try:
        with _log_lock():
            d = load_login_log()
            u = d["users"].setdefault(key, {"count": 0, "first": now, "last": "", "last_seen": ""})
            u["count"] = int(u.get("count", 0)) + 1
            u["first"] = u.get("first") or now
            u["last"] = u["last_seen"] = now
            d["events"] = (d.get("events", []) + [{"email": email, "role": role, "time": now}])[-2000:]
            _save_login_log(d)
    except OSError:
        pass


def touch_seen(email):
    """Cập nhật 'hoạt động gần nhất' (tối đa 1 lần / phút / phiên) để biết ai đang online."""
    t = time.time()
    if t - st.session_state.get("_seen_ts", 0) < 60:
        return
    st.session_state["_seen_ts"] = t
    key = str(email).strip().lower()
    try:
        with _log_lock():
            d = load_login_log()
            u = d["users"].setdefault(key, {"count": 0, "first": "", "last": "", "last_seen": ""})
            u["last_seen"] = _now_iso()
            _save_login_log(d)
    except OSError:
        pass


def merge_login_log(csv_bytes):
    """Nạp lại lịch sử đăng nhập đã tải trước đó (CSV: email,count,first,last,last_seen). Trả về số tài khoản đã gộp."""
    df = pd.read_csv(io.BytesIO(csv_bytes), dtype=str).fillna("")
    n = 0
    with _log_lock():
        d = load_login_log()
        for _, r in df.iterrows():
            key = str(r.get("email", "")).strip().lower()
            if not key:
                continue
            u = d["users"].setdefault(key, {"count": 0, "first": "", "last": "", "last_seen": ""})
            u["count"] = max(int(u.get("count", 0)), int(float(r.get("count") or 0)))
            firsts = [x for x in (u.get("first"), r.get("first")) if x]
            u["first"] = min(firsts) if firsts else ""
            u["last"] = max([x for x in (u.get("last"), r.get("last")) if x] or [""])
            u["last_seen"] = max([x for x in (u.get("last_seen"), r.get("last_seen")) if x] or [""])
            n += 1
        _save_login_log(d)
    return n


def login_log_csv():
    d = load_login_log()
    rows = [{"email": k, "count": v.get("count", 0), "first": v.get("first", ""), "last": v.get("last", ""),
             "last_seen": v.get("last_seen", "")} for k, v in d["users"].items()]
    return pd.DataFrame(rows, columns=["email", "count", "first", "last", "last_seen"]).to_csv(index=False).encode("utf-8")


def fmt_ts(s):
    try:
        return pd.Timestamp(s).strftime("%d/%m/%Y %H:%M") if s else ""
    except Exception:  # noqa: BLE001
        return ""


def login_state(u, now=None):
    """Trả về (nhãn, đã đăng nhập?, đang online?) từ bản ghi đăng nhập của một tài khoản."""
    u = u or {}
    now = now or pd.Timestamp.now(tz="Asia/Ho_Chi_Minh")
    ever = int(u.get("count", 0) or 0) > 0 or bool(u.get("last_seen"))
    online = False
    if u.get("last_seen"):
        try:
            online = (now - pd.Timestamp(u["last_seen"])).total_seconds() <= ONLINE_MIN * 60
        except Exception:  # noqa: BLE001
            online = False
    return ("🟢 Đang online" if online else "✅ Đã đăng nhập" if ever else "⚪ Chưa đăng nhập"), ever, online


# =====================================================================
# Quên mật khẩu / Kích hoạt bằng mã dùng một lần
# =====================================================================
USER_SAVE_COLS = ["email", "role", "display_name", "lead", "field_names", "salt", "hash", "active"]
RESET_FILE = DATA_DIR / "reset_requests.json"
RESET_HOURS_ADMIN = 24  # mã do admin cấp có hiệu lực 24 giờ
RESET_HOURS_MAIL = 1    # mã gửi tự động qua email có hiệu lực 1 giờ
RESET_MAX_TRIES = 5
CODE_ALPHABET = "ABCDEFGHJKLMNPQRTUVWXYZ2346789"


def save_users(df):
    with _log_lock():
        DATA_DIR.mkdir(exist_ok=True)
        tmp = USERS_LIVE.with_suffix(".tmp")
        df[USER_SAVE_COLS].to_csv(tmp, index=False, encoding="utf-8")
        tmp.replace(USERS_LIVE)
        persist(USERS_LIVE)


def gen_code(n=8):
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(n))


def check_password_rules(new, confirm):
    """Quy tắc mật khẩu mới (rỗng nếu hợp lệ)."""
    if not new or not confirm:
        return "Vui lòng nhập mật khẩu mới và nhập lại."
    if new != confirm:
        return "Mật khẩu mới nhập lại không khớp."
    if len(new) < 8:
        return "Mật khẩu mới phải có ít nhất 8 ký tự."
    if not (re.search(r"[A-Za-z]", new) and re.search(r"\d", new)):
        return "Mật khẩu mới cần có cả chữ và số."
    return ""


def load_resets():
    try:
        return json.loads(RESET_FILE.read_text("utf-8")) if RESET_FILE.exists() else []
    except Exception:  # noqa: BLE001
        return []


def _save_resets(items):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = RESET_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-500:], ensure_ascii=False), "utf-8")
    tmp.replace(RESET_FILE)
    persist(RESET_FILE)


def pending_resets():
    return [r for r in load_resets() if r.get("status") == "Chờ cấp mã"]


def _find_user(key):
    u = load_users(users_signature())
    r = u[u["key"] == key]
    return None if r.empty else r.iloc[0]


def _store_issued(email, code, by, hours, name="", note=""):
    key, salt = str(email).strip().lower(), secrets.token_hex(16)
    exp = (pd.Timestamp.now(tz="Asia/Ho_Chi_Minh") + pd.Timedelta(hours=hours)).isoformat(timespec="seconds")
    with _log_lock():
        items = load_resets()
        rec = next((r for r in items if r.get("key") == key and r.get("status") == "Chờ cấp mã"), None)
        if rec is None:
            rec = {"id": f"p{int(time.time() * 1000)}{secrets.token_hex(2)}", "key": key, "email": email, "name": name,
                   "note": note, "created": _now_iso(), "status": "Chờ cấp mã"}
            items.append(rec)
        for r in items:  # mã cũ của cùng tài khoản mất hiệu lực
            if r.get("key") == key and r.get("status") == "Đã cấp mã":
                r["status"] = "Thay bằng mã mới"
        rec.update({"status": "Đã cấp mã", "hash": hash_pw(code, salt), "salt": salt, "expires": exp, "issued_by": by,
                    "issued_at": _now_iso(), "attempts": 0})
        _save_resets(items)
    return exp


def issue_reset_code(email, by, hours=RESET_HOURS_ADMIN, name="", note=""):
    """Admin cấp mã cho một tài khoản. Trả về (mã, thời điểm hết hạn). Mã chỉ hiện một lần, hệ thống chỉ lưu bản băm."""
    code = gen_code()
    return code, _store_issued(email, code, by, hours, name, note)


def reject_reset(rid):
    with _log_lock():
        items = load_resets()
        for r in items:
            if r.get("id") == rid and r.get("status") == "Chờ cấp mã":
                r["status"] = "Từ chối"
        _save_resets(items)


def smtp_cfg():
    """Cấu hình gửi email (Streamlit Secrets, mục [smtp]). Không có thì chạy chế độ admin cấp mã."""
    try:
        c = st.secrets.get("smtp", None)
        c = dict(c) if c else None
    except Exception:  # noqa: BLE001
        return None
    return c if c and all(c.get(k) for k in ("host", "user", "password")) else None


def send_reset_email(to, code, name="", hours=RESET_HOURS_MAIL):
    cfg = smtp_cfg()
    if not cfg:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = "Mã đặt lại mật khẩu CellphoneS Audit"
        msg["From"] = f'{cfg.get("from_name", "CellphoneS Audit")} <{cfg["user"]}>'
        msg["To"] = to
        msg.set_content(f"Chào {name or to},\n\nMã đặt lại mật khẩu của bạn: {code}\n"
                        f"Mã có hiệu lực {hours} giờ và chỉ dùng được một lần.\n"
                        "Nếu bạn không yêu cầu, hãy bỏ qua email này.\n")
        port = int(cfg.get("port", 465))
        with (smtplib.SMTP_SSL(cfg["host"], port, timeout=15) if port == 465 else smtplib.SMTP(cfg["host"], port, timeout=15)) as s:
            if port != 465:
                s.starttls()
            s.login(cfg["user"], cfg["password"])
            s.send_message(msg)
        return True
    except Exception:  # noqa: BLE001
        return False


def request_reset(email, name="", note=""):
    """Người dùng bấm 'Quên mật khẩu'. Không tiết lộ tài khoản có tồn tại hay không.
    Nếu đã cấu hình email: gửi mã tự động; ngược lại tạo yêu cầu chờ admin cấp mã."""
    key = str(email).strip().lower()
    u = _find_user(key)
    if u is None or str(u.get("active", "1")) == "0":
        return
    if smtp_cfg():
        code = gen_code()
        if send_reset_email(u["email"], code, u["display_name"], RESET_HOURS_MAIL):
            _store_issued(u["email"], code, "Tự động (email)", RESET_HOURS_MAIL, name, note)
            return
    with _log_lock():
        items = load_resets()
        if any(r.get("key") == key and r.get("status") == "Chờ cấp mã" for r in items):
            return
        items.append({"id": f"p{int(time.time() * 1000)}{secrets.token_hex(2)}", "key": key, "email": u["email"], "name": name,
                      "note": note, "created": _now_iso(), "status": "Chờ cấp mã"})
        _save_resets(items)


def apply_reset_code(email, code, new, confirm):
    """Đặt mật khẩu mới bằng mã dùng một lần. Trả về thông báo lỗi (rỗng nếu thành công)."""
    err = check_password_rules(new, confirm)
    if err:
        return err
    generic = "Mã không đúng hoặc đã hết hạn. Hãy gửi yêu cầu cấp mã mới."
    key = str(email).strip().lower()
    fails = _login_fails()
    n, ts = fails.get("rs:" + key, (0, 0.0))
    if n >= 8 and time.time() - ts < 900:
        return "Đã nhập sai nhiều lần, tạm khóa 15 phút."
    code = str(code).strip().upper().replace(" ", "")
    with _log_lock():
        items = load_resets()
        cand = [r for r in items if r.get("key") == key and r.get("status") == "Đã cấp mã"]
        if not code or not cand:
            fails["rs:" + key] = ((n + 1) if time.time() - ts < 900 else 1, time.time())
            return generic
        r = cand[-1]
        if pd.Timestamp.now(tz="Asia/Ho_Chi_Minh") > pd.Timestamp(r["expires"]):
            r["status"] = "Hết hạn"
            _save_resets(items)
            return generic
        if not hmac.compare_digest(hash_pw(code, r["salt"]), r["hash"]):
            r["attempts"] = int(r.get("attempts", 0)) + 1
            if r["attempts"] >= RESET_MAX_TRIES:
                r["status"] = "Khóa mã (nhập sai nhiều lần)"
            fails["rs:" + key] = ((n + 1) if time.time() - ts < 900 else 1, time.time())
            _save_resets(items)
            return generic
        users = load_users(users_signature()).reset_index(drop=True)
        idx = users.index[users["key"] == key]
        if len(idx) == 0:
            return generic
        salt = secrets.token_hex(16)
        users.loc[idx[0], "salt"], users.loc[idx[0], "hash"] = salt, hash_pw(new, salt)
        save_users(users)
        r["status"], r["used_at"] = "Đã đặt lại", _now_iso()
        _save_resets(items)
        fails.pop("rs:" + key, None)
    return ""


def login_screen():
    st.markdown('<div class="brand" style="justify-content:center;margin-top:60px"><div class="logo">C</div><div>'
                '<div class="bn">CellphoneS Audit</div><div class="bs">Đăng nhập để xem dashboard</div></div></div>',
                unsafe_allow_html=True)
    _, mid, _ = st.columns([1, 1.9, 1])
    with mid:
        notice = st.session_state.pop("login_msg", None)
        if notice:
            st.warning(notice)
        st.markdown('<div class="lg-title">Đăng nhập</div><div class="lg-sub">Dùng email tài khoản dự án đã được cấp.</div>',
                    unsafe_allow_html=True)
        if MODE == "payroll":
            st.caption("Dùng tài khoản và mật khẩu của dashboard chính. Quên mật khẩu: vào dashboard chính → 'Kích hoạt / Quên MK'"
                       + (f" ({DASHBOARD_URL})." if DASHBOARD_URL else "."))
        t_login, t_reset = st.tabs(["Đăng nhập", "Kích hoạt / Quên MK"]) if MODE != "payroll" else (st.container(), None)
        with t_login:
            with st.form("login_form"):
                email = st.text_input("Email / tên đăng nhập", key="login_email")
                pw = st.text_input("Mật khẩu", type="password", key="login_pw")
                go = st.form_submit_button("Đăng nhập", type="primary")
            if go:
                user, msg = verify_login(email, pw)
                if user:
                    st.session_state["user"] = user
                    record_login(user["email"], user.get("role", ""))
                    st.rerun()
                st.error(msg)
        if t_reset is not None:
            with t_reset:
                st.caption("Kích hoạt tài khoản mới hoặc đặt lại mật khẩu bằng **mã dùng một lần**.")
                st.markdown("**Bước 1 – Lấy mã**")
                with st.form("reqcode_form"):
                    r_email = st.text_input("Email tài khoản", key="rq_email")
                    r_name = st.text_input("Họ tên (để quản trị nhận diện)", key="rq_name")
                    r_note = st.text_input("Ghi chú (không bắt buộc)", key="rq_note")
                    go_rq = st.form_submit_button("Gửi yêu cầu cấp mã")
                if go_rq:
                    if not r_email.strip():
                        st.error("Vui lòng nhập email tài khoản.")
                    else:
                        request_reset(r_email, r_name, r_note)
                        st.success("Đã ghi nhận yêu cầu. Nếu email có trong hệ thống, bạn sẽ nhận mã qua email "
                                   "(kiểm tra cả mục Spam) hoặc từ quản trị viên. Có mã rồi thì sang Bước 2.")
                st.markdown("**Bước 2 – Nhập mã và đặt mật khẩu mới**")
                with st.form("applycode_form"):
                    a_email = st.text_input("Email tài khoản", key="ap_email")
                    a_code = st.text_input("Mã nhận được", key="ap_code")
                    a_new = st.text_input("Mật khẩu mới (từ 8 ký tự, có chữ và số)", type="password", key="ap_new")
                    a_cf = st.text_input("Nhập lại mật khẩu mới", type="password", key="ap_cf")
                    go_ap = st.form_submit_button("Đặt mật khẩu mới", type="primary")
                if go_ap:
                    e_ = apply_reset_code(a_email, a_code, a_new, a_cf)
                    if e_:
                        st.error(e_)
                    else:
                        st.success("Đã đặt mật khẩu mới. Quay lại tab 'Đăng nhập' để vào hệ thống.")
        st.caption("Cần hỗ trợ thêm: liên hệ quản trị dashboard.")


def emergency_reset():
    """Đặt lại mật khẩu bằng Streamlit Secrets [emergency]. Dùng xong phải xóa khỏi Secrets."""
    try:
        c = st.secrets.get("emergency", None)
    except Exception:  # noqa: BLE001
        return
    if not c or not c.get("email") or not c.get("new_password"):
        return
    key, pw = str(c["email"]).strip().lower(), str(c["new_password"])
    if check_password_rules(pw, pw):
        return
    sig = hashlib.sha256((key + pw).encode()).hexdigest()
    marker = DATA_DIR / ".emergency_done"
    if marker.exists() and marker.read_text() == sig:
        return
    users = load_users(users_signature()).reset_index(drop=True)
    idx = users.index[users["key"] == key]
    if len(idx) == 0:
        return
    salt = secrets.token_hex(16)
    users.loc[idx[0], "salt"], users.loc[idx[0], "hash"] = salt, hash_pw(pw, salt)
    users.loc[idx[0], "active"] = "1"
    save_users(users)
    DATA_DIR.mkdir(exist_ok=True)
    marker.write_text(sig)
    persist(marker)


# Cấu hình [emergency] đặt trong Streamlit Secrets (Manage app → Settings → Secrets), KHÔNG viết vào file này.
gh_restore()  # tải dữ liệu đã lưu trên GitHub về trước khi đọc tài khoản
gh_sync(30 if MODE == "payroll" else 60)  # nhận bản mới do app kia ghi (tài khoản, raw / kỳ lương)
if MODE != "payroll":  # app tính lương không ghi tài khoản
    emergency_reset()
AUTH_ON = True  # luôn bật đăng nhập (không còn chế độ mở)
if AUTH_ON:
    USER = st.session_state.get("user")
    if not USER:
        login_screen()
        st.stop()
    _u = load_users(users_signature())
    _r = _u[_u["key"] == str(USER["email"]).strip().lower()]
    if _r.empty or str(_r.iloc[0].get("active", "1")) == "0":  # tài khoản bị xóa hoặc bị khóa -> buộc đăng xuất
        st.session_state.pop("user", None)
        st.session_state["login_msg"] = "Tài khoản đã bị khóa hoặc không còn tồn tại. Liên hệ quản trị dashboard."
        st.rerun()
    USER = {k: _r.iloc[0][k] for k in ("email", "role", "display_name", "lead", "field_names")}  # cập nhật theo chỉnh sửa mới nhất
    st.session_state["user"] = USER
    touch_seen(USER["email"])
else:  # chưa có users.csv -> chạy chế độ mở như trước (có cảnh báo)
    USER = {"email": "", "role": "admin", "display_name": "Chưa bật đăng nhập", "lead": "", "field_names": ""}
ROLE = USER["role"]
IS_ADMIN = ROLE == "admin"
MY_LEAD = USER.get("lead", "") if ROLE == "lead" else ""
MY_NAMES = {norm(n) for n in (str(USER.get("field_names", "")).split("|") + [USER.get("display_name", "")]) if norm(n)}
if ROLE == "lead" and not MY_LEAD:
    st.error("Tài khoản Lead chưa được gán tên Lead. Liên hệ quản trị.")
    st.stop()

# =====================================================================
# Yêu cầu bổ sung (Lead -> nhân sự Field). Lưu trong data/requests.json trên máy chủ.
# =====================================================================
REQ_FILE = DATA_DIR / "requests.json"


@st.cache_resource
def _req_lock():
    return threading.Lock()


def now_str():
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").strftime("%d/%m %H:%M")


def load_requests():
    try:
        return json.loads(REQ_FILE.read_text("utf-8")) if REQ_FILE.exists() else []
    except Exception:  # noqa: BLE001
        return []


def _save_requests(items):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = REQ_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), "utf-8")
    tmp.replace(REQ_FILE)
    persist(REQ_FILE)


def add_requests(new_items):
    """Thêm yêu cầu; bỏ qua plan đang có yêu cầu 'Mở'. Trả về (số đã thêm, số bỏ qua)."""
    with _req_lock():
        items = load_requests()
        open_plans = {r["plan"] for r in items if r.get("status") == "Mở"}
        added = skipped = 0
        for it in new_items:
            if it["plan"] in open_plans:
                skipped += 1
                continue
            it["id"] = f"r{int(time.time() * 1000)}{secrets.token_hex(2)}"
            items.append(it)
            open_plans.add(it["plan"])
            added += 1
        _save_requests(items)
    return added, skipped


def update_request(rid, **fields):
    with _req_lock():
        items = load_requests()
        for r in items:
            if r.get("id") == rid:
                r.update(fields)
        _save_requests(items)


def name_email_map():
    m = {}
    for _, r in load_users(users_signature()).iterrows():
        for n in str(r["field_names"]).split("|"):
            if norm(n):
                m.setdefault(norm(n), r["email"])
    return m


VALID_ROLES = ("admin", "lead", "field")
PW_ALPHABET = "abcdefghjkmnpqrstuvwxyzACDEFGHJKLMNPQRTUVWXYZ2346789"


def gen_password(n=10):
    return "".join(secrets.choice(PW_ALPHABET) for _ in range(n))


def _clean(v):
    return "" if pd.isna(v) else str(v).strip()


def apply_user_edits(orig, edited, me_id, known_leads, scope=None):
    """Áp dụng bảng chỉnh sửa tài khoản. Giữ nguyên mật khẩu (salt/hash) của tài khoản cũ, cấp mật khẩu mới cho dòng mới.
    Trả về (bảng users mới | None, danh sách mật khẩu mới, danh sách lỗi)."""
    orig = orig.reset_index(drop=True)
    errors, rows, new_pw, seen, used = [], [], [], {}, {}
    if scope is not None:  # đang lọc: các dòng ngoài bộ lọc giữ nguyên, nhưng vẫn tính để chống trùng email
        for oid in range(len(orig)):
            if oid not in scope:
                o = orig.loc[oid]
                seen[str(o["email"]).strip().lower()] = -1
                used[oid] = (o["role"], o.get("active", "1") or "1")
                rows.append({"email": o["email"], "role": o["role"], "display_name": o["display_name"], "lead": o["lead"],
                             "field_names": o["field_names"], "salt": o["salt"], "hash": o["hash"], "active": o.get("active", "1") or "1"})
    for pos, r in edited.reset_index(drop=True).iterrows():
        email, role, name, lead, names = (_clean(r.get(c)) for c in ("email", "role", "display_name", "lead", "field_names"))
        if not any([email, role, name, lead, names]):
            continue
        active = "0" if _clean(r.get("status")).lower() in ("đã khóa", "da khoa", "khóa", "khoa", "locked", "0") else "1"
        line = f"Dòng {pos + 1}"
        key = email.lower()
        if not email or " " in email:
            errors.append(f"{line}: tài khoản trống hoặc có khoảng trắng.")
            continue
        if key in seen:
            errors.append(f"{line}: tài khoản '{email}' bị trùng với một tài khoản khác.")
            continue
        seen[key] = pos
        if role not in VALID_ROLES:
            errors.append(f"{line} ({email}): vai trò phải là admin, lead hoặc field.")
            continue
        if role == "lead" and lead not in known_leads:
            errors.append(f"{line} ({email}): vai trò Lead cần chọn đúng tên Lead ({', '.join(known_leads)}).")
            continue
        oid = r.get("_id")
        base = None
        if pd.notna(oid) and int(oid) in range(len(orig)) and int(oid) not in used and (scope is None or int(oid) in scope):
            base = orig.loc[int(oid)]
            used[int(oid)] = (role, active)
        if base is not None:
            salt, hh = base["salt"], base["hash"]
        else:
            pw = gen_password()
            salt = secrets.token_hex(16)
            hh = hash_pw(pw, salt)
            new_pw.append({"Tài khoản": email, "Vai trò": role, "Tên": name or email, "Lead": lead, "Mật khẩu ban đầu": pw})
        rows.append({"email": email, "role": role, "display_name": name or email, "lead": lead,
                     "field_names": names, "salt": salt, "hash": hh, "active": active})
    if not any(x["role"] == "admin" and x["active"] == "1" for x in rows):
        errors.append("Phải còn ít nhất một tài khoản Quản trị (admin) đang hoạt động.")
    if me_id is not None:
        if me_id not in used:
            errors.append("Không thể xóa tài khoản đang đăng nhập.")
        elif used[me_id][0] != "admin":
            errors.append("Không thể tự hạ quyền Quản trị của chính mình.")
        elif used[me_id][1] == "0":
            errors.append("Không thể tự khóa tài khoản đang đăng nhập.")
    return (None if errors else pd.DataFrame(rows)), new_pw, errors


def reset_passwords(users, keys):
    u = users.reset_index(drop=True).copy()
    out = []
    for i, r in u.iterrows():
        if r["email"].strip().lower() in keys:
            pw = gen_password()
            salt = secrets.token_hex(16)
            u.loc[i, "salt"], u.loc[i, "hash"] = salt, hash_pw(pw, salt)
            out.append({"Tài khoản": r["email"], "Vai trò": r["role"], "Tên": r["display_name"], "Lead": r["lead"],
                        "Mật khẩu ban đầu": pw})
    return u, out


def base_users():
    """Danh sách tài khoản gốc (users.csv trên GitHub hoặc bản tích hợp), không tính chỉnh sửa trên máy chủ."""
    if USERS_FILE is not None and USERS_FILE.exists():
        raw = USERS_FILE.read_bytes()
    else:
        raw = gzip.decompress(base64.b64decode("".join(_EMBEDDED_USERS.split())))
    d = pd.read_csv(io.BytesIO(raw), dtype=str).fillna("")
    if "active" not in d.columns:
        d["active"] = "1"
    d["active"] = d["active"].replace("", "1")
    d["key"] = d["email"].str.strip().str.lower()
    return d


def check_new_password(old, new, confirm):
    """Trả về thông báo lỗi (rỗng nếu hợp lệ)."""
    if not old or not new or not confirm:
        return "Vui lòng nhập đủ 3 ô."
    if new != confirm:
        return "Mật khẩu mới nhập lại không khớp."
    if len(new) < 8:
        return "Mật khẩu mới phải có ít nhất 8 ký tự."
    if not (re.search(r"[A-Za-z]", new) and re.search(r"\d", new)):
        return "Mật khẩu mới cần có cả chữ và số."
    if new == old:
        return "Mật khẩu mới phải khác mật khẩu hiện tại."
    return ""


def change_password(email, old, new):
    """Tự đổi mật khẩu. Trả về thông báo lỗi (rỗng nếu thành công). Khóa 15 phút sau 5 lần nhập sai mật khẩu hiện tại."""
    key = str(email).strip().lower()
    fails = _login_fails()
    n, ts = fails.get("pw:" + key, (0, 0.0))
    if n >= 5 and time.time() - ts < 900:
        return "Đã nhập sai nhiều lần, tạm khóa đổi mật khẩu 15 phút."
    users = load_users(users_signature()).reset_index(drop=True)
    idx = users.index[users["key"] == key]
    if len(idx) == 0:
        return "Không tìm thấy tài khoản."
    r = users.loc[idx[0]]
    if not hmac.compare_digest(hash_pw(old, r["salt"]), r["hash"]):
        fails["pw:" + key] = ((n + 1) if time.time() - ts < 900 else 1, time.time())
        return "Mật khẩu hiện tại không đúng."
    fails.pop("pw:" + key, None)
    salt = secrets.token_hex(16)
    users.loc[idx[0], "salt"], users.loc[idx[0], "hash"] = salt, hash_pw(new, salt)
    save_users(users)
    return ""


def pw_xlsx_bytes(rows):
    buf = io.BytesIO()
    pd.DataFrame(rows).to_excel(buf, index=False)
    return buf.getvalue()


def _decode_embedded(blob):
    return gzip.decompress(base64.b64decode("".join(blob.split())))


def store_file_diff():
    """Cửa hàng mà store_master.csv trên GitHub ghi Lead khác với bản mới nhất tích hợp trong app (file GitHub đang đè bản mới)."""
    cols = ["Mã cửa hàng", "Lead trên GitHub (cũ)", "Lead bản mới nhất"]
    if STORE_FILE is None or not STORE_FILE.exists():
        return pd.DataFrame(columns=cols)
    repo = parse_store_master(STORE_FILE.read_bytes(), STORE_FILE.name)
    emb = parse_store_master(_decode_embedded(_EMBEDDED_STORES), "store_master.csv")
    if repo.empty or emb.empty:
        return pd.DataFrame(columns=cols)
    m = repo[["Mã cửa hàng", "Lead"]].merge(emb[["Mã cửa hàng", "Lead"]], on="Mã cửa hàng", suffixes=("_repo", "_new"))
    d = m[m["Lead_repo"] != m["Lead_new"]]
    ovr = load_store_overrides()  # cửa hàng đã được áp dụng Lead mới bằng phân luồng thì không báo nữa
    done = set(ovr.loc[ovr["lead"].isin(d["Lead_new"]), "store"]) if len(ovr) else set()
    if done:
        om = dict(zip(ovr["store"], ovr["lead"]))
        d = d[~d.apply(lambda r: om.get(r["Mã cửa hàng"]) == r["Lead_new"], axis=1)]
    return d.rename(columns={"Lead_repo": cols[1], "Lead_new": cols[2]}).reset_index(drop=True)


def users_file_diff():
    """Tài khoản bản mới nhất tích hợp trong app mà users.csv trên GitHub thiếu hoặc ghi khác (tên, vai trò, Lead, tên người thực hiện)."""
    cols = ["Tài khoản", "Tình trạng", "Bản mới nhất", "Trên GitHub (cũ)"]
    if USERS_FILE is None or not USERS_FILE.exists():
        return pd.DataFrame(columns=cols)
    repo = pd.read_csv(io.BytesIO(USERS_FILE.read_bytes()), dtype=str).fillna("")
    repo["key"] = repo["email"].str.strip().str.lower()
    emb = pd.read_csv(io.BytesIO(_decode_embedded(_EMBEDDED_USERS)), dtype=str).fillna("")
    emb["key"] = emb["email"].str.strip().str.lower()
    rk = repo.set_index("key")
    cur = load_users(users_signature()).set_index("key")  # tài khoản đã được cập nhật trong app (bản chỉnh sửa) thì không báo nữa
    rows = []
    f0 = ["display_name", "role", "lead", "field_names"]
    for _, e in emb.iterrows():
        if e["key"] in cur.index and all(str(e[c]) == str(cur.loc[e["key"], c]) for c in f0):
            continue
        if e["key"] not in rk.index:
            rows.append({cols[0]: e["email"], cols[1]: "Thiếu trên GitHub", cols[2]: f"{e['display_name']} · {e['lead']}", cols[3]: "—"})
            continue
        r = rk.loc[e["key"]]
        f = ["display_name", "role", "lead", "field_names"]
        if any(str(e[c]) != str(r[c]) for c in f):
            rows.append({cols[0]: e["email"], cols[1]: "Khác bản mới nhất", cols[2]: f"{e['display_name']} · {e['lead']}",
                         cols[3]: f"{r['display_name']} · {r['lead']}"})
    return pd.DataFrame(rows, columns=cols)


def sync_users_from_embedded(keys):
    """Cập nhật các tài khoản theo bản mới nhất tích hợp: tài khoản có rồi chỉ đổi tên/vai trò/Lead/tên người thực hiện (giữ mật khẩu),
    tài khoản thiếu thì thêm mới (mật khẩu ban đầu như trong file mật khẩu)."""
    emb = pd.read_csv(io.BytesIO(_decode_embedded(_EMBEDDED_USERS)), dtype=str).fillna("")
    emb["key"] = emb["email"].str.strip().str.lower()
    cur = load_users(users_signature()).reset_index(drop=True).copy()
    for c in USER_SAVE_COLS:
        if c not in cur.columns:
            cur[c] = "1" if c == "active" else ""
    add, n = [], 0
    for k in keys:
        e = emb[emb["key"] == k]
        if e.empty:
            continue
        e = e.iloc[0]
        idx = cur.index[cur["key"] == k]
        if len(idx):
            for c in ["display_name", "role", "lead", "field_names"]:
                cur.loc[idx[0], c] = e[c]
        else:
            row = {c: e.get(c, "") for c in USER_SAVE_COLS}
            row["active"] = row.get("active") or "1"
            row["key"] = k
            add.append(row)
        n += 1
    if add:
        cur = pd.concat([cur, pd.DataFrame(add)], ignore_index=True)
    save_users(cur)
    return n


# =====================================================================
# Lịch sử plan bị QC trả về (để tính tỷ lệ sai sót của Field, không phụ thuộc việc plan đã được bổ sung sau đó)
# =====================================================================
REJ_FILE = DATA_DIR / "reject_history.json"


def load_rej_hist():
    try:
        return json.loads(REJ_FILE.read_text("utf-8")) if REJ_FILE.exists() else {}
    except Exception:  # noqa: BLE001
        return {}


def _save_rej_hist(h):
    DATA_DIR.mkdir(exist_ok=True)
    tmp = REJ_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(h, ensure_ascii=False), "utf-8")
    tmp.replace(REJ_FILE)
    persist(REJ_FILE)


def update_reject_history(P):
    """Ghi nhận plan đang bị trả về; khi plan được bổ sung xong thì đóng lại nhưng vẫn giữ trong lịch sử (số lần trả về)."""
    if P is None or P.empty:
        return load_rej_hist()
    cur = P[P["Bị từ chối"]]
    cur_names = set(cur["Tên Plan"])
    present = set(P["Tên Plan"])
    now = _now_iso()
    try:
        with _log_lock():
            h = load_rej_hist()
            ch = False
            for name, store_, who, item in zip(cur["Tên Plan"], cur["store"], cur["Field name"], cur["Hạng mục"]):
                e = h.get(name)
                if e is None:
                    h[name] = {"first": now, "last": now, "times": 1, "open": True, "store": store_, "who": clean_name(who), "item": item}
                    ch = True
                elif not e.get("open"):
                    e["times"] = int(e.get("times", 1)) + 1
                    e["open"], e["last"] = True, now
                    ch = True
            for name, e in h.items():
                if e.get("open") and name in present and name not in cur_names:
                    e["open"], e["resolved"] = False, now
                    ch = True
            if ch:
                _save_rej_hist(h)
            return h
    except OSError:
        return load_rej_hist()


def mark_returned(P, update=True):
    """Thêm 'Số lần bị trả về' / 'Từng bị trả về' cho từng plan (gồm cả plan đang bị trả về và plan đã từng bị trả về rồi bổ sung).
    update=False: chỉ đọc lịch sử (dùng cho raw tháng cũ nạp riêng để tính lương, không làm lẫn lịch sử của dashboard)."""
    h = update_reject_history(P) if update else load_rej_hist()
    P = P.copy()
    P["Số lần bị trả về"] = P["Tên Plan"].map(lambda n: int(h.get(n, {}).get("times", 0)))
    P.loc[P["Bị từ chối"] & (P["Số lần bị trả về"] < 1), "Số lần bị trả về"] = 1
    P["Từng bị trả về"] = P["Số lần bị trả về"] > 0
    return P


def rej_hist_csv():
    h = load_rej_hist()
    rows = [{"plan": k, **{c: v.get(c, "") for c in ("first", "last", "times", "open", "store", "who", "item", "resolved")}} for k, v in h.items()]
    return pd.DataFrame(rows, columns=["plan", "first", "last", "times", "open", "store", "who", "item", "resolved"]).to_csv(index=False).encode("utf-8")


def merge_rej_hist(csv_bytes):
    df = pd.read_csv(io.BytesIO(csv_bytes), dtype=str).fillna("")
    n = 0
    with _log_lock():
        h = load_rej_hist()
        for _, r in df.iterrows():
            k = str(r.get("plan", "")).strip()
            if not k:
                continue
            e = h.setdefault(k, {"first": r.get("first", ""), "last": r.get("last", ""), "times": 0, "open": False,
                                 "store": r.get("store", ""), "who": r.get("who", ""), "item": r.get("item", "")})
            e["times"] = max(int(e.get("times", 0)), int(float(r.get("times") or 0)))
            if r.get("first"):
                e["first"] = min([x for x in (e.get("first"), r.get("first")) if x])
            n += 1
        _save_rej_hist(h)
    return n


# =====================================================================
# Phân luồng cửa hàng -> Lead (Admin xác nhận). Lưu data/store_lead_override.csv (hoặc store_lead_override.csv trên GitHub)
# =====================================================================
STORE_OVR_FILE = find_file("store_lead_override.csv")
STORE_OVR_LIVE = DATA_DIR / "store_lead_override.csv"
OVR_COLS = ["store", "lead", "time", "by"]


def load_store_overrides():
    p = STORE_OVR_LIVE if STORE_OVR_LIVE.exists() else STORE_OVR_FILE
    if p is None or not Path(p).exists():
        return pd.DataFrame(columns=OVR_COLS)
    try:
        d = pd.read_csv(p, dtype=str).fillna("")
    except Exception:  # noqa: BLE001
        return pd.DataFrame(columns=OVR_COLS)
    for c in OVR_COLS:
        if c not in d.columns:
            d[c] = ""
    d["store"] = d["store"].apply(norm_code)
    return d[d["store"] != ""].drop_duplicates("store", keep="last")[OVR_COLS].reset_index(drop=True)


def save_store_overrides(rows, by=""):
    """rows: [{'store':..., 'lead':...}]. Gộp vào danh sách hiện có (cửa hàng đã có thì cập nhật)."""
    with _req_lock():
        cur = load_store_overrides().set_index("store").to_dict("index")
        t = now_str()
        for r in rows:
            cur[norm_code(r["store"])] = {"lead": r["lead"], "time": t, "by": by}
        out = pd.DataFrame([{"store": k, **v} for k, v in cur.items()], columns=OVR_COLS)
        DATA_DIR.mkdir(exist_ok=True)
        tmp = STORE_OVR_LIVE.with_suffix(".tmp")
        out.to_csv(tmp, index=False, encoding="utf-8")
        tmp.replace(STORE_OVR_LIVE)
        persist(STORE_OVR_LIVE)


def apply_store_overrides(stores, ovr, campus_kw="CAMPUS"):
    """Áp dụng phân luồng của Admin: đổi Lead cho cửa hàng đã có, thêm cửa hàng mới (ví dụ CAMPUS) vào danh sách."""
    if ovr is None or ovr.empty:
        return stores
    s = stores.copy()
    m = ovr.set_index("store")["lead"].to_dict()
    hit = s["Mã cửa hàng"].isin(m)
    s.loc[hit, "Lead"] = s.loc[hit, "Mã cửa hàng"].map(m)
    known = set(s["Mã cửa hàng"])
    new = [{"Mã cửa hàng": c, "Hệ thống": system_of(c, "", "", campus_kw), "Miền": "", "Địa chỉ cửa hàng": "",
            "Lead": l, "Mystery": "Không", "L2": "Không"} for c, l in m.items() if c not in known]
    if new:
        s = pd.concat([s, pd.DataFrame(new)], ignore_index=True).fillna("")
    return s


# =====================================================================
# Sidebar
# =====================================================================
DATA_DIR = Path(__file__).parent / "data"


def saved_file(pre):
    for ext in ("xlsx", "xls"):
        p = DATA_DIR / f"raw_{pre}.{ext}"
        if p.exists():
            return p
    return None


def save_raw(pre, data):
    try:
        DATA_DIR.mkdir(exist_ok=True)
        for ext in ("xlsx", "xls"):
            (DATA_DIR / f"raw_{pre}.{ext}").unlink(missing_ok=True)
        (DATA_DIR / f"raw_{pre}.xlsx").write_bytes(data)
        persist(DATA_DIR / f"raw_{pre}.xlsx")
        return True
    except OSError:
        return False


for _pre in ("l1", "l2"):
    st.session_state.setdefault(f"{_pre}_bytes", None)
    st.session_state.setdefault(f"{_pre}_name", None)
    st.session_state.setdefault(f"{_pre}_saved", None)
    p = saved_file(_pre)
    if p is not None and (st.session_state[f"{_pre}_bytes"] is None
                          or st.session_state.get(f"{_pre}_mtime", 0) < p.stat().st_mtime):  # mở lại app / có raw mới -> tự nạp
        st.session_state[f"{_pre}_mtime"] = p.stat().st_mtime
        st.session_state[f"{_pre}_bytes"] = p.read_bytes()
        st.session_state[f"{_pre}_name"] = p.name
        st.session_state[f"{_pre}_saved"] = pd.Timestamp(p.stat().st_mtime, unit="s", tz="UTC") \
            .tz_convert("Asia/Ho_Chi_Minh").strftime("%d/%m %H:%M")

default_stores, store_src = load_default_stores(store_signature())

with st.sidebar:
    st.markdown('<div class="brand"><div class="logo">C</div><div><div class="bn">CellphoneS Audit</div>'
                '<div class="bs">Màn hình điều hành</div></div></div>', unsafe_allow_html=True)
    if AUTH_ON:
        st.markdown('<div class="sbt">Tài khoản</div>', unsafe_allow_html=True)
        st.markdown(chip(f"👤 {USER.get('display_name') or USER['email']} · {ROLE_LABEL[ROLE]}", "ok"), unsafe_allow_html=True)
        if st.button("Đăng xuất", key="logout"):
            st.session_state.pop("user", None)
            st.rerun()
        if MODE == "payroll":
            st.caption("Đổi mật khẩu, quản lý tài khoản và nạp raw ở dashboard chính" + (f": {DASHBOARD_URL}" if DASHBOARD_URL else "."))
        else:
            with st.expander("🔑 Đổi mật khẩu"):
                with st.form("pw_form", clear_on_submit=True):
                    p_old = st.text_input("Mật khẩu hiện tại", type="password", key="pw_old")
                    p_new = st.text_input("Mật khẩu mới (từ 8 ký tự, có chữ và số)", type="password", key="pw_new")
                    p_cf = st.text_input("Nhập lại mật khẩu mới", type="password", key="pw_cf")
                    go_pw = st.form_submit_button("Đổi mật khẩu")
                if go_pw:
                    err_pw = check_new_password(p_old, p_new, p_cf) or change_password(USER["email"], p_old, p_new)
                    if err_pw:
                        st.error(err_pw)
                    else:
                        st.success("Đã đổi mật khẩu. Lần đăng nhập sau dùng mật khẩu mới.")
    else:
        st.markdown(chip("⚠️ Chưa bật đăng nhập (thiếu users.csv)", "warn"), unsafe_allow_html=True)
    if MODE == "payroll":
        view = "💰 LƯƠNG"
    else:
        st.markdown('<div class="sbt">Chế độ xem</div>', unsafe_allow_html=True)
        view = st.radio("Chế độ", ["📌 LẦN 1", "📌 LẦN 2"] + (["📊 CEO VIEW"] if IS_ADMIN else []), index=0,
                        label_visibility="collapsed", key="view_mode")
    st.markdown('<div class="sbt">Dữ liệu</div>', unsafe_allow_html=True)
    for lbl, pre in [("Raw Data Lần 1", "l1"), ("Raw Data Lần 2", "l2")]:
        up = st.file_uploader(lbl, type=["xlsx", "xls"], key=f"up_{pre}") if IS_ADMIN and MODE != "payroll" else None
        if up:
            data = up.getvalue()
            if data != st.session_state[f"{pre}_bytes"]:
                st.session_state[f"{pre}_bytes"], st.session_state[f"{pre}_name"] = data, up.name
                ok = save_raw(pre, data)
                if ok:
                    st.session_state[f"{pre}_mtime"] = (DATA_DIR / f"raw_{pre}.xlsx").stat().st_mtime
                st.session_state[f"{pre}_saved"] = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").strftime("%d/%m %H:%M") if ok else None
        if st.session_state[f"{pre}_bytes"] is not None:
            when = st.session_state[f"{pre}_saved"]
            st.markdown(chip(f"{pre.upper()} · {st.session_state[f'{pre}_name']}" + (f" · {when}" if when else ""),
                             "ok" if when else "warn"), unsafe_allow_html=True)
    st.markdown('<div class="sbt">Bộ lọc</div>', unsafe_allow_html=True)
    stores_all = default_stores
    leaders = sorted(set(stores_all["Lead"]) - {""}) if not stores_all.empty else []
    if ROLE == "lead":
        selected_leader = MY_LEAD
        st.markdown(chip(f"Lead: {MY_LEAD}", "dark"), unsafe_allow_html=True)
    elif ROLE == "field":
        selected_leader = "Tất cả"
    else:
        selected_leader = st.selectbox("Lead", ["Tất cả"] + leaders)
    search = st.text_input("Tìm cửa hàng / NV / MSNV", "")
    THR, DEFAULT_MAX, ALLOWED_KW, CAMPUS_KW, u3, u4, OVERDUE_DAYS = 80, 100, DEFAULT_ALLOWED, "CAMPUS", None, None, 2
    GAP_DAYS = 7
    if IS_ADMIN:
        with st.expander("⚙️ Thiết lập"):
            THR = st.slider("Ngưỡng điểm trả bài (%)", 50, 100, 80, 5)
            GAP_DAYS = st.slider("Khoảng cách tối thiểu giữa Lần 1 và Lần 2 Field upload (ngày)", 1, 30, 7,
                                 help="Trade Audit và Trade Audit Plus của cùng cửa hàng: Lần 2 phải up sau Lần 1 ít nhất ngần này ngày.")
            OVERDUE_DAYS = st.slider("Plan bị từ chối quá hạn bổ sung sau (ngày)", 1, 10, 2,
                                     help="Plan bị từ chối mà sau ngần này ngày (tính từ ngày update trong raw) vẫn chưa bổ sung sẽ báo quá hạn tới Field, Lead và Quản trị.")
            DEFAULT_MAX = st.number_input("Điểm tối đa (khi raw thiếu 'Thang điểm')", 1, 1000, 100)
            ALLOWED_KW = st.text_input("Vị trí được phép phỏng vấn Plus (từ khóa, cách nhau bằng dấu phẩy)", DEFAULT_ALLOWED,
                                       help="Bài Plus của MSNV có vị trí không chứa từ khóa nào ở đây sẽ bị báo SAI ĐỐI TƯỢNG.")
            u4 = st.file_uploader("Danh sách nhân sự mới (Excel/CSV)", type=["xlsx", "xls", "csv"], key="up_staff") if MODE != "payroll" else None
            CAMPUS_KW = st.text_input("Từ khóa nhận diện CAMPUS", "CAMPUS",
                                      help="App xếp plan vào CAMPUS khi từ khóa này có trong Mã cửa hàng, Hệ thống hoặc Tên plan.")
            u3 = st.file_uploader("DS cửa hàng thay thế (CSV/Excel)", type=["csv", "xlsx", "xls"], key="up_store") if MODE != "payroll" else None
    stores = default_stores
    if u3:
        parsed = parse_store_master(u3.getvalue(), u3.name)
        if parsed.empty:
            st.warning("Không đọc được DS cửa hàng vừa nạp, dùng bảng mặc định.")
        else:
            stores = merge_flags(parsed, default_stores)
    OVR = load_store_overrides()
    stores = apply_store_overrides(stores, OVR, CAMPUS_KW)
    try:
        DATA_DIR.mkdir(exist_ok=True)
    except OSError:
        pass
    _u4_target = DATA_DIR / f"nhan_su_upload{Path(u4.name).suffix.lower()}" if u4 else None
    if u4 and not (_u4_target.exists() and _u4_target.read_bytes() == u4.getvalue()):
        try:
            for ext in (".xlsx", ".xls", ".csv"):
                if (DATA_DIR / f"nhan_su_upload{ext}").exists():
                    (DATA_DIR / f"nhan_su_upload{ext}").unlink(missing_ok=True)
                    persist(DATA_DIR / f"nhan_su_upload{ext}")  # xóa bản cũ trên GitHub
            (DATA_DIR / f"nhan_su_upload{Path(u4.name).suffix.lower()}").write_bytes(u4.getvalue())
            persist(DATA_DIR / f"nhan_su_upload{Path(u4.name).suffix.lower()}")
        except OSError:
            pass
    _sp = next((p for ext in (".xlsx", ".xls", ".csv") if (p := DATA_DIR / f"nhan_su_upload{ext}").exists()), None)
    staff = parse_staff(_sp.read_bytes(), _sp.name) if _sp else pd.DataFrame(columns=STAFF_COLS)
    staff_src = (f"file nạp lúc {pd.Timestamp(_sp.stat().st_mtime, unit='s', tz='UTC').tz_convert('Asia/Ho_Chi_Minh'):%d/%m %H:%M}"
                 if _sp is not None and not staff.empty else "")
    if staff.empty:
        staff = load_default_staff(staff_signature())
        staff_src = "nhan_su.csv trên GitHub" if len(staff) else ""
    FLAGS_OK = (not stores.empty) and bool((stores["Mystery"] == "Có").any())
    st.markdown(chip(f"DS cửa hàng: {len(stores)} shop ({'file đã nạp' if u3 and stores is not default_stores else store_src})"
                     if len(stores) else "⚠️ Thiếu danh sách cửa hàng",
                     "dark" if len(stores) else "warn"), unsafe_allow_html=True)
    st.markdown(chip(f"Danh sách nhân sự: {len(staff):,} người · {staff_src}" if len(staff) else "⚠️ Chưa có danh sách nhân sự (nhan_su.csv)",
                     "dark" if len(staff) else "warn"), unsafe_allow_html=True)
    if IS_ADMIN:
        _gk, _gt = gh_status()
        st.markdown(chip(_gt, _gk), unsafe_allow_html=True)
        _rm = _gh_state()["restore_msg"] if GH else ""
        if _rm:
            st.caption(_rm)
    if len(stores) and not FLAGS_OK:
        st.markdown(chip("⚠️ store_master.csv là bản cũ (thiếu cột Mystery/L2)", "warn"), unsafe_allow_html=True)

VIEW_TITLE = {"📌 LẦN 1": "Đợt audit Lần 1", "📌 LẦN 2": "Đợt audit Lần 2", "📊 CEO VIEW": "Tổng quan điều hành",
              "💰 LƯƠNG": "Tính lương Field Lead · dùng chung tài khoản và raw với dashboard"}
_p = "l2" if view == "📌 LẦN 2" else "l1"
_chips = []
if view == "💰 LƯƠNG":
    for _pp, _lb in (("l1", "L1"), ("l2", "L2")):
        _nm, _when = st.session_state.get(f"{_pp}_name"), st.session_state.get(f"{_pp}_saved")
        _chips.append(chip(f"Raw {_lb}: " + (f"{_when}" if _nm else "chưa có"), ""))
elif view != "📊 CEO VIEW":
    _nm, _when = st.session_state.get(f"{_p}_name"), st.session_state.get(f"{_p}_saved")
    _chips.append(chip(f"📄 {_nm}" + (f" · {_when}" if _when else "") if _nm else "Chưa nạp dữ liệu", ""))
if selected_leader != "Tất cả":
    _chips.append(chip(f"Lead: {selected_leader}", ""))
if AUTH_ON:
    _chips.append(chip(f"👤 {USER.get('display_name') or USER['email']} · {ROLE_LABEL[ROLE]}", ""))
_chips.append(chip(f"v{APP_VERSION}", ""))
st.markdown(
    f'<div class="hero"><div><div class="hero-title">{"CellphoneS Payroll · Tính lương" if MODE == "payroll" else "CellphoneS Audit Control Tower"}</div>'
    f'<div class="hero-sub">{VIEW_TITLE[view]}{"" if MODE == "payroll" else " · " + ("Trade CPS · Plus · Trả bài · QC" if view == "📌 LẦN 2" else "Trade CPS/DTV · Plus · Mystery · CAMPUS · Trả bài · QC")}</div></div>'
    f'<div class="chips">{"".join(_chips)}</div></div>', unsafe_allow_html=True)


def lead_filter(df):
    if selected_leader != "Tất cả" and df is not None and not df.empty and "Lead" in df.columns:
        return df[df["Lead"] == selected_leader]
    return df


# =====================================================================
# Tab renderers
# =====================================================================
def add_overdue(P):
    """Thêm ngày trả về (= Ngày update trong raw), số ngày chưa bổ sung và cờ quá hạn cho plan bị từ chối.
    Số ngày tính đến ngày dữ liệu = ngày update mới nhất trong file raw."""
    P = P.copy()
    upd = pd.to_datetime(P["Ngày update"], errors="coerce")
    ref = upd.max()
    ref = ref.normalize() if pd.notna(ref) else pd.Timestamp.now().normalize()
    P["Ngày trả về"] = upd.dt.normalize()
    ref_row = pd.to_datetime(P["_src_ref"], errors="coerce").dt.normalize().fillna(ref) if "_src_ref" in P.columns else ref
    P["Số ngày chưa bổ sung"] = (ref_row - P["Ngày trả về"]).dt.days.clip(lower=0).fillna(0).astype(int)
    P["Quá hạn"] = P["Bị từ chối"] & (P["Số ngày chưa bổ sung"] > OVERDUE_DAYS)
    P["Ngày dữ liệu"] = ref
    return P


def fmt_date(v):
    return v.strftime("%d/%m/%Y") if pd.notna(v) else ""


def overdue_table(over, e2m=None):
    """Bảng plan bị từ chối quá hạn bổ sung (dùng cho popup và file báo cáo khấu trừ phí dịch vụ)."""
    e2m = e2m or {}
    o = over.sort_values("Số ngày chưa bổ sung", ascending=False)
    return pd.DataFrame({
        "Lead": o["Lead"].values, "Mã cửa hàng": o["store"].values, "Nghiệp vụ": o["Nghiệp vụ"].values,
        "Hạng mục": o["Hạng mục"].values, "Tên plan": o["Tên Plan"].values,
        "Người thực hiện": o["Field name"].apply(clean_name).values,
        "Tài khoản": [e2m.get(norm(clean_name(x)), "") for x in o["Field name"]],
        "Ngày trả về (Ngày update)": [fmt_date(x) for x in o["Ngày trả về"]],
        "Số ngày chưa bổ sung": o["Số ngày chưa bổ sung"].astype(int).values,
        f"Quá hạn (> {OVERDUE_DAYS} ngày)": (o["Số ngày chưa bổ sung"].astype(int) - OVERDUE_DAYS).values,
        "Lý do từ chối": o["Ghi chú QC"].replace("", "Chưa có ghi chú QC").values})


def need_cols(df, spec):
    """Đảm bảo bảng có đủ cột (tránh KeyError khi dữ liệu cũ / thiếu cột)."""
    for c, default in spec.items():
        if c not in df.columns:
            df[c] = default
    return df


def safe(fn, *args, **kw):
    """Chạy một mục; nếu lỗi chỉ báo lỗi ở mục đó, không làm sập cả trang."""
    try:
        fn(*args, **kw)
    except Exception as e:  # noqa: BLE001
        st.error(f"Mục này đang gặp lỗi dữ liệu ({type(e).__name__}: {e}). Các mục khác vẫn dùng bình thường.")
        with st.expander("Chi tiết kỹ thuật (gửi cho người hỗ trợ)"):
            st.code(traceback.format_exc())


# =====================================================================
# Khoảng cách tối thiểu giữa Lần 1 và Lần 2 Field upload (Trade Audit, Trade Audit Plus)
# =====================================================================
GAP_VIOL, GAP_WAIT, GAP_READY, GAP_OK = "🚨 Chưa đủ khoảng cách", "⏳ Chưa đến ngày up Lần 2", "🟢 Đã có thể up Lần 2", "✅ Đủ khoảng cách"
GAP_NV = {"Trade": "Trade Audit", "Plus": "Trade Audit Plus"}


def _names(s):
    return ", ".join(sorted({clean_name(x) for x in s if clean_name(x)}))


def round_gap_df(min_days):
    """Mỗi dòng = cửa hàng × nghiệp vụ (Trade Audit / Trade Audit Plus):
    ngày Field up cuối cùng của Lần 1, ngày up sớm nhất của Lần 2 và số ngày cách nhau (theo cột 'Ngày thực hiện' trong raw).
    Lần 2 chưa up thì cho biết ngày sớm nhất được up."""
    Ps = {}
    for label, pre in (("Lần 1", "l1"), ("Lần 2", "l2")):
        b = st.session_state.get(f"{pre}_bytes")
        if b is None:
            continue
        P = compute_all(b, label, stores, DEFAULT_MAX, CAMPUS_KW, APP_VERSION)["P"]
        if P.empty:
            continue
        P = P[P["Nghiệp vụ"].isin(list(GAP_NV)) & P["Hệ thống"].isin(["CPS", "DTV"])].copy()
        P["th_date"] = pd.to_datetime(P["th_date"], errors="coerce").dt.normalize()
        Ps[label] = P[P["th_date"].notna()]
    cols = ["Lead", "Mã cửa hàng", "Nghiệp vụ", "Ngày up cuối Lần 1", "Ngày up đầu Lần 2", "Khoảng cách (ngày)", "Thiếu (ngày)",
            "Được up Lần 2 từ ngày", "Tình trạng", "Người thực hiện Lần 1", "Người thực hiện Lần 2", "Plan Lần 2 up quá sớm", "_names"]
    if "Lần 1" not in Ps or Ps["Lần 1"].empty:
        return pd.DataFrame(columns=cols)
    today = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()
    a = Ps["Lần 1"]
    g1 = a.groupby(["store", "Nghiệp vụ"]).agg(L1=("th_date", "max"), Lead=("Lead", "first"), w1=("Field name", _names))
    b2 = Ps.get("Lần 2", a.iloc[0:0])
    g2 = b2.groupby(["store", "Nghiệp vụ"]).agg(L2=("th_date", "min"), w2=("Field name", _names))
    m = g1.join(g2, how="left").reset_index()
    m["earliest"] = m["L1"] + pd.Timedelta(days=int(min_days))
    early = {}
    for (code, nv), g in b2.groupby(["store", "Nghiệp vụ"]):
        lim = m.loc[(m["store"] == code) & (m["Nghiệp vụ"] == nv), "earliest"]
        if len(lim):
            bad = g[g["th_date"] < lim.iloc[0]]
            early[(code, nv)] = "; ".join(f"{r['Tên Plan']} ({r['th_date']:%d/%m})" for _, r in bad.iterrows())
    gap = (m["L2"] - m["L1"]).dt.days
    st_ = np.select([m["L2"].notna() & (gap < min_days), m["L2"].notna(), m["earliest"] > today],
                    [GAP_VIOL, GAP_OK, GAP_WAIT], GAP_READY)
    out = pd.DataFrame({
        "Lead": m["Lead"], "Mã cửa hàng": m["store"], "Nghiệp vụ": m["Nghiệp vụ"].map(GAP_NV),
        "Ngày up cuối Lần 1": m["L1"].dt.strftime("%d/%m/%Y"), "Ngày up đầu Lần 2": m["L2"].dt.strftime("%d/%m/%Y").fillna("—"),
        "Khoảng cách (ngày)": gap.astype("Int64"), "Thiếu (ngày)": pd.Series(np.where(st_ == GAP_VIOL, int(min_days) - gap, np.nan)).astype("Int64"),
        "Được up Lần 2 từ ngày": m["earliest"].dt.strftime("%d/%m/%Y"), "Tình trạng": st_,
        "Người thực hiện Lần 1": m["w1"], "Người thực hiện Lần 2": m["w2"].fillna(""),
        "Plan Lần 2 up quá sớm": [early.get((c, n), "") for c, n in zip(m["store"], m["Nghiệp vụ"])],
        "_names": [{norm(x) for x in f"{p}, {q}".split(", ") if norm(x)} for p, q in zip(m["w1"], m["w2"].fillna(""))]})
    order = {GAP_VIOL: 0, GAP_READY: 1, GAP_WAIT: 2, GAP_OK: 3}
    return out.assign(_o=out["Tình trạng"].map(order)).sort_values(["_o", "Lead", "Mã cửa hàng"]).drop(columns="_o").reset_index(drop=True)


def gap_scope(df):
    """Mỗi người chỉ thấy phần của mình: Lead thấy team, Field thấy cửa hàng mình thực hiện."""
    if df is None or df.empty:
        return df
    if ROLE == "lead":
        return df[df["Lead"] == MY_LEAD]
    if ROLE == "field":
        return df[df["_names"].apply(lambda s: bool(s & MY_NAMES))]
    return lead_filter(df)


def gap_view(df):
    return df.drop(columns=[c for c in df.columns if c.startswith("_")])


def tab_gap(G, key):
    st.caption(f"Quy định: Trade Audit và Trade Audit Plus của cùng một cửa hàng, Lần 2 phải được Field upload sau Lần 1 "
               f"**ít nhất {GAP_DAYS} ngày** (tính theo cột 'Ngày thực hiện' trong raw: ngày up cuối Lần 1 → ngày up sớm nhất Lần 2).")
    if G is None or G.empty:
        st.info("Chưa có dữ liệu Lần 1 có ngày thực hiện (cột 'Ngày thực hiện' trong raw) để tính khoảng cách.")
        return
    if st.session_state.get("l2_bytes") is None:
        st.info("Chưa nạp raw Lần 2: bảng dưới cho biết từng cửa hàng được up Lần 2 từ ngày nào.")
    cnt = G["Tình trạng"].value_counts()
    cs = G.groupby("Tình trạng")["Mã cửa hàng"].nunique()
    cards = [kpi_card("Chưa đủ khoảng cách", f"{int(cs.get(GAP_VIOL, 0))} cửa hàng", f"Lần 2 up khi chưa đủ {GAP_DAYS} ngày", None, bad=bool(cnt.get(GAP_VIOL, 0))),
             kpi_card("Chưa đến ngày up Lần 2", f"{int(cs.get(GAP_WAIT, 0))} cửa hàng", "Field chưa được up Lần 2"),
             kpi_card("Đã có thể up Lần 2", f"{int(cs.get(GAP_READY, 0))} cửa hàng", "đủ ngày, Lần 2 chưa up"),
             kpi_card("Đủ khoảng cách", f"{int(cs.get(GAP_OK, 0))} cửa hàng", "Lần 2 đã up đúng quy định")]
    st.markdown('<div class="kpi-row compact">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    f1, f2, f3 = st.columns([2, 1, 2])
    flt = f1.multiselect("Tình trạng", [GAP_VIOL, GAP_READY, GAP_WAIT, GAP_OK], default=[x for x in [GAP_VIOL, GAP_READY, GAP_WAIT] if cnt.get(x, 0)],
                         key=f"gap_st_{key}")
    nv = f2.selectbox("Nghiệp vụ", ["Tất cả", "Trade Audit", "Trade Audit Plus"], key=f"gap_nv_{key}")
    q = f3.text_input("🔎 Mã cửa hàng / người thực hiện", key=f"gap_q_{key}")
    v = G[G["Tình trạng"].isin(flt)] if flt else G
    if nv != "Tất cả":
        v = v[v["Nghiệp vụ"] == nv]
    v = token_filter(v, ["Mã cửa hàng", "Người thực hiện Lần 1", "Người thực hiện Lần 2"], q)
    st.caption(f"{len(v)} / {len(G)} dòng (cửa hàng × nghiệp vụ)")
    show_df(gap_view(v), height=min(80 + 36 * len(v), 520),
            column_config={"Plan Lần 2 up quá sớm": st.column_config.TextColumn(width="large")})
    if len(v):
        dl_button(gap_view(v), "Khoang_cach_L1_L2", f"Khoang_cach_L1_L2_{stamp()}.xlsx", f"dl_gap_{key}")


def tab_overview(P, cps_m, dtv_m, my_m, ls, label, n_alert=0, n_low=0, n_over=0, n_unres=0, n_reset=0, n_gap=0):
    if n_gap:
        st.error(f"⏱️ Có {n_gap} cửa hàng có Lần 2 Field upload chưa đủ {GAP_DAYS} ngày sau Lần 1 (Trade Audit / Plus). "
                 "Bấm chuông 🔔 hoặc mở tab '⏱️ Khoảng cách L1–L2'.")
    if n_reset:
        st.error(f"🔑 Có {n_reset} người dùng đang chờ cấp mã kích hoạt / đặt lại mật khẩu. Mở tab '🔐 Tài khoản' (hoặc bấm chuông 🔔) để cấp mã.")
    if n_unres:
        st.error(f"🧭 Có {n_unres} cửa hàng chưa xác định rõ Lead. Mở tab '🧭 Phân luồng Lead' (hoặc bấm chuông 🔔) để gán đúng Lead, "
                 "tránh thiếu cửa hàng ở dashboard của Lead.")
    if n_over:
        st.error(f"⏰ Có {n_over} plan bị từ chối quá {OVERDUE_DAYS} ngày chưa bổ sung. Bấm chuông 🔔 hoặc mở tab '⚠️ Bị từ chối' để xem và follow.")
    if n_alert:
        st.error(f"🚨 Có {n_alert} bài Plus phỏng vấn SAI ĐỐI TƯỢNG. Bấm chuông 🔔 ở góc trên bên phải "
                 "hoặc mở tab 'Trả bài Plus' để xem chi tiết.")
    if n_low:
        st.warning(f"⚠️ Có {n_low} nhân viên phỏng vấn dưới {THR}% điểm cần follow, trả bài ở kỳ tiếp theo. "
                   "Bấm chuông 🔔 hoặc mở tab 'Trả bài Plus'.")
    l2 = label == "Lần 2"  # Lần 2 chỉ có Trade Audit (CPS) và Audit Plus
    plus = P[P["Nghiệp vụ"] == "Plus"]
    my_t = my_m[~my_m["Ngoài DS giao"]]
    cd, ct = int(cps_m["_done"].sum()), len(cps_m)
    dd, dt = int(dtv_m["_done"].sum()), len(dtv_m)
    md, mt = int(my_t["_done"].sum()), len(my_t)
    pdn, pt = int(plus["Hoàn thành"].sum()), len(plus)
    up_lead = upload_by_lead(P)
    sp_o = store_progress_df(P)
    sp_cps = sp_o[sp_o["Hệ thống"] == "CPS"] if not sp_o.empty else sp_o
    n_up_full = int((sp_cps["up_stt"] == "UP_FULL").sum()) if len(sp_cps) else 0
    pp_o = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & P["Hệ thống"].isin(["CPS", "DTV"])]
    _es = err_stats(P) if len(P) else {"Plan đã up": 0, "Từng bị QC trả về": 0, "Tỷ lệ sai sót %": np.nan}
    up_pl, ev_pl, err_o = _es["Plan đã up"], _es["Từng bị QC trả về"], _es["Tỷ lệ sai sót %"]
    cards = [kpi_card("CPS – Field đã up đủ", f"{n_up_full}/{len(sp_cps)}", "cửa hàng Field up đủ 4 hạng mục + Plus", pct(n_up_full, len(sp_cps))),
             kpi_card("CPS – QC đã duyệt đủ", f"{cd}/{ct}", "cửa hàng đạt đủ 4 hạng mục", pct(cd, ct))]
    if not l2:
        cards.append(kpi_card("DTV – đủ hạng mục", f"{dd}/{dt}", "cửa hàng có plan DTV trong raw đã hoàn thành", pct(dd, dt)) if dt
                     else kpi_card("DTV – đủ hạng mục", "0/0", "Raw đợt này không có plan DTV · không tính vào KPI tổng"))
    cards.append(kpi_card("Plus – plan hoàn thành", f"{pdn}/{pt}", "Field và QC đều đã xong", pct(pdn, pt)))
    if not l2:
        cards.append(kpi_card("Mystery – cửa hàng hoàn tất", f"{md}/{mt}", "trên tổng số cửa hàng được giao", pct(md, mt)))
    cards += [kpi_card("Tỷ lệ sai sót của Field", "—" if pd.isna(err_o) else f"{err_o:.1f}%", f"{ev_pl}/{up_pl} plan đã up từng bị QC trả về (tất cả nghiệp vụ)", None,
                       bad=bool(not pd.isna(err_o) and err_o >= 10)),
              kpi_card("Plan bị từ chối", int(P["Bị từ chối"].sum()), "cần chấm lại / bổ sung", None, bad=True),
              kpi_card("QC chưa chấm", int((P["_st"] == "WAIT_QC").sum()), "plan Field xong, chờ QC viên", None, bad=True)]
    st.markdown('<div class="kpi-row">' + "".join(cards) + "</div>", unsafe_allow_html=True)

    section("Tỷ lệ sai sót theo nghiệp vụ", "Tách riêng Trade Audit CPS, Trade Audit DTV, Trade Audit Plus, Mystery và CAMPUS để biết nghiệp vụ nào sai nhiều")
    render_error_analysis(lead_filter(P), f"ov_{label}")

    section("Scorecard theo Lead", "KPI = số cửa hàng Lead đang quản lý · Xanh ≥ 80% · Cam 50–80% · Đỏ < 50%")
    lead_cards(ls, "CPS" if l2 else "CPS + DTV + Mystery")
    if not up_lead.empty:
        section("Tiến độ upload của Field theo Lead",
                "Đã up = Field đã upload (plan bị QC trả về vẫn tính đã up) · Chưa up (0) = chưa up lần nào · Sai sót = plan từng bị QC trả về / plan đã up")
        show_df(up_lead, column_config=PCT_CFG(["% cửa hàng up đủ", "% plan đã up", "Tỷ lệ sai sót %"]))
    section("Bảng số liệu theo Lead")
    if l2:  # Lần 2: bỏ cột DTV / Mystery
        ls = ls.drop(columns=[c for c in ls.columns if c.startswith("DTV") or c.startswith("Mystery") or c in ("% DTV", "% Mystery")]).rename(
            columns={"% KPI tổng (CPS+DTV+Mystery)": "% KPI tổng (CPS)"})
        pcols = ["% CPS", "% Plus", "% KPI tổng (CPS)"]
        vv = ["CPS (cửa hàng)", "CPS hoàn thành"]
    else:
        pcols = ["% CPS", "% DTV", "% Mystery", "% Plus", "% KPI tổng (CPS+DTV+Mystery)"]
        vv = ["CPS (cửa hàng)", "CPS hoàn thành", "DTV (cửa hàng)", "DTV hoàn thành", "Mystery (giao)", "Mystery hoàn tất"]
    show_df(ls, column_config=PCT_CFG(pcols))
    if ls.empty:
        return
    a, b = st.columns(2)
    with a:
        long = ls.melt(id_vars="Lead", value_vars=vv, var_name="Chỉ tiêu", value_name="Số lượng")
        bar_chart(long, "Lead", "Số lượng", "Số cửa hàng được giao và đã hoàn thành", color="Chỉ tiêu")
    with b:
        long = ls.melt(id_vars="Lead", value_vars=pcols, var_name="Hạng mục", value_name="%")
        fig = px.bar(long, x="Lead", y="%", color="Hạng mục", barmode="group", title="Tỷ lệ hoàn thành theo Lead (%)")
        fig.update_traces(texttemplate="%{y:.0f}%", textangle=0, textposition="outside")
        show_chart(fig)
    a, b = st.columns(2)
    with a:
        cnt = P["_st"].map(STATUS_LABEL).value_counts()
        pie_chart(cnt.index.tolist(), cnt.values.tolist(), "Tình trạng của tất cả plan", STATUS_COLOR)
    with b:
        pie_chart(["CPS đủ 4 hạng mục", "CPS chưa đủ"], [cd, ct - cd], "Cửa hàng CPS: đủ / chưa đủ",
                  {"CPS đủ 4 hạng mục": "#12b76a", "CPS chưa đủ": "#f04438"})


def tab_trade(M, items, system, key, n_plans, label):
    if n_plans == 0:
        st.warning(f"Chưa có plan Trade nào của {system} trong dữ liệu {label}. "
                   "Hãy xem mục 'Kiểm tra dữ liệu' (cột Chấm, Hệ thống, Hạng mục).")
    M = text_filter(lead_filter(M), ["Mã cửa hàng", "Địa chỉ cửa hàng", "Lead"], search)
    if M.empty:
        if system == "DTV" and n_plans == 0:
            st.info("DTV = 0/0: file raw của đợt này không có plan DTV nên không tính cửa hàng DTV vào tỷ lệ hoàn thành chung của các team.")
            return
        why = "Lead đang chọn không quản lý cửa hàng này" if selected_leader != "Tất cả" else \
            f"danh sách cửa hàng chưa có shop {system}"
        st.info(f"Không có cửa hàng {system} để hiển thị ({why}).")
        return
    done, tot = int(M["_done"].sum()), len(M)
    c = st.columns(3)
    c[0].metric(f"Tổng số cửa hàng {system}", tot)
    c[1].metric("Đã đủ hạng mục", f"{done}  ({pct(done, tot):.0f}%)")
    c[2].metric("Chưa đủ hạng mục", tot - done)

    a, b, c3 = st.columns([5, 6, 4])
    with a:
        g = M.groupby("Lead").agg(**{"Đã đủ": ("_done", "sum"), "Tổng": ("_done", "size")}).reset_index()
        g["Chưa đủ"] = g["Tổng"] - g["Đã đủ"]
        bar_chart(g, "Lead", ["Đã đủ", "Chưa đủ"], f"Cửa hàng {system} theo Lead", barmode="stack")
    with b:
        long = pd.concat([M[it].value_counts().rename_axis("Tình trạng").reset_index(name="Số lượng")
                          .assign(**{"Hạng mục": it}) for it in items])
        bar_chart(long, "Hạng mục", "Số lượng", "Tình trạng từng hạng mục", barmode="stack",
                  color="Tình trạng", color_discrete_map=STATUS_COLOR)
    with c3:
        pie_chart(["Đã đủ", "Chưa đủ"], [done, tot - done], f"{system}: đủ / chưa đủ",
                  {"Đã đủ": "#12b76a", "Chưa đủ": "#f04438"})

    section(f"Cửa hàng {system} chưa đủ hạng mục", "Liệt kê hạng mục còn thiếu và lý do (theo ghi chú QC)")
    inc = M[~M["_done"]].sort_values(["Lead", "Mã cửa hàng"])
    cols = ["Lead", "Mã cửa hàng", "Địa chỉ cửa hàng"] + items + ["Số HM đạt", "Thiếu hạng mục", "Ghi chú"]
    if inc.empty:
        st.success("Tất cả cửa hàng đã hoàn thành đủ hạng mục.")
    else:
        show_df(inc[cols], height=520, column_config={"Ghi chú": st.column_config.TextColumn("Ghi chú", width="large")})
        dl_button(inc[cols], f"{system}_chua_du", f"{system}_chua_du_hang_muc.xlsx", f"dl_{key}")
    with st.expander(f"Xem tất cả cửa hàng {system}"):
        show_df(M[cols], height=500)


def tab_plus(P):
    t = lead_filter(P[P["Nghiệp vụ"] == "Plus"])
    t = text_filter(t, ["store", "Tên Plan", "Lead"], search)
    if t.empty:
        st.info("Chưa có plan Plus nào theo bộ lọc hiện tại.")
        return
    rows = []
    for it in PLUS_ITEMS + sorted(set(t["Hạng mục"]) - set(PLUS_ITEMS)):
        g = t[t["Hạng mục"] == it]
        if g.empty and it not in PLUS_ITEMS:
            continue
        rows.append({"Hạng mục": it, "Tổng plan": len(g), "Field đã up": int(g["Field done"].sum()),
                     "QC duyệt xong": int(g["QC done"].sum()), "Hoàn thành (Field + QC)": int(g["Hoàn thành"].sum()),
                     "Chờ QC": int((g["_st"] == "WAIT_QC").sum()), "Bị từ chối": int(g["Bị từ chối"].sum())})
    s = pd.DataFrame(rows)
    c = st.columns(4)
    c[0].metric("Tổng số plan Plus", len(t))
    c[1].metric("Field đã up", int(t["Field done"].sum()))
    c[2].metric("QC đã duyệt xong", int(t["QC done"].sum()))
    c[3].metric("Bị từ chối", int(t["Bị từ chối"].sum()))
    section("Tiến độ Plus 1 → Plus 5")
    show_df(s)
    a, b = st.columns(2)
    with a:
        bar_chart(s, "Hạng mục", ["Field đã up", "QC duyệt xong", "Hoàn thành (Field + QC)", "Bị từ chối"],
                  "Tiến độ từng Plus")
    with b:
        cnt = t["_st"].map(STATUS_LABEL).value_counts()
        pie_chart(cnt.index.tolist(), cnt.values.tolist(), "Tình trạng plan Plus", STATUS_COLOR)
    g = t.groupby("Lead").agg(**{"Tổng plan": ("Tên Plan", "size"), "Hoàn thành": ("Hoàn thành", "sum"),
                                 "Bị từ chối": ("Bị từ chối", "sum")}).reset_index()
    bar_chart(g, "Lead", ["Tổng plan", "Hoàn thành", "Bị từ chối"], "Plus theo Lead")
    section("Plan Plus bị từ chối và lý do")
    rej = t[t["Bị từ chối"]][["Lead", "store", "Hạng mục", "Tên Plan", "Ghi chú QC"]] \
        .rename(columns={"store": "Mã cửa hàng", "Tên Plan": "Tên plan", "Ghi chú QC": "Lý do từ chối"})
    if rej.empty:
        st.success("Không có plan Plus nào bị từ chối.")
    else:
        show_df(rej, height=400, column_config={"Lý do từ chối": st.column_config.TextColumn(width="large")})


def tab_mystery(M, P, sheets, mys_src=""):
    if "Mystery Audit" not in sheets:
        st.warning("Raw data không có sheet Mystery (tên sheet cần chứa chữ 'Mystery'). "
                   f"Các sheet đọc được: {', '.join(sheets) or 'không có'}.")
        return
    if mys_src:
        st.info(f"Dữ liệu Mystery lấy từ file {mys_src} (file của đợt này không có sheet Mystery). Mystery không theo đợt, nên số liệu là của lần xuất gần nhất có sheet này.")
    if not FLAGS_OK:
        st.warning("File store_master.csv đang thiếu cột Mystery nên chưa biết đâu là 127 cửa hàng được giao. "
                   "Tạm tính mọi cửa hàng có plan Mystery là cửa hàng được giao. "
                   "Hãy upload store_master.csv bản mới lên GitHub để tính đúng.")
    M = text_filter(lead_filter(M), ["Mã cửa hàng", "Địa chỉ cửa hàng", "Lead"], search)
    tgt = M[~M["Ngoài DS giao"]]
    if tgt.empty:
        st.info("Không có cửa hàng Mystery nào theo bộ lọc hiện tại.")
        return
    done = int(tgt["_done"].sum())
    stt = tgt["Trạng thái"].value_counts()
    c = st.columns(4)
    c[0].metric("Cửa hàng được giao", len(tgt))
    c[1].metric("Đã hoàn tất", f"{done}  ({pct(done, len(tgt)):.0f}%)")
    c[2].metric("Có plan bị từ chối", int(stt.get("❌ Có plan bị từ chối", 0)))
    c[3].metric("Chưa có plan", int(stt.get("— Chưa có plan", 0)))
    a, b = st.columns(2)
    with a:
        g = tgt.groupby("Lead").agg(**{"Giao": ("_done", "size"), "Hoàn tất": ("_done", "sum")}).reset_index()
        bar_chart(g, "Lead", ["Giao", "Hoàn tất"], "Mystery theo Lead")
    with b:
        pie_chart(stt.index.tolist(), stt.values.tolist(), "Tình trạng cửa hàng Mystery",
                  {"✅ Hoàn tất": "#12b76a", "🕓 Đang thực hiện": "#f79009",
                   "❌ Có plan bị từ chối": "#f04438", "— Chưa có plan": "#d0d5dd"})
    section("Cửa hàng Mystery chưa hoàn tất", "Kèm lý do: plan bị từ chối (theo QC note), đang thực hiện hoặc chưa có plan")
    cols = ["Lead", "Mã cửa hàng", "Địa chỉ cửa hàng", "Số plan", "Plan hoàn thành", "Plan bị từ chối", "Trạng thái", "Ghi chú"]
    inc = tgt[~tgt["_done"]].sort_values(["Lead", "Mã cửa hàng"])
    show_df(inc[cols], height=480, column_config={"Ghi chú": st.column_config.TextColumn(width="large")})
    if not inc.empty:
        dl_button(inc[cols], "Mystery_chua_xong", "Mystery_chua_hoan_tat.xlsx", "dl_my")
    extra = M[M["Ngoài DS giao"]]
    if not extra.empty:
        st.warning(f"Có {len(extra)} cửa hàng có plan Mystery nhưng không nằm trong danh sách được giao.")
    mp = lead_filter(P[P["Nghiệp vụ"] == "Mystery"])
    if not mp.empty:
        section("Kịch bản Mystery theo Lead")
        g = mp.groupby(["Lead", "Hạng mục"]).agg(**{"Tổng plan": ("Tên Plan", "size"),
                                                   "Hoàn thành": ("Hoàn thành", "sum")}).reset_index()
        show_df(g)
        bar_chart(g, "Lead", "Tổng plan", "Cơ cấu kịch bản Mystery", barmode="stack", color="Hạng mục")


def tab_campus(C, P):
    C = lead_filter(C)
    if C.empty:
        st.info("Chưa tìm thấy cơ sở CAMPUS nào trong dữ liệu.")
        st.caption(f"App nhận diện CAMPUS khi từ khóa '{CAMPUS_KW}' xuất hiện trong Mã cửa hàng, Hệ thống hoặc Tên plan. "
                   "Nếu mã CAMPUS của bạn viết khác, đổi từ khóa ở Thiết lập (thanh bên trái).")
        with st.expander("Giá trị 'Hệ thống' và mẫu mã cửa hàng trong dữ liệu"):
            show_df(P.groupby("Hệ thống").agg(**{"Số plan": ("Tên Plan", "size"),
                                                 "Mã cửa hàng mẫu": ("store", lambda s: ", ".join(sorted(set(s))[:3]))}).reset_index())
        return
    done = int(C["_done"].sum())
    c = st.columns(3)
    c[0].metric("Số cơ sở CAMPUS", len(C))
    c[1].metric("Đã hoàn thành hết", done)
    c[2].metric("Chưa xong / bị từ chối", len(C) - done)
    cols = ["Lead", "Mã cửa hàng", "Số plan", "Plan hoàn thành", "Plan bị từ chối", "Trạng thái", "Ghi chú"]
    show_df(C[cols], height=420, column_config={"Ghi chú": st.column_config.TextColumn(width="large")})
    cnt = C["Trạng thái"].value_counts()
    pie_chart(cnt.index.tolist(), cnt.values.tolist(), "Tình trạng các cơ sở CAMPUS")


def tab_interviews(IV):
    st.caption(f"Kết quả chấm của từng nhân viên theo dữ liệu Field/QC hiện tại. "
               f"Dưới {THR}% điểm tối đa thì phải trả bài lại ở đợt 2 và được follow.")
    if IV.empty:
        st.info("Chưa có dữ liệu trả bài (cần sheet Trade Audit Plus có dòng mã câu hỏi TT1).")
        return
    d = need_cols(IV.copy(), {"field_done": False, "plus_item": "Plus ?", "qc_status": "NONE", "Lead": "Chưa gán",
                              "field_name": "", "employee_id": "", "store_code": "", "pct": np.nan,
                              "score": np.nan, "max_score": np.nan, "Sai đối tượng": False,
                              "Kiểm tra đối tượng": "Chưa kiểm tra", "Vị trí (nhân sự)": "", "Trạng thái làm việc": ""})
    d["Kết luận"] = d["pct"].apply(lambda v: eval_pct(v, THR))
    d = text_filter(lead_filter(d), ["employee_name", "employee_id", "store_code", "plan_name"], search)
    if d.empty:
        st.info("Không có bài nào theo bộ lọc hiện tại.")
        return
    low = d[d["Kết luận"].str.startswith("CHƯA ĐẠT")]
    ok = d[d["Kết luận"].eq("ĐẠT")]
    nos = d[d["Kết luận"].eq("CHƯA CÓ ĐIỂM")]
    wrong = d[d["Sai đối tượng"].astype(bool)]
    c = st.columns(6)
    c[0].metric("Số bài đã chấm", len(d))
    c[1].metric(f"Đạt (≥ {THR}%)", len(ok))
    c[2].metric(f"Chưa đạt (< {THR}%)", len(low))
    c[3].metric("Chưa có điểm", len(nos))
    c[4].metric("Field chưa xong", int((~d["field_done"].astype(bool)).sum()))
    c[5].metric("🚨 Sai đối tượng", len(wrong))
    if len(wrong):
        st.error(f"🚨 Có {len(wrong)} bài Plus phỏng vấn SAI ĐỐI TƯỢNG (MSNV không thuộc nhân viên bán hàng, "
                 "trưởng/quản lý cửa hàng, trợ lý cửa hàng hoặc vị trí AIO theo danh sách nhân sự).")
        wt = alert_table(wrong)
        show_df(wt, height=300)
        dl_button(wt, "Sai_doi_tuong", "Bai_Plus_sai_doi_tuong.xlsx", "dl_wrong_tab")
    elif d["Kiểm tra đối tượng"].eq("Chưa kiểm tra").all():
        st.warning("Chưa kiểm tra được đối tượng phỏng vấn vì chưa có danh sách nhân sự (nhan_su.csv).")
    if "Kiểm tra tên – MSNV" in d.columns:
        nb, npart = d[d["Lệch tên/MSNV"].astype(bool)], d[d["Kiểm tra tên – MSNV"].eq(NAME_PART)]
        section("Kiểm tra tên và MSNV theo danh sách tra cứu nhân sự",
                "So tên nhân viên ghi trong bài Plus với tên của MSNV đó trong danh sách nhân sự (không phân biệt dấu, hoa thường)")
        if d["Kiểm tra tên – MSNV"].eq("Danh sách nhân sự chưa có cột họ tên").all():
            st.warning("File danh sách nhân sự đang dùng chưa có cột họ tên nên chưa so được tên. Nạp file tra cứu nhân sự có cột "
                       "'Họ và tên' ở mục ⚙️ Thiết lập.")
        elif len(nb) or len(npart):
            if len(nb):
                st.error(f"🪪 {len(nb)} bài có tên KHÔNG khớp MSNV: có thể Field điền sai MSNV hoặc sai tên. Cột 'MSNV gợi ý theo tên' "
                         "cho biết MSNV đúng nếu tìm thấy tên trong danh sách.")
            if len(npart):
                st.caption(f"⚠️ {len(npart)} bài ghi tên thiếu / khác một phần (ví dụ thiếu họ) nhưng cùng tên gọi: nên kiểm tra thêm.")
            nt = name_table(pd.concat([nb, npart]))
            show_df(nt, height=min(80 + 36 * len(nt), 360))
            dl_button(nt, "Ten_vs_MSNV", f"Plus_kiem_tra_ten_MSNV_{stamp()}.xlsx", "dl_name_tab")
        else:
            st.success("Tên nhân viên trong các bài Plus đều khớp với MSNV theo danh sách nhân sự.")

    kq = np.where(d["Kết luận"].eq("ĐẠT"), "Đạt",
                  np.where(d["Kết luận"].str.startswith("CHƯA ĐẠT"), f"Chưa đạt (<{THR}%)", "Chưa có điểm"))
    cmap = {"Đạt": "#12b76a", f"Chưa đạt (<{THR}%)": "#f04438", "Chưa có điểm": "#98a2b3"}
    a, b = st.columns(2)
    with a:
        g = d.assign(KQ=kq).groupby(["Lead", "KQ"]).size().reset_index(name="Số bài")
        bar_chart(g, "Lead", "Số bài", "Kết quả trả bài theo Lead", barmode="stack", color="KQ", color_discrete_map=cmap)
    with b:
        pie_chart(["Đạt", f"Chưa đạt (<{THR}%)", "Chưa có điểm"], [len(ok), len(low), len(nos)],
                  "Tỷ lệ đạt / chưa đạt", cmap)
    g = d.assign(KQ=kq).groupby(["plus_item", "KQ"]).size().reset_index(name="Số bài") \
        .rename(columns={"plus_item": "Plus"})
    bar_chart(g, "Plus", "Số bài", "Kết quả theo Plus 1 → 5", barmode="stack", color="KQ", color_discrete_map=cmap)

    def fmt(x):
        y = pd.DataFrame({
            "Lead": x["Lead"], "Nhân viên": x["employee_name"], "MSNV": x["employee_id"],
            "Mã cửa hàng": x["store_code"], "Plus": x["plus_item"],
            "Vị trí": x["Vị trí (nhân sự)"], "Đối tượng": x["Kiểm tra đối tượng"], "Điểm": x["score"],
            "Điểm tối đa": x["max_score"], "% điểm": x["pct"],
            "Trạng thái Field": np.where(x["field_done"].astype(bool), "Đã xong", "Chưa xong"),
            "Trạng thái QC": x["qc_status"].map(QC_LABEL).fillna("Khác"),
            "Người chấm (Field)": x["field_name"], "Kết luận": x["Kết luận"]})
        return y

    section(f"Nhân sự chưa đạt (< {THR}%) – cần trả bài đợt 2 và follow")
    lt = fmt(low.sort_values("pct"))
    show_df(lt, height=460, column_config={"% điểm": st.column_config.NumberColumn(format="%.1f%%")})
    if not lt.empty:
        dl_button(lt, "Chua_dat_tra_bai_dot2", "Nhan_su_chua_dat_tra_bai_dot2.xlsx", "dl_low")
    with st.expander("Xem tất cả bài đã chấm"):
        allv = fmt(d.sort_values("pct"))
        show_df(allv, height=460, column_config={"% điểm": st.column_config.NumberColumn(format="%.1f%%")})
        dl_button(allv, "Tat_ca_bai_Plus", "Tat_ca_bai_Plus_hien_tai.xlsx", "dl_all_iv")


def raw_plan_viewer(P, file_bytes):
    plans = P.loc[P["Bị từ chối"], "Tên Plan"].tolist()
    if not plans:
        return
    with st.expander("🔍 Xem dòng gốc trong file raw của một plan bị từ chối (để kiểm tra ghi chú QC)"):
        pick = st.selectbox("Chọn plan", plans, key="raw_plan_pick")
        shown = False
        for name, df in load_report(file_bytes, APP_VERSION).items():
            if "Tên Plan" not in df.columns:
                continue
            sub = df[df["Tên Plan"].astype(str).str.strip() == pick]
            if len(sub):
                shown = True
                st.caption(f"Sheet {name}: {len(sub)} dòng · cột ghi chú đọc được: "
                           + (", ".join(c for c in sub.columns if c == "QC note" or is_note_col(c)) or "không có"))
                show_df(sub.head(60), height=300)
        if not shown:
            st.info("Không tìm thấy dòng nào của plan này trong file raw.")


def tab_reject(P, file_bytes=None, file_info=""):
    r = text_filter(lead_filter(P[P["Bị từ chối"]]), ["store", "Tên Plan", "Lead"], search)
    if r.empty:
        st.success("Không có plan nào bị từ chối hoặc yêu cầu bổ sung.")
        return
    ref = P["Ngày dữ liệu"].iloc[0] if "Ngày dữ liệu" in P.columns and len(P) else pd.NaT
    n_no = int(r["Ghi chú QC"].eq("").sum())
    over = r[r["Quá hạn"]]
    c = st.columns(4)
    c[0].metric("Plan bị từ chối / yêu cầu bổ sung", len(r))
    c[1].metric(f"⏰ Quá hạn bổ sung (> {OVERDUE_DAYS} ngày)", len(over))
    c[2].metric("Đã có ghi chú QC", len(r) - n_no)
    c[3].metric("Chưa có ghi chú trong file raw", n_no)
    st.caption(f"Ngày trả về = cột 'Ngày update' trong file raw. Số ngày chưa bổ sung tính đến {fmt_date(ref)} (ngày cập nhật mới nhất của file raw). "
               f"Plan chưa bổ sung sau hơn {OVERDUE_DAYS} ngày bị báo quá hạn tới Field, Lead và Quản trị.")
    if len(over):
        section(f"⏰ Quá hạn bổ sung (> {OVERDUE_DAYS} ngày)", "Danh sách dùng để follow và làm căn cứ khấu trừ phí dịch vụ")
        e2m = name_email_map() if AUTH_ON else {}
        ot = overdue_table(over, e2m)
        st.error(f"{len(over)} plan bị từ chối quá {OVERDUE_DAYS} ngày vẫn chưa bổ sung.")
        show_df(ot, height=min(80 + 36 * len(ot), 360), column_config={"Lý do từ chối": st.column_config.TextColumn(width="large")})
        dl_button(ot, "Qua_han_bo_sung", f"Plan_qua_han_bo_sung_{stamp()}.xlsx", "dl_over_tab")
    if n_no:
        st.info(f"{n_no} plan chưa có ghi chú trong file raw đang dùng ({file_info or 'file đã nạp'}). "
                "Nếu trên hệ thống QC đã ghi chú, rất có thể file được xuất TRƯỚC khi QC ghi — hãy xuất lại và nạp file mới. "
                "Còn nếu file mới vẫn thiếu, mở mục 'Xem dòng gốc' bên dưới để xem ghi chú nằm ở cột nào.")
    a, b = st.columns(2)
    with a:
        bar_chart(r.groupby("Nghiệp vụ").size().reset_index(name="Số plan"), "Nghiệp vụ", "Số plan",
                  "Plan bị từ chối theo nghiệp vụ")
    with b:
        bar_chart(r.groupby("Lead").size().reset_index(name="Số plan"), "Lead", "Số plan", "Plan bị từ chối theo Lead")
    rr = r.sort_values(["Quá hạn", "Số ngày chưa bổ sung"], ascending=[False, False])
    out = pd.DataFrame({"Nghiệp vụ": rr["Nghiệp vụ"], "Lead": rr["Lead"], "Mã cửa hàng": rr["store"],
                        "Hạng mục": rr["Hạng mục"], "Tên plan": rr["Tên Plan"],
                        "Người thực hiện": rr["Field name"].apply(clean_name),
                        "Trạng thái QC": rr["QC"].map(QC_LABEL).fillna("Khác"),
                        "Ngày trả về (Ngày update)": rr["Ngày trả về"].map(fmt_date),
                        "Số ngày chưa bổ sung": rr["Số ngày chưa bổ sung"].astype(int),
                        "Quá hạn": np.where(rr["Quá hạn"], "⏰ Quá hạn", ""),
                        "Lý do": rr["Ghi chú QC"].replace("", "Chưa có ghi chú QC trong file raw")})
    section("Danh sách plan bị từ chối / yêu cầu bổ sung")
    show_df(out, height=520, column_config={"Lý do": st.column_config.TextColumn(width="large")})
    dl_button(out, "Plan_bi_tu_choi", "Plan_bi_tu_choi.xlsx", "dl_rej")
    if file_bytes is not None:
        raw_plan_viewer(P, file_bytes)


def tab_validation(P, bundle, label):
    sheets = bundle["sheets"]
    n_flag = int((stores["Mystery"] == "Có").sum()) if not stores.empty else 0
    n_l2 = int((stores["L2"] == "Có").sum()) if not stores.empty else 0
    checks = [("Sheet Trade Audit", "Có" if "Trade Audit" in sheets else "THIẾU"),
              ("Sheet Trade Audit Plus", "Có" if "Trade Audit Plus" in sheets else "THIẾU"),
              ("Sheet Mystery Audit", "Không áp dụng (Lần 2)" if label == "Lần 2" else ("Có" if "Mystery Audit" in sheets else "THIẾU")),
              ("Các giá trị cột Chấm trong file", ", ".join(bundle["rounds"]) or "không có"),
              ("Số cửa hàng trong danh sách (store_master.csv)", len(stores)),
              ("Số cửa hàng được gắn cờ Mystery (cần = 127)", n_flag if n_flag else "THIẾU – cần upload store_master.csv bản mới"),
              ("Số cửa hàng trong danh sách Lần 2 của Excel (= 179; cửa hàng nào có plan Lần 2 trong raw vẫn được hiện thêm)", n_l2 if n_l2 else "THIẾU – cần upload store_master.csv bản mới"),
              ("Số nhân sự trong danh sách nhân sự", len(staff) if len(staff) else "THIẾU – cần file nhan_su.csv"),
              ("Số nhân sự có họ tên (để so tên – MSNV bài Plus)", int(staff["name"].astype(str).str.strip().ne("").sum())
               if "name" in staff.columns and len(staff) else "THIẾU – file nhân sự chưa có cột họ tên"),
              ("Số bài Plus tên không khớp MSNV", int(bundle["IV"]["Lệch tên/MSNV"].sum()) if "Lệch tên/MSNV" in bundle["IV"].columns else "Chưa kiểm tra"),
              ("Số bài Plus sai đối tượng", int(bundle["IV"]["Sai đối tượng"].sum())
               if "Sai đối tượng" in bundle["IV"].columns else "Chưa kiểm tra"),
              ("Plan chưa nhận diện được hạng mục", int(P["Hạng mục"].isin(["Trade khác", "Plus ?"]).sum())),
              ("Plan có trạng thái QC không nhận diện được", int(P["QC"].eq("UNKNOWN").sum())),
              ("Cửa hàng có trong raw nhưng không có trong danh sách (không tính CAMPUS)",
               len([c for c in set(P["store"]) - set(stores["Mã cửa hàng"]) if (norm(CAMPUS_KW).upper() or "CAMPUS") not in c]))]
    note_rows = []
    if bundle.get("fb") is not None:
        for sh, df in load_report(bundle["fb"], APP_VERSION).items():
            for c in df.columns:
                if c == "QC note" or is_note_col(c):
                    note_rows.append({"Sheet": sh, "Cột ghi chú": c,
                                      "Số dòng có nội dung": int((df[c].notna() & df[c].astype(str).str.strip().ne("")).sum()),
                                      "Dùng làm": "Ghi chú QC (ưu tiên)" if c == "QC note" else "Dự phòng khi 'QC note' trống"})
    section("Kiểm tra nguồn dữ liệu")
    show_df(pd.DataFrame(checks, columns=["Nội dung kiểm tra", "Kết quả"]).astype(str))
    if note_rows:
        section("Cột ghi chú đọc được từ file raw", "Nếu thiếu cột chứa ghi chú QC của bạn, gửi tên cột đó cho người hỗ trợ")
        show_df(pd.DataFrame(note_rows))
    else:
        st.warning("Không tìm thấy cột ghi chú nào (QC note / Ghi chú / Note…) trong file raw.")
    section("Số plan theo nghiệp vụ, hệ thống và hạng mục", "Dùng để phát hiện hạng mục bị nhận diện sai")
    show_df(P.groupby(["Nghiệp vụ", "Hệ thống", "Hạng mục"]).size().reset_index(name="Số plan"))
    if not stores.empty:
        diff = P[(P["lead_raw"] != "") & (P["Lead"] != P["lead_raw"]) & P["store"].isin(stores["Mã cửa hàng"])]
        if not diff.empty:
            section("Cửa hàng có Lead trong raw khác danh sách", "App đang dùng Lead theo danh sách cửa hàng")
            show_df(diff.drop_duplicates("store")[["store", "lead_raw", "Lead"]]
                    .rename(columns={"store": "Mã cửa hàng", "lead_raw": "Lead trong raw", "Lead": "Lead theo danh sách"}))
    # Cửa hàng nghi gán sai Lead: tất cả người thực hiện đều thuộc team của một Lead khác
    ud = load_users(users_signature())
    name_lead = {}
    for _, r_ in ud[ud["role"] == "field"].iterrows():
        for n_ in str(r_["field_names"]).split("|"):
            if norm(n_):
                name_lead.setdefault(norm(n_), set()).add(r_["lead"])
    sus = []
    pt = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & P["Hệ thống"].isin(["CPS", "DTV"])]
    for code_, g_ in pt.groupby("store"):
        lds = set()
        for n_ in g_["Field name"].fillna("").map(norm):
            lds |= name_lead.get(n_, set())
        lds.discard("")
        ml = g_["Lead"].iloc[0]
        if lds and ml not in lds:
            sus.append({"Mã cửa hàng": code_, "Lead trong danh sách cửa hàng": ml, "Lead của người thực hiện": ", ".join(sorted(lds)),
                        "Người thực hiện": ", ".join(sorted({clean_name(x) for x in g_["Field name"] if clean_name(x)}))})
    section("Cửa hàng nghi gán sai Lead", "Người thực hiện thuộc team một Lead khác với Lead đang gán cho cửa hàng trong store_master.csv")
    if sus:
        st.warning(f"{len(sus)} cửa hàng nghi gán sai Lead: cửa hàng có thể đang nằm ở dashboard của Lead khác. "
                   "Kiểm tra rồi sửa cột Lead trong store_master.csv (hoặc báo người hỗ trợ).")
        show_df(pd.DataFrame(sus))
    else:
        st.success("Không phát hiện cửa hàng nào gán lệch Lead so với team người thực hiện.")
    miss = sorted(set(P["store"]) - set(stores["Mã cửa hàng"]))
    camp = [c for c in miss if (norm(CAMPUS_KW).upper() or "CAMPUS") in c]
    other = [c for c in miss if c not in camp]
    if camp:
        st.info(f"{len(camp)} mã CAMPUS nằm ngoài danh sách cửa hàng (bình thường): " + ", ".join(camp))
    if other:
        st.warning(f"{len(other)} mã cửa hàng có trong raw nhưng chưa có trong danh sách cửa hàng "
                   "(Lead sẽ lấy theo raw). Nếu gần như toàn bộ mã đều bị báo, danh sách cửa hàng chưa được nạp.")
        with st.expander("Xem các mã này"):
            st.write(", ".join(other))


def clean_name(v):
    return "" if pd.isna(v) else str(v).strip()


def token_filter(df, cols, q):
    """Tìm nhiều từ khóa một lúc (ví dụ dán nhiều mã cửa hàng, cách nhau bằng dấu phẩy / khoảng trắng / xuống dòng)."""
    toks = [norm(t) for t in re.split(r"[,;\s]+", str(q or "")) if norm(t)]
    if not toks or df is None or df.empty:
        return df
    hay = pd.Series("", index=df.index)
    for c in cols:
        hay = hay + " " + df[c].fillna("").astype(str).apply(norm)
    return df[hay.str.contains("|".join(re.escape(t) for t in toks), regex=True)]


FOLLOW_COLS = ["STT", "Mã cửa hàng", "Địa chỉ cửa hàng", "Lead", "Nghiệp vụ", "Hạng mục", "Tên plan", "Người thực hiện",
               "Tài khoản", "Tình trạng", "Lý do QC", "Ngày trả về (Ngày update)", "Số ngày chưa bổ sung", "Trạng thái yêu cầu",
               "Nội dung yêu cầu", "Ngày gửi", "Phản hồi của Field", "Ngày bổ sung"]


def followup_df(sub, reqs, e2m):
    """File theo dõi bổ sung: mỗi plan một dòng, kèm trạng thái yêu cầu mới nhất đã gửi."""
    last = {r["plan"]: r for r in reqs}  # yêu cầu mới nhất của từng plan
    rows = []
    for i, (_, r) in enumerate(sub.iterrows(), 1):
        q = last.get(r["Tên Plan"], {})
        who = clean_name(r["Field name"])
        rows.append({"STT": i, "Mã cửa hàng": r["store"], "Địa chỉ cửa hàng": r.get("Địa chỉ", ""), "Lead": r["Lead"],
                     "Nghiệp vụ": r["Nghiệp vụ"], "Hạng mục": r["Hạng mục"], "Tên plan": r["Tên Plan"],
                     "Người thực hiện": who, "Tài khoản": e2m.get(norm(who), ""),
                     "Tình trạng": STATUS_LABEL.get(r["_st"], r["_st"]),
                     "Lý do QC": r["Ghi chú QC"] or "Chưa có ghi chú QC",
                     "Ngày trả về (Ngày update)": fmt_date(r.get("Ngày trả về")) if r["Bị từ chối"] else "",
                     "Số ngày chưa bổ sung": int(r.get("Số ngày chưa bổ sung", 0)) if r["Bị từ chối"] else "",
                     "Trạng thái yêu cầu": q.get("status", "Chưa gửi"), "Nội dung yêu cầu": q.get("message", ""),
                     "Ngày gửi": q.get("created", ""), "Phản hồi của Field": q.get("field_reply", ""),
                     "Ngày bổ sung": q.get("done_at", "")})
    return pd.DataFrame(rows, columns=FOLLOW_COLS)


def followup_by_person(fu):
    if fu.empty:
        return pd.DataFrame(columns=["Người thực hiện", "Tài khoản", "Số plan", "Số cửa hàng", "Đã gửi yêu cầu", "Chưa gửi yêu cầu"])
    d = fu.assign(_who=fu["Người thực hiện"].replace("", "(chưa có người thực hiện)"))
    g = d.groupby("_who").agg(**{"Tài khoản": ("Tài khoản", "first"), "Số plan": ("Tên plan", "size"),
                                 "Số cửa hàng": ("Mã cửa hàng", "nunique"),
                                 "Đã gửi yêu cầu": ("Trạng thái yêu cầu", lambda s: int((s != "Chưa gửi").sum())),
                                 "Chưa gửi yêu cầu": ("Trạng thái yêu cầu", lambda s: int((s == "Chưa gửi").sum()))})
    return g.reset_index().rename(columns={"_who": "Người thực hiện"}).sort_values("Số plan", ascending=False)


def followup_message(person, g, sender, note="Bạn kiểm tra và bổ sung giúp mình, xong báo lại nhé."):
    lines = [f"Chào {person},", f"{sender} nhờ bạn bổ sung {len(g)} plan sau:"]
    for i, (_, r) in enumerate(g.iterrows(), 1):
        lines.append(f"{i}. {r['Mã cửa hàng']} – {r['Nghiệp vụ']} {r['Hạng mục']}: {r['Lý do QC']}")
    lines += [note, "Cảm ơn bạn!"]
    return "\n".join(lines)


def followup_messages(fu, sender, note="Bạn kiểm tra và bổ sung giúp mình, xong báo lại nhé."):
    out = {}
    for who, g in fu.groupby(fu["Người thực hiện"].replace("", "(chưa có người thực hiện)")):
        out[who] = followup_message(who, g, sender, note)
    return out


def followup_sheets(fu, sender):
    msgs = followup_messages(fu, sender)
    by = followup_by_person(fu)
    mdf = pd.DataFrame({"Người thực hiện": list(msgs), "Số plan": [int((fu["Người thực hiện"].replace("", "(chưa có người thực hiện)") == k).sum()) for k in msgs],
                        "Tin nhắn gửi nhân sự": list(msgs.values())})
    return {"Cần bổ sung": fu, "Theo người thực hiện": by, "Tin nhắn gửi nhân sự": mdf}, msgs


def stamp():
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").strftime("%Y%m%d_%H%M")


XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def editor(df, **kw):
    try:
        return st.data_editor(df, hide_index=True, **STRETCH, **kw)
    except Exception:  # noqa: BLE001  (phiên bản Streamlit cũ không nhận width)
        return st.data_editor(df, hide_index=True, **kw)


PLUS_MIN = 2  # cửa hàng CPS cần đủ 4 hạng mục và từ 2 bài Plus trở lên
STORE_STATUS = {"DONE": ("✅ QC đã duyệt đủ", "ok"), "REJECT": ("❌ Có plan bị QC trả về", "bad"),
                "PROGRESS": ("🕓 Đã up, chờ QC", "warn"), "NOT_STARTED": ("⏳ Chưa up", "idle")}
UP_STATUS = {"UP_FULL": ("📤 Đã up đủ", "ok"), "UP_PART": ("📤 Đang up dở", "warn"), "UP_NONE": ("⏳ Chưa up (0)", "idle")}
STORE_ORDER = {"REJECT": 0, "PROGRESS": 1, "NOT_STARTED": 2, "DONE": 3}
ITEM_ICON = {"DONE": "✅", "REJECT": "❌", "WAIT_QC": "🕓", "NOT_FIELD": "⏳", "NONE": "▫️"}
ITEM_CLS = {"DONE": "ok", "REJECT": "bad", "WAIT_QC": "warn", "NOT_FIELD": "idle", "NONE": "idle"}
ITEM_TEXT = {"DONE": "QC đã duyệt", "REJECT": "đã up, QC trả về", "WAIT_QC": "đã up, chờ QC", "NOT_FIELD": "chưa up",
             "NONE": "chưa có plan"}
SP_COLS = ["store", "Địa chỉ", "Lead", "Hệ thống", "stt", "Trạng thái", "comp", "Plus hoàn thành", "Plus chờ QC",
           "Plus bị từ chối", "Plus tổng", "Plus cần", "Còn thiếu", "Người thực hiện", "up_stt", "Trạng thái up",
           "HM đã up", "HM tổng", "Plus đã up", "Bị trả về", "Chưa up"]


def store_progress_df(Pall):
    """Tiến độ theo cửa hàng (CPS / DTV) theo HAI trục độc lập:
    - Upload của Field: đã up đủ = đủ 4 hạng mục CPS (hoặc hạng mục DTV) và từ PLUS_MIN bài Plus đã up. Plan bị QC trả về VẪN tính đã up.
    - Kết quả QC: QC đã duyệt đủ cùng điều kiện đó; plan bị trả về được đếm riêng."""
    t = Pall[Pall["Nghiệp vụ"].isin(["Trade", "Plus"]) & Pall["Hệ thống"].isin(["CPS", "DTV"])]
    if t.empty:
        return pd.DataFrame(columns=SP_COLS)
    tr = t[t["Nghiệp vụ"] == "Trade"]
    best = pick_best(tr)
    bm = {(r["store"], r["Hạng mục"]): r for _, r in best.iterrows()}
    up_item = tr.groupby(["store", "Hạng mục"])["Đã up"].any().to_dict()
    plus_by = {k: g for k, g in t[t["Nghiệp vụ"] == "Plus"].groupby("store")}
    rows = []
    for code, g in t.groupby("store"):
        system = g["Hệ thống"].iloc[0]
        items = CPS_ITEMS if system == "CPS" else DTV_ITEMS
        comp = {}
        for it in items:
            r = bm.get((code, it))
            up = bool(up_item.get((code, it), False))
            comp[it] = ({"st": r["_st"], "who": clean_name(r["Field name"]), "note": r["Ghi chú QC"], "up": up} if r is not None
                        else {"st": "NONE", "who": "", "note": "", "up": False})
        pg = plus_by.get(code, g.iloc[0:0])
        n_done, n_wait = int(pg["Hoàn thành"].sum()), int((pg["_st"] == "WAIT_QC").sum())
        n_rej, n_tot, n_up = int(pg["Bị từ chối"].sum()), len(pg), int(pg["Đã up"].sum())
        need = PLUS_MIN if system == "CPS" else 0
        plus_ok = n_done >= need
        all_items = all(v["st"] == "DONE" for v in comp.values())
        rejected = any(v["st"] == "REJECT" for v in comp.values()) or (not plus_ok and n_rej > 0)
        started = any(v["st"] in ("DONE", "WAIT_QC", "REJECT") for v in comp.values()) or (n_done + n_wait + n_rej) > 0
        stt = "DONE" if (all_items and plus_ok) else "REJECT" if rejected else "PROGRESS" if started else "NOT_STARTED"
        items_up = sum(1 for v in comp.values() if v["up"])
        up_stt = "UP_FULL" if (items_up == len(items) and n_up >= need) else ("UP_PART" if (items_up or n_up) else "UP_NONE")
        not_up = [it for it, v in comp.items() if not v["up"]]
        if n_up < need:
            not_up.append(f"Plus (mới up {n_up}/{need})")
        missing = [f"{it}: {ITEM_TEXT[v['st']]}" for it, v in comp.items() if v["st"] != "DONE"]
        if not plus_ok:
            extra = (f", {n_wait} chờ QC" if n_wait else "") + (f", {n_rej} bị trả về" if n_rej else "")
            missing.append(f"Plus: mới {n_done}/{need} bài QC đã duyệt{extra}")
        rows.append({"store": code, "Địa chỉ": g["Địa chỉ"].iloc[0], "Lead": g["Lead"].iloc[0], "Hệ thống": system, "stt": stt,
                     "Trạng thái": STORE_STATUS[stt][0], "comp": comp, "Plus hoàn thành": n_done, "Plus chờ QC": n_wait,
                     "Plus bị từ chối": n_rej, "Plus tổng": n_tot, "Plus cần": need, "Còn thiếu": " · ".join(missing),
                     "Người thực hiện": ", ".join(sorted({clean_name(x) for x in g["Field name"] if clean_name(x)})),
                     "up_stt": up_stt, "Trạng thái up": UP_STATUS[up_stt][0], "HM đã up": items_up, "HM tổng": len(items),
                     "Plus đã up": n_up, "Bị trả về": int(g["Bị từ chối"].sum()), "Chưa up": ", ".join(not_up)})
    out = pd.DataFrame(rows, columns=SP_COLS)
    out["_o"] = out["up_stt"].map({"UP_NONE": 0, "UP_PART": 1, "UP_FULL": 2}) * 10 + out["stt"].map(STORE_ORDER)
    return out.sort_values(["_o", "store"]).drop(columns="_o").reset_index(drop=True)


def store_card_html(r, me):
    up_label, up_cls = UP_STATUS[r["up_stt"]]
    qc_label, qc_cls = STORE_STATUS[r["stt"]]
    chips, others = [], []
    for it, v in r["comp"].items():
        txt = f"{it} {ITEM_ICON[v['st']]}"
        if v["who"] and norm(v["who"]) not in me:
            others.append(f"{it} ({v['who']})")
        chips.append(f'<span class="sc {ITEM_CLS[v["st"]]}">{html.escape(txt)}</span>')
    if r["Plus cần"]:
        ok = r["Plus đã up"] >= r["Plus cần"]
        chips.append(f'<span class="sc {"ok" if ok else "warn"}">Plus up {r["Plus đã up"]}/{r["Plus cần"]}+ {"📤" if ok else "⏳"}</span>')
    plus_line = ""
    if r["Plus cần"]:
        bits = [f'{r["Plus đã up"]} đã up', f'{r["Plus hoàn thành"]} QC đã duyệt']
        if r["Plus bị từ chối"]:
            bits.append(f'{r["Plus bị từ chối"]} bị trả về')
        plus_line = f'<div class="splus">Bài Plus: {" · ".join(bits)} / {r["Plus tổng"]} bài</div>'
    upl = (f'<div class="splus">Đã up: <b>{r["HM đã up"]}/{r["HM tổng"]}</b> hạng mục'
           + (f' · Plus {r["Plus đã up"]}/{r["Plus cần"]}+' if r["Plus cần"] else "") + "</div>")
    notup = (f'<div class="smiss">Chưa up: {html.escape(r["Chưa up"])}</div>' if r["Chưa up"] else
             '<div class="smiss ok">Đã up đủ yêu cầu của cửa hàng.</div>')
    ret = f'<div class="smiss">QC đang trả về {r["Bị trả về"]} plan, cần sửa và up lại.</div>' if r["Bị trả về"] else ""
    oth = f'<div class="sother">Do người khác thực hiện: {html.escape(", ".join(others))}</div>' if others else ""
    addr = f'<div class="saddr">{html.escape(str(r["Địa chỉ"]))}</div>' if r["Địa chỉ"] else ""
    card_cls = "bad" if r["Bị trả về"] else up_cls
    return (f'<div class="scard {card_cls}"><div class="shead"><span class="scode">{html.escape(r["store"])}</span>'
            f'<span class="sbadge {up_cls}">{up_label}</span></div>{addr}'
            f'<div class="shead" style="margin-top:6px"><span class="sbadge {qc_cls}">{qc_label}</span></div>'
            f'<div class="schips">{"".join(chips)}</div>{upl}{plus_line}{notup}{ret}{oth}</div>')


def store_export_df(sp):
    rows = []
    for _, r in sp.iterrows():
        d = {"Mã cửa hàng": r["store"], "Địa chỉ cửa hàng": r["Địa chỉ"], "Lead": r["Lead"], "Hệ thống": r["Hệ thống"],
             "Trạng thái upload": r["Trạng thái up"], "Trạng thái QC": r["Trạng thái"]}
        for it, v in r["comp"].items():
            d[it] = f"{ITEM_ICON[v['st']]} {ITEM_TEXT[v['st']]}" + (f" ({v['who']})" if v["who"] else "")
        d.update({"Hạng mục đã up": f'{r["HM đã up"]}/{r["HM tổng"]}', "Plus đã up": r["Plus đã up"], "Plus QC đã duyệt": r["Plus hoàn thành"],
                  "Plan đang bị trả về": r["Bị trả về"], "Chưa up": r["Chưa up"] or "Đã up đủ",
                  "Người thực hiện": r["Người thực hiện"]})
        rows.append(d)
    df = pd.DataFrame(rows)
    first = ["Mã cửa hàng", "Địa chỉ cửa hàng", "Lead", "Hệ thống", "Trạng thái upload", "Trạng thái QC"] + [c for c in CPS_ITEMS + DTV_ITEMS if c in df.columns]
    return df[first + [c for c in df.columns if c not in first]] if len(df) else df


def upload_by_lead(P):
    """Tiến độ upload của Field theo Lead: cửa hàng chưa up / up dở / up đủ, QC đã duyệt, và tỷ lệ sai sót (plan từng bị QC trả về / plan đã up)."""
    sp = store_progress_df(P)
    if sp.empty:
        return pd.DataFrame()
    pp = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & P["Hệ thống"].isin(["CPS", "DTV"])]
    rows = []
    for ld, g in sp.groupby("Lead"):
        pl = pp[pp["Lead"] == ld]
        up, ev = int(pl["Đã up"].sum()), int(pl["Từng bị trả về"].sum()) if "Từng bị trả về" in pl.columns else int(pl["Bị từ chối"].sum())
        rows.append({"Lead": ld, "Cửa hàng": len(g), "Chưa up (0)": int((g["up_stt"] == "UP_NONE").sum()),
                     "Đang up dở": int((g["up_stt"] == "UP_PART").sum()), "Đã up đủ": int((g["up_stt"] == "UP_FULL").sum()),
                     "% cửa hàng up đủ": pct(int((g["up_stt"] == "UP_FULL").sum()), len(g)),
                     "QC đã duyệt đủ": int((g["stt"] == "DONE").sum()), "Có plan bị trả về": int((g["Bị trả về"] > 0).sum()),
                     "Plan được giao": len(pl), "Plan đã up": up, "% plan đã up": pct(up, len(pl)),
                     "Plan từng bị trả về": ev, "Tỷ lệ sai sót %": pct(ev, up)})
    return pd.DataFrame(rows)


# =====================================================================
# Tỷ lệ sai sót theo nghiệp vụ (Trade Audit CPS / DTV, Trade Audit Plus, Mystery, CAMPUS)
# Sai sót = plan Field đã up nhưng TỪNG bị QC trả về (kể cả plan đã bổ sung xong) / plan Field đã up.
# =====================================================================
ERR_ORDER = ["Trade Audit CPS", "Trade Audit DTV", "Trade Audit Plus", "Mystery", "CAMPUS"]
ERR_COLORS = {"Trade Audit CPS": "#2e90fa", "Trade Audit DTV": "#7a5af8", "Trade Audit Plus": "#06aed4",
              "Mystery": "#f79009", "CAMPUS": "#ee46bc", "TỔNG CỘNG": "#d70018"}


def err_group(nv, ht):
    if ht == "CAMPUS":
        return "CAMPUS"
    if nv == "Trade":
        return "Trade Audit DTV" if ht == "DTV" else "Trade Audit CPS"
    if nv == "Plus":
        return "Trade Audit Plus"
    return "Mystery"


def with_err_group(P):
    if P is None or P.empty:
        return P.assign(_g=pd.Series(dtype=str)) if P is not None else pd.DataFrame()
    return P.assign(_g=[err_group(a, b) for a, b in zip(P["Nghiệp vụ"], P["Hệ thống"])])


def err_stats(g):
    """Chỉ số sai sót của một nhóm plan."""
    ever = (g["Từng bị trả về"] if "Từng bị trả về" in g.columns else g["Bị từ chối"]).astype(bool)
    times = (g["Số lần bị trả về"] if "Số lần bị trả về" in g.columns else ever.astype(int)).fillna(0).astype(int)
    up, ev, now = int(g["Đã up"].sum()), int(ever.sum()), int(g["Bị từ chối"].sum())
    return {"Plan được giao": len(g), "Plan đã up": up, "% plan đã up": pct(up, len(g)),
            "Từng bị QC trả về": ev, "Đang bị trả về (chưa bổ sung)": now, "Đã bổ sung sau khi bị trả về": max(ev - now, 0),
            "Bị trả về từ 2 lần": int((times >= 2).sum()), "Tổng lượt trả về": int(times.sum()),
            "Tỷ lệ sai sót %": pct(ev, up)}


def error_by_business(P):
    d = with_err_group(P)
    if d.empty:
        return pd.DataFrame()
    rows = [{"Nghiệp vụ": k, **err_stats(d[d["_g"] == k])} for k in ERR_ORDER if (d["_g"] == k).any()]
    if len(rows) > 1:
        rows.append({"Nghiệp vụ": "TỔNG CỘNG", **err_stats(d)})
    return pd.DataFrame(rows)


def error_by_item(P):
    d = with_err_group(P)
    if d.empty:
        return pd.DataFrame()
    rows = []
    for k in ERR_ORDER:
        gk = d[d["_g"] == k]
        for it, g in gk.groupby("Hạng mục"):
            rows.append({"Nghiệp vụ": k, "Hạng mục": it, **err_stats(g)})
    return pd.DataFrame(rows)


def error_pivot(P, by, label):
    """Bảng tỷ lệ sai sót theo `by` (Lead / Field) × nghiệp vụ: mỗi nghiệp vụ một cột % và một cột 'sai/đã up'."""
    d = with_err_group(P)
    if d.empty:
        return pd.DataFrame()
    groups = [k for k in ERR_ORDER if (d["_g"] == k).any()]
    rows = []
    for key, g in d.groupby(by):
        r = {label: key}
        for k in groups:
            s = err_stats(g[g["_g"] == k]) if (g["_g"] == k).any() else None
            r[f"{k} – sai sót %"] = s["Tỷ lệ sai sót %"] if s else np.nan
            r[f"{k} – sai/đã up"] = f'{s["Từng bị QC trả về"]}/{s["Plan đã up"]}' if s else "—"
        t = err_stats(g)
        r["TỔNG – sai sót %"], r["TỔNG – sai/đã up"] = t["Tỷ lệ sai sót %"], f'{t["Từng bị QC trả về"]}/{t["Plan đã up"]}'
        rows.append(r)
    return pd.DataFrame(rows).sort_values("TỔNG – sai sót %", ascending=False, na_position="last").reset_index(drop=True)


def error_plan_list(P):
    d = with_err_group(P)
    if d.empty:
        return pd.DataFrame()
    ever = (d["Từng bị trả về"] if "Từng bị trả về" in d.columns else d["Bị từ chối"]).astype(bool)
    x = d[ever].copy()
    if x.empty:
        return pd.DataFrame()
    stt = np.select([x["Bị từ chối"], x["Hoàn thành"]], ["❌ Đang bị trả về, chưa bổ sung", "✅ Đã bổ sung, QC đã duyệt"],
                    "🕓 Đã bổ sung, chờ QC duyệt lại")
    times = x["Số lần bị trả về"] if "Số lần bị trả về" in x.columns else 1
    out = pd.DataFrame({"Nghiệp vụ": x["_g"], "Hạng mục": x["Hạng mục"], "Lead": x["Lead"], "Mã cửa hàng": x["store"],
                        "Tên plan": x["Tên Plan"], "Người thực hiện": x["Field name"].apply(clean_name),
                        "Số lần bị trả về": times, "Tình trạng hiện tại": stt,
                        "Lý do QC (ghi chú hiện có)": x["Ghi chú QC"].replace("", "—")})
    out["_o"] = out["Nghiệp vụ"].map({k: i for i, k in enumerate(ERR_ORDER)})
    return out.sort_values(["_o", "Số lần bị trả về"], ascending=[True, False]).drop(columns="_o").reset_index(drop=True)


ERR_PCT_COLS = ["% plan đã up", "Tỷ lệ sai sót %"]


def render_error_analysis(P, key):
    """Phân tích tỷ lệ sai sót theo nghiệp vụ: thẻ KPI, bảng, biểu đồ, chi tiết theo hạng mục / Lead / Field / plan."""
    bz = error_by_business(P)
    if bz.empty:
        st.info("Chưa có plan nào để tính tỷ lệ sai sót.")
        return
    cards = []
    for _, r in bz.iterrows():
        v = r["Tỷ lệ sai sót %"]
        cards.append(kpi_card(f"Sai sót – {r['Nghiệp vụ']}", "—" if pd.isna(v) else f"{v:.1f}%",
                              f"{r['Từng bị QC trả về']}/{r['Plan đã up']} plan đã up từng bị trả về", None,
                              bad=bool(not pd.isna(v) and v >= 10)))
    st.markdown('<div class="kpi-row compact">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    st.caption("**Tỷ lệ sai sót** = số plan Field đã up mà TỪNG bị QC trả về (kể cả plan đã bổ sung xong) / số plan Field đã up. "
               "Plan bị trả về nhiều lần vẫn tính 1 plan sai; số lần lặp lại xem ở cột 'Bị trả về từ 2 lần' và 'Tổng lượt trả về'.")
    show_df(bz, column_config=PCT_CFG(ERR_PCT_COLS))
    ch = bz[bz["Nghiệp vụ"] != "TỔNG CỘNG"]
    if len(ch):
        a, b = st.columns(2)
        with a:
            fig = px.bar(ch, x="Nghiệp vụ", y="Tỷ lệ sai sót %", color="Nghiệp vụ", color_discrete_map=ERR_COLORS,
                         title="Tỷ lệ sai sót theo nghiệp vụ (%)", text_auto=".1f")
            fig.update_layout(showlegend=False)
            show_chart(fig)
        with b:
            long = ch.melt(id_vars="Nghiệp vụ", value_vars=["Đang bị trả về (chưa bổ sung)", "Đã bổ sung sau khi bị trả về"],
                           var_name="Tình trạng", value_name="Số plan")
            fig = px.bar(long, x="Nghiệp vụ", y="Số plan", color="Tình trạng", barmode="stack", text_auto=True,
                         title="Plan từng bị trả về: còn tồn / đã bổ sung",
                         color_discrete_map={"Đang bị trả về (chưa bổ sung)": "#f04438", "Đã bổ sung sau khi bị trả về": "#12b76a"})
            show_chart(fig)
    it = error_by_item(P)
    ld = error_pivot(P, "Lead", "Lead")
    fd = error_pivot(P.assign(_fn=P["Field name"].fillna("").astype(str).str.strip().replace("", "(chưa gán)")), "_fn", "Nhân sự Field")
    pl = error_plan_list(P)
    t1, t2, t3, t4 = st.tabs(["Theo hạng mục", "Theo Lead", "Theo nhân sự Field", f"Danh sách plan bị trả về ({len(pl)})"])
    with t1:
        st.caption("Trade Audit CPS: Demo / Tủ máy / Vách-Đảo / CellphoneS · Trade Audit Plus: Plus 1 → 5 · Mystery: theo kịch bản.")
        if it.empty:
            st.info("Chưa có dữ liệu.")
        else:
            show_df(it, height=min(80 + 36 * len(it), 460), column_config=PCT_CFG(ERR_PCT_COLS))
            fig = px.bar(it, x="Hạng mục", y="Tỷ lệ sai sót %", color="Nghiệp vụ", color_discrete_map=ERR_COLORS, barmode="group",
                         text_auto=".1f", title="Tỷ lệ sai sót theo hạng mục (%)")
            show_chart(fig)
    pc = lambda df: PCT_CFG([c for c in df.columns if c.endswith("sai sót %")])  # noqa: E731
    with t2:
        if ld.empty:
            st.info("Chưa có dữ liệu.")
        else:
            show_df(ld, column_config=pc(ld))
    with t3:
        if fd.empty:
            st.info("Chưa có dữ liệu.")
        else:
            st.caption("Sắp xếp theo tỷ lệ sai sót tổng giảm dần. Ô '—' = người đó không có plan ở nghiệp vụ này.")
            show_df(fd, height=420, column_config=pc(fd))
    with t4:
        if pl.empty:
            st.success("Chưa có plan nào từng bị QC trả về.")
        else:
            nv = st.multiselect("Lọc nghiệp vụ", [k for k in ERR_ORDER if k in set(pl["Nghiệp vụ"])], key=f"err_nv_{key}")
            v = pl[pl["Nghiệp vụ"].isin(nv)] if nv else pl
            show_df(v, height=420, column_config={"Lý do QC (ghi chú hiện có)": st.column_config.TextColumn(width="large")})
            st.caption("Lý do QC lấy từ ghi chú hiện có trong file raw; plan đã bổ sung xong có thể không còn ghi chú.")
    st.download_button("📥 Xuất Excel – phân tích sai sót theo nghiệp vụ",
                       data=to_excel_multi({"Theo nghiep vu": bz, "Theo hang muc": it, "Theo Lead": ld, "Theo Field": fd,
                                            "Plan bi tra ve": pl}),
                       file_name=f"ty_le_sai_sot_theo_nghiep_vu_{stamp()}.xlsx", mime=XLSX_MIME, key=f"dl_err_{key}")


def tab_field_staff(P):
    t = text_filter(lead_filter(P), ["Field name", "Tên Plan", "store"], search)
    users = load_users(users_signature())
    acct = name_email_map() if AUTH_ON else {}
    reqs = load_requests()
    open_by = pd.Series([norm(r.get("to_name", "")) for r in reqs if r.get("status") == "Mở"], dtype=str).value_counts().to_dict()
    if "Từng bị trả về" not in t.columns:
        t = t.assign(**{"Từng bị trả về": t["Bị từ chối"]})
    t = t.assign(_n=t["Field name"].fillna("").astype(str).str.strip().replace("", "(chưa gán)"))
    g = t.groupby("_n").agg(**{
        "Plan được giao": ("Tên Plan", "size"), "Plan đã up": ("Đã up", "sum"), "QC đã duyệt": ("Hoàn thành", "sum"),
        "Chờ QC": ("_st", lambda s: int((s == "WAIT_QC").sum())), "Đang bị trả về": ("Bị từ chối", "sum"),
        "Từng bị trả về": ("Từng bị trả về", "sum"),
        "Chưa up": ("_st", lambda s: int((s == "NOT_FIELD").sum()))}).reset_index().rename(columns={"_n": "Nhân sự Field"})
    scope_lead = MY_LEAD or (selected_leader if selected_leader != "Tất cả" else "")
    if AUTH_ON and not users.empty:  # thêm tài khoản Field thuộc Lead nhưng chưa có plan nào
        mine = users[(users["role"] == "field") & ((users["lead"] == scope_lead) if scope_lead else True)]
        have = {norm(x) for x in g["Nhân sự Field"]}
        extra = [{"Nhân sự Field": r["display_name"], "Plan được giao": 0, "Plan đã up": 0, "QC đã duyệt": 0, "Chờ QC": 0,
                  "Đang bị trả về": 0, "Từng bị trả về": 0, "Chưa up": 0}
                 for _, r in mine.iterrows() if norm(r["display_name"]) not in have]
        if extra:
            g = pd.concat([g, pd.DataFrame(extra).drop_duplicates("Nhân sự Field")], ignore_index=True)
    if g.empty:
        st.info("Chưa có nhân sự Field nào để hiển thị.")
        return
    sp_all = store_progress_df(P)
    up_s, qc_s = dict(zip(sp_all["store"], sp_all["up_stt"])), dict(zip(sp_all["store"], sp_all["stt"]))
    tt = t[t["Nghiệp vụ"].isin(["Trade", "Plus"]) & t["Hệ thống"].isin(["CPS", "DTV"])]
    owned = tt.groupby("_n")["store"].agg(lambda x: set(x)).to_dict()
    cs = g["Nhân sự Field"].map(lambda n: owned.get(n, set()))
    g.insert(1, "Cửa hàng được giao", cs.map(len))
    g.insert(2, "Cửa hàng đã up đủ", cs.map(lambda s: sum(1 for c in s if up_s.get(c) == "UP_FULL")))
    g.insert(3, "% cửa hàng up đủ", [pct(a, b) if b else np.nan for a, b in zip(g["Cửa hàng đã up đủ"], g["Cửa hàng được giao"])])
    g.insert(4, "Cửa hàng chưa up (0)", cs.map(lambda s: sum(1 for c in s if up_s.get(c) == "UP_NONE")))
    g.insert(5, "Cửa hàng QC đã duyệt đủ", cs.map(lambda s: sum(1 for c in s if qc_s.get(c) == "DONE")))
    g["% plan đã up"] = [pct(a, b) if b else np.nan for a, b in zip(g["Plan đã up"], g["Plan được giao"])]
    g["Tỷ lệ sai sót %"] = [pct(a, b) if b else np.nan for a, b in zip(g["Từng bị trả về"], g["Plan đã up"])]
    g["Yêu cầu đang mở"] = g["Nhân sự Field"].apply(lambda n: int(open_by.get(norm(n), 0)))
    g["Tài khoản"] = g["Nhân sự Field"].apply(lambda n: acct.get(norm(n), "—"))
    g = g.sort_values(["Plan được giao", "Nhân sự Field"], ascending=[False, True]).reset_index(drop=True)
    tot_up, tot_ev = int(g["Plan đã up"].sum()), int(g["Từng bị trả về"].sum())
    c = st.columns(4)
    c[0].metric("Nhân sự Field", len(g))
    c[1].metric("Plan đã up", f"{tot_up} / {int(g['Plan được giao'].sum())}")
    c[2].metric("Đang bị QC trả về", int(g["Đang bị trả về"].sum()))
    c[3].metric("Tỷ lệ sai sót chung", "—" if not tot_up else f"{100 * tot_ev / tot_up:.1f}%")
    st.caption("**Đã up** = Field đã upload plan ít nhất một lần; plan bị QC trả về vẫn tính đã up. "
               "**Tỷ lệ sai sót** = plan từng bị QC trả về / plan đã up (không trừ vào số đã up).")
    top = g[g["Plan được giao"] > 0].head(25)
    if not top.empty:
        long = top.melt(id_vars="Nhân sự Field", value_vars=["QC đã duyệt", "Chờ QC", "Đang bị trả về", "Chưa up"],
                        var_name="Tình trạng", value_name="Số plan")
        fig = px.bar(long, x="Nhân sự Field", y="Số plan", color="Tình trạng", barmode="stack", text_auto=True,
                     title="Tình trạng plan của từng nhân sự Field (Chưa up = chưa upload lần nào)",
                     color_discrete_map={"QC đã duyệt": "#12b76a", "Chờ QC": "#f79009", "Đang bị trả về": "#f04438", "Chưa up": "#98a2b3"})
        show_chart(fig)
        er = g[g["Plan đã up"] >= 5].sort_values("Tỷ lệ sai sót %", ascending=False).head(25)
        if not er.empty:
            fig2 = px.bar(er, x="Nhân sự Field", y="Tỷ lệ sai sót %", text_auto=".1f", title="Tỷ lệ sai sót của từng Field (%) – từ 5 plan đã up",
                          color_discrete_sequence=["#f04438"])
            show_chart(fig2)
    section("Bảng kết quả từng nhân sự Field", "Chọn một người ở bên dưới để xem chi tiết plan của họ")
    show_df(g, height=420, column_config=PCT_CFG(["% cửa hàng up đủ", "% plan đã up", "Tỷ lệ sai sót %"]))
    section("Tỷ lệ sai sót của từng Field theo nghiệp vụ", "Trade Audit CPS / DTV, Trade Audit Plus, Mystery, CAMPUS tách riêng")
    fdp = error_pivot(t, "_n", "Nhân sự Field")
    if fdp.empty:
        st.info("Chưa có dữ liệu.")
    else:
        show_df(fdp, height=380, column_config=PCT_CFG([c for c in fdp.columns if c.endswith("sai sót %")]))
        dl_button(fdp, "Sai_sot_Field_theo_NV", f"Sai_sot_Field_theo_nghiep_vu_{stamp()}.xlsx", "dl_err_field_staff")
    pick = st.selectbox("Xem chi tiết plan của", ["—"] + g["Nhân sự Field"].tolist(), key="staff_pick")
    if pick != "—":
        d = t[t["_n"] == pick]
        show_df(pd.DataFrame({"Nghiệp vụ": d["Nghiệp vụ"], "Mã cửa hàng": d["store"], "Hạng mục": d["Hạng mục"],
                              "Tên plan": d["Tên Plan"], "Tình trạng": d["_st"].map(STATUS_LABEL),
                              "Số lần bị trả về": d["Số lần bị trả về"] if "Số lần bị trả về" in d.columns else 0,
                              "Lý do / ghi chú QC": d["Ghi chú QC"]}), height=320)
    if IS_ADMIN:
        with st.expander("Lịch sử plan bị QC trả về (dùng để tính tỷ lệ sai sót)"):
            st.caption("App ghi nhận mỗi plan khi bị trả về nên tỷ lệ sai sót không mất khi Field đã bổ sung. Lịch sử lưu trên máy chủ "
                       "và mất khi app khởi động lại: tải về định kỳ, sau khi khởi động lại nạp lại vào ô bên dưới.")
            h1, h2 = st.columns(2)
            h1.download_button("💾 Tải lịch sử trả bài (CSV)", data=rej_hist_csv(), file_name="reject_history.csv", mime="text/csv", key="rh_dl")
            up_rh = h2.file_uploader("Nạp lại lịch sử (CSV đã tải)", type=["csv"], key="rh_up")
            if up_rh is not None and st.session_state.get("_rh_up_name") != (up_rh.name, up_rh.size):
                try:
                    st.success(f"Đã nạp lịch sử của {merge_rej_hist(up_rh.getvalue())} plan.")
                    st.session_state["_rh_up_name"] = (up_rh.name, up_rh.size)
                except Exception as e:  # noqa: BLE001
                    st.error(f"File không đúng định dạng: {e}")


REQ_KINDS = {"Bị từ chối / yêu cầu bổ sung": "REJ", "Đã Field xong – chờ QC duyệt": "WAIT_QC",
             "Chưa Field xong": "NOT_FIELD", "Tất cả plan chưa hoàn thành": "ALL"}


def sender_label():
    if ROLE == "lead":
        return f"Lead {MY_LEAD}"
    return f"Lead {selected_leader}" if selected_leader != "Tất cả" else "Quản trị"


def tab_requests(P):
    section("Gửi yêu cầu bổ sung cho nhân sự Field",
            "Tìm theo mã cửa hàng, chọn plan rồi gửi: nhân sự Field sẽ thấy yêu cầu trong màn hình của họ")
    kind = REQ_KINDS[st.selectbox("Loại plan", list(REQ_KINDS), key="req_kind")]
    base = lead_filter(P)
    mask = {"REJ": base["Bị từ chối"], "WAIT_QC": base["_st"].eq("WAIT_QC"), "NOT_FIELD": base["_st"].eq("NOT_FIELD"),
            "ALL": ~base["Hoàn thành"]}[kind]
    pool = base[mask]
    f1, f2, f3 = st.columns([2.2, 1, 1.4])
    q = f1.text_area("🔎 Tìm mã cửa hàng / tên plan / người thực hiện", key="req_search", height=70,
                     placeholder="Dán 1 hoặc nhiều mã cửa hàng, cách nhau bằng dấu phẩy, khoảng trắng hoặc xuống dòng")
    sel_nv = f2.multiselect("Nghiệp vụ", sorted(pool["Nghiệp vụ"].unique()), key="req_nv")
    sel_who = f3.multiselect("Người thực hiện", sorted({clean_name(x) for x in pool["Field name"] if clean_name(x)}), key="req_who")
    cand = pool
    if sel_nv:
        cand = cand[cand["Nghiệp vụ"].isin(sel_nv)]
    if sel_who:
        cand = cand[cand["Field name"].apply(clean_name).isin(sel_who)]
    cand = token_filter(cand, ["store", "Tên Plan", "Field name"], q)
    cand = text_filter(cand, ["store", "Tên Plan", "Field name"], search).reset_index(drop=True)
    st.caption(f"Đang hiển thị {len(cand)} / {len(pool)} plan")
    reqs_all = load_requests()
    e2m = name_email_map() if AUTH_ON else {}
    sender = sender_label()
    if cand.empty:
        st.success("Không có plan nào khớp bộ lọc.")
    else:
        sel_all = st.checkbox("Chọn tất cả plan đang hiển thị", key="req_selall")
        tbl = pd.DataFrame({"Chọn": bool(sel_all), "Mã cửa hàng": cand["store"], "Nghiệp vụ": cand["Nghiệp vụ"], "Hạng mục": cand["Hạng mục"],
                            "Tên plan": cand["Tên Plan"], "Người thực hiện": cand["Field name"].apply(clean_name),
                            "Tình trạng": cand["_st"].map(STATUS_LABEL),
                            "Ngày trả về": cand["Ngày trả về"].where(cand["Bị từ chối"]).map(fmt_date),
                            "Số ngày": cand["Số ngày chưa bổ sung"].where(cand["Bị từ chối"]),
                            "Lý do QC": cand["Ghi chú QC"].replace("", "Chưa có ghi chú QC")})
        ed = editor(tbl, disabled=[c for c in tbl.columns if c != "Chọn"], height=380,
                    key=f"req_editor_{kind}_{int(sel_all)}_{abs(hash(tuple(cand['Tên Plan']))) % 10**8}",
                    column_config={"Chọn": st.column_config.CheckboxColumn("Chọn", default=False)})
        msg = st.text_area("Nội dung yêu cầu", "Vui lòng bổ sung / chấm lại plan này theo ghi chú QC và cập nhật lại sớm.",
                           key="req_msg")
        n_sel = int(ed["Chọn"].sum())
        if st.button(f"📨 Gửi yêu cầu cho {n_sel} plan đã chọn", disabled=n_sel == 0, type="primary", key="req_send"):
            new, no_owner = [], 0
            for i in ed.index[ed["Chọn"]]:
                r = cand.loc[i]
                nm = clean_name(r["Field name"])
                if not nm:
                    no_owner += 1
                    continue
                new.append({"created": now_str(), "plan": r["Tên Plan"], "store": r["store"], "item": r["Hạng mục"],
                            "kind": r["Nghiệp vụ"], "reason": r["Ghi chú QC"], "to_name": nm, "to_email": e2m.get(norm(nm), ""),
                            "from_email": USER["email"], "from_lead": r["Lead"], "message": msg, "status": "Mở",
                            "done_at": "", "field_reply": ""})
            a, s_ = add_requests(new) if new else (0, 0)
            if a:
                st.success(f"Đã gửi {a} yêu cầu." + (f" Bỏ qua {s_} plan đang có yêu cầu mở." if s_ else ""))
            if s_ and not a:
                st.info(f"Bỏ qua {s_} plan vì đang có yêu cầu mở.")
            if no_owner:
                st.warning(f"{no_owner} plan chưa có người thực hiện trong dữ liệu nên chưa gửi được.")
        section("Xuất file theo dõi và tin nhắn gửi nhân sự",
                "File Excel gồm 3 sheet: danh sách cần bổ sung (kèm trạng thái yêu cầu), tổng hợp theo người, tin nhắn soạn sẵn")
        fu = followup_df(cand, reqs_all, e2m)
        sheets, msgs = followup_sheets(fu, sender)
        e1, e2 = st.columns(2)
        e1.download_button(f"📥 Xuất Excel – {len(fu)} plan đang hiển thị", data=to_excel_multi(sheets),
                           file_name=f"yeu_cau_bo_sung_{stamp()}.xlsx", mime=XLSX_MIME, key="req_dl_all")
        if n_sel:
            sh2, _ = followup_sheets(followup_df(cand.loc[ed.index[ed["Chọn"]]], reqs_all, e2m), sender)
            e2.download_button(f"📥 Xuất Excel – {n_sel} plan đã chọn", data=to_excel_multi(sh2),
                               file_name=f"yeu_cau_bo_sung_da_chon_{stamp()}.xlsx", mime=XLSX_MIME, key="req_dl_sel")
        who = st.selectbox("Tin nhắn soạn sẵn gửi cho", list(msgs), key="req_msg_who")
        st.caption("Bấm biểu tượng sao chép ở góc phải khung bên dưới rồi dán vào Zalo / tin nhắn gửi nhân sự.")
        st.code(msgs[who], language=None)

    section("Yêu cầu đã gửi", "Trạng thái: Mở → Đã bổ sung (nhân sự Field bấm) → Đã đóng (Lead xác nhận)")
    items = [r for r in load_requests() if IS_ADMIN or r.get("from_lead") == MY_LEAD]
    if selected_leader != "Tất cả" and IS_ADMIN:
        items = [r for r in items if r.get("from_lead") == selected_leader]
    if not items:
        st.info("Chưa có yêu cầu nào.")
        return
    df = pd.DataFrame(items)
    c = st.columns(3)
    c[0].metric("Đang mở", int((df["status"] == "Mở").sum()))
    c[1].metric("Đã bổ sung – chờ xác nhận", int((df["status"] == "Đã bổ sung").sum()))
    c[2].metric("Đã đóng", int((df["status"] == "Đã đóng").sum()))
    g1, g2 = st.columns([2.2, 1])
    fq = g1.text_area("🔎 Tìm trong yêu cầu đã gửi (mã cửa hàng / tên plan / người nhận)", key="req_sent_q", height=70)
    fs = g2.multiselect("Trạng thái", ["Mở", "Đã bổ sung", "Đã đóng"], key="req_sent_s")
    dff = token_filter(df, ["store", "plan", "to_name"], fq)
    if fs:
        dff = dff[dff["status"].isin(fs)]
    view = dff[["id", "created", "status", "store", "kind", "item", "to_name", "message", "field_reply", "done_at", "plan"]].rename(columns={
        "id": "Mã YC", "created": "Gửi lúc", "status": "Trạng thái", "store": "Mã cửa hàng", "kind": "Nghiệp vụ", "item": "Hạng mục",
        "to_name": "Gửi cho", "message": "Nội dung", "field_reply": "Phản hồi của Field", "done_at": "Bổ sung lúc", "plan": "Tên plan"})
    st.caption(f"Đang hiển thị {len(view)} / {len(df)} yêu cầu")
    show_df(view.iloc[::-1], height=360)
    if not dff.empty:
        summ = pd.crosstab(dff["to_name"], dff["status"]).reindex(columns=["Mở", "Đã bổ sung", "Đã đóng"], fill_value=0)
        summ["Tổng"] = summ.sum(axis=1)
        summ = summ.rename_axis("Gửi cho").reset_index().sort_values("Tổng", ascending=False)
        st.download_button(f"📥 Xuất Excel – theo dõi {len(view)} yêu cầu đã gửi",
                           data=to_excel_multi({"Theo dõi yêu cầu": view.iloc[::-1], "Tổng hợp theo người nhận": summ}),
                           file_name=f"theo_doi_yeu_cau_{stamp()}.xlsx", mime=XLSX_MIME, key="req_dl_sent")
    open_ids = df[df["status"] != "Đã đóng"]["id"].tolist()
    close = st.multiselect("Đóng yêu cầu (đã nhận đủ bổ sung)", open_ids, key="req_close")
    if st.button("Đóng các yêu cầu đã chọn", disabled=not close, key="req_close_btn"):
        for rid in close:
            update_request(rid, status="Đã đóng")
        st.rerun()


def field_stores_tab(sp):
    me = MY_NAMES
    f1, f2 = st.columns([3, 2])
    flt = f1.radio("Hiển thị", ["Tất cả", "Chưa up (0)", "Đang up dở", "Đã up đủ", "Đang bị QC trả về", "QC đã duyệt đủ"],
                   horizontal=True, key="fld_sfilter")
    q = f2.text_input("🔎 Tìm mã cửa hàng", key="fld_sq", placeholder="Dán 1 hoặc nhiều mã, cách nhau bằng dấu phẩy")
    d = {"Tất cả": sp, "Chưa up (0)": sp[sp["up_stt"] == "UP_NONE"], "Đang up dở": sp[sp["up_stt"] == "UP_PART"],
         "Đã up đủ": sp[sp["up_stt"] == "UP_FULL"], "Đang bị QC trả về": sp[sp["Bị trả về"] > 0],
         "QC đã duyệt đủ": sp[sp["stt"] == "DONE"]}[flt]
    d = token_filter(d, ["store", "Địa chỉ"], q)
    st.caption(f"Đang hiển thị {len(d)} / {len(sp)} cửa hàng. **Đã up đủ** = Field đã upload đủ 4 hạng mục CPS (Demo, Tủ máy, Vách/Đảo, CellphoneS) "
               f"và từ {PLUS_MIN} bài Plus trở lên (cửa hàng DTV: hạng mục Trade Audit DTV). Plan bị QC trả về **vẫn tính là đã up**, "
               "chỉ ghi nhận ở chỉ số sai sót; cửa hàng chưa up lần nào hiển thị 0.")
    if d.empty:
        st.info("Không có cửa hàng nào khớp bộ lọc.")
        return
    st.markdown('<div class="sgrid">' + "".join(store_card_html(r, me) for _, r in d.iterrows()) + "</div>", unsafe_allow_html=True)
    st.download_button(f"📥 Xuất Excel – tiến độ {len(d)} cửa hàng", data=to_excel_multi({"Tiến độ cửa hàng": store_export_df(d)}),
                       file_name=f"tien_do_cua_hang_{stamp()}.xlsx", mime=XLSX_MIME, key="fld_dl_stores")


def field_home(P, P_all, IV, label, G=None):
    me = USER.get("display_name") or USER["email"]
    if P.empty:
        st.info(f"Chưa có plan nào được giao cho {me} trong đợt {label}. Nếu bạn nghĩ đây là nhầm lẫn, báo Lead hoặc quản trị.")
        return
    n_over = int(P["Quá hạn"].sum()) if "Quá hạn" in P.columns else 0
    if n_over:
        st.error(f"⏰ Bạn có {n_over} plan bị QC trả về quá {OVERDUE_DAYS} ngày chưa bổ sung. Hãy bổ sung ngay "
                 "(xem tab 'Việc cần xử lý'); các trường hợp quá hạn được ghi nhận để xử lý khấu trừ phí dịch vụ.")
    sp_all = store_progress_df(P_all)
    mine = set(P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & P["Hệ thống"].isin(["CPS", "DTV"])]["store"])
    sp = sp_all[sp_all["store"].isin(mine)].reset_index(drop=True)
    n = len(sp)
    up_full, up_part, up_none = (int((sp["up_stt"] == k).sum()) if n else 0 for k in ("UP_FULL", "UP_PART", "UP_NONE"))
    qc_done = int((sp["stt"] == "DONE").sum()) if n else 0
    ret_st = int((sp["Bị trả về"] > 0).sum()) if n else 0
    if n:
        p = pct(up_full, n)
        msg = ("🎉 Bạn đã up đủ tất cả cửa hàng được giao." if up_full == n else
               f"Còn {n - up_full} cửa hàng chưa up đủ: {up_part} đang up dở · {up_none} chưa up lần nào (0).")
        msg += f" QC đã duyệt đủ {qc_done}/{n} cửa hàng" + (f" · {ret_st} cửa hàng đang có plan bị QC trả về." if ret_st else ".")
        st.markdown(
            f'<div class="fbanner"><div class="ft">Tiến độ upload của bạn</div>'
            f'<div class="fv">{up_full}<span> / {n} cửa hàng Field đã up đủ</span></div>'
            f'<div class="kbar"><span style="width:{min(max(p, 0), 100)}%;background:{tone(p)}"></span></div>'
            f'<div class="fm">{html.escape(msg)}</div></div>', unsafe_allow_html=True)
        cards = [kpi_card("Cửa hàng được giao", n, "CPS + DTV"),
                 kpi_card("Đã up đủ", up_full, "Field đã upload đủ yêu cầu", pct(up_full, n)),
                 kpi_card("Đang up dở", up_part, "đã up một phần"),
                 kpi_card("Chưa up (0)", up_none, "chưa up lần nào", None, bad=bool(up_none)),
                 kpi_card("QC đã duyệt đủ", qc_done, "cửa hàng đạt", pct(qc_done, n)),
                 kpi_card("Đang bị QC trả về", ret_st, "cửa hàng có plan cần sửa", None, bad=bool(ret_st))]
        st.markdown('<div class="kpi-row compact">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    else:
        st.info("Bạn chưa có cửa hàng CPS/DTV nào được giao trong đợt này (có thể bạn chỉ phụ trách Mystery / CAMPUS).")
    tot, upl = len(P), int(P["Đã up"].sum())
    qdone, ret_now = int(P["Hoàn thành"].sum()), int(P["Bị từ chối"].sum())
    ever = int(P["Từng bị trả về"].sum()) if "Từng bị trả về" in P.columns else ret_now
    err = pct(ever, upl)
    section("Chất lượng upload của bạn", "Plan bị QC trả về không làm mất số plan đã up; chỉ tính vào tỷ lệ sai sót")
    q = [kpi_card("Plan đã up", f"{upl}/{tot}", "Field đã upload (kể cả plan bị QC trả về)", pct(upl, tot)),
         kpi_card("QC đã duyệt", qdone, "plan đạt", pct(qdone, upl)),
         kpi_card("Đang bị QC trả về", ret_now, "cần sửa và up lại", None, bad=bool(ret_now)),
         kpi_card("Tỷ lệ sai sót", "—" if pd.isna(err) else f"{err:.1f}%", f"{ever}/{upl} plan đã up từng bị QC trả về", None,
                  bad=bool(not pd.isna(err) and err >= 10))]
    st.markdown('<div class="kpi-row compact">' + "".join(q) + "</div>", unsafe_allow_html=True)
    _bz = error_by_business(P)
    if len(_bz):
        st.caption("Tỷ lệ sai sót của bạn theo từng nghiệp vụ:")
        show_df(_bz[["Nghiệp vụ", "Plan đã up", "Từng bị QC trả về", "Đang bị trả về (chưa bổ sung)", "Bị trả về từ 2 lần", "Tỷ lệ sai sót %"]],
                column_config=PCT_CFG(["Tỷ lệ sai sót %"]))
    others = P[~P["Nghiệp vụ"].isin(["Trade", "Plus"]) | ~P["Hệ thống"].isin(["CPS", "DTV"])]
    if len(others):
        st.caption(f"Mystery/CAMPUS: {int(others['Hoàn thành'].sum())}/{len(others)} plan hoàn thành")
    my_e2m = {n_: USER["email"] for n_ in MY_NAMES}
    nviol = int(G.loc[G["Tình trạng"] == GAP_VIOL, "Mã cửa hàng"].nunique()) if G is not None and len(G) else 0
    nwait = int(G.loc[G["Tình trạng"] == GAP_WAIT, "Mã cửa hàng"].nunique()) if G is not None and len(G) else 0
    if nviol:
        st.error(f"⏱️ {nviol} cửa hàng bạn up Lần 2 khi chưa đủ {GAP_DAYS} ngày sau Lần 1. Xem tab '⏱️ Khoảng cách L1–L2' và báo Lead.")
    elif nwait:
        st.info(f"⏱️ {nwait} cửa hàng chưa đến ngày được up Lần 2 (phải cách Lần 1 ít nhất {GAP_DAYS} ngày). Xem ngày được up ở tab '⏱️ Khoảng cách L1–L2'.")
    t0, t1, t2, t3, t4 = st.tabs(["🏬 Cửa hàng của tôi", "🔔 Việc cần xử lý", "📋 Tất cả plan của tôi", "🎤 Kết quả Plus của tôi",
                                  "⏱️ Khoảng cách L1–L2" + (f" ({nviol})" if nviol else "")])
    with t4:
        safe(tab_gap, G, "field")
    with t0:
        safe(field_stores_tab, sp)
    with t1:
        fq = st.text_area("🔎 Tìm mã cửa hàng / tên plan", key="fld_q", height=70,
                          placeholder="Dán 1 hoặc nhiều mã cửa hàng, cách nhau bằng dấu phẩy, khoảng trắng hoặc xuống dòng")
        toks = [norm(t) for t in re.split(r"[,;\s]+", fq or "") if norm(t)]
        mine_all = [r for r in load_requests() if (str(r.get("to_email", "")).lower() == USER["email"].lower()
                                                   or norm(r.get("to_name", "")) in MY_NAMES)]
        mine = [r for r in mine_all if r.get("status") in ("Mở", "Đã bổ sung")
                and (not toks or any(t in norm(f"{r.get('store', '')} {r.get('plan', '')}") for t in toks))]
        Pq = token_filter(P, ["store", "Tên Plan"], fq)
        need = Pq[Pq["Bị từ chối"] | Pq["_st"].eq("NOT_FIELD")]
        req_df = pd.DataFrame([{"Mã YC": r.get("id"), "Gửi lúc": r.get("created"), "Trạng thái": r.get("status"),
                                "Mã cửa hàng": r.get("store"), "Nghiệp vụ": r.get("kind"), "Hạng mục": r.get("item"),
                                "Lead": r.get("from_lead"), "Nội dung": r.get("message"), "Ghi chú QC": r.get("reason"),
                                "Phản hồi của tôi": r.get("field_reply"), "Bổ sung lúc": r.get("done_at"),
                                "Tên plan": r.get("plan")} for r in mine_all],
                              columns=["Mã YC", "Gửi lúc", "Trạng thái", "Mã cửa hàng", "Nghiệp vụ", "Hạng mục", "Lead", "Nội dung",
                                       "Ghi chú QC", "Phản hồi của tôi", "Bổ sung lúc", "Tên plan"])
        st.download_button(f"📥 Xuất Excel – {len(need)} plan cần xử lý + yêu cầu từ Lead",
                           data=to_excel_multi({"Cần xử lý của tôi": followup_df(need, load_requests(), my_e2m),
                                                "Yêu cầu từ Lead": req_df}),
                           file_name=f"viec_can_xu_ly_{stamp()}.xlsx", mime=XLSX_MIME, key="fld_dl_need")
        section("Yêu cầu bổ sung từ Lead", f"{sum(r['status'] == 'Mở' for r in mine)} yêu cầu đang chờ bạn")
        if not mine:
            st.success("Không có yêu cầu nào từ Lead." if not toks else "Không có yêu cầu nào khớp mã cửa hàng đã tìm.")
        for r in mine:
            with st.container(border=True):
                st.markdown(f"**{r['store']} · {r['kind']} · {r['item']}**  \n`{r['plan']}`")
                st.caption(f"Gửi lúc {r['created']} · Lead: {r['from_lead']}")
                st.write(r["message"])
                if r.get("reason"):
                    st.warning(f"Ghi chú QC: {r['reason']}")
                if r["status"] == "Mở":
                    reply = st.text_input("Phản hồi (không bắt buộc)", key=f"fr_{r['id']}")
                    if st.button("✅ Tôi đã bổ sung xong", key=f"fd_{r['id']}", type="primary"):
                        update_request(r["id"], status="Đã bổ sung", done_at=now_str(), field_reply=reply)
                        st.rerun()
                else:
                    st.success(f"Bạn đã báo bổ sung lúc {r['done_at']} – chờ Lead xác nhận.")
        section("Plan bị từ chối / cần làm lại")
        d = Pq[Pq["Bị từ chối"]]
        if d.empty:
            st.success("Không có plan nào bị từ chối.")
        else:
            d = d.sort_values(["Quá hạn", "Số ngày chưa bổ sung"], ascending=[False, False])
            show_df(pd.DataFrame({"Mã cửa hàng": d["store"], "Hạng mục": d["Hạng mục"], "Tên plan": d["Tên Plan"],
                                  "Ngày trả về (Ngày update)": d["Ngày trả về"].map(fmt_date),
                                  "Số ngày chưa bổ sung": d["Số ngày chưa bổ sung"].astype(int),
                                  "Quá hạn": np.where(d["Quá hạn"], "⏰ Quá hạn", ""),
                                  "Lý do": d["Ghi chú QC"].replace("", "Chưa có ghi chú QC")}), height=260,
                    column_config={"Lý do": st.column_config.TextColumn(width="large")})
        section("Plan chưa làm xong")
        d = Pq[Pq["_st"] == "NOT_FIELD"]
        if d.empty:
            st.success("Bạn không còn plan nào chưa làm.")
        else:
            show_df(pd.DataFrame({"Mã cửa hàng": d["store"], "Nghiệp vụ": d["Nghiệp vụ"], "Hạng mục": d["Hạng mục"],
                                  "Tên plan": d["Tên Plan"]}), height=260)
    with t2:
        q2 = st.text_area("🔎 Tìm mã cửa hàng / tên plan", key="fld_q2", height=70,
                          placeholder="Dán 1 hoặc nhiều mã cửa hàng, cách nhau bằng dấu phẩy, khoảng trắng hoặc xuống dòng")
        f1, f2 = st.columns(2)
        sel_st = f1.multiselect("Tình trạng", list(STATUS_LABEL.values()), default=[], key="fld_status")
        sel_kind = f2.multiselect("Nghiệp vụ", sorted(P["Nghiệp vụ"].unique()), default=[], key="fld_kind")
        d = P
        if sel_st:
            d = d[d["_st"].map(STATUS_LABEL).isin(sel_st)]
        if sel_kind:
            d = d[d["Nghiệp vụ"].isin(sel_kind)]
        d = text_filter(token_filter(d, ["store", "Tên Plan"], q2), ["store", "Tên Plan"], search)
        st.caption(f"Đang hiển thị {len(d)} / {len(P)} plan")
        show_df(pd.DataFrame({"Nghiệp vụ": d["Nghiệp vụ"], "Mã cửa hàng": d["store"], "Hạng mục": d["Hạng mục"],
                              "Tên plan": d["Tên Plan"], "Tình trạng": d["_st"].map(STATUS_LABEL),
                              "Ghi chú QC": d["Ghi chú QC"]}), height=480)
        st.download_button(f"📥 Xuất Excel – {len(d)} plan đang hiển thị",
                           data=to_excel_multi({"Plan của tôi": followup_df(d, load_requests(), my_e2m)}),
                           file_name=f"plan_cua_toi_{stamp()}.xlsx", mime=XLSX_MIME, key="fld_dl_all")
    with t3:
        if IV is None or IV.empty:
            st.info("Bạn chưa có bài phỏng vấn Plus nào được chấm.")
        else:
            d = IV.copy()
            d["Kết luận"] = d["pct"].apply(lambda v: eval_pct(v, THR))
            show_df(pd.DataFrame({"Nhân viên được phỏng vấn": d["employee_name"], "MSNV": d["employee_id"],
                                  "Mã cửa hàng": d["store_code"], "Plus": d["plus_item"], "Điểm": d["score"],
                                  "Điểm tối đa": d["max_score"], "% điểm": d["pct"], "Kết luận": d["Kết luận"]}).sort_values("% điểm"),
                    height=420, column_config={"% điểm": st.column_config.NumberColumn(format="%.1f%%")})


def tab_accounts(P):
    users = load_users(users_signature())
    if users.empty:
        st.warning("Chưa có file users.csv nên chưa bật đăng nhập: bất kỳ ai có link đều thấy toàn bộ dữ liệu.")
        return
    src = users_source()
    st.info("Đang dùng bản chỉnh sửa lưu trên máy chủ." if src is USERS_LIVE else
            "Đang dùng file users.csv trên GitHub. Khi bạn bấm Lưu, thay đổi được lưu trên máy chủ và có hiệu lực ngay." if src is not None else
            "Đang dùng danh sách tài khoản tích hợp sẵn trong app (chưa thấy users.csv trên GitHub). Khi bạn bấm Lưu, thay đổi được lưu trên máy chủ và có hiệu lực ngay.")
    if GH:
        st.success("💾 Tài khoản và mật khẩu được tự lưu sang repo dữ liệu GitHub, không mất khi app khởi động lại.")
    else:
        st.warning("Bản chỉnh sửa lưu trên máy chủ sẽ mất khi app khởi động lại. Sau khi sửa xong, bấm **Tải users.csv** "
               "bên dưới và upload lên GitHub (ghi đè users.csv) để giữ lâu dài.")
    fields = ["hash", "active", "role", "lead", "field_names", "display_name"]
    base_t = {r["key"]: tuple(r[c] for c in fields) for _, r in base_users().iterrows()}
    cur_t = {r["key"]: tuple(r[c] for c in fields) for _, r in users.iterrows()}
    changed = [k for k, v in cur_t.items() if base_t.get(k) != v] + [k for k in base_t if k not in cur_t]
    n_locked = int((users["active"] == "0").sum())
    st.caption(f"Tổng {len(users)} tài khoản · {len(users) - n_locked} đang hoạt động · {n_locked} đã khóa")
    if changed and not GH:
        st.error(f"{len(changed)} tài khoản đang có mật khẩu/thông tin/trạng thái khác bản gốc trên GitHub (do nhân viên tự đổi mật khẩu hoặc admin chỉnh sửa). "
                 "Các thay đổi này **mất khi app khởi động lại**: hãy bấm **📥 Tải users.csv hiện tại** ở dưới rồi upload ghi đè `users.csv` lên GitHub.")
    msg = st.session_state.pop("acct_msg", None)
    if msg:
        st.success(msg)
    ud_ = users_file_diff()
    if len(ud_):
        st.warning(f"File users.csv trên GitHub thiếu hoặc ghi khác bản mới nhất tích hợp trong app ở {len(ud_)} tài khoản "
                   "(ví dụ tên / Lead / tên người thực hiện chưa cập nhật). Bấm nút để cập nhật các tài khoản này; "
                   "mật khẩu của tài khoản đã có được giữ nguyên.")
        show_df(ud_, height=min(60 + 36 * len(ud_), 240))
        if st.button(f"🔄 Cập nhật {len(ud_)} tài khoản theo bản mới nhất", type="primary", key="acct_sync_btn"):
            keys_ = [str(x).strip().lower() for x in ud_["Tài khoản"]]
            st.session_state["acct_msg"] = f"Đã cập nhật {sync_users_from_embedded(keys_)} tài khoản theo bản mới nhất."
            st.rerun()
    pws = st.session_state.get("acct_pw")
    if pws:
        section("Mật khẩu ban đầu (chỉ hiện một lần)", "Gửi riêng cho từng người; tải về ngay vì sẽ không xem lại được")
        show_df(pd.DataFrame(pws))
        c1, c2 = st.columns([1, 1])
        with c1:
            st.download_button("📥 Tải danh sách mật khẩu (Excel)", data=pw_xlsx_bytes(pws), key="acct_pw_dl",
                               file_name="mat_khau_moi.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with c2:
            if st.button("Đã lưu, ẩn danh sách này", key="acct_pw_hide"):
                st.session_state.pop("acct_pw", None)
                st.rerun()

    cnt = P["Field name"].fillna("").apply(norm).value_counts().to_dict()
    uidx = users.reset_index(drop=True).copy()
    uidx["_plans"] = uidx["field_names"].apply(
        lambda s: int(sum(cnt.get(norm(x), 0) for x in str(s).split("|"))) if str(s).strip() else 0)
    llog = load_login_log()["users"]
    _now = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh")
    sts = [login_state(llog.get(k), _now) for k in uidx["key"]]
    uidx["_lstate"] = [x[0] for x in sts]
    uidx["_ever"] = [x[1] for x in sts]
    uidx["_online"] = [x[2] for x in sts]
    uidx["_last"] = [fmt_ts(llog.get(k, {}).get("last", "") or llog.get(k, {}).get("last_seen", "")) for k in uidx["key"]]
    uidx["_first"] = [fmt_ts(llog.get(k, {}).get("first", "")) for k in uidx["key"]]
    uidx["_lcount"] = [int(llog.get(k, {}).get("count", 0) or 0) for k in uidx["key"]]
    known_leads = sorted(set(stores["Lead"]) - {""}) if not stores.empty else []
    me_key = USER["email"].strip().lower()
    me_rows = uidx.index[uidx["key"] == me_key].tolist()
    me_id = int(me_rows[0]) if me_rows else None

    section("Lọc tài khoản", "Lọc để tìm nhanh tài khoản cần sửa, khóa hoặc xóa. 'Có plan trong đợt này' dựa trên đợt đang chọn ở thanh bên trái.")
    lead_opts = ["Tất cả"] + sorted({x for x in uidx["lead"] if x}) + ["(chưa gán Lead)"]
    f1, f2, f3 = st.columns([1.3, 1.2, 1])
    f_lead = f1.selectbox("Lead", lead_opts, key="acct_f_lead")
    f_role = f2.multiselect("Vai trò", list(VALID_ROLES), key="acct_f_role")
    f_stat = f3.selectbox("Trạng thái", ["Tất cả", "Hoạt động", "Đã khóa"], key="acct_f_stat")
    f4, f5, f6 = st.columns([1.2, 1.2, 1.4])
    f_use = f4.selectbox("Có plan trong đợt này", ["Tất cả", "Có plan", "Không có plan"], key="acct_f_use")
    f_login = f5.selectbox("Đăng nhập", ["Tất cả", "Chưa đăng nhập", "Đã đăng nhập", "Đang online"], key="acct_f_login")
    f_q = f6.text_input("🔎 Tìm theo email / tên", key="acct_f_q")
    m = pd.Series(True, index=uidx.index)
    if f_lead == "(chưa gán Lead)":
        m &= uidx["lead"].eq("")
    elif f_lead != "Tất cả":
        m &= uidx["lead"].eq(f_lead)
    if f_role:
        m &= uidx["role"].isin(f_role)
    if f_stat != "Tất cả":
        m &= uidx["active"].eq("0" if f_stat == "Đã khóa" else "1")
    if f_use == "Có plan":
        m &= uidx["_plans"] > 0
    elif f_use == "Không có plan":
        m &= uidx["_plans"] == 0
    if f_login == "Chưa đăng nhập":
        m &= ~uidx["_ever"]
    elif f_login == "Đã đăng nhập":
        m &= uidx["_ever"]
    elif f_login == "Đang online":
        m &= uidx["_online"]
    view_u = uidx[m]
    if f_q.strip():
        view_u = token_filter(view_u, ["email", "display_name"], f_q)
    st.caption(f"Đang lọc {len(view_u)} / {len(uidx)} tài khoản")

    section("Tình trạng đăng nhập", "Ai đã đăng nhập, ai chưa đăng nhập, ai đang online (hoạt động trong " + str(ONLINE_MIN) + " phút gần nhất). Áp dụng bộ lọc ở trên.")
    n_ever, n_on = int(view_u["_ever"].sum()), int(view_u["_online"].sum())
    lc = st.columns(3)
    lc[0].metric("Đã đăng nhập", f"{n_ever} / {len(view_u)}")
    lc[1].metric("Chưa đăng nhập", len(view_u) - n_ever)
    lc[2].metric("Đang online", n_on)
    st.caption("Lịch sử ghi từ khi bật tính năng này và lưu trên máy chủ: mất khi app khởi động lại. "
               "Bấm 'Tải lịch sử' định kỳ; sau khi khởi động lại, nạp file đó vào ô bên dưới để khôi phục.")
    lg = view_u.assign(**{"Trạng thái đăng nhập": view_u["_lstate"]})[
        ["email", "display_name", "role", "lead", "Trạng thái đăng nhập", "_last", "_lcount", "_first"]].rename(columns={
        "email": "Tài khoản", "display_name": "Tên", "role": "Vai trò", "lead": "Lead", "_last": "Lần đăng nhập gần nhất",
        "_lcount": "Số lần đăng nhập", "_first": "Lần đầu đăng nhập"})
    lg = lg.assign(_o=lg["Trạng thái đăng nhập"].map({"🟢 Đang online": 0, "✅ Đã đăng nhập": 1, "⚪ Chưa đăng nhập": 2})).sort_values(
        ["_o", "Tài khoản"]).drop(columns="_o")
    show_df(lg, height=300)
    d1, d2, d3 = st.columns([1.2, 1.2, 2])
    d1.download_button("📥 Xuất Excel – tình trạng đăng nhập", data=to_excel_multi({"Tình trạng đăng nhập": lg}),
                       file_name=f"tinh_trang_dang_nhap_{stamp()}.xlsx", mime=XLSX_MIME, key="acct_login_xlsx")
    d2.download_button("💾 Tải lịch sử (CSV)", data=login_log_csv(), file_name="login_log.csv", mime="text/csv", key="acct_login_csv")
    up_log = d3.file_uploader("Nạp lại lịch sử đăng nhập (CSV đã tải)", type=["csv"], key="acct_login_up")
    if up_log is not None and st.session_state.get("_log_up_name") != (up_log.name, up_log.size):
        try:
            st.success(f"Đã nạp lịch sử của {merge_login_log(up_log.getvalue())} tài khoản.")
            st.session_state["_log_up_name"] = (up_log.name, up_log.size)
        except Exception as e:  # noqa: BLE001
            st.error(f"File không đúng định dạng: {e}")

    base = view_u[["email", "role", "display_name", "lead", "field_names"]].copy()
    base.insert(0, "_id", view_u.index)
    base.insert(3, "status", view_u["active"].map(lambda a: "Đã khóa" if a == "0" else "Hoạt động"))
    section("Chỉnh sửa tài khoản", "Sửa trực tiếp trong bảng (đổi cột Trạng thái để khóa / mở khóa). Thêm dòng mới ở cuối bảng; chọn dòng rồi nhấn Delete để xóa tài khoản. Chỉ các dòng đang lọc bị ảnh hưởng.")
    sig_f = abs(hash((f_lead, tuple(f_role), f_stat, f_use, f_login, f_q))) % 10**8
    ed = editor(base, num_rows="dynamic", height=430, key=f"acct_editor_{sig_f}", column_config={
        "_id": None,
        "email": st.column_config.TextColumn("Tài khoản (email)", required=True),
        "role": st.column_config.SelectboxColumn("Vai trò", options=list(VALID_ROLES), required=True),
        "status": st.column_config.SelectboxColumn("Trạng thái", options=["Hoạt động", "Đã khóa"], required=True),
        "display_name": st.column_config.TextColumn("Tên nhân viên / tên hiển thị"),
        "lead": st.column_config.SelectboxColumn("Lead", options=[""] + known_leads),
        "field_names": st.column_config.TextColumn("Tên người thực hiện trong plan (nhiều tên cách nhau bằng |)", width="large")})
    b1, b2 = st.columns([1, 3])
    with b1:
        save = st.button("💾 Lưu thay đổi", type="primary", key="acct_save")
    with b2:
        st.download_button("📥 Tải users.csv hiện tại (để cập nhật GitHub)", key="acct_csv_dl", file_name="users.csv",
                           data=users[USER_SAVE_COLS].to_csv(index=False).encode("utf-8"), mime="text/csv")
    if save:
        new, new_pw, errs = apply_user_edits(users, ed, me_id, known_leads, scope=set(view_u.index))
        if errs:
            for e in errs:
                st.error(e)
        else:
            save_users(new)
            st.session_state["acct_pw"] = new_pw or None
            st.session_state["acct_msg"] = f"Đã lưu {len(new)} tài khoản." + (f" Đã cấp mật khẩu cho {len(new_pw)} tài khoản mới." if new_pw else "")
            if not new_pw:
                st.session_state.pop("acct_pw", None)
            st.rerun()

    reset_admin_section(users)
    section("Đặt lại mật khẩu ngẫu nhiên", "Cách nhanh: tạo mật khẩu mới ngẫu nhiên ngay, mật khẩu cũ mất hiệu lực (admin gửi mật khẩu mới cho người dùng)")
    pick = st.multiselect("Chọn tài khoản", users["email"].tolist(), key="acct_reset_pick")
    if st.button("🔑 Đặt lại mật khẩu cho tài khoản đã chọn", disabled=not pick, key="acct_reset_btn"):
        newdf, out = reset_passwords(users, {p.strip().lower() for p in pick})
        save_users(newdf)
        st.session_state["acct_pw"] = out
        st.session_state["acct_msg"] = f"Đã đặt lại mật khẩu cho {len(out)} tài khoản."
        st.rerun()

    section("Khóa / mở khóa tài khoản", "Khóa: người dùng không đăng nhập được, nếu đang đăng nhập sẽ bị đăng xuất ngay; dữ liệu và mật khẩu được giữ nguyên. Mở khóa để dùng lại.")
    lock_pick = st.multiselect("Chọn tài khoản", users["email"].tolist(), key="acct_lock_pick")
    l1, l2 = st.columns(2)
    for col, label_, val, key_ in [(l1, "🔒 Khóa tài khoản đã chọn", "0", "acct_lock_btn"), (l2, "🔓 Mở khóa tài khoản đã chọn", "1", "acct_unlock_btn")]:
        with col:
            if st.button(label_, disabled=not lock_pick, key=key_):
                keys_ = {p.strip().lower() for p in lock_pick}
                if val == "0" and me_key in keys_:
                    st.error("Không thể tự khóa tài khoản đang đăng nhập.")
                else:
                    u2 = users.reset_index(drop=True).copy()
                    u2.loc[u2["key"].isin(keys_), "active"] = val
                    if val == "0" and not ((u2["role"] == "admin") & (u2["active"] == "1")).any():
                        st.error("Phải còn ít nhất một tài khoản Quản trị đang hoạt động.")
                    else:
                        save_users(u2)
                        st.session_state["acct_msg"] = f"Đã {'khóa' if val == '0' else 'mở khóa'} {len(keys_)} tài khoản."
                        st.rerun()

    section("Xóa tài khoản không hoạt động", "Dùng bộ lọc ở trên (ví dụ Lead + 'Không có plan', hoặc Trạng thái 'Đã khóa') để thu hẹp danh sách, rồi chọn tài khoản cần xóa. Tài khoản đang đăng nhập không xóa được.")
    cand = view_u[view_u["key"] != me_key]
    st.caption(f"{len(cand)} tài khoản trong bộ lọc hiện tại có thể xóa")
    if cand.empty:
        st.info("Không có tài khoản nào trong bộ lọc hiện tại.")
    else:
        prev = cand[["email", "role", "display_name", "lead", "active", "_plans"]].rename(columns={
            "email": "Tài khoản", "role": "Vai trò", "display_name": "Tên", "lead": "Lead", "_plans": "Số plan (đợt này)"})
        prev["Trạng thái"] = prev.pop("active").map(lambda a: "🔒 Đã khóa" if a == "0" else "🟢 Hoạt động")
        show_df(prev[["Tài khoản", "Vai trò", "Trạng thái", "Tên", "Lead", "Số plan (đợt này)"]], height=260)
        sel_all = st.checkbox("Chọn tất cả tài khoản đang lọc", key="acct_del_all")
        pick_del = st.multiselect("Tài khoản cần xóa", cand["email"].tolist(), default=cand["email"].tolist() if sel_all else [],
                                  key=f"acct_del_pick_{int(sel_all)}_{sig_f}")
        conf = st.checkbox(f"Tôi xác nhận xóa {len(pick_del)} tài khoản đã chọn", key=f"acct_del_conf_{len(pick_del)}")
        if st.button("🗑️ Xóa tài khoản đã chọn", disabled=not (pick_del and conf), type="primary", key="acct_del_btn"):
            keys_ = {p.strip().lower() for p in pick_del}
            remaining = uidx[~uidx["key"].isin(keys_)]
            if me_key in keys_:
                st.error("Không thể xóa tài khoản đang đăng nhập.")
            elif not ((remaining["role"] == "admin") & (remaining["active"] == "1")).any():
                st.error("Phải còn ít nhất một tài khoản Quản trị đang hoạt động.")
            else:
                save_users(remaining)
                st.session_state["acct_msg"] = f"Đã xóa {len(keys_)} tài khoản."
                st.rerun()

    show = users.assign(**{"Số tên Field": users["field_names"].apply(lambda s: len([x for x in str(s).split("|") if x.strip()])),
                           "Số plan (đợt này)": users["field_names"].apply(
                               lambda s: int(sum(cnt.get(norm(x), 0) for x in str(s).split("|")) if str(s).strip() else 0))})
    section("Thống kê tài khoản", "Mật khẩu không hiển thị (chỉ lưu dạng băm)")
    show["Trạng thái"] = show["active"].map(lambda a: "🔒 Đã khóa" if a == "0" else "🟢 Hoạt động")
    show_df(show[["email", "role", "Trạng thái", "display_name", "lead", "Số tên Field", "Số plan (đợt này)"]].rename(columns={
        "email": "Tài khoản", "role": "Vai trò", "display_name": "Tên", "lead": "Lead"}), height=320)
    known = {norm(n) for s in users["field_names"] for n in str(s).split("|") if norm(n)}
    miss = pd.Series({k: v for k, v in cnt.items() if k and k not in known}).sort_values(ascending=False)
    section("Tên người thực hiện chưa có tài khoản", "Các plan này chỉ Lead và Quản trị thấy; thêm tài khoản (hoặc thêm tên vào cột 'Tên người thực hiện') để họ tự xem")
    if miss.empty:
        st.success("Mọi người thực hiện plan đều đã có tài khoản.")
    else:
        show_df(miss.rename_axis("Tên (không dấu)").reset_index(name="Số plan"), height=260)


def qc_group(nv, ht):
    if nv == "Trade":
        return "Trade DTV" if ht == "DTV" else "Trade CPS (CellphoneS)"
    if nv == "Plus":
        return "Audit Plus"
    return "Mystery CAMPUS" if ht == "CAMPUS" else "Mystery CPS"


AGE_BINS = [-1, 1, 3, 7, 10_000]
AGE_LABELS = ["0–1 ngày", "2–3 ngày", "4–7 ngày", "Trên 7 ngày"]
QC_COLORS = {"Đã duyệt": "#12b76a", "Từ chối": "#f04438", "Chưa chấm": "#f79009"}


def tab_qc(P):
    P = need_cols(P.copy(), {"auditor": "", "QM": "NONE", "Chờ QM": False, "th_date": pd.NaT})
    f = P[P["Field done"]].copy()
    if f.empty:
        st.info("Chưa có plan nào Field xong nên chưa có gì để QC.")
        return
    ref = P["Ngày update"].max()
    if pd.isna(ref):
        ref = pd.Timestamp.now().normalize()
    f["th_date"] = pd.to_datetime(f["th_date"], errors="coerce")
    f["Nhóm"] = [qc_group(a, b) for a, b in zip(f["Nghiệp vụ"], f["Hệ thống"])]
    f["QC viên"] = f["auditor"].replace("", "(chưa giao QC viên)")
    f["t1"] = np.select([f["QC"].eq("DONE"), f["Bị từ chối"]], ["Đã duyệt", "Từ chối"], "Chưa chấm")
    f["Tồn (ngày)"] = (ref.normalize() - f["th_date"]).dt.days.clip(lower=0)
    f["Quản lý chờ"] = f["Chờ QM"].astype(bool)
    st.caption(f"Số liệu tính đến {ref:%d/%m/%Y} (ngày cập nhật mới nhất trong file raw). "
               "QC viên = cấp chấm đầu; QC Manager = cấp duyệt thứ hai (chỉ tính plan QC viên đã duyệt xong). "
               "'Tồn' = số ngày từ lúc Field thực hiện đến ngày số liệu.")
    n, d, r = len(f), int((f["t1"] == "Đã duyệt").sum()), int((f["t1"] == "Từ chối").sum())
    w, qw = int((f["t1"] == "Chưa chấm").sum()), int(f["Quản lý chờ"].sum())
    cards = [kpi_card("Plan Field đã up", n, "kể cả plan bị QC trả về"),
             kpi_card("QC viên đã xử lý", f"{d + r}/{n}", f"duyệt {d} · từ chối {r}", pct(d + r, n)),
             kpi_card("QC viên CHƯA CHẤM", w, "plan chờ QC viên", None, bad=True),
             kpi_card("QC Manager chưa duyệt", qw, "plan QC viên đã duyệt, chờ Manager", None, bad=True),
             kpi_card("Tồn lâu nhất", f"{int(f.loc[f['t1'] == 'Chưa chấm', 'Tồn (ngày)'].max() or 0) if w else 0} ngày",
                      "plan chờ QC viên lâu nhất")]
    st.markdown('<div class="kpi-row">' + "".join(cards) + "</div>", unsafe_allow_html=True)

    def summarize(g):
        gw = g[g["t1"] == "Chưa chấm"]
        done_ = int((g["t1"] == "Đã duyệt").sum())
        rej_ = int((g["t1"] == "Từ chối").sum())
        return pd.Series({
            "Field đã up": len(g), "QC viên – đã duyệt": done_, "QC viên – từ chối": rej_, "QC viên – CHƯA CHẤM": len(gw),
            "% QC viên đã xử lý": pct(done_ + rej_, len(g)),
            "QC Manager – đã duyệt": int((g["QC"].eq("DONE") & g["QM"].eq("DONE")).sum()),
            "QC Manager – chưa duyệt": int(g["Quản lý chờ"].sum()),
            "Tồn lâu nhất (ngày)": int(gw["Tồn (ngày)"].max()) if len(gw) and gw["Tồn (ngày)"].notna().any() else 0,
            "Tồn trung bình (ngày)": round(float(gw["Tồn (ngày)"].mean()), 1) if len(gw) and gw["Tồn (ngày)"].notna().any() else 0.0})

    order = ["Trade CPS (CellphoneS)", "Trade DTV", "Audit Plus", "Mystery CPS", "Mystery CAMPUS"]
    by = pd.DataFrame({k: summarize(g) for k, g in f.groupby("Nhóm")}).T.reindex([o for o in order if o in set(f["Nhóm"])])
    for c_ in by.columns:
        by[c_] = pd.to_numeric(by[c_])
    tot = summarize(f).to_frame("TỔNG CỘNG").T
    by_show = pd.concat([by, tot]).rename_axis("Nghiệp vụ").reset_index()
    for c_ in ["Field đã up", "QC viên – đã duyệt", "QC viên – từ chối", "QC viên – CHƯA CHẤM", "QC Manager – đã duyệt",
               "QC Manager – chưa duyệt", "Tồn lâu nhất (ngày)"]:
        by_show[c_] = pd.to_numeric(by_show[c_]).astype(int)
    section("QC chưa chấm theo từng nghiệp vụ")
    show_df(by_show, column_config=PCT_CFG(["% QC viên đã xử lý"]))

    a, b = st.columns(2)
    with a:
        ch = by.rename_axis("Nhóm").reset_index()[["Nhóm", "QC viên – đã duyệt", "QC viên – từ chối", "QC viên – CHƯA CHẤM"]].rename(columns={
            "QC viên – đã duyệt": "Đã duyệt", "QC viên – từ chối": "Từ chối", "QC viên – CHƯA CHẤM": "Chưa chấm"})
        bar_chart(ch, "Nhóm", ["Đã duyệt", "Từ chối", "Chưa chấm"], "QC viên: đã duyệt / từ chối / chưa chấm", barmode="stack")
    with b:
        ch2 = by.rename_axis("Nhóm").reset_index()[["Nhóm", "QC viên – CHƯA CHẤM", "QC Manager – chưa duyệt"]].rename(columns={
            "QC viên – CHƯA CHẤM": "Chờ QC viên", "QC Manager – chưa duyệt": "Chờ QC Manager"})
        fig = px.bar(ch2, x="Nhóm", y=["Chờ QC viên", "Chờ QC Manager"], barmode="group", text_auto=True,
                     title="Tồn đọng chờ QC theo cấp", color_discrete_map={"Chờ QC viên": "#f79009", "Chờ QC Manager": "#7a5af8"})
        fig.update_yaxes(title_text="Số plan")
        show_chart(fig)

    wait = f[f["t1"] == "Chưa chấm"].copy()
    if not wait.empty:
        wait["Độ tồn"] = pd.cut(wait["Tồn (ngày)"].fillna(0), bins=AGE_BINS, labels=AGE_LABELS)
        ag = wait.groupby(["Độ tồn", "Nhóm"], observed=False).size().reset_index(name="Số plan")
        fig = px.bar(ag, x="Độ tồn", y="Số plan", color="Nhóm", barmode="stack", text_auto=True,
                     title="Plan chờ QC viên theo độ tồn (ngày kể từ lúc Field thực hiện)")
        show_chart(fig)

    section("Hiệu suất từng QC viên", "Tính theo plan được giao cho từng QC viên (cột 'Tên Auditor' trong raw)")
    proc = f[f["t1"] != "Chưa chấm"]
    def per_qc(name, g):
        gw = g[g["t1"] == "Chưa chấm"]
        return {"QC viên": name, "Được giao (Field xong)": len(g), "Đã duyệt": int((g["t1"] == "Đã duyệt").sum()),
                "Từ chối": int((g["t1"] == "Từ chối").sum()), "Chưa chấm": len(gw),
                "% đã xử lý": pct(len(g) - len(gw), len(g)),
                "Tồn lâu nhất (ngày)": int(gw["Tồn (ngày)"].max()) if len(gw) and gw["Tồn (ngày)"].notna().any() else 0}

    q = pd.DataFrame([per_qc(k, g) for k, g in f.groupby("QC viên")])
    spd = (proc["Ngày update"].dt.normalize() - proc["th_date"]).dt.days.clip(lower=0).groupby(proc["QC viên"]).mean().round(1)
    q["Ngày từ Field đến cập nhật cuối (TB, ước tính)"] = q["QC viên"].map(spd)
    q = q.sort_values("Chưa chấm", ascending=False).reset_index(drop=True)
    show_df(q, column_config=PCT_CFG(["% đã xử lý"]))
    bar_chart(q.melt(id_vars="QC viên", value_vars=["Đã duyệt", "Từ chối", "Chưa chấm"], var_name="Tình trạng", value_name="Số plan"),
              "QC viên", "Số plan", "Khối lượng và tồn đọng từng QC viên", barmode="stack", color="Tình trạng",
              color_discrete_map=QC_COLORS)

    section("Danh sách plan QC viên chưa chấm", "Dùng để đôn đốc, sắp xếp theo độ tồn giảm dần")
    c1, c2 = st.columns(2)
    sel_g = c1.multiselect("Lọc nghiệp vụ", order, key="qc_flt_g")
    sel_q = c2.multiselect("Lọc QC viên", sorted(wait["QC viên"].unique()), key="qc_flt_q")
    lst = wait
    if sel_g:
        lst = lst[lst["Nhóm"].isin(sel_g)]
    if sel_q:
        lst = lst[lst["QC viên"].isin(sel_q)]
    lst = lst.sort_values("Tồn (ngày)", ascending=False)
    out = pd.DataFrame({"Nghiệp vụ": lst["Nhóm"], "Hạng mục": lst["Hạng mục"], "Mã cửa hàng": lst["store"], "Lead": lst["Lead"],
                        "Tên plan": lst["Tên Plan"], "QC viên được giao": lst["QC viên"],
                        "Ngày Field thực hiện": lst["th_date"].dt.strftime("%d/%m/%Y"), "Tồn (ngày)": lst["Tồn (ngày)"],
                        "Trạng thái QC": lst["QC"].map(QC_LABEL)})
    show_df(out, height=420)
    if not out.empty:
        dl_button(out, "QC_chua_cham", "QC_chua_cham.xlsx", "dl_qc_wait")
    mg = f[f["Quản lý chờ"]]
    with st.expander(f"Plan chờ QC Manager duyệt ({len(mg)})"):
        outm = pd.DataFrame({"Nghiệp vụ": mg["Nhóm"], "Hạng mục": mg["Hạng mục"], "Mã cửa hàng": mg["store"], "Lead": mg["Lead"],
                             "Tên plan": mg["Tên Plan"], "QC viên đã duyệt": mg["QC viên"],
                             "Tồn (ngày)": mg["Tồn (ngày)"], "Trạng thái Manager": mg["QM"].map(QC_LABEL)}).sort_values("Tồn (ngày)", ascending=False)
        show_df(outm, height=360)
        if not outm.empty:
            dl_button(outm, "QCManager_chua_duyet", "QC_Manager_chua_duyet.xlsx", "dl_qm_wait")


def lead_directory():
    """Danh sách (tên Lead, email) lấy từ tài khoản Lead; Lead chưa có tài khoản thì email để trống."""
    u = load_users(users_signature())
    ld = u[(u["role"] == "lead") & (u["active"] != "0")]
    out = [(r["lead"], r["email"]) for _, r in ld.iterrows() if r["lead"]]
    names = {x[0] for x in out}
    out += [(x, "") for x in sorted(set(stores["Lead"]) - {""} - names)]
    return out


def unresolved_stores(P, ovr):
    """Cửa hàng chưa xác định rõ Lead: chưa có trong danh sách, chưa gán Lead, raw ghi Lead khác, hoặc người thực hiện thuộc team Lead khác."""
    ud = load_users(users_signature())
    name_lead = {}
    for _, r_ in ud[ud["role"] == "field"].iterrows():
        for n_ in str(r_["field_names"]).split("|"):
            if norm(n_):
                name_lead.setdefault(norm(n_), set()).add(r_["Lead"] if "Lead" in r_ else r_["lead"])
    known = set(stores["Mã cửa hàng"])
    confirmed = set(ovr["store"]) if ovr is not None and not ovr.empty else set()
    rows = []
    for code, g in P.groupby("store"):
        if not code or code in confirmed:
            continue
        assigned = g["Lead"].iloc[0]
        raw = sorted({x for x in g["lead_raw"] if x})
        team = set()
        for n_ in g["Field name"].fillna("").map(norm):
            team |= name_lead.get(n_, set())
        team.discard("")
        reasons = []
        if code not in known:
            reasons.append("Chưa có trong danh sách cửa hàng")
        if assigned in ("", "Chưa gán"):
            reasons.append("Chưa gán Lead")
        if raw and assigned not in raw:
            reasons.append("Raw ghi Lead: " + ", ".join(raw))
        if team and assigned not in team:
            reasons.append("Người thực hiện thuộc team: " + ", ".join(sorted(team)))
        if not reasons:
            continue
        if code in known:  # cửa hàng đã có trong danh sách: ưu tiên team người thực hiện, rồi Lead đang gán, rồi raw
            sug = sorted(team)[0] if len(team) == 1 else (assigned if assigned not in ("", "Chưa gán") else (raw[0] if len(raw) == 1 else ""))
        else:  # cửa hàng mới (ví dụ CAMPUS): ưu tiên Lead ghi trong raw, rồi team người thực hiện
            sug = raw[0] if len(raw) == 1 else (sorted(team)[0] if len(team) == 1 else "")
        rows.append({"store": code, "Hệ thống": g["Hệ thống"].iloc[0], "Lý do": " · ".join(reasons), "Lead hiện tại": assigned,
                     "Lead theo raw": ", ".join(raw), "Lead theo team": ", ".join(sorted(team)), "Gợi ý": sug,
                     "Số plan": len(g), "Người thực hiện": ", ".join(sorted({clean_name(x) for x in g["Field name"] if clean_name(x)})[:3])})
    return pd.DataFrame(rows, columns=["store", "Hệ thống", "Lý do", "Lead hiện tại", "Lead theo raw", "Lead theo team", "Gợi ý",
                                       "Số plan", "Người thực hiện"])


def assign_unresolved_ui(unres, ctx):
    leads = lead_directory()
    labels = [f"{l} — {e}" if e else l for l, e in leads]
    by_name = {l: lab for (l, _), lab in zip(leads, labels)}
    MAXR = 60
    shown = unres.head(MAXR)
    if len(unres) > MAXR:
        st.caption(f"Hiển thị {MAXR}/{len(unres)} cửa hàng, phần còn lại xử lý ở tab 🧭 Phân luồng Lead.")
    choices = {}
    for _, r in shown.iterrows():
        with st.container(border=True):
            c1, c2 = st.columns([2.2, 1.6])
            c1.markdown(f"**{r['store']}** · {r['Hệ thống']} · {r['Số plan']} plan  \n{r['Lý do']}"
                        + (f"  \nNgười thực hiện: {r['Người thực hiện']}" if r["Người thực hiện"] else ""))
            dflt = by_name.get(r["Gợi ý"])
            choices[r["store"]] = c2.selectbox("Gán cho Lead (tên — email)", ["— chọn Lead —"] + labels,
                                               index=(labels.index(dflt) + 1) if dflt in labels else 0,
                                               key=f"asg_{ctx}_{r['store']}", label_visibility="collapsed")
    n_ok = sum(1 for v in choices.values() if v != "— chọn Lead —")
    if st.button(f"💾 Lưu phân luồng ({n_ok} cửa hàng)", disabled=n_ok == 0, type="primary", key=f"asg_save_{ctx}"):
        save_store_overrides([{"store": s, "lead": v.split(" — ")[0]} for s, v in choices.items() if v != "— chọn Lead —"],
                             by=USER["email"])
        st.session_state["route_msg"] = f"Đã phân luồng {n_ok} cửa hàng."
        st.rerun()


def tab_routing(P, unres):
    ovr = load_store_overrides()
    leads = lead_directory()
    labels = [f"{l} — {e}" if e else l for l, e in leads]
    msg = st.session_state.pop("route_msg", None)
    if msg:
        st.success(msg)
    st_tbl = P.groupby("store").agg(**{"Hệ thống": ("Hệ thống", "first"), "Lead": ("Lead", "first"), "Số plan": ("Tên Plan", "size"),
                                       "Địa chỉ": ("Địa chỉ", "first")}).reset_index()
    n_unassigned = int(st_tbl["Lead"].isin(["", "Chưa gán"]).sum())
    c = st.columns(4)
    c[0].metric("Cửa hàng có plan trong raw", len(st_tbl))
    c[1].metric("Đã gán Lead", len(st_tbl) - n_unassigned)
    c[2].metric("Chưa xác định rõ Lead", len(unres))
    c[3].metric("Admin đã phân luồng thủ công", len(ovr))
    if not GH and not len(ovr) == 0 and STORE_OVR_LIVE.exists():
        st.warning("Phân luồng thủ công đang lưu trên máy chủ, **mất khi app khởi động lại**. Bấm **📥 Tải store_lead_override.csv** "
                   "ở cuối trang rồi upload lên GitHub (cùng thư mục với app.py) để giữ lâu dài.")
    sd = store_file_diff()
    if len(sd):
        st.warning(f"File store_master.csv trên GitHub đang ghi Lead khác với bản mới nhất tích hợp trong app ở {len(sd)} cửa hàng "
                   "(file cũ trên GitHub đang đè bản mới). Bấm nút bên dưới để áp dụng Lead của bản mới nhất, "
                   "hoặc upload store_master.csv mới lên GitHub.")
        show_df(sd, height=min(60 + 36 * len(sd), 260))
        if st.button(f"🔄 Áp dụng Lead bản mới nhất cho {len(sd)} cửa hàng", type="primary", key="route_sync_btn"):
            save_store_overrides([{"store": r["Mã cửa hàng"], "lead": r["Lead bản mới nhất"]} for _, r in sd.iterrows()], by=USER["email"])
            st.session_state["route_msg"] = f"Đã áp dụng Lead bản mới nhất cho {len(sd)} cửa hàng."
            st.rerun()
    section("Cửa hàng chưa xác định rõ Lead", "Chưa có trong danh sách cửa hàng, chưa gán Lead, hoặc raw / người thực hiện chỉ về Lead khác")
    if unres.empty:
        st.success("Mọi cửa hàng có plan trong raw đều đã xác định rõ Lead.")
    else:
        assign_unresolved_ui(unres, "tab")

    section("Số cửa hàng theo Lead", "Dùng để chắc chắn không thiếu cửa hàng ở dashboard nào")
    em = dict(leads)
    cnt = st_tbl.pivot_table(index="Lead", columns="Hệ thống", values="store", aggfunc="count", fill_value=0)
    cnt["Tổng"] = cnt.sum(axis=1)
    cnt.insert(0, "Email Lead", [em.get(i, "") for i in cnt.index])
    show_df(cnt.rename_axis("Lead").reset_index())

    section("Phân luồng lại cửa hàng", "Chọn cửa hàng rồi gán sang Lead khác (tên và email). Có hiệu lực ngay ở dashboard của các Lead.")
    f1, f2 = st.columns([1, 2])
    flt_lead = f1.selectbox("Lọc theo Lead hiện tại", ["Tất cả"] + sorted(set(st_tbl["Lead"])), key="route_flt_lead")
    flt_q = f2.text_input("🔎 Tìm mã cửa hàng (dán nhiều mã được)", key="route_flt_q")
    d = st_tbl if flt_lead == "Tất cả" else st_tbl[st_tbl["Lead"] == flt_lead]
    d = token_filter(d, ["store", "Địa chỉ"], flt_q)
    st.caption(f"{len(d)} cửa hàng đang lọc")
    pick = st.multiselect("Chọn cửa hàng cần phân luồng", d["store"].tolist(), key="route_pick",
                          format_func=lambda s: f"{s} ({d.loc[d['store'] == s, 'Lead'].iloc[0]})" if (d["store"] == s).any() else s)
    tgt = st.selectbox("Gán cho Lead (tên — email)", ["— chọn Lead —"] + labels, key="route_target")
    if st.button(f"➡️ Gán {len(pick)} cửa hàng cho Lead đã chọn", disabled=not pick or tgt == "— chọn Lead —", type="primary", key="route_btn"):
        save_store_overrides([{"store": s, "lead": tgt.split(" — ")[0]} for s in pick], by=USER["email"])
        st.session_state["route_msg"] = f"Đã gán {len(pick)} cửa hàng cho {tgt}."
        st.rerun()

    section("Lưu lại và xuất file")
    src = st_tbl["store"].map(lambda s: "Admin phân luồng" if s in set(ovr["store"]) else ("Danh sách cửa hàng" if s in set(default_stores["Mã cửa hàng"]) else "Theo raw"))
    full = pd.DataFrame({"Mã cửa hàng": st_tbl["store"], "Hệ thống": st_tbl["Hệ thống"], "Địa chỉ": st_tbl["Địa chỉ"], "Lead": st_tbl["Lead"],
                         "Email Lead": st_tbl["Lead"].map(lambda x: em.get(x, "")), "Nguồn gán": src, "Số plan": st_tbl["Số plan"]})
    e1, e2 = st.columns(2)
    e1.download_button("📥 Tải store_lead_override.csv (để lưu lên GitHub)", key="route_dl_csv", file_name="store_lead_override.csv", mime="text/csv",
                       data=ovr.to_csv(index=False).encode("utf-8"))
    e2.download_button("📥 Xuất Excel – danh sách cửa hàng theo Lead", key="route_dl_xlsx", file_name=f"cua_hang_theo_lead_{stamp()}.xlsx",
                       mime=XLSX_MIME, data=to_excel_multi({"Cửa hàng theo Lead": full}))
    if len(ovr):
        section("Phân luồng thủ công đã lưu")
        show_df(ovr.assign(**{"Email Lead": ovr["lead"].map(lambda x: em.get(x, ""))}).rename(columns={
            "store": "Mã cửa hàng", "lead": "Lead", "time": "Lưu lúc", "by": "Người lưu"}), height=240)


def reset_requests_ui(ctx):
    """Danh sách yêu cầu cấp mã đang chờ; admin bấm Cấp mã (mã hiện một lần) hoặc Từ chối."""
    pend = pending_resets()
    if not pend:
        st.success("Không có yêu cầu cấp mã nào đang chờ.")
        return
    st.caption("Bấm 'Cấp mã', mã hiện **một lần**: gửi riêng cho người dùng (Zalo/tin nhắn). Họ nhập mã ở tab 'Kích hoạt / Quên MK' trên màn hình đăng nhập.")
    for r in pend:
        with st.container(border=True):
            c1, c2, c3 = st.columns([3.2, 1.1, 1])
            c1.markdown(f"**{r['email']}** · khai báo: {r.get('name') or '—'}  \nGhi chú: {r.get('note') or '—'} · gửi lúc {fmt_ts(r.get('created', ''))}")
            if c2.button("🔑 Cấp mã", key=f"rs_issue_{ctx}_{r['id']}", type="primary"):
                code, exp = issue_reset_code(r["email"], USER["email"], name=r.get("name", ""), note=r.get("note", ""))
                st.success(f"Mã cho {r['email']} (hết hạn {fmt_ts(exp)}), chỉ hiện một lần:")
                st.code(code, language=None)
            if c3.button("Từ chối", key=f"rs_rej_{ctx}_{r['id']}"):
                reject_reset(r["id"])
                st.rerun()


def reset_admin_section(users):
    section("Cấp mã kích hoạt / đặt lại mật khẩu",
            "Người dùng tự bấm 'Kích hoạt / Quên MK' trên màn hình đăng nhập; admin cấp mã một lần cho họ tự đặt mật khẩu mới")
    cfg = smtp_cfg()
    st.caption("🟢 Đã bật gửi mã tự động qua email: người dùng nhận mã trong email (hiệu lực 1 giờ), admin không cần cấp tay."
               if cfg else "⚪ Chưa bật gửi email tự động: yêu cầu của người dùng sẽ hiện ở đây để admin cấp mã (hướng dẫn bật email nằm trong phần trả lời của người hỗ trợ).")
    st.markdown("**Yêu cầu đang chờ**")
    reset_requests_ui("tab")
    st.markdown("**Tạo mã trực tiếp cho tài khoản** (kích hoạt tài khoản mới hoặc người dùng nhờ qua Zalo)")
    pick = st.multiselect("Chọn tài khoản", users["email"].tolist(), key="rs_direct_pick")
    if st.button("🔑 Tạo mã cho các tài khoản đã chọn", disabled=not pick, key="rs_direct_btn"):
        out = []
        for e in pick:
            code, exp = issue_reset_code(e, USER["email"])
            out.append({"Tài khoản": e, "Mã dùng một lần": code, "Hết hạn": fmt_ts(exp)})
        st.success(f"Đã tạo {len(out)} mã (hiệu lực {RESET_HOURS_ADMIN} giờ, chỉ hiện một lần). Gửi riêng cho từng người:")
        show_df(pd.DataFrame(out))
        st.download_button("📥 Tải danh sách mã (Excel)", data=to_excel_multi({"Mã dùng một lần": pd.DataFrame(out)}),
                           file_name=f"ma_kich_hoat_{stamp()}.xlsx", mime=XLSX_MIME, key="rs_direct_dl")
    hist = load_resets()
    if hist:
        with st.expander(f"Lịch sử cấp mã ({len(hist)})"):
            h = pd.DataFrame(hist[::-1])
            cols = {"email": "Tài khoản", "status": "Trạng thái", "created": "Yêu cầu lúc", "issued_by": "Người cấp",
                    "expires": "Hết hạn", "used_at": "Dùng lúc"}
            for c in cols:
                if c not in h.columns:
                    h[c] = ""
            h = h[list(cols)].rename(columns=cols)
            for c in ["Yêu cầu lúc", "Hết hạn", "Dùng lúc"]:
                h[c] = h[c].map(fmt_ts)
            show_df(h.head(100), height=260)


# =====================================================================
# Lương Field Lead (chỉ Admin) – theo cơ chế bảng lương CellphoneS (Field Lead)
# =====================================================================
SAL_FILE = DATA_DIR / "salary_config.json"
SAL_REPO = find_file("salary_config.json")
ROSTER_LIVE = DATA_DIR / "salary_roster.csv"
ROSTER_REPO = find_file("salary_roster.csv")
ROSTER_COLS = ["Họ tên", "Field Lead", "Số tiền chuyển khoản", "Ghi chú"]
LEAD_ALIAS = {"Anh Tiến": "Đỗ Quang Tiến", "Anh Nam": "Vũ Hoài Nam", "Anh Nghĩa": "Trần Trung Nghĩa", "Anh Cảnh": "Ngô Tuấn Cảnh"}
LEAD_SHORT = {v: k for k, v in LEAD_ALIAS.items()}
SAL_DEFAULT = {
    "period": "", "basis": "qc",  # qc = chỉ tính khi QC đã duyệt; up = tính cả plan Field đã up (kể cả chờ QC)
    "trade_hi": 200000, "trade_lo": 250000,        # cost visit Trade Audit: Hà Nội/HCM/Bình Dương và tỉnh khác
    "plus_cps": 50000, "plus_dtv": 75000, "myst": 250000,   # cost visit Trade Audit Plus (CPS/DTV) và Khách hàng bí mật
    "sup_trade": 50000, "sup_plus_cps": 15000, "sup_plus_dtv": 20000, "sup_myst": 50000,  # cost hỗ trợ Lead
    "photo": 30000, "reject": 20000,               # trừ Admin hỗ trợ up hình / trừ plan từ chối-bổ sung (mỗi mục)
    "data_mat": 30000, "vipham": 50000,            # cộng hỗ trợ data mất (mỗi lượt) / trừ vi phạm (mỗi lỗi) – theo bảng lương tháng 10/2026
    "late_in": 0.2, "late_after": 0.5,             # trễ tiến độ trong / sau thời gian bổ sung: trừ 20% / 50% phí dịch vụ của lượt
    "hi_provinces": ["Hà Nội", "Hồ Chí Minh", "Bình Dương"],
    "no_support_leads": ["Trần Trung Nghĩa"],      # Lead không nhận cost hỗ trợ Lead (như bảng lương tháng 4)
    "campus_on": True,  # kỳ có CAMPUS: chỉ tháng nào có cơ sở CAMPUS mới tính (từ 12/2026 mặc định tắt)
    "campus": 800000, "sup_campus": 0, "qc_campus": 45000,  # CAMPUS: 800.000 đ / cơ sở hoàn thành; QC Campus 45.000 đ / cơ sở
    "count": {"Trade": {"L1": True, "L2": True}, "Plus": {"L1": True, "L2": True}, "Mystery": {"L1": True, "L2": False},
              "DTV": {"L1": True, "L2": False}, "Campus": {"L1": True, "L2": False}},
    "photo_counts": {}, "reject_override": {},
}


def sal_load():
    p = SAL_FILE if SAL_FILE.exists() else SAL_REPO
    try:
        if p is not None and Path(p).exists():
            return sal_merge(json.loads(Path(p).read_text("utf-8")))
    except Exception:  # noqa: BLE001
        pass
    return sal_merge({})


def sal_save(cfg):
    with _log_lock():
        DATA_DIR.mkdir(exist_ok=True)
        tmp = SAL_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), "utf-8")
        tmp.replace(SAL_FILE)
        persist(SAL_FILE)


def prov_of_code(code, hi=None):
    """Nhóm tỉnh tính cost visit suy ra từ mã cửa hàng (HNO / HCM / BDU), còn lại là Others."""
    seg = str(code).split("-")[1] if "-" in str(code) else ""
    return {"HNO": "Hà Nội", "HCM": "Hồ Chí Minh", "BDU": "Bình Dương"}.get(seg, "Others")


def salary_store_units(rounds, cfg):
    """Số lượt tính lương theo từng cửa hàng và đợt. Trade Audit: đủ hạng mục của cửa hàng trong đợt; Plus: đủ số bài Plus tối thiểu;
    Mystery: có plan Mystery hoàn thành. basis='qc' chỉ tính khi QC đã duyệt; 'up' tính cả plan Field đã up."""
    basis, recs = cfg.get("basis", "qc"), {}
    for label, short in (("Lần 1", "L1"), ("Lần 2", "L2")):
        P = rounds.get(label)
        if P is None or P.empty:
            continue
        sp = store_progress_df(P)
        for _, r in sp.iterrows():
            e = recs.setdefault(r["store"], {"store": r["store"], "Lead": r["Lead"], "Hệ thống": r["Hệ thống"]})
            comp = list(r["comp"].values())
            tr = all(v["st"] == "DONE" for v in comp) if basis == "qc" else all(v["up"] for v in comp)
            pl = int((r["Plus hoàn thành"] if basis == "qc" else r["Plus đã up"]) >= r["Plus cần"]) if r["Plus cần"] else 0
            e[f"Trade_{short}"], e[f"Plus_{short}"] = int(tr), pl
        cp = P[P["Hệ thống"] == "CAMPUS"] if cfg.get("campus_on", True) else P.iloc[0:0]
        if len(cp):  # CAMPUS: 1 cơ sở hoàn thành khi mọi plan của cơ sở đã hoàn thành (QC duyệt) / đã up
            colc = "Hoàn thành" if basis == "qc" else "Đã up"
            for code, g in cp.groupby("store"):
                e = recs.setdefault(code, {"store": code, "Lead": g["Lead"].iloc[0], "Hệ thống": "CAMPUS"})
                e[f"Camp_{short}"] = int(bool(g[colc].all()))
        my = P[(P["Nghiệp vụ"] == "Mystery") & (P["Hệ thống"] != "CAMPUS")]
        if len(my):
            col = "Hoàn thành" if basis == "qc" else "Đã up"
            for code, g in my.groupby("store"):
                e = recs.setdefault(code, {"store": code, "Lead": g["Lead"].iloc[0], "Hệ thống": "CPS"})
                e[f"Myst_{short}"] = int(bool(g[col].any()))
    cols = ["Trade_L1", "Trade_L2", "Plus_L1", "Plus_L2", "Myst_L1", "Myst_L2", "Camp_L1", "Camp_L2"]
    df = pd.DataFrame(list(recs.values()), columns=["store", "Lead", "Hệ thống"] + cols)
    df[cols] = df[cols].fillna(0).astype(int)
    df["Province"] = df["store"].map(prov_of_code)
    cnt = cfg["count"]
    tr_cps = sum(df[f"Trade_{s}"] * int(bool(cnt["Trade"][s])) for s in ("L1", "L2"))
    tr_dtv = sum(df[f"Trade_{s}"] * int(bool(cnt.get("DTV", {"L1": True, "L2": False})[s])) for s in ("L1", "L2"))
    df["Trade"] = np.where(df["Hệ thống"] == "DTV", tr_dtv, tr_cps)
    df["Plus"] = sum(df[f"Plus_{s}"] * int(bool(cnt["Plus"][s])) for s in ("L1", "L2"))
    df["Mystery"] = sum(df[f"Myst_{s}"] * int(bool(cnt["Mystery"][s])) for s in ("L1", "L2"))
    df["Campus"] = sum(df[f"Camp_{s}"] * int(bool(cnt.get("Campus", {"L1": True, "L2": False})[s])) for s in ("L1", "L2"))
    return df.sort_values(["Lead", "Hệ thống", "store"]).reset_index(drop=True)


def salary_rows(units, cfg):
    """Dòng lương theo Lead × Hệ thống × Tỉnh (giống sheet 'Bang luong'): số lượng × đơn giá + hỗ trợ Lead."""
    if units.empty:
        return pd.DataFrame()
    units = units.copy()
    if "Campus" not in units.columns:
        units["Campus"] = 0
    units = units[units[["Trade", "Plus", "Mystery", "Campus"]].sum(axis=1) > 0]  # chỉ cửa hàng có lượt tính lương
    g = units.groupby(["Lead", "Hệ thống", "Province"]).agg(**{"Số cửa hàng": ("store", "nunique"), "Trade Audit": ("Trade", "sum"),
                                                              "Trade Audit Plus": ("Plus", "sum"), "Khách hàng bí mật": ("Mystery", "sum"),
                                                              "Campus": ("Campus", "sum")}).reset_index()
    g = g[(g[["Trade Audit", "Trade Audit Plus", "Khách hàng bí mật", "Campus"]].sum(axis=1) > 0)].copy()
    if g.empty:
        return g
    hi = g["Province"].isin(cfg["hi_provinces"])
    cps = g["Hệ thống"] == "CPS"
    g["Cost visit Trade"] = np.where(hi, cfg["trade_hi"], cfg["trade_lo"])
    g["Cost visit Plus"] = np.where(cps, cfg["plus_cps"], cfg["plus_dtv"])
    g["Cost visit Mystery"] = cfg["myst"]
    g["Cost Campus"] = cfg["campus"]
    sup = ~g["Lead"].isin(cfg["no_support_leads"])
    g["Lương thực hiện"] = (g["Trade Audit"] * g["Cost visit Trade"] + g["Trade Audit Plus"] * g["Cost visit Plus"]
                            + g["Khách hàng bí mật"] * g["Cost visit Mystery"] + g["Campus"] * g["Cost Campus"])
    g["Hỗ trợ Lead"] = np.where(sup, g["Trade Audit"] * cfg["sup_trade"]
                                + g["Trade Audit Plus"] * np.where(cps, cfg["sup_plus_cps"], cfg["sup_plus_dtv"])
                                + g["Khách hàng bí mật"] * cfg["sup_myst"] + g["Campus"] * cfg["sup_campus"], 0)
    return g.reset_index(drop=True)


def salary_rejects(rounds):
    """Số plan từng bị QC trả về trong kỳ theo Lead (mỗi plan tính một lần), cộng cả hai đợt."""
    tot = {}
    for P in rounds.values():
        if P is None or P.empty or "Từng bị trả về" not in P.columns:
            continue
        for ld, n in P[P["Từng bị trả về"] & (P["Hệ thống"] != "CAMPUS")].groupby("Lead").size().items():  # CAMPUS không thuộc cơ chế lương
            tot[ld] = tot.get(ld, 0) + int(n)
    return tot


def salary_by_lead(rows, rejects, cfg):
    if rows.empty:
        return pd.DataFrame()
    g = rows.groupby("Lead").agg(**{"Số cửa hàng được tính": ("Số cửa hàng", "sum"), "Trade Audit": ("Trade Audit", "sum"),
                                   "Trade Audit Plus": ("Trade Audit Plus", "sum"), "Khách hàng bí mật": ("Khách hàng bí mật", "sum"),
                                   "Campus": ("Campus", "sum"), "Lương thực hiện": ("Lương thực hiện", "sum"), "Hỗ trợ Lead": ("Hỗ trợ Lead", "sum")}).reset_index()
    ro = cfg.get("reject_override", {})
    g["Plan từ chối/bổ sung"] = g["Lead"].map(lambda l: int(ro[l]) if l in ro and str(ro[l]).strip() != "" else int(rejects.get(l, 0)))
    g["Số mục admin hỗ trợ up hình"] = g["Lead"].map(lambda l: int(cfg.get("photo_counts", {}).get(l, 0) or 0))
    g["Trừ admin hỗ trợ up hình"] = g["Số mục admin hỗ trợ up hình"] * cfg["photo"]
    g["Trừ từ chối/bổ sung"] = g["Plan từ chối/bổ sung"] * cfg["reject"]
    g["TỔNG LƯƠNG"] = g["Lương thực hiện"] + g["Hỗ trợ Lead"] - g["Trừ admin hỗ trợ up hình"] - g["Trừ từ chối/bổ sung"]
    g.insert(1, "Tên trong bảng lương", g["Lead"].map(lambda x: LEAD_SHORT.get(x, x)))
    return g


def roster_load():
    p = ROSTER_LIVE if ROSTER_LIVE.exists() else ROSTER_REPO
    try:
        if p is not None and Path(p).exists():
            d = pd.read_csv(p, dtype=str).fillna("")
            for c in ROSTER_COLS:
                if c not in d.columns:
                    d[c] = ""
            d["Số tiền chuyển khoản"] = pd.to_numeric(d["Số tiền chuyển khoản"], errors="coerce").fillna(0).astype(int)
            return d[ROSTER_COLS]
    except Exception:  # noqa: BLE001
        pass
    return pd.DataFrame(columns=ROSTER_COLS).astype({"Số tiền chuyển khoản": int})


def roster_save(df):
    with _log_lock():
        DATA_DIR.mkdir(exist_ok=True)
        tmp = ROSTER_LIVE.with_suffix(".tmp")
        df[ROSTER_COLS].to_csv(tmp, index=False, encoding="utf-8")
        tmp.replace(ROSTER_LIVE)
        persist(ROSTER_LIVE)


def _clean_roster(df):
    d = df.copy()
    d["Họ tên"] = d["Họ tên"].fillna("").astype(str).str.strip()
    d = d[d["Họ tên"] != ""]
    d["Field Lead"] = d["Field Lead"].fillna("").astype(str)
    d["Ghi chú"] = d["Ghi chú"].fillna("").astype(str)
    d["Số tiền chuyển khoản"] = pd.to_numeric(d["Số tiền chuyển khoản"], errors="coerce").fillna(0).astype(int)
    return d[ROSTER_COLS].reset_index(drop=True)


def roster_from_xlsx(xlsx_bytes):
    """Đọc danh sách nhân sự nhận lương và Lead từ sheet 'Chuyen khoan' của file bảng lương (không lấy CCCD/tài khoản ngân hàng)."""
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), read_only=True, data_only=True)
    ws = wb["Chuyen khoan"]
    rows = []
    for r in ws.iter_rows(min_row=13, max_col=15, values_only=True):
        name, lead = r[3], r[14]
        if r[1] and str(r[1]).upper().startswith("TỔNG"):
            break
        if name and lead:
            rows.append({"Họ tên": str(name).strip(), "Field Lead": LEAD_ALIAS.get(str(lead).strip(), str(lead).strip()),
                         "Số tiền chuyển khoản": 0, "Ghi chú": ""})
    return pd.DataFrame(rows, columns=ROSTER_COLS)


def vnd(x):
    try:
        return f"{int(round(float(x))):,}".replace(",", ".")
    except (TypeError, ValueError):
        return ""


def month_raw_paths(sel):
    return sorted(DATA_DIR.glob(f"{PAYROLL_RAW_PREFIX}{sel}_*.xlsx"))


def salary_rounds(paths=None):
    """Dữ liệu hai đợt để tính lương: Lần 1 đầy đủ, Lần 2 chỉ Trade Audit CPS và Audit Plus.
    paths = các file raw cả tháng của kỳ (một file chứa cả Lần 1 và Lần 2, phân biệt bằng cột 'Chấm'; hoặc 2 file riêng)."""
    if paths:
        out = {}
        for label in ("Lần 1", "Lần 2"):
            frames = []
            for p in paths:
                try:
                    P = compute_all(p.read_bytes(), label, stores, DEFAULT_MAX, CAMPUS_KW, APP_VERSION)["P"]
                except Exception:  # noqa: BLE001
                    continue
                if not P.empty:
                    frames.append(P)
            if not frames:
                continue
            P = pd.concat(frames, ignore_index=True).drop_duplicates("Tên Plan", keep="last")
            if label == "Lần 2":
                P = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & (P["Hệ thống"] == "CPS")]
            if len(P):
                out[label] = mark_returned(add_overdue(P.reset_index(drop=True)), update=False)
        return out
    out = {}
    for label, pre in (("Lần 1", "l1"), ("Lần 2", "l2")):
        b = st.session_state.get(f"{pre}_bytes")
        if b is None:
            continue
        P = compute_all(b, label, stores, DEFAULT_MAX, CAMPUS_KW, APP_VERSION)["P"]
        if P.empty:
            continue
        if label == "Lần 2":
            P = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & (P["Hệ thống"] == "CPS")]
        out[label] = mark_returned(add_overdue(P.reset_index(drop=True)))
    return out


PER_FILE = DATA_DIR / "salary_periods.json"
PER_REPO = find_file("salary_periods.json")


def per_load():
    p = PER_FILE if PER_FILE.exists() else PER_REPO
    try:
        return json.loads(Path(p).read_text("utf-8")) if p is not None and Path(p).exists() else {}
    except Exception:  # noqa: BLE001
        return {}


def per_save(d):
    with _log_lock():
        DATA_DIR.mkdir(exist_ok=True)
        tmp = PER_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
        tmp.replace(PER_FILE)
        persist(PER_FILE)


def per_label(k):
    try:
        y, m = k.split("-")
        return f"Tháng {m}/{y}"
    except ValueError:
        return k


def sal_merge(d):
    cfg = json.loads(json.dumps(SAL_DEFAULT))
    d = dict(d or {})
    if d and "campus" not in d:  # cấu hình phiên bản cũ (trước khi có CAMPUS/DTV): dùng quy tắc tính lượt mới
        d.pop("count", None)
    for k, v in d.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    for k in ("Trade", "Plus", "Mystery", "DTV", "Campus"):
        cfg["count"].setdefault(k, SAL_DEFAULT["count"][k])
    return cfg


def campus_default(key):
    """CAMPUS chỉ có ở một số tháng: từ kỳ 2026-12 trở đi mặc định không tính (admin vẫn bật lại được nếu tháng đó có)."""
    return str(key) < "2026-12"


def per_new(D, key, from_key=None):
    """Tạo kỳ lương tháng mới: sao chép nhân sự, phân công cửa hàng và đơn giá từ kỳ trước (số tiền chuyển khoản đặt lại 0)."""
    if from_key and from_key in D:
        src = D[from_key]
        cfg_new = sal_merge(src.get("config"))
        cfg_new["campus_on"] = campus_default(key)
        D[key] = {"config": cfg_new, "roster": [{**r, "Số tiền chuyển khoản": 0} for r in src.get("roster", [])],
                  "store_lead": dict(src.get("store_lead", {})), "staff_store": dict(src.get("staff_store", {})),
                  "locked": False, "created": _now_iso(), "from": from_key}
    else:
        cfg_new = sal_load()
        cfg_new["campus_on"] = campus_default(key)
        D[key] = {"config": cfg_new, "roster": roster_load().to_dict("records"), "store_lead": {}, "staff_store": {},
                  "locked": False, "created": _now_iso(), "from": ""}
    return D[key]


def salary_store_pay(units, cfg):
    """Lương theo từng cửa hàng (cộng lại bằng đúng lương thực hiện + hỗ trợ Lead của Lead)."""
    u = units.copy()
    if "Campus" not in u.columns:
        u["Campus"] = 0
    hi, cps = u["Province"].isin(cfg["hi_provinces"]), u["Hệ thống"] == "CPS"
    t_cost, p_cost = np.where(hi, cfg["trade_hi"], cfg["trade_lo"]), np.where(cps, cfg["plus_cps"], cfg["plus_dtv"])
    u["Lương thực hiện"] = u["Trade"] * t_cost + u["Plus"] * p_cost + u["Mystery"] * cfg["myst"] + u["Campus"] * cfg["campus"]
    sup = ~u["Lead"].isin(cfg["no_support_leads"])
    u["Hỗ trợ Lead"] = np.where(sup, u["Trade"] * cfg["sup_trade"] + u["Plus"] * np.where(cps, cfg["sup_plus_cps"], cfg["sup_plus_dtv"])
                                + u["Mystery"] * cfg["sup_myst"] + u["Campus"] * cfg["sup_campus"], 0)
    u["Lương cửa hàng"] = u["Lương thực hiện"] + u["Hỗ trợ Lead"]
    u["Lượt"] = u["Trade"] + u["Plus"] + u["Mystery"] + u["Campus"]
    return u


def split_by_stores(roster, bylead, upay):
    """Chia tổng lương của từng Lead cho nhân sự trong team theo lương của các cửa hàng họ phụ trách (không có phân công thì chia đều)."""
    r = roster.copy().reset_index(drop=True)
    for _, rr in bylead.iterrows():
        idx = r.index[r["Field Lead"] == rr["Lead"]]
        if not len(idx):
            continue
        total = int(rr["TỔNG LƯƠNG"])
        w = np.array([float(upay.loc[upay["Nhân sự phụ trách"] == r.loc[i, "Họ tên"], "Lương cửa hàng"].sum()) for i in idx])
        if w.sum() <= 0:
            w = np.ones(len(idx))
        amt = (total * w / w.sum() // 1000 * 1000).astype(int)
        amt[int(np.argmax(w))] += total - int(amt.sum())
        r.loc[idx, "Số tiền chuyển khoản"] = amt
    return r


def parse_assign_file(name, data):
    """Đọc file cập nhật hằng tháng: cột Mã cửa hàng (bắt buộc), Lead và/hoặc Nhân sự phụ trách (tùy chọn)."""
    df = pd.read_csv(io.BytesIO(data), dtype=str) if str(name).lower().endswith(".csv") else pd.read_excel(io.BytesIO(data), dtype=str)
    cols = {norm(c): c for c in df.columns}
    c_store = next((v for k, v in cols.items() if "ma cua hang" in k or k in ("store", "ma ch")), None)
    c_lead = next((v for k, v in cols.items() if k.startswith("lead") or "field lead" in k), None)
    c_staff = next((v for k, v in cols.items() if "nhan su" in k or "nhan vien" in k or k == "staff"), None)
    if not c_store:
        raise ValueError("Thiếu cột 'Mã cửa hàng'")
    out = pd.DataFrame({"store": df[c_store].fillna("").map(norm_code),
                        "lead": df[c_lead].fillna("").map(lambda x: LEAD_ALIAS.get(str(x).strip(), str(x).strip())) if c_lead else "",
                        "staff": df[c_staff].fillna("").astype(str).str.strip() if c_staff else ""})
    return out[out["store"] != ""]


def salary_qc_campus(rounds, cfg):
    """Chi phí QC Campus (không cộng vào lương Lead): 45.000 đ cho mỗi cơ sở CAMPUS đã QC xong; chia cho các QC viên
    theo số plan mỗi người đã duyệt ở cơ sở đó."""
    rate, rec = float(cfg.get("qc_campus", 45000)), {}
    if not cfg.get("campus_on", True):
        return pd.DataFrame(columns=["QC viên", "Số cơ sở (quy đổi)", "Số plan đã QC", "Chi phí QC Campus"])
    for label, short in (("Lần 1", "L1"), ("Lần 2", "L2")):
        P = rounds.get(label)
        if P is None or P.empty or not bool(cfg["count"].get("Campus", {"L1": True, "L2": False})[short]):
            continue
        for code, g in P[P["Hệ thống"] == "CAMPUS"].groupby("store"):
            if not bool(g["Hoàn thành"].all()):
                continue
            w = g[g["auditor"].fillna("") != ""].groupby("auditor").size()
            if w.empty:
                w = pd.Series({"(chưa rõ QC viên)": len(g)})
            for aud, n in w.items():
                e = rec.setdefault(aud, {"cs": 0.0, "plan": 0, "amt": 0.0})
                e["cs"] += n / w.sum()
                e["plan"] += int(n)
                e["amt"] += rate * n / w.sum()
    df = pd.DataFrame([{"QC viên": k, "Số cơ sở (quy đổi)": round(v["cs"], 2), "Số plan đã QC": v["plan"], "Chi phí QC Campus": int(round(v["amt"]))}
                       for k, v in rec.items()], columns=["QC viên", "Số cơ sở (quy đổi)", "Số plan đã QC", "Chi phí QC Campus"])
    return df.sort_values("Chi phí QC Campus", ascending=False).reset_index(drop=True)


def salary_excel(period, rows, bylead, units, roster, cfg, qc=None):
    r = rows.copy()
    r.insert(0, "Stt", range(1, len(r) + 1))
    r["Field Lead"] = r["Lead"].map(lambda x: LEAD_SHORT.get(x, x))
    ded = bylead.set_index("Lead")
    first = ~r["Lead"].duplicated()
    nosup = r["Lead"].isin(cfg["no_support_leads"])
    r["Cost hỗ trợ Lead – Trade"] = np.where(nosup, 0, cfg["sup_trade"])
    r["Cost hỗ trợ Lead – Plus"] = np.where(nosup, 0, np.where(r["Hệ thống"] == "CPS", cfg["sup_plus_cps"], cfg["sup_plus_dtv"]))
    r["Cost hỗ trợ Lead – Mystery"] = np.where(nosup, 0, cfg["sup_myst"])
    r["Trừ admin hỗ trợ up hình"] = np.where(first, r["Lead"].map(ded["Trừ admin hỗ trợ up hình"]), 0)
    r["Trừ từ chối/bổ sung"] = np.where(first, r["Lead"].map(ded["Trừ từ chối/bổ sung"]), 0)
    r["Total lương"] = r["Lương thực hiện"] + r["Hỗ trợ Lead"] - r["Trừ admin hỗ trợ up hình"] - r["Trừ từ chối/bổ sung"]
    if "Campus" not in r.columns:
        r["Campus"], r["Cost Campus"] = 0, cfg.get("campus", 0)
    r["Total (số lượng)"] = r["Trade Audit"] + r["Trade Audit Plus"] + r["Khách hàng bí mật"] + r["Campus"]
    bang = r[["Stt", "Field Lead", "Hệ thống", "Province", "Trade Audit", "Trade Audit Plus", "Khách hàng bí mật", "Campus", "Total (số lượng)",
              "Cost visit Trade", "Cost visit Plus", "Cost visit Mystery", "Cost Campus", "Cost hỗ trợ Lead – Trade", "Cost hỗ trợ Lead – Plus",
              "Cost hỗ trợ Lead – Mystery", "Lương thực hiện", "Hỗ trợ Lead", "Trừ admin hỗ trợ up hình", "Trừ từ chối/bổ sung", "Total lương"]]
    tg = bylead.copy()
    mem = (roster.groupby("Field Lead").agg(**{"Số nhân sự nhận lương": ("Họ tên", "count"), "Đã phân bổ chuyển khoản": ("Số tiền chuyển khoản", "sum")})
           if not roster.empty else pd.DataFrame(columns=["Số nhân sự nhận lương", "Đã phân bổ chuyển khoản"]))
    tg = tg.merge(mem, left_on="Lead", right_index=True, how="left").fillna({"Số nhân sự nhận lương": 0, "Đã phân bổ chuyển khoản": 0})
    tg["Chênh lệch (Tổng lương − phân bổ)"] = tg["TỔNG LƯƠNG"] - tg["Đã phân bổ chuyển khoản"]
    ck = roster.copy()
    ck.insert(0, "STT", range(1, len(ck) + 1))
    ck["Field Lead"] = ck["Field Lead"].map(lambda x: LEAD_SHORT.get(x, x))
    cols = [c for c in ["store", "Lead", "Hệ thống", "Province", "Nhân sự phụ trách", "Trade_L1", "Trade_L2", "Plus_L1", "Plus_L2", "Myst_L1", "Myst_L2", "Camp_L1", "Camp_L2",
                        "Trade", "Plus", "Mystery", "Campus", "Lương thực hiện", "Hỗ trợ Lead", "Lương cửa hàng"] if c in units.columns]
    ct = units[cols].rename(columns={"store": "Mã cửa hàng", "Province": "Tỉnh (nhóm)", "Trade": "Lượt Trade tính lương",
                                     "Plus": "Lượt Plus tính lương", "Mystery": "Lượt Mystery tính lương", "Campus": "Lượt Campus tính lương"})
    info = pd.DataFrame({"Thông số": ["Kỳ lương", "Tính theo", "Cost visit Trade (HN/HCM/BD)", "Cost visit Trade (tỉnh khác)", "Cost visit Plus CPS", "Cost visit Plus DTV",
                                       "Cost visit Mystery", "CAMPUS (mỗi cơ sở)", "QC Campus (mỗi cơ sở, chi phí QC riêng)", "Hỗ trợ Lead – Trade", "Hỗ trợ Lead – Plus CPS",
                                       "Hỗ trợ Lead – Plus DTV", "Hỗ trợ Lead – Mystery", "Hỗ trợ Lead – CAMPUS", "Trừ admin hỗ trợ up hình (mỗi mục)", "Trừ từ chối/bổ sung (mỗi plan)", "Lead không nhận hỗ trợ"],
                         "Giá trị": [period, "QC đã duyệt" if cfg["basis"] == "qc" else "Field đã up (gồm chờ QC)", cfg["trade_hi"], cfg["trade_lo"], cfg["plus_cps"],
                                     cfg["plus_dtv"], cfg["myst"], cfg["campus"], cfg["qc_campus"], cfg["sup_trade"], cfg["sup_plus_cps"], cfg["sup_plus_dtv"],
                                     cfg["sup_myst"], cfg["sup_campus"], cfg["photo"],
                                     cfg["reject"], ", ".join(cfg["no_support_leads"]) or "—"]})
    if not cfg.get("campus_on", True):  # kỳ không có CAMPUS: bỏ mọi cột và dòng liên quan
        bang = bang.drop(columns=[c for c in ("Campus", "Cost Campus") if c in bang.columns])
        ct = ct.drop(columns=[c for c in ct.columns if "Campus" in c or "Camp_" in c])
        info = info[~info["Thông số"].str.contains("CAMPUS|Campus", regex=True)]
        qc = None
    sheets = {"Bang luong": bang, "Tong hop Lead": tg.drop(columns=[c for c in ("Campus",) if c in tg.columns and not cfg.get("campus_on", True)]),
              "Chi tiet cua hang": ct, "Chuyen khoan": ck}
    if qc is not None and len(qc):
        sheets["QC Campus"] = qc
    sheets["Co che"] = info
    return to_excel_multi(sheets)


# =====================================================================
# Bảng lương theo mẫu CellphoneS Field Lead (tháng 10/2026): Data theo lượt, khấu trừ, chia thu nhập cho nhân sự
# =====================================================================
_EMBEDDED_SAL_TEMPLATE = """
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"""
PROV_NAME = {'BGI': 'Bắc Giang', 'LSO': 'Lạng Sơn', 'GLA': 'Gia Lai', 'BNI': 'Bắc Ninh', 'HNO': 'Hà Nội', 'DNA': 'Đà Nẵng',
             'HTI': 'Hà Tĩnh', 'HDU': 'Hải Dương', 'HPH': 'Hải Phòng', 'HUE': 'Huế', 'NDI': 'Nam Định', 'NAN': 'Nghệ An',
             'PTH': 'Phú Thọ', 'QBI': 'Quảng Bình', 'QNI': 'Quảng Ninh', 'TBI': 'Thái Bình', 'TNG': 'Thái Nguyên',
             'NBI': 'Ninh Bình', 'THO': 'Thanh Hóa', 'VPH': 'Vĩnh Phúc', 'BDI': 'Bình Định', 'BPH': 'Bình Phước',
             'BTH': 'Bình Thuận', 'DLA': 'Đắk Lắk', 'KHO': 'Khánh Hoà', 'LDO': 'Lâm Đồng', 'NTH': 'Ninh Thuận',
             'QNG': 'Quảng Ngãi', 'TNI': 'Tây Ninh', 'BRI': 'Bà Rịa Vũng Tàu', 'BDU': 'Bình Dương', 'DON': 'Đồng Nai',
             'HCM': 'Hồ Chí Minh', 'BTR': 'Bến Tre', 'TGI': 'Tiền Giang', 'TVI': 'Trà Vinh', 'AGI': 'An Giang',
             'DTH': 'Đồng Tháp', 'LAN': 'Long An', 'BLI': 'Bạc Liêu', 'CMA': 'Cà Mau', 'CTH': 'Cần Thơ', 'KGI': 'Kiên Giang',
             'STR': 'Sóc Trăng', 'VLO': 'Vĩnh Long', 'VTA': 'Vũng Tàu'}
HM_TRADE, HM_PLUS, HM_KHBM = "Trade Audit", "Trade Audit Plus", "Khách hàng bí mật"
HM_LIST = [HM_TRADE, HM_PLUS, HM_KHBM]
SYS_ORDER = {"CPS": 0, "DTV": 1, "CAM": 2}
PROV_ORDER = {"Hà Nội": 0, "Hồ Chí Minh": 1, "Bình Dương": 2, "Others": 3}
LEAD_ORDER = ["Vũ Hoài Nam", "Đỗ Quang Tiến", "Ngô Tuấn Cảnh", "Trần Trung Nghĩa", "Giang Văn Huy"]
NO_PERF = "(chưa rõ người thực hiện)"
PAY_COMPONENTS = ["Lương thực hiện", "Hỗ trợ Lead", "Hỗ trợ data mất", "Trừ trễ tiến độ (trong thời gian)",
                  "Trừ trễ tiến độ (sau thời gian)", "Trừ vi phạm", "Trừ từ chối/bổ sung"]


def lead_rank(x):
    return (LEAD_ORDER.index(x) if x in LEAD_ORDER else len(LEAD_ORDER), str(x))


def tinh_of_code(code):
    parts = str(code).split("-")
    return PROV_NAME.get(parts[1], "") if len(parts) > 1 else ""


def _split_int(amount, weights):
    """Chia một số tiền nguyên theo trọng số; phần dư dồn cho người có trọng số lớn nhất để tổng khớp tuyệt đối."""
    amount = int(round(amount))
    names = list(weights)
    if not names:
        return {}
    tot = float(sum(weights.values())) or float(len(names))
    w = {n: (weights[n] if sum(weights.values()) else 1) for n in names}
    out = {n: int(amount * w[n] / tot) for n in names}
    out[max(names, key=lambda n: w[n])] += amount - sum(out.values())
    return out


def _fmt_dmy(v):
    try:
        return pd.Timestamp(v).strftime("%d/%m/%Y") if pd.notna(v) else ""
    except Exception:  # noqa: BLE001
        return ""


def payroll_ledger(rounds, cfg, PD):
    """Mỗi dòng = một LƯỢT tính lương (giống sheet Data của bảng lương): cửa hàng × đợt × hạng mục
    (Trade Audit / Trade Audit Plus / Khách hàng bí mật), kèm người thực hiện theo raw và các đánh dấu khấu trừ."""
    basis, cnt = cfg.get("basis", "qc"), cfg["count"]
    sl, marks = PD.get("store_lead", {}), PD.get("marks", {})
    colc = "Hoàn thành" if basis == "qc" else "Đã up"
    out = []

    def unit(short, label, code, sys_, hm, plans, lead):
        key = f"{short}|{code}|{hm}"
        names = plans["Field name"].map(clean_name).replace("", NO_PERF)
        perf = {k: int(v) for k, v in names.value_counts().items()}
        th = pd.to_datetime(plans["th_date"], errors="coerce") if "th_date" in plans.columns else pd.Series(pd.NaT, index=plans.index)
        last = plans.loc[th.fillna(pd.Timestamp(0)).idxmax()] if len(plans) else None
        mk = marks.get(key, {})
        out.append({"key": key, "Chấm": label, "Tên Plan": "" if last is None else str(last["Tên Plan"]), "Hệ thống": sys_,
                    "Mã cửa hàng": code, "Tên Leader": "" if last is None else str(last.get("lead_raw", "") or ""),
                    "Tỉnh": tinh_of_code(code), "Province": prov_of_code(code), "Field Lead": sl.get(code, lead) or "Chưa gán",
                    "Hạng mục": hm, "Ngày thực hiện": _fmt_dmy(th.max()),
                    "Trễ trong TG": bool(mk.get("in")), "Trễ sau TG": bool(mk.get("after")),
                    "Vi phạm": int(mk.get("vp", 0) or 0), "Data mất": bool(mk.get("mat")), "Note": str(mk.get("note", "") or ""),
                    "Người thực hiện": ", ".join(perf) if perf else NO_PERF, "_perf": perf,
                    "Người thụ hưởng thay thế": str(mk.get("ben", "") or ""), "Số plan": int(len(plans))})

    for label, short in (("Lần 1", "L1"), ("Lần 2", "L2")):
        P = rounds.get(label)
        if P is None or P.empty:
            continue
        sp = store_progress_df(P)
        best = pick_best(P[P["Nghiệp vụ"] == "Trade"])
        plus = P[P["Nghiệp vụ"] == "Plus"]
        for _, r in sp.iterrows():
            code, sys_ = r["store"], r["Hệ thống"]
            comp = list(r["comp"].values())
            tr_ok = all(v["st"] == "DONE" for v in comp) if basis == "qc" else all(v["up"] for v in comp)
            if tr_ok and cnt["Trade" if sys_ == "CPS" else "DTV"][short]:
                unit(short, label, code, sys_, HM_TRADE, best[best["store"] == code], r["Lead"])
            if r["Plus cần"] and cnt["Plus"][short]:
                n_ok = r["Plus hoàn thành"] if basis == "qc" else r["Plus đã up"]
                if n_ok >= r["Plus cần"]:
                    g = plus[plus["store"] == code]
                    unit(short, label, code, sys_, HM_PLUS, g[g[colc]], r["Lead"])
        if cnt["Mystery"][short]:
            my = P[(P["Nghiệp vụ"] == "Mystery") & (P["Hệ thống"] != "CAMPUS")]
            for code, g in my.groupby("store"):
                gg = g[g[colc]]
                if len(gg):
                    unit(short, label, code, "CPS", HM_KHBM, gg, g["Lead"].iloc[0])
        if cfg.get("campus_on", True) and cnt["Campus"][short]:
            for code, g in P[P["Hệ thống"] == "CAMPUS"].groupby("store"):
                if bool(g[colc].all()):
                    unit(short, label, code, "CAM", HM_KHBM, g, g["Lead"].iloc[0])
    return out


def payroll_rejects(rounds, PD):
    """Danh sách plan bị QC từ chối / yêu cầu bổ sung trong kỳ (giống sheet 'Data tu choi'); CAMPUS không thuộc cơ chế trừ."""
    sl, seen, out = PD.get("store_lead", {}), set(), []
    kind = {"Trade": HM_TRADE, "Plus": HM_PLUS, "Mystery": HM_KHBM}
    for label, P in rounds.items():
        if P is None or P.empty or "Từng bị trả về" not in P.columns:
            continue
        x = P[P["Từng bị trả về"] & (P["Hệ thống"] != "CAMPUS")]
        for _, r in x.iterrows():
            if r["Tên Plan"] in seen:
                continue
            seen.add(r["Tên Plan"])
            sys_ = "DTV" if r["Hệ thống"] == "DTV" else "CPS"
            out.append({"Tên plan": r["Tên Plan"], "Chấm": label, "Hệ thống": sys_, "Mã cửa hàng": r["store"],
                        "Tên nhân viên thực hiện": clean_name(r["Field name"]) or NO_PERF, "Tên Leader": r.get("lead_raw", "") or "",
                        "Trade audit type": kind.get(r["Nghiệp vụ"], r["Nghiệp vụ"]), "Tên auditer": r.get("auditor", "") or "",
                        "Số lần từ chối plan": int(r.get("Số lần bị trả về", 1) or 1), "Lý do (QC note)": r.get("Ghi chú QC", "") or "",
                        "Admin note": "", "Field Lead": sl.get(r["store"], r["Lead"]) or "Chưa gán", "Province": prov_of_code(r["store"])})
    return out


def unit_rates(u, cfg):
    """(phí visit, hỗ trợ Lead) của một lượt – đúng như các cột I:N của sheet Bang luong."""
    hi, sys_, hm = u["Province"] in cfg["hi_provinces"], u["Hệ thống"], u["Hạng mục"]
    if hm == HM_TRADE:
        v, s = (cfg["trade_hi"] if hi else cfg["trade_lo"]), cfg["sup_trade"]
    elif hm == HM_PLUS:
        v, s = (cfg["plus_cps"], cfg["sup_plus_cps"]) if sys_ == "CPS" else (cfg["plus_dtv"], cfg["sup_plus_dtv"])
    else:
        v, s = (cfg["campus"], cfg["sup_campus"]) if sys_ == "CAM" else (cfg["myst"], cfg["sup_myst"])
    if u["Field Lead"] in cfg["no_support_leads"]:
        s = 0
    return int(v), int(s)


def payroll_compute(ledger, rejects, cfg, PD):
    """Tính lương: bảng theo Lead × Hệ thống × Tỉnh (sheet Bang luong), tổng theo Lead, và chia chi tiết cho từng người nhận lương.
    Người nhận = người có tên trong raw; nếu nhập 'Người thụ hưởng thay thế' (theo lượt, hoặc theo người) thì chuyển cho người đó."""
    rep = {k: v for k, v in PD.get("replace", {}).items() if str(v).strip()}

    def ben(name):
        return str(rep.get(norm(name), "") or "").strip() or name

    lines = []

    def add(b, lead, comp, amt, perf, key="", note=""):
        if amt:
            lines.append({"Người nhận lương": b, "Field Lead": lead, "Khoản": comp, "Số tiền": int(amt),
                          "Người thực hiện (raw)": perf, "Mã lượt": key, "Ghi chú": note})

    li, la, vpr, mat = float(cfg["late_in"]), float(cfg["late_after"]), int(cfg["vipham"]), int(cfg["data_mat"])
    agg = {}
    for u in ledger:
        v, s = unit_rates(u, cfg)
        lead = u["Field Lead"]
        k = (lead, u["Hệ thống"], u["Province"])
        a = agg.setdefault(k, {"n": {h: 0 for h in HM_LIST}, "in": {h: 0 for h in HM_LIST}, "after": {h: 0 for h in HM_LIST},
                               "U": 0, "W": 0, "X": 0, "rate": {}})
        a["n"][u["Hạng mục"]] += 1
        a["rate"][u["Hạng mục"]] = (v, s)
        a["in"][u["Hạng mục"]] += int(u["Trễ trong TG"])
        a["after"][u["Hạng mục"]] += int(u["Trễ sau TG"])
        a["U"] += int(u["Data mất"])
        a["W"] += int(u["Vi phạm"])
        if u["Người thụ hưởng thay thế"].strip():
            w = {u["Người thụ hưởng thay thế"].strip(): 1}
            src = {u["Người thụ hưởng thay thế"].strip(): u["Người thực hiện"]}
        else:
            w, src = {}, {}
            for p, c in u["_perf"].items():
                b = ben(p)
                w[b] = w.get(b, 0) + c
                src[b] = ", ".join(x for x in [src.get(b, ""), p] if x)
        lp = ben(lead)
        key = u["key"]
        for b, x in _split_int(v, w).items():
            add(b, lead, "Lương thực hiện", x, src[b], key)
        add(lp, lead, "Hỗ trợ Lead", s, lead, key)
        for flag, rate, comp in (("Trễ trong TG", li, "Trừ trễ tiến độ (trong thời gian)"), ("Trễ sau TG", la, "Trừ trễ tiến độ (sau thời gian)")):
            if u[flag]:
                for b, x in _split_int(v * rate, w).items():
                    add(b, lead, comp, -x, src[b], key)
                add(lp, lead, comp, -int(round(s * rate)), lead, key)
        if u["Vi phạm"]:
            for b, x in _split_int(u["Vi phạm"] * vpr, w).items():
                add(b, lead, "Trừ vi phạm", -x, src[b], key)
        if u["Data mất"]:
            for b, x in _split_int(mat, w).items():
                add(b, lead, "Hỗ trợ data mất", x, src[b], key)
    rej_cnt = {}
    for r in rejects:
        k = (r["Field Lead"], r["Hệ thống"], r["Province"])
        agg.setdefault(k, {"n": {h: 0 for h in HM_LIST}, "in": {h: 0 for h in HM_LIST}, "after": {h: 0 for h in HM_LIST},
                           "U": 0, "W": 0, "X": 0, "rate": {}})["X"] += 1
        rej_cnt[r["Field Lead"]] = rej_cnt.get(r["Field Lead"], 0) + 1
        add(ben(r["Tên nhân viên thực hiện"]), r["Field Lead"], "Trừ từ chối/bổ sung", -int(cfg["reject"]), r["Tên nhân viên thực hiện"],
            r["Tên plan"])
    ro = cfg.get("reject_override", {}) or {}
    adj = {ld: int(ro[ld]) - rej_cnt.get(ld, 0) for ld in ro if str(ro[ld]).strip() != "" and int(ro[ld]) != rej_cnt.get(ld, 0)}
    for ld, d in adj.items():
        add(ben(ld), ld, "Trừ từ chối/bổ sung", -d * int(cfg["reject"]), ld, "", "Điều chỉnh số plan từ chối nhập tay")
    rows = []
    for (lead, sys_, prov) in sorted(agg, key=lambda k: (lead_rank(k[0]), SYS_ORDER.get(k[1], 9), PROV_ORDER.get(k[2], 9))):
        a = agg[(lead, sys_, prov)]
        tmp = {"Province": prov, "Hệ thống": sys_, "Field Lead": lead}
        rate = {h: a["rate"].get(h) or unit_rates({**tmp, "Hạng mục": h}, cfg) for h in HM_LIST}
        n, i_, o_ = a["n"], a["in"], a["after"]
        Y = sum(n[h] * rate[h][0] for h in HM_LIST)
        Z = sum(n[h] * rate[h][1] for h in HM_LIST)
        AB = int(round(sum(i_[h] * (rate[h][0] + rate[h][1]) for h in HM_LIST) * li))
        AC = int(round(sum(o_[h] * (rate[h][0] + rate[h][1]) for h in HM_LIST) * la))
        rows.append({"Field Lead": lead, "Hệ thống": sys_, "Province": prov, HM_TRADE: n[HM_TRADE], HM_PLUS: n[HM_PLUS], HM_KHBM: n[HM_KHBM],
                     "Total": sum(n.values()), "Trễ trong TG": sum(i_.values()), "Trễ sau TG": sum(o_.values()),
                     "Mất (hỗ trợ)": a["U"], "Vi phạm (lỗi)": a["W"], "Từ chối/ bổ sung": a["X"],
                     "Lương thực hiện": Y, "Hỗ trợ Lead": Z, "Hỗ trợ data mất": a["U"] * mat,
                     "Trừ trễ (trong TG)": AB, "Trừ trễ (sau TG)": AC, "Trừ vi phạm": a["W"] * vpr,
                     "Trừ từ chối/bổ sung": a["X"] * int(cfg["reject"]), "_rate": {h: list(rate[h]) for h in HM_LIST},
                     "_late": {h: [i_[h], o_[h]] for h in HM_LIST}})
    seen_lead = set()
    for r in rows:  # điều chỉnh số plan từ chối nhập tay: cộng vào dòng đầu tiên của Lead
        if r["Field Lead"] in adj and r["Field Lead"] not in seen_lead:
            r["Từ chối/ bổ sung"] += adj[r["Field Lead"]]
            r["Trừ từ chối/bổ sung"] += adj[r["Field Lead"]] * int(cfg["reject"])
            r["_adj"] = adj[r["Field Lead"]]
        seen_lead.add(r["Field Lead"])
    for r in rows:
        r["Total lương"] = (r["Lương thực hiện"] + r["Hỗ trợ Lead"] + r["Hỗ trợ data mất"] - r["Trừ trễ (trong TG)"]
                            - r["Trừ trễ (sau TG)"] - r["Trừ vi phạm"] - r["Trừ từ chối/bổ sung"])
    R = pd.DataFrame(rows)
    money = ["Lương thực hiện", "Hỗ trợ Lead", "Hỗ trợ data mất", "Trừ trễ (trong TG)", "Trừ trễ (sau TG)", "Trừ vi phạm",
             "Trừ từ chối/bổ sung", "Total lương"]
    if R.empty:
        bylead = pd.DataFrame(columns=["Field Lead"] + money)
    else:
        bylead = R.groupby("Field Lead", sort=False)[[HM_TRADE, HM_PLUS, HM_KHBM, "Mất (hỗ trợ)", "Vi phạm (lỗi)", "Từ chối/ bổ sung"] + money].sum().reset_index()
    L = pd.DataFrame(lines, columns=["Người nhận lương", "Field Lead", "Khoản", "Số tiền", "Người thực hiện (raw)", "Mã lượt", "Ghi chú"])
    if L.empty:
        staff = pd.DataFrame(columns=["Người nhận lương", "Field Lead"] + PAY_COMPONENTS + ["Tổng nhận", "Thu nhập từ (người thực hiện theo raw)", "Số lượt"])
    else:
        staff = L.pivot_table(index=["Người nhận lương", "Field Lead"], columns="Khoản", values="Số tiền", aggfunc="sum", fill_value=0)
        for c in PAY_COMPONENTS:
            if c not in staff.columns:
                staff[c] = 0
        staff = staff[PAY_COMPONENTS].reset_index()
        staff["Tổng nhận"] = staff[PAY_COMPONENTS].sum(axis=1)
        for c in PAY_COMPONENTS[3:]:
            staff[c] = -staff[c]  # các khoản trừ hiển thị số dương
        frm = L.groupby(["Người nhận lương", "Field Lead"])["Người thực hiện (raw)"].agg(
            lambda s: ", ".join(sorted({p.strip() for x in s for p in str(x).split(",") if p.strip()})))
        nunit = L[L["Mã lượt"].str.contains(r"\|", regex=True)].groupby(["Người nhận lương", "Field Lead"])["Mã lượt"].nunique()
        staff["Thu nhập từ (người thực hiện theo raw)"] = [frm.get((a, b), "") for a, b in zip(staff["Người nhận lương"], staff["Field Lead"])]
        staff["Số lượt"] = [int(nunit.get((a, b), 0)) for a, b in zip(staff["Người nhận lương"], staff["Field Lead"])]
        staff = staff.assign(_r=staff["Field Lead"].map(lead_rank)).sort_values(["_r", "Tổng nhận"], ascending=[True, False]).drop(columns="_r").reset_index(drop=True)
    return {"rows": R, "bylead": bylead, "lines": L, "staff": staff}


# ---------- Xuất Excel theo đúng bố cục file mẫu ----------
def _tpl_wb():
    return openpyxl.load_workbook(io.BytesIO(_decode_embedded(_EMBEDDED_SAL_TEMPLATE)))


def _cp_style(dst, src):
    dst.font, dst.fill, dst.border = copy.copy(src.font), copy.copy(src.fill), copy.copy(src.border)
    dst.alignment, dst.number_format = copy.copy(src.alignment), src.number_format


def parse_pii_file(data):
    """Đọc thông tin cá nhân (ngày bắt đầu, ngày sinh, CCCD, tài khoản…) từ sheet 'Chuyen khoan' của một file bảng lương cũ.
    Chỉ dùng trong bộ nhớ khi xuất file, KHÔNG lưu lên máy chủ."""
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb["Chuyen khoan"] if "Chuyen khoan" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(max_col=16, values_only=True))
    h = next((i for i, r in enumerate(rows) if any(norm(x).startswith("ho va ten") for x in r if x)), None)
    if h is None:
        return {}
    name_c = next(j for j, x in enumerate(rows[h]) if x and norm(x).startswith("ho va ten"))
    out = {}
    for r in rows[h + 1:]:
        nm = r[name_c] if len(r) > name_c else None
        if not nm or norm(nm) in ("tong cong", "luong kpi"):
            continue
        out[norm(nm)] = {"C": r[2], **{chr(ord("E") + i): (r[4 + i] if len(r) > 4 + i else None) for i in range(9)}}
    return out


def payroll_workbook(snap, lead=None, pii=None):
    """Tạo file Excel theo bố cục mẫu: Chuyen khoan, Bang luong (công thức như mẫu), Data, Data tu choi, Data mat,
    cộng 2 sheet đối chiếu: Tong hop nhan su, Chi tiet nhan su. lead=… thì chỉ xuất team của Lead đó."""
    cfg = sal_merge(snap.get("cfg"))
    ledger = [u for u in snap["ledger"] if lead is None or u["Field Lead"] == lead]
    rejects = [r for r in snap["rejects"] if lead is None or r["Field Lead"] == lead]
    rows = [r for r in snap["rows"] if lead is None or r["Field Lead"] == lead]
    staff = [s for s in snap["staff"] if lead is None or s["Field Lead"] == lead]
    lines = [x for x in snap["lines"] if lead is None or x["Field Lead"] == lead]
    leads = sorted({r["Field Lead"] for r in rows} | {s["Field Lead"] for s in staff}, key=lead_rank)
    wb = _tpl_wb()
    li, la = float(cfg["late_in"]), float(cfg["late_after"])

    # ---------- Data ----------
    d = wb["Data"]
    hdr_s, row_s = [d.cell(8, c) for c in range(1, 16)], [d.cell(9, c) for c in range(1, 16)]
    extra = ["Người thực hiện (theo raw)", "Người thụ hưởng thay thế", "Data mất (x)", "Số plan trong lượt", "Mã lượt"]
    for j, h in enumerate(extra):
        c = d.cell(8, 16 + j, h)
        _cp_style(c, hdr_s[1])
        d.column_dimensions[openpyxl.utils.get_column_letter(16 + j)].width = 22
    for i, u in enumerate(ledger):
        r = 9 + i
        vals = [i + 1, u["Tên Plan"], u["Chấm"], u["Hệ thống"], u["Mã cửa hàng"], u["Tên Leader"], u["Tỉnh"], u["Province"],
                u["Field Lead"], u["Hạng mục"], u["Ngày thực hiện"], "x" if u["Trễ trong TG"] else None,
                "x" if u["Trễ sau TG"] else None, u["Vi phạm"] or None, u["Note"] or None,
                u["Người thực hiện"], u["Người thụ hưởng thay thế"] or None, "x" if u["Data mất"] else None, u["Số plan"], u["key"]]
        for c, v in enumerate(vals, 1):
            cell = d.cell(r, c, v)
            _cp_style(cell, row_s[min(c, 15) - 1])
    last = 8 + max(len(ledger), 1)
    d["C7"], d["L7"], d["M7"], d["N7"] = f"=COUNTA(C9:C{last})", f'=COUNTIF(L9:L{last},"x")', f'=COUNTIF(M9:M{last},"x")', f"=SUM(N9:N{last})"
    d.freeze_panes = "C9"
    d.auto_filter.ref = f"A8:T{last}"

    # ---------- Data tu choi ----------
    t = wb["Data tu choi"]
    th, tr = t.cell(1, 1), t.cell(2, 1)
    for j, h in enumerate(["Field Lead", "Province", "Người chịu trừ (sau thay thế)"]):
        _cp_style(t.cell(1, 12 + j, h), th)
        t.column_dimensions[openpyxl.utils.get_column_letter(12 + j)].width = 22
    rep = snap.get("replace", {})
    for i, x in enumerate(rejects):
        b = str(rep.get(norm(x["Tên nhân viên thực hiện"]), "") or "").strip() or x["Tên nhân viên thực hiện"]
        vals = [x["Tên plan"], x["Chấm"], x["Hệ thống"], x["Mã cửa hàng"], x["Tên nhân viên thực hiện"], x["Tên Leader"],
                x["Trade audit type"], x["Tên auditer"], x["Số lần từ chối plan"], x["Lý do (QC note)"], x["Admin note"] or None,
                x["Field Lead"], x["Province"], b]
        for c, v in enumerate(vals, 1):
            _cp_style(t.cell(2 + i, c, v), tr)
    t.freeze_panes = "A2"
    t.auto_filter.ref = f"A1:N{1 + max(len(rejects), 1)}"

    # ---------- Data mat ----------
    m = wb["Data mat"]
    mh, mr = m.cell(1, 1), m.cell(2, 1)
    for j, h in enumerate(["Hệ thống", "Province", "Chấm", "Hạng mục", "Người nhận hỗ trợ"]):
        _cp_style(m.cell(1, 4 + j, h), mh)
        m.column_dimensions[openpyxl.utils.get_column_letter(4 + j)].width = 20
    m.column_dimensions["B"].width, m.column_dimensions["C"].width = 26, 20
    mats = [u for u in ledger if u["Data mất"]]
    for i, u in enumerate(mats):
        b = u["Người thụ hưởng thay thế"] or u["Người thực hiện"]
        for c, v in enumerate([i + 1, u["Mã cửa hàng"], u["Field Lead"], u["Hệ thống"], u["Province"], u["Chấm"], u["Hạng mục"], b], 1):
            _cp_style(m.cell(2 + i, c, v), mr)

    # ---------- Bang luong ----------
    bl = wb["Bang luong"]
    st6 = {c: bl.cell(6, c) for c in range(1, 46)}
    st7 = {c: bl.cell(7, c) for c in range(1, 46)}
    st6 = {c: copy.copy(v._style) for c, v in st6.items()}
    st7 = {c: copy.copy(v._style) for c, v in st7.items()}
    for addr, v in {"J1": cfg["plus_dtv"], "M1": cfg["sup_plus_dtv"], "I2": cfg["trade_lo"], "K2": cfg["campus"], "N2": cfg["sup_campus"],
                    "I3": cfg["trade_hi"], "J3": cfg["plus_cps"], "K3": cfg["myst"], "L3": cfg["sup_trade"], "M3": cfg["sup_plus_cps"],
                    "N3": cfg["sup_myst"], "U3": cfg["data_mat"], "V3": None, "W3": cfg["vipham"], "X3": cfg["reject"]}.items():
        bl[addr] = v
    bl["N2"]._style = copy.copy(bl["N3"]._style)
    bl["O4"] = f"Data trễ tiến độ - trong thời gian bổ sung (trừ {li:.0%} Phí dịch vụ)"
    bl["R4"] = f"Data trễ tiến độ sau thời gian bổ sung (trừ {la:.0%} phí dịch vụ)"
    bl["AG3"] = "Đơn giá: dòng 1 DTV · dòng 2 tỉnh khác / CAMPUS · dòng 3 CPS (HN, HCM, BD). U3 hỗ trợ data mất, W3 vi phạm, X3 từ chối"
    q = "Data!"
    n_rows = max(len(rows), 1)
    for i, x in enumerate(rows):
        r = 6 + i
        for c in range(1, 34):
            bl.cell(r, c)._style = copy.copy(st6[c])
        nos = x["Field Lead"] in cfg["no_support_leads"]
        f = {
            "A": i + 1, "B": x["Field Lead"], "C": x["Hệ thống"], "D": x["Province"],
            "E": f"=COUNTIFS({q}$I:$I,$B{r},{q}$D:$D,$C{r},{q}$H:$H,$D{r},{q}$J:$J,E$5)",
            "F": f"=COUNTIFS({q}$I:$I,$B{r},{q}$D:$D,$C{r},{q}$H:$H,$D{r},{q}$J:$J,F$5)",
            "G": f"=COUNTIFS({q}$I:$I,$B{r},{q}$D:$D,$C{r},{q}$H:$H,$D{r},{q}$J:$J,G$5)",
            "H": f"=SUM(E{r}:G{r})",
            "I": f'=IF(OR(D{r}="Hà Nội",D{r}="Hồ Chí Minh",D{r}="Bình Dương"),$I$3,$I$2)',
            "J": f'=IF(C{r}="CPS",$J$3,$J$1)', "K": f'=IF(OR(C{r}="CPS",C{r}="DTV"),$K$3,$K$2)',
            "L": None if nos else "=$L$3", "M": None if nos else f'=IF(C{r}="CPS",$M$3,$M$1)',
            "N": None if nos else f'=IF(C{r}="CAM",$N$2,$N$3)',
            "U": f"=COUNTIFS('Data mat'!$C:$C,$B{r},'Data mat'!$D:$D,$C{r},'Data mat'!$E:$E,$D{r})",
            "V": f"=SUM(O{r}:T{r})", "W": f"=SUMIFS({q}$N:$N,{q}$I:$I,$B{r},{q}$D:$D,$C{r},{q}$H:$H,$D{r})",
            "X": f"=COUNTIFS('Data tu choi'!$L:$L,$B{r},'Data tu choi'!$C:$C,$C{r},'Data tu choi'!$M:$M,$D{r})" + (f"+{x['_adj']}" if x.get("_adj") else ""),
            "Y": f"=SUMPRODUCT(E{r}:G{r},I{r}:K{r})", "Z": f"=SUMPRODUCT(E{r}:G{r},L{r}:N{r})", "AA": f"=U{r}*$U$3",
            "AB": f"=(SUMPRODUCT(I{r}:K{r},O{r}:Q{r})+SUMPRODUCT(O{r}:Q{r},L{r}:N{r}))*{li}",
            "AC": f"=(SUMPRODUCT(R{r}:T{r},I{r}:K{r})+SUMPRODUCT(R{r}:T{r},L{r}:N{r}))*{la}",
            "AD": f"=W{r}*$W$3", "AE": f"=X{r}*$X$3", "AF": f"=SUM(Y{r}:AA{r})-SUM(AB{r}:AE{r})",
            "AG": ("Lead không nhận hỗ trợ" if nos else None),
        }
        for col, (cl, mk) in zip("OPQRST", [(HM_TRADE, "L"), (HM_PLUS, "L"), (HM_KHBM, "L"), (HM_TRADE, "M"), (HM_PLUS, "M"), (HM_KHBM, "M")]):
            hc = {HM_TRADE: "O", HM_PLUS: "P", HM_KHBM: "Q"}[cl] if mk == "L" else {HM_TRADE: "R", HM_PLUS: "S", HM_KHBM: "T"}[cl]
            f[col] = f'=COUNTIFS({q}$I:$I,$B{r},{q}$H:$H,$D{r},{q}$D:$D,$C{r},{q}$J:$J,{hc}$5,{q}${mk}:${mk},"x")'
        for col, v in f.items():
            bl[f"{col}{r}"] = v
    gt = 6 + n_rows
    for c in range(1, 34):
        bl.cell(gt, c)._style = copy.copy(st7[c])
    bl[f"B{gt}"] = "Grand Total"
    for col in ["E", "F", "G", "H", "O", "P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z", "AA", "AB", "AC", "AD", "AE", "AF"]:
        bl[f"{col}{gt}"] = f"=SUBTOTAL(9,{col}6:{col}{gt - 1})"
    ck_end_ref = "'Chuyen khoan'"
    for i, ld in enumerate(leads):
        r = 6 + i
        for c in range(35, 46):
            bl.cell(r, c)._style = copy.copy(st6[c])
        bl[f"AI{r}"] = ld
        bl[f"AJ{r}"] = f"=SUMIF(B:B,$AI{r},AF:AF)"
        bl[f"AK{r}"] = f"=COUNTIF({ck_end_ref}!O:O,'Bang luong'!$AI{r})"
        bl[f"AM{r}"] = f"=SUMIF({ck_end_ref}!$O:$O,$AI{r},{ck_end_ref}!$N:$N)"
        bl[f"AN{r}"] = f"=AJ{r}-AM{r}"
        bl[f"AO{r}"] = f"=SUM(AM{r}:AN{r})"
        bl[f"AP{r}"] = f"=SUMIF({ck_end_ref}!O:O,AI{r},{ck_end_ref}!N:N)"
        bl[f"AQ{r}"] = f"=AJ{r}=AO{r}"
        bl[f"AR{r}"] = f"=AO{r}=AP{r}"
    rg = 6 + max(len(leads), 1)
    for c in range(35, 46):
        bl.cell(rg, c)._style = copy.copy(st7[c])
    bl[f"AI{rg}"] = "Grand Total"
    for col in ["AJ", "AK", "AL", "AM", "AN", "AO", "AP"]:
        bl[f"{col}{rg}"] = f"=SUBTOTAL(9,{col}6:{col}{rg - 1})"
    bl[f"AQ{rg}"], bl[f"AR{rg}"] = f"=AJ{rg}=AO{rg}", f"=AO{rg}=AP{rg}"
    bl["AS5"] = "Sup confirm"
    bl.freeze_panes = "E6"

    # ---------- Chuyen khoan ----------
    ck = wb["Chuyen khoan"]
    s13 = {c: copy.copy(ck.cell(13, c)._style) for c in range(1, 20)}
    s14 = {c: copy.copy(ck.cell(14, c)._style) for c in range(1, 20)}
    s15 = {c: (ck.cell(15, c).value, copy.copy(ck.cell(15, c)._style)) for c in range(1, 20)}
    s16 = {c: (ck.cell(16, c).value, copy.copy(ck.cell(16, c)._style)) for c in range(1, 20)}
    for r in (13, 14, 15, 16):
        for c in range(1, 20):
            ck.cell(r, c).value = None
    ck["E5"] = f"BẢNG LƯƠNG DỰ ÁN CELLPHONES {snap.get('label', '')}"
    ck["E7"] = f"Team {lead}" if lead else None
    ck["E8"], ck["E9"] = snap.get("ngay_nop") or None, snap.get("ngay_tt") or None
    for addr, txt in (("P12", "Ghi chú"), ("Q12", "Thu nhập từ (người thực hiện theo raw)")):
        ck[addr] = txt
        ck[addr]._style = copy.copy(ck["O12"]._style)
    ck.column_dimensions["P"].width, ck.column_dimensions["Q"].width = 26, 40
    pii = pii or {}
    notes = snap.get("replace_note", {})
    for i, s in enumerate(staff):
        r = 13 + i
        for c in range(1, 18):
            ck.cell(r, c)._style = copy.copy(s13[min(c, 19)])
        info = pii.get(norm(s["Người nhận lương"]), {})
        ck[f"A{r}"] = 1 if i == 0 else f"=A{r - 1}+1"
        ck[f"B{r}"] = "CPS"
        ck[f"C{r}"] = info.get("C")
        ck[f"D{r}"] = s["Người nhận lương"]
        for col in "EFGHIJKLM":
            ck[f"{col}{r}"] = info.get(col)
        ck[f"N{r}"] = int(s["Tổng nhận"])
        ck[f"O{r}"] = s["Field Lead"]
        frm = s.get("Thu nhập từ (người thực hiện theo raw)", "")
        others = [p for p in str(frm).split(", ") if p and norm(p) != norm(s["Người nhận lương"])]
        note = "; ".join(x for x in [("Thụ hưởng thay cho: " + ", ".join(others)) if others else "",
                                     notes.get(norm(s["Người nhận lương"]), "")] if x)
        ck[f"P{r}"] = note or None
        ck[f"Q{r}"] = frm or None
    end = 12 + max(len(staff), 1)
    tot = end + 1
    for c in range(1, 20):
        ck.cell(tot, c)._style = copy.copy(s14[c])
    ck[f"B{tot}"] = "TỔNG CỘNG"
    ck[f"N{tot}"] = f"=SUBTOTAL(9,N13:N{end})"
    sig = tot + 3
    for c, (v, sty) in s15.items():
        ck.cell(sig, c).value, ck.cell(sig, c)._style = v, sty
    ck[f"N{sig}"] = f"=N{tot}='Bang luong'!AF{gt}"
    for c, (v, sty) in s16.items():
        if v is not None:  # chỉ giữ ô có tên người ký, bỏ khung / nền thừa của dòng mẫu
            ck.cell(sig + 6, c).value, ck.cell(sig + 6, c)._style = v, sty
    ck.freeze_panes = "E13"

    # ---------- Tong hop nhan su + Chi tiet nhan su (đối chiếu) ----------
    hs, ms = bl["Y5"], bl["Y6"]
    th_ = wb.create_sheet("Tong hop nhan su")
    cols = ["STT", "Người nhận lương", "Field Lead", "Số lượt"] + PAY_COMPONENTS + ["Tổng nhận", "Có trong Chuyển khoản", "Khớp",
                                                                                   "Thu nhập từ (người thực hiện theo raw)"]
    for j, h in enumerate(cols, 1):
        _cp_style(th_.cell(1, j, h), hs)
        th_.column_dimensions[openpyxl.utils.get_column_letter(j)].width = 16 if j > 3 else (6 if j == 1 else 24)
    th_.column_dimensions[openpyxl.utils.get_column_letter(len(cols))].width = 40
    th_.row_dimensions[1].height = 45
    for i, s in enumerate(staff):
        r = 2 + i
        vals = [i + 1, s["Người nhận lương"], s["Field Lead"], s["Số lượt"]] + [int(s[c]) for c in PAY_COMPONENTS]
        for j, v in enumerate(vals, 1):
            _cp_style(th_.cell(r, j, v), ms)
        # Tổng nhận = cộng các khoản (+) trừ các khoản trừ
        th_.cell(r, 12, f"=SUM(E{r}:G{r})-SUM(H{r}:K{r})")
        th_.cell(r, 13, f"=SUMIFS('Chuyen khoan'!$N:$N,'Chuyen khoan'!$D:$D,$B{r},'Chuyen khoan'!$O:$O,$C{r})")
        th_.cell(r, 14, f"=L{r}=M{r}")
        th_.cell(r, 15, s.get("Thu nhập từ (người thực hiện theo raw)", ""))
        for j in (12, 13, 14, 15):
            _cp_style(th_.cell(r, j), ms)
    tr_ = 2 + len(staff)
    _cp_style(th_.cell(tr_, 2, "TỔNG CỘNG"), hs)
    for j in range(4, 14):
        col = openpyxl.utils.get_column_letter(j)
        _cp_style(th_.cell(tr_, j, f"=SUM({col}2:{col}{tr_ - 1})"), hs)
    th_.freeze_panes = "D2"
    th_.auto_filter.ref = f"A1:{openpyxl.utils.get_column_letter(len(cols))}{max(tr_ - 1, 2)}"

    ct = wb.create_sheet("Chi tiet nhan su")
    cols2 = ["Người nhận lương", "Field Lead", "Khoản", "Số tiền", "Người thực hiện (raw)", "Chấm", "Mã cửa hàng", "Hạng mục",
             "Mã lượt / Tên plan", "Ghi chú"]
    for j, h in enumerate(cols2, 1):
        _cp_style(ct.cell(1, j, h), hs)
        ct.column_dimensions[openpyxl.utils.get_column_letter(j)].width = [24, 20, 30, 14, 30, 9, 24, 18, 60, 30][j - 1]
    for i, x in enumerate(sorted(lines, key=lambda z: (lead_rank(z["Field Lead"]), z["Người nhận lương"], z["Mã lượt"]))):
        k = str(x["Mã lượt"]).split("|")
        chm = {"L1": "Lần 1", "L2": "Lần 2"}.get(k[0], "") if len(k) == 3 else ""
        vals = [x["Người nhận lương"], x["Field Lead"], x["Khoản"], int(x["Số tiền"]), x["Người thực hiện (raw)"], chm,
                k[1] if len(k) == 3 else "", k[2] if len(k) == 3 else "", x["Mã lượt"], x.get("Ghi chú") or None]
        for j, v in enumerate(vals, 1):
            _cp_style(ct.cell(2 + i, j, v), ms)
    ct.freeze_panes = "A2"
    ct.auto_filter.ref = f"A1:J{1 + max(len(lines), 1)}"

    hd = wb.create_sheet("Huong dan")
    guide = [
        "HƯỚNG DẪN ĐỐI CHIẾU BẢNG LƯƠNG",
        f"Kỳ lương: {snap.get('label', '')} · Tính theo: {'QC đã duyệt' if cfg.get('basis') == 'qc' else 'Field đã up'} · Xuất lúc {snap.get('made', '')}",
        "1. Sheet Data: mỗi dòng là 1 lượt tính lương (cửa hàng × đợt × hạng mục). Cột L/M ghi 'x' nếu trễ tiến độ trong / sau thời gian bổ sung, cột N số lỗi vi phạm.",
        "2. Cột P 'Người thực hiện (theo raw)' là người có tên trong rawdata audit → người được tính thu nhập. Cột Q 'Người thụ hưởng thay thế' nếu lượt đó trả cho người khác.",
        "3. Sheet Data tu choi: plan bị QC từ chối / yêu cầu bổ sung (mỗi plan trừ theo X3 của Bang luong). Sheet Data mat: lượt được hỗ trợ data mất (cộng theo U3).",
        "4. Sheet Bang luong: tổng hợp theo Field Lead × Hệ thống × Tỉnh bằng công thức trên sheet Data, giống bảng lương mẫu. Khối AI:AR đối chiếu với Chuyen khoan.",
        "5. Sheet Chuyen khoan: số tiền từng người (cột N) = phần thu nhập từ các lượt họ thực hiện (hoặc được thụ hưởng), cộng hỗ trợ Lead cho Lead, trừ các khoản lỗi.",
        "6. Sheet Tong hop nhan su / Chi tiet nhan su: từng khoản cộng / trừ của từng người, dùng để Lead gửi Field đối chiếu.",
        "Chia thu nhập: phí visit của một lượt chia cho người thực hiện theo số plan họ làm trong lượt; hỗ trợ Lead tính cho Lead; trừ trễ phần visit tính cho người thực hiện, phần hỗ trợ tính cho Lead.",
        "Muốn sửa: nhập 'x' / số lỗi / người thụ hưởng thay thế trên màn hình Lương của dashboard (hoặc sửa sheet Data rồi nạp lại), rồi xuất lại file.",
    ]
    for i, g in enumerate(guide, 1):
        c = hd.cell(i, 1, g)
        c.font = openpyxl.styles.Font(name="Calibri", size=13 if i == 1 else 11, bold=(i == 1))
    hd.column_dimensions["A"].width = 160
    wb.move_sheet("Huong dan", offset=-(len(wb.sheetnames) - 1))
    wb.calculation.fullCalcOnLoad = True
    wb.active = 1
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def payroll_xlsx_cached(snap, lead=None, pii=None):
    """Tạo file Excel một lần cho mỗi bản lương (tránh tạo lại mỗi lần màn hình chạy lại)."""
    base = {k: v for k, v in snap.items() if k != "made"}
    sig = hashlib.sha1((json.dumps(base, ensure_ascii=False, sort_keys=True, default=str) + f"|{lead}|{len(pii or {})}").encode()).hexdigest()
    cache = st.session_state.setdefault("_payroll_xlsx", {})
    if sig not in cache:
        if len(cache) > 12:
            cache.clear()
        cache[sig] = payroll_workbook(snap, lead, pii)
    return cache[sig]


def marks_from_xlsx(data):
    """Đọc lại đánh dấu khấu trừ từ sheet Data của file bảng lương đã xuất (cột L, M, N, O, Q, R)."""
    wb = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb["Data"] if "Data" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    h = next((i for i, r in enumerate(rows) if r and "Mã cửa hàng" in [str(x).strip() for x in r if x is not None]
              and "Hạng mục" in [str(x).strip() for x in r if x is not None]), None)
    if h is None:
        raise ValueError("Không thấy dòng tiêu đề có 'Mã cửa hàng' và 'Hạng mục'")
    idx = {str(x).strip(): j for j, x in enumerate(rows[h]) if x is not None}

    def g(r, name, alt=None):
        j = idx.get(name, alt)
        return r[j] if j is not None and j < len(r) else None

    out = {}
    for r in rows[h + 1:]:
        code, hm, chm = g(r, "Mã cửa hàng"), g(r, "Hạng mục"), g(r, "Chấm")
        if not code or not hm:
            continue
        short = "L2" if "2" in str(chm or "") else "L1"
        key = f"{short}|{norm_code(code)}|{str(hm).strip()}"
        x = lambda v: str(v or "").strip().lower() == "x"  # noqa: E731
        vp = g(r, "Vi phạm")
        out[key] = {"in": x(g(r, "Data trễ tiến độ - trong thời gian bổ sung", 11)), "after": x(g(r, "Data trễ tiến độ - sau thời gian bổ sung", 12)),
                    "vp": int(float(vp)) if str(vp or "").strip() not in ("", "None") else 0,
                    "mat": x(g(r, "Data mất (x)")), "ben": str(g(r, "Người thụ hưởng thay thế") or "").strip(),
                    "note": str(g(r, "Note") or "").strip()}
    return out


def _clean_mark(m):
    return {k: v for k, v in m.items() if v not in (False, 0, "", None)}


def payroll_snapshot(sel, cfg, PD, ledger, rejects, res):
    lab = per_label(sel)
    try:
        y, mth = sel.split("-")
        label = f"THÁNG {mth}'{y}"
    except ValueError:
        label = lab
    conv = lambda df: json.loads(df.drop(columns=[c for c in df.columns if c.startswith("_")], errors="ignore").to_json(orient="records", force_ascii=False))  # noqa: E731
    rows = json.loads(res["rows"].to_json(orient="records", force_ascii=False)) if len(res["rows"]) else []
    return {"period": sel, "label": label, "cfg": cfg, "ledger": [{**u} for u in ledger], "rejects": rejects, "rows": rows,
            "bylead": conv(res["bylead"]), "staff": conv(res["staff"]), "lines": conv(res["lines"]),
            "replace": PD.get("replace", {}), "replace_note": PD.get("replace_note", {}),
            "ngay_nop": PD.get("ngay_nop", ""), "ngay_tt": PD.get("ngay_tt", ""), "made": _now_iso()}


def _sal_header(D, now_key):
    """Chọn / tạo kỳ lương. Trả về key kỳ đang chọn hoặc None (đang ở màn tạo kỳ mới)."""
    opts = sorted(D, reverse=True)
    pend = st.session_state.pop("sal_sel_pending", None)
    top = st.columns([1.3, 1.1, 1.1])
    sel = top[0].selectbox("Kỳ lương (theo tháng)", opts + ["➕ Tạo kỳ mới"], index=opts.index(pend) if pend in opts else 0,
                           format_func=lambda k: k if k.startswith("➕") else per_label(k) + (" 🔒" if D[k].get("locked") else "")
                           + (" 📢" if D[k].get("published") else ""))
    if not sel.startswith("➕"):
        return sel
    nk = top[1].text_input("Tháng mới (YYYY-MM)", now_key, key="sal_new_key")
    src = top[2].selectbox("Sao chép từ kỳ", ["(mặc định)"] + opts, format_func=lambda k: k if k.startswith("(") else per_label(k), key="sal_new_src")
    st.caption("Kỳ mới sao chép đơn giá, phân công Lead và danh sách người thụ hưởng thay thế của kỳ nguồn; đánh dấu khấu trừ theo lượt bắt đầu trống.")
    if st.button("Tạo kỳ lương", type="primary", key="sal_new_btn"):
        if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", nk.strip()):
            st.error("Tháng phải có dạng YYYY-MM, ví dụ 2026-11.")
        elif nk.strip() in D:
            st.error("Kỳ này đã tồn tại.")
        else:
            src_ = None if src.startswith("(") else src
            per_new(D, nk.strip(), src_)
            if src_:
                D[nk.strip()]["replace"] = dict(D[src_].get("replace", {}))
                D[nk.strip()]["replace_note"] = dict(D[src_].get("replace_note", {}))
            per_save(D)
            st.session_state["sal_sel_pending"] = nk.strip()
            st.rerun()
    return None


def _money_cols(df, cols):
    d = df.copy()
    for c in cols:
        if c in d.columns:
            d[c] = d[c].map(vnd)
    return d


BL_MONEY = ["Lương thực hiện", "Hỗ trợ Lead", "Hỗ trợ data mất", "Trừ trễ (trong TG)", "Trừ trễ (sau TG)", "Trừ vi phạm",
            "Trừ từ chối/bổ sung", "Total lương"]


def _show_snapshot(snap, lead=None, key="snap", pii=None, allow_pii=False):
    """Hiển thị một bản lương (đã chốt / đã gửi Lead) và nút tải file theo mẫu."""
    bylead = pd.DataFrame(snap.get("bylead", []))
    staff = pd.DataFrame(snap.get("staff", []))
    if lead:
        bylead = bylead[bylead["Field Lead"] == lead] if len(bylead) else bylead
        staff = staff[staff["Field Lead"] == lead] if len(staff) else staff
    if bylead.empty:
        st.info("Bản lương này chưa có dữ liệu" + (f" của team {lead}." if lead else "."))
        return
    tot = float(bylead["Total lương"].sum())
    st.markdown('<div class="kpi-row compact">' + "".join([
        kpi_card("Tổng lương" + (f" team {lead}" if lead else ""), vnd(tot) + " đ", f"{len(staff)} người nhận lương"),
        kpi_card("Lương thực hiện", vnd(bylead["Lương thực hiện"].sum()) + " đ"),
        kpi_card("Hỗ trợ Lead + data mất", vnd(bylead["Hỗ trợ Lead"].sum() + bylead["Hỗ trợ data mất"].sum()) + " đ"),
        kpi_card("Các khoản trừ", vnd(bylead[["Trừ trễ (trong TG)", "Trừ trễ (sau TG)", "Trừ vi phạm", "Trừ từ chối/bổ sung"]].sum().sum()) + " đ",
                 "trễ tiến độ, vi phạm, từ chối/bổ sung", None, bad=True)]) + "</div>", unsafe_allow_html=True)
    show_df(_money_cols(bylead, BL_MONEY))
    section("Người nhận lương" + (f" – team {lead}" if lead else ""), "Định dạng như sheet Chuyển khoản; chi tiết từng khoản cộng / trừ")
    if len(staff):
        show_df(_money_cols(staff, PAY_COMPONENTS + ["Tổng nhận"]), height=min(80 + 36 * len(staff), 520))
    c1, c2 = st.columns(2)
    nm = f"bang_luong_{snap.get('period', '')}" + (f"_team_{norm(lead).replace(' ', '_')}" if lead else "") + ".xlsx"
    c1.download_button("📥 Tải bảng lương theo mẫu" + (f" – team {lead}" if lead else ""), data=payroll_xlsx_cached(snap, lead, pii if allow_pii else None),
                       file_name=nm, mime=XLSX_MIME, key=f"dl_{key}")
    c2.caption(f"Bản tính lúc {fmt_ts(snap.get('made', ''))}. File gồm Chuyen khoan, Bang luong, Data, Data tu choi, Data mat và 2 sheet đối chiếu nhân sự.")


def tab_salary():
    if not IS_ADMIN:
        st.error("Chức năng lương chỉ dành cho Quản trị.")
        return
    if MODE != "payroll" and PAYROLL_URL:
        st.info("Tính lương đã chuyển sang app riêng (dùng chung tài khoản và raw với dashboard).")
        st.link_button("💰 Mở app tính lương", PAYROLL_URL, type="primary")
        return
    D = per_load()
    now_key = pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").strftime("%Y-%m")
    rounds = salary_rounds()
    try:
        dts = [P["Ngày dữ liệu"].max() for P in rounds.values() if "Ngày dữ liệu" in P.columns]
        dts = [d for d in dts if pd.notna(d)]
        if dts:
            now_key = max(dts).strftime("%Y-%m")
    except Exception:  # noqa: BLE001
        pass
    if not D:
        per_new(D, now_key)
        per_save(D)
    sel = _sal_header(D, now_key)
    if sel is None:
        return
    PD = D[sel]
    period = per_label(sel)
    cfg = sal_merge(PD.get("config"))
    K = lambda n: f"{n}_{sel}"  # noqa: E731
    up_pii = st.session_state.get(K("pii"))

    if PD.get("locked"):
        snap = PD.get("result") or {}
        st.success(f"🔒 {period} đã chốt lúc {fmt_ts(PD.get('locked_at', ''))}. Số liệu là bản chốt, không đổi khi raw cập nhật"
                   + (" · đã gửi Lead đối chiếu." if PD.get("published") else "."))
        if snap.get("ledger") is not None and "lines" in snap:
            _show_snapshot(snap, key=K("locked"), pii=up_pii, allow_pii=True)
            lead_pick = st.selectbox("Tải file theo team", ["—"] + sorted({x["Field Lead"] for x in snap["bylead"]}, key=lead_rank), key=K("lk_team"))
            if lead_pick != "—":
                st.download_button(f"📥 File team {lead_pick}", data=payroll_xlsx_cached(snap, lead_pick), file_name=f"bang_luong_{sel}_team.xlsx",
                                   mime=XLSX_MIME, key=K("lk_team_dl"))
        else:
            st.info("Kỳ này được chốt bằng phiên bản cũ của app (chưa có dữ liệu theo lượt). Mở khóa và chốt lại để có file theo mẫu mới.")
        if st.button("🔓 Mở khóa kỳ để chỉnh sửa", key=K("sal_unlock")):
            PD["locked"] = False
            per_save(D)
            st.rerun()
        return
    # ----- Nguồn raw của kỳ lương -----
    src_opts = {"dash": "Raw hiện tại của dashboard (Lần 1 + Lần 2)", "month": "File raw cả tháng nạp riêng cho kỳ này"}
    s1, s2 = st.columns([1.3, 2])
    src = s1.radio("Nguồn rawdata để tính lương", list(src_opts), format_func=src_opts.get,
                   index=0 if PD.get("raw_src", "dash") == "dash" else 1, key=K("src"))
    if src != PD.get("raw_src", "dash"):
        PD["raw_src"] = src
        per_save(D)
    if src == "month":
        paths = month_raw_paths(sel)
        with s2:
            if paths:
                st.caption("Đang dùng: " + ", ".join(f"{p.name.split('_', 3)[-1]} ({p.stat().st_size / 1e6:.1f}MB)" for p in paths)
                           + f" · nạp lúc {fmt_ts(pd.Timestamp(max(p.stat().st_mtime for p in paths), unit='s', tz='UTC').tz_convert('Asia/Ho_Chi_Minh').isoformat())}")
            ups = st.file_uploader(f"Raw cả tháng {period}: 1 file có cả Lần 1 và Lần 2 (cột 'Chấm'), hoặc 2 file Lần 1 + Lần 2",
                                   type=["xlsx"], accept_multiple_files=True, key=K("mraw"))
            if ups and st.button(f"📥 Dùng {len(ups)} file này cho {period}", type="primary", key=K("mraw_btn")):
                for p in month_raw_paths(sel):
                    p.unlink(missing_ok=True)
                    persist(p)
                DATA_DIR.mkdir(exist_ok=True)
                for i, u in enumerate(ups[:4], 1):
                    tgt = DATA_DIR / f"{PAYROLL_RAW_PREFIX}{sel}_{i}.xlsx"
                    tgt.write_bytes(u.getvalue())
                    persist(tgt)
                st.rerun()
        rounds = salary_rounds(month_raw_paths(sel))
        if not rounds:
            st.info(f"Chưa có raw cả tháng cho {period}. Nạp file ở trên (xuất từ hệ thống audit, gồm sheet Trade Audit, "
                    "Trade Audit Plus, Mystery Audit).")
            return
    elif not rounds:
        st.info("Chưa có dữ liệu raw. Nạp raw Lần 1 và Lần 2 ở dashboard, hoặc chọn 'File raw cả tháng nạp riêng cho kỳ này'.")
        return
    miss = [lb for lb in ("Lần 1", "Lần 2") if lb not in rounds]
    if miss:
        st.warning(f"Raw chưa có dữ liệu {', '.join(miss)}: lương chỉ tính trên dữ liệu đang có ({', '.join(rounds)}).")

    b1, b2 = st.columns([2, 2])
    bchoice = b1.radio("Tính lương theo", ["QC đã duyệt (chuẩn)", "Field đã up (dự kiến, gồm plan chờ QC)"], horizontal=True,
                       index=0 if cfg.get("basis", "qc") == "qc" else 1, key=K("sal_basis"))
    cfg["basis"], cfg["period"] = ("qc" if bchoice.startswith("QC") else "up"), period
    camp_on = b2.checkbox("Kỳ này có CAMPUS", bool(cfg.get("campus_on", True)), key=K("sal_campus_on"))
    cfg["campus_on"] = camp_on
    if bool((PD.get("config") or {}).get("campus_on", True)) != camp_on:
        PD.setdefault("config", {})["campus_on"] = camp_on
        per_save(D)
    leads_all = sorted({x for P in rounds.values() for x in P["Lead"].unique() if x} | set(PD.get("store_lead", {}).values()), key=lead_rank)

    with st.expander("⚙️ Cơ chế và đơn giá của kỳ (theo bảng lương Field Lead tháng 10/2026)", expanded=False):
        a = st.columns(4)
        cfg["trade_hi"] = a[0].number_input("Visit Trade – HN/HCM/BD", 0, 5_000_000, int(cfg["trade_hi"]), 10_000, key=K("c1"))
        cfg["trade_lo"] = a[1].number_input("Visit Trade – tỉnh khác", 0, 5_000_000, int(cfg["trade_lo"]), 10_000, key=K("c2"))
        cfg["plus_cps"] = a[2].number_input("Visit Plus – CPS", 0, 5_000_000, int(cfg["plus_cps"]), 5_000, key=K("c3"))
        cfg["plus_dtv"] = a[3].number_input("Visit Plus – DTV", 0, 5_000_000, int(cfg["plus_dtv"]), 5_000, key=K("c4"))
        b = st.columns(4)
        cfg["myst"] = b[0].number_input("Khách hàng bí mật (CPS)", 0, 5_000_000, int(cfg["myst"]), 10_000, key=K("c5"))
        cfg["campus"] = b[1].number_input("CAMPUS (mỗi cơ sở)", 0, 10_000_000, int(cfg["campus"]), 50_000, key=K("c6"))
        cfg["data_mat"] = b[2].number_input("Hỗ trợ data mất (+ mỗi lượt)", 0, 1_000_000, int(cfg["data_mat"]), 5_000, key=K("c7"))
        cfg["reject"] = b[3].number_input("Trừ từ chối/bổ sung (mỗi plan)", 0, 1_000_000, int(cfg["reject"]), 5_000, key=K("c8"))
        c = st.columns(4)
        cfg["sup_trade"] = c[0].number_input("Hỗ trợ Lead – Trade", 0, 1_000_000, int(cfg["sup_trade"]), 5_000, key=K("c9"))
        cfg["sup_plus_cps"] = c[1].number_input("Hỗ trợ Lead – Plus CPS", 0, 1_000_000, int(cfg["sup_plus_cps"]), 1_000, key=K("c10"))
        cfg["sup_plus_dtv"] = c[2].number_input("Hỗ trợ Lead – Plus DTV", 0, 1_000_000, int(cfg["sup_plus_dtv"]), 1_000, key=K("c11"))
        cfg["sup_myst"] = c[3].number_input("Hỗ trợ Lead – KHBM", 0, 1_000_000, int(cfg["sup_myst"]), 5_000, key=K("c12"))
        e = st.columns(4)
        cfg["vipham"] = e[0].number_input("Trừ vi phạm (mỗi lỗi)", 0, 5_000_000, int(cfg["vipham"]), 5_000, key=K("c13"))
        cfg["late_in"] = e[1].number_input("Trễ trong TG bổ sung (% phí)", 0, 100, int(round(float(cfg["late_in"]) * 100)), 5, key=K("c14")) / 100
        cfg["late_after"] = e[2].number_input("Trễ sau TG bổ sung (% phí)", 0, 100, int(round(float(cfg["late_after"]) * 100)), 5, key=K("c15")) / 100
        cfg["qc_campus"] = e[3].number_input("QC Campus (chi phí QC riêng)", 0, 1_000_000, int(cfg["qc_campus"]), 5_000, key=K("c16"))
        cfg["no_support_leads"] = st.multiselect("Lead không nhận hỗ trợ Lead", leads_all, default=[x for x in cfg["no_support_leads"] if x in leads_all], key=K("c17"))
        st.markdown("**Lượt tính lương theo đợt** (bật = cửa hàng hoàn thành hạng mục đó trong đợt được tính 1 lượt)")
        cats = [("Trade", "Trade Audit CPS"), ("DTV", "Trade Audit DTV"), ("Plus", "Trade Audit Plus"), ("Mystery", "Khách hàng bí mật")] + \
               ([("Campus", "CAMPUS")] if camp_on else [])
        mt = st.columns(len(cats))
        for col_, (k, lab) in zip(mt, cats):
            with col_:
                st.caption(lab)
                cfg["count"][k]["L1"] = st.checkbox("Lần 1", bool(cfg["count"][k]["L1"]), key=K(f"cc_{k}_1"))
                cfg["count"][k]["L2"] = st.checkbox("Lần 2", bool(cfg["count"][k]["L2"]), key=K(f"cc_{k}_2"))
        if st.button("💾 Lưu cơ chế của kỳ", key=K("sal_save"), type="primary"):
            PD["config"] = cfg
            per_save(D)
            st.success(f"Đã lưu cơ chế {period}.")

    ledger = payroll_ledger(rounds, cfg, PD)
    rejects = payroll_rejects(rounds, PD)
    team_opts = ["Tất cả các team"] + sorted({u["Field Lead"] for u in ledger} | {r["Field Lead"] for r in rejects}, key=lead_rank)
    team = st.selectbox("👥 Tính lương cho", team_opts, key=K("team"),
                        help="Chọn một Lead: chỉ tính và xuất bảng lương của team đó, theo nhân sự có tên trong rawdata của team.")
    team_on = team != "Tất cả các team"
    if team_on:
        ledger = [u for u in ledger if u["Field Lead"] == team]
        rejects = [r for r in rejects if r["Field Lead"] == team]
        st.info(f"Đang tính riêng **team {team}**: {len(ledger)} lượt, {len(rejects)} plan từ chối/bổ sung. "
                "Bảng lương, nhân sự và file xuất chỉ gồm team này.")
    if not ledger and not rejects:
        st.info("Chưa có lượt nào đủ điều kiện tính lương (cửa hàng cần hoàn thành hạng mục). Thử chọn 'Field đã up' để xem dự kiến.")
        return
    res = payroll_compute(ledger, rejects, cfg, PD)
    bylead, staff, R = res["bylead"], res["staff"], res["rows"]
    tot_now = float(bylead["Total lương"].sum())
    ded = float(bylead[["Trừ trễ (trong TG)", "Trừ trễ (sau TG)", "Trừ vi phạm", "Trừ từ chối/bổ sung"]].sum().sum())
    st.markdown('<div class="kpi-row compact">' + "".join([
        kpi_card("Tổng lương", vnd(tot_now) + " đ", f"{period} · {'QC đã duyệt' if cfg['basis'] == 'qc' else 'Field đã up'}"),
        kpi_card("Lương thực hiện", vnd(bylead["Lương thực hiện"].sum()) + " đ", f"{len(ledger)} lượt tính lương"),
        kpi_card("Hỗ trợ Lead + data mất", vnd(bylead["Hỗ trợ Lead"].sum() + bylead["Hỗ trợ data mất"].sum()) + " đ"),
        kpi_card("Các khoản trừ", vnd(ded) + " đ", f"{len(rejects)} plan từ chối/bổ sung", None, bad=True),
        kpi_card("Người nhận lương", len(staff), "theo tên trong raw audit")]) + "</div>", unsafe_allow_html=True)

    t1, t2, t3, t4, t5 = st.tabs(["📊 Bảng lương Lead", "🧾 Khấu trừ theo lượt (Data)", "👥 Nhân sự & chuyển khoản",
                                  "🏬 Phân công Lead", "📥 Xuất file · gửi Lead · chốt kỳ"])
    with t1:
        st.caption("Lương Lead = Lương thực hiện + Hỗ trợ Lead + Hỗ trợ data mất − Trừ trễ tiến độ (trong / sau thời gian) − Trừ vi phạm − Trừ từ chối/bổ sung.")
        show_df(_money_cols(bylead, BL_MONEY))
        fig = px.bar(bylead, x="Field Lead", y=["Lương thực hiện", "Hỗ trợ Lead", "Hỗ trợ data mất"], barmode="stack", text_auto=".3s",
                     title="Cấu phần lương theo Lead (đ)", color_discrete_sequence=["#d70018", "#7a5af8", "#06aed4"])
        show_chart(fig)
        section("Chi tiết theo Hệ thống × Tỉnh", "Giống sheet 'Bang luong' của file mẫu")
        if len(R):
            show_df(_money_cols(R.drop(columns=[c for c in R.columns if c.startswith("_")]), BL_MONEY), height=360)
        qc_df = salary_qc_campus(rounds, cfg)
        if not qc_df.empty:
            section("Chi phí QC Campus (riêng, không cộng vào lương Lead)")
            show_df(_money_cols(qc_df, ["Chi phí QC Campus"]), height=180)

    with t2:
        st.caption("Mỗi dòng là một lượt tính lương (cửa hàng × đợt × hạng mục), giống sheet Data của bảng lương. "
                   "Đánh dấu trễ tiến độ, số lỗi vi phạm, data mất, hoặc nhập người thụ hưởng thay thế cho riêng lượt đó rồi bấm Lưu.")
        LD = pd.DataFrame(ledger)
        f1, f2, f3, f4 = st.columns([1.2, 1, 1.2, 2])
        fl = f1.selectbox("Field Lead", ["Tất cả"] + sorted(LD["Field Lead"].unique(), key=lead_rank), key=K("lg_lead"))
        fc = f2.selectbox("Chấm", ["Tất cả", "Lần 1", "Lần 2"], key=K("lg_ch"))
        fh = f3.selectbox("Hạng mục", ["Tất cả"] + HM_LIST, key=K("lg_hm"))
        fq = f4.text_input("🔎 Mã cửa hàng / người thực hiện (dán nhiều mã được)", key=K("lg_q"))
        only = st.checkbox("Chỉ hiện lượt đã có đánh dấu", key=K("lg_only"))
        v = LD
        if fl != "Tất cả":
            v = v[v["Field Lead"] == fl]
        if fc != "Tất cả":
            v = v[v["Chấm"] == fc]
        if fh != "Tất cả":
            v = v[v["Hạng mục"] == fh]
        v = token_filter(v, ["Mã cửa hàng", "Người thực hiện"], fq)
        if only:
            v = v[v["Trễ trong TG"] | v["Trễ sau TG"] | (v["Vi phạm"] > 0) | v["Data mất"] | v["Người thụ hưởng thay thế"].ne("") | v["Note"].ne("")]
        st.caption(f"{len(v)} / {len(LD)} lượt đang hiển thị")
        cols = ["key", "Chấm", "Mã cửa hàng", "Hạng mục", "Hệ thống", "Province", "Field Lead", "Ngày thực hiện", "Người thực hiện",
                "Trễ trong TG", "Trễ sau TG", "Vi phạm", "Data mất", "Người thụ hưởng thay thế", "Note"]
        ed = editor(v[cols].reset_index(drop=True), height=420, key=K(f"lg_ed_{abs(hash(tuple(v['key']))) % 10**8}"),
                    disabled=cols[:9], column_config={
                        "key": None, "Trễ trong TG": st.column_config.CheckboxColumn(f"Trễ trong TG (−{cfg['late_in']:.0%})"),
                        "Trễ sau TG": st.column_config.CheckboxColumn(f"Trễ sau TG (−{cfg['late_after']:.0%})"),
                        "Vi phạm": st.column_config.NumberColumn("Vi phạm (số lỗi)", min_value=0, step=1),
                        "Data mất": st.column_config.CheckboxColumn(f"Data mất (+{vnd(cfg['data_mat'])})"),
                        "Người thụ hưởng thay thế": st.column_config.TextColumn("Người thụ hưởng thay thế (lượt này)")})
        if st.button(f"💾 Lưu đánh dấu ({len(ed)} lượt đang hiển thị)", type="primary", key=K("lg_save")):
            mk = PD.setdefault("marks", {})
            for _, r in ed.iterrows():
                m = _clean_mark({"in": bool(r["Trễ trong TG"]), "after": bool(r["Trễ sau TG"]), "vp": int(r["Vi phạm"] or 0),
                                 "mat": bool(r["Data mất"]), "ben": str(r["Người thụ hưởng thay thế"] or "").strip(),
                                 "note": str(r["Note"] or "").strip()})
                if m:
                    mk[r["key"]] = m
                else:
                    mk.pop(r["key"], None)
            per_save(D)
            st.success("Đã lưu đánh dấu khấu trừ của kỳ.")
            st.rerun()
        u1, u2 = st.columns(2)
        upm = u1.file_uploader("Nạp đánh dấu từ file bảng lương đã xuất (sheet Data, cột L/M/N/O/Q/R)", type=["xlsx"], key=K("lg_up"))
        if upm is not None and st.session_state.get(K("_lg_done")) != (upm.name, upm.size):
            try:
                got = marks_from_xlsx(upm.getvalue())
                keys = {u["key"] for u in ledger}
                mk = PD.setdefault("marks", {})
                n = 0
                for k_, m in got.items():
                    if k_ in keys:
                        m = _clean_mark(m)
                        if m:
                            mk[k_] = m
                        else:
                            mk.pop(k_, None)
                        n += 1
                per_save(D)
                st.session_state[K("_lg_done")] = (upm.name, upm.size)
                st.success(f"Đã cập nhật đánh dấu cho {n} lượt ({len(got) - n} dòng không khớp lượt của kỳ này).")
                st.rerun()
            except Exception as ex:  # noqa: BLE001
                st.error(f"Không đọc được file: {ex}")
        u2.caption("Cách nhanh: tải file bảng lương ở tab Xuất file, điền 'x' vào cột L/M, số lỗi cột N, người thụ hưởng cột Q, "
                   "data mất cột R trên sheet Data, rồi nạp lại file vào đây.")
        section("Plan bị từ chối / yêu cầu bổ sung (sheet Data tu choi)", f"Mỗi plan trừ {vnd(cfg['reject'])} đ cho người thực hiện plan đó")
        rj = pd.DataFrame(rejects)
        if rj.empty:
            st.success("Không có plan nào bị từ chối trong kỳ.")
        else:
            show_df(rj, height=300, column_config={"Lý do (QC note)": st.column_config.TextColumn(width="large")})
        with st.expander("Điều chỉnh số plan từ chối theo Lead (nhập tay, nếu khác hệ thống)"):
            cnt_auto = rj.groupby("Field Lead").size().to_dict() if len(rj) else {}
            for ld in leads_all:
                auto = int(cnt_auto.get(ld, 0))
                v_ = st.number_input(f"{ld} (hệ thống: {auto})", 0, 100_000, int(cfg["reject_override"].get(ld, auto) or 0), 1, key=K(f"rj_{ld}"))
                if v_ != auto:
                    cfg["reject_override"][ld] = int(v_)
                else:
                    cfg["reject_override"].pop(ld, None)
            if st.button("💾 Lưu điều chỉnh", key=K("rj_save")):
                PD["config"] = cfg
                per_save(D)
                st.rerun()

    with t3:
        st.caption("Ai có tên trong raw audit thì được tính thu nhập. Nếu một người được người khác nhận thay, nhập tên vào cột "
                   "'Người thụ hưởng thay thế': toàn bộ thu nhập của người đó trong kỳ chuyển sang người thụ hưởng. "
                   "Muốn chuyển riêng từng lượt thì dùng tab Khấu trừ theo lượt.")
        raw = payroll_compute([{**u, "Người thụ hưởng thay thế": ""} for u in ledger], rejects, cfg, {})["staff"]
        rep, rnote = PD.get("replace", {}), PD.get("replace_note", {})
        tl = st.selectbox("Team", ["Tất cả"] + sorted(raw["Field Lead"].unique(), key=lead_rank) if len(raw) else ["Tất cả"], key=K("rp_team"))
        rv = raw if tl == "Tất cả" else raw[raw["Field Lead"] == tl]
        tb = pd.DataFrame({"STT": range(1, len(rv) + 1), "Tên dự án": "CPS", "Họ tên (theo raw)": rv["Người nhận lương"].values,
                           "Field Lead": rv["Field Lead"].values, "Số lượt": rv["Số lượt"].values,
                           "Thu nhập tính từ raw": rv["Tổng nhận"].astype(int).values,
                           "Người thụ hưởng thay thế": [rep.get(norm(n), "") for n in rv["Người nhận lương"]],
                           "Ghi chú": [rnote.get(norm(n), "") for n in rv["Người nhận lương"]]})
        ed2 = editor(tb, height=420, key=K(f"rp_ed_{tl}"), disabled=["STT", "Tên dự án", "Họ tên (theo raw)", "Field Lead", "Số lượt", "Thu nhập tính từ raw"],
                     column_config={"Thu nhập tính từ raw": st.column_config.NumberColumn(format="%d"),
                                    "Người thụ hưởng thay thế": st.column_config.TextColumn("Người thụ hưởng thay thế (nhập họ tên)")})
        if st.button("💾 Lưu người thụ hưởng thay thế", type="primary", key=K("rp_save")):
            rp, rn = PD.setdefault("replace", {}), PD.setdefault("replace_note", {})
            for _, r in ed2.iterrows():
                k_ = norm(r["Họ tên (theo raw)"])
                b_ = str(r["Người thụ hưởng thay thế"] or "").strip()
                if b_ and norm(b_) != k_:
                    rp[k_] = b_
                else:
                    rp.pop(k_, None)
                n_ = str(r["Ghi chú"] or "").strip()
                if n_:
                    rn[k_] = n_
                else:
                    rn.pop(k_, None)
            per_save(D)
            st.success("Đã lưu. Bảng chuyển khoản bên dưới đã tính lại theo người thụ hưởng.")
            st.rerun()
        section("Bảng chuyển khoản (theo người thụ hưởng)", "Đúng thứ tự cột như sheet Chuyen khoan; thông tin cá nhân điền khi xuất file")
        sv = staff if tl == "Tất cả" else staff[staff["Field Lead"] == tl]
        ckv = pd.DataFrame({"STT": range(1, len(sv) + 1), "Tên dự án": "CPS", "Họ và tên nhân viên": sv["Người nhận lương"].values,
                            "TOTAL": sv["Tổng nhận"].map(vnd).values, "Field Lead": sv["Field Lead"].values,
                            "Thu nhập từ (người thực hiện theo raw)": sv["Thu nhập từ (người thực hiện theo raw)"].values})
        show_df(ckv, height=min(80 + 36 * len(ckv), 460))
        neg = sv[sv["Tổng nhận"] < 0]
        if len(neg):
            st.warning(f"{len(neg)} người có tổng nhận âm (khoản trừ lớn hơn thu nhập): kiểm tra lại đánh dấu hoặc người thụ hưởng.")
        recon = bylead[["Field Lead", "Total lương"]].merge(staff.groupby("Field Lead")["Tổng nhận"].agg(["sum", "count"]).reset_index(),
                                                             on="Field Lead", how="left").fillna(0)
        recon["Khớp"] = np.where(recon["Total lương"].astype(int) == recon["sum"].astype(int), "✅ Khớp", "⚠️ Lệch")
        show_df(_money_cols(recon.rename(columns={"sum": "Tổng chuyển khoản", "count": "Số người nhận"}), ["Total lương", "Tổng chuyển khoản"]))

    with t4:
        st.caption("Gán lại cửa hàng sang Lead khác cho riêng kỳ này (lượt, hỗ trợ Lead và khấu trừ của cửa hàng chuyển theo).")
        sl = PD.get("store_lead", {})
        stores_ = sorted({u["Mã cửa hàng"] for u in ledger} | {r["Mã cửa hàng"] for r in rejects})
        cur_lead = {u["Mã cửa hàng"]: u["Field Lead"] for u in ledger}
        p1, p2 = st.columns([2, 1])
        pick = p1.multiselect("Cửa hàng", stores_, format_func=lambda s_: f"{s_} ({cur_lead.get(s_, '')})", key=K("as_pick"))
        tl2 = p2.selectbox("Gán về Lead", ["— chọn —", "(trả về Lead gốc)"] + leads_all, key=K("as_tl"))
        if st.button(f"➡️ Áp dụng cho {len(pick)} cửa hàng", disabled=not pick or tl2.startswith("—"), type="primary", key=K("as_btn")):
            for s_ in pick:
                if tl2.startswith("("):
                    PD.setdefault("store_lead", {}).pop(s_, None)
                else:
                    PD.setdefault("store_lead", {})[s_] = tl2
            per_save(D)
            st.rerun()
        if sl:
            show_df(pd.DataFrame([{"Mã cửa hàng": k_, "Lead kỳ này": v_} for k_, v_ in sl.items()]), height=220)

    with t5:
        c1, c2 = st.columns(2)
        nn = c1.text_input("Ngày nộp", PD.get("ngay_nop", ""), key=K("nn"), placeholder="dd/mm/yyyy")
        nt = c2.text_input("Ngày thanh toán", PD.get("ngay_tt", ""), key=K("nt"), placeholder="dd/mm/yyyy")
        if (nn, nt) != (PD.get("ngay_nop", ""), PD.get("ngay_tt", "")):
            PD["ngay_nop"], PD["ngay_tt"] = nn, nt
            per_save(D)
        pf = st.file_uploader("Thông tin cá nhân cho sheet Chuyển khoản (tuỳ chọn): nạp file bảng lương cũ có sheet 'Chuyen khoan'. "
                              "Chỉ dùng khi xuất, không lưu lên máy chủ, không có trong file gửi Lead.", type=["xlsx"], key=K("pii_up"))
        if pf is not None:
            try:
                st.session_state[K("pii")] = parse_pii_file(pf.getvalue())
                up_pii = st.session_state[K("pii")]
                matched = sum(1 for n_ in staff["Người nhận lương"] if norm(n_) in up_pii)
                st.caption(f"Đã đọc thông tin của {len(up_pii)} người · khớp {matched}/{len(staff)} người nhận lương kỳ này.")
            except Exception as ex:  # noqa: BLE001
                st.error(f"Không đọc được file: {ex}")
        snap = payroll_snapshot(sel, cfg, PD, ledger, rejects, res)
        x1, x2 = st.columns(2)
        x1.download_button(f"📥 Xuất bảng lương team {team} (theo mẫu)" if team_on else "📥 Xuất bảng lương đầy đủ (theo mẫu)",
                           data=payroll_xlsx_cached(snap, None, up_pii),
                           file_name=f"bang_luong_{sel}" + (f"_team_{norm(team).replace(' ', '_')}" if team_on else "") + f"_{stamp()}.xlsx",
                           mime=XLSX_MIME, key=K("dl_full"), type="primary")
        team = x2.selectbox("File cho từng team (để Lead gửi Field đối chiếu)", ["—"] + list(bylead["Field Lead"]), key=K("dl_team_pick"))
        if team != "—":
            x2.download_button(f"📥 Tải file team {team}", data=payroll_xlsx_cached(snap, team, None), file_name=f"bang_luong_{sel}_team_{stamp()}.xlsx",
                               mime=XLSX_MIME, key=K("dl_team"))
        section("Gửi Lead đối chiếu và chốt kỳ")
        st.caption("📢 Gửi Lead: mỗi Lead thấy bảng lương team mình trong tab '💰 Lương team' và tải file về gửi Field đối chiếu "
                   "(không có thông tin cá nhân). Lead thấy đúng bản đã gửi; sửa xong bấm gửi lại để cập nhật. "
                   "🔒 Chốt kỳ: lưu bản cuối, không đổi khi raw thay đổi.")
        if PD.get("published"):
            st.info(f"Đang gửi Lead bản lúc {fmt_ts(PD.get('published_at', ''))}.")
        g1, g2, g3 = st.columns(3)
        if team_on:
            st.warning("Đang tính riêng một team: chọn 'Tất cả các team' ở đầu trang để gửi Lead đối chiếu hoặc chốt kỳ (tránh bản gửi chỉ có 1 team).")
        if g1.button("📢 Gửi / cập nhật cho Lead đối chiếu", key=K("pub"), disabled=team_on):
            PD["config"] = cfg
            PD["result"], PD["published"], PD["published_at"] = snap, True, _now_iso()
            per_save(D)
            st.success("Đã gửi cho Lead.")
        if PD.get("published") and g2.button("Thu hồi (ẩn với Lead)", key=K("unpub")):
            PD["published"] = False
            per_save(D)
            st.rerun()
        if g3.button("🔒 Chốt kỳ lương", key=K("lock"), type="primary", disabled=team_on):
            PD["config"] = cfg
            PD["result"], PD["published"], PD["published_at"] = snap, True, _now_iso()
            PD["locked"], PD["locked_at"] = True, _now_iso()
            per_save(D)
            st.rerun()
        st.download_button("💾 Tải salary_periods.json (lưu lên GitHub)", data=json.dumps(D, ensure_ascii=False).encode("utf-8"),
                           file_name="salary_periods.json", mime="application/json", key=K("per_dl"))
        st.caption("Dữ liệu kỳ lương lưu trên máy chủ, mất khi app khởi động lại: tải salary_periods.json và upload lên GitHub (repo Private).")


def tab_salary_lead():
    """Lead xem bảng lương team mình theo bản Quản trị đã gửi, tải file gửi Field đối chiếu."""
    D = per_load()
    pub = sorted([k for k, v in D.items() if v.get("published") and v.get("result", {}).get("lines") is not None], reverse=True)
    if not pub:
        st.info("Chưa có kỳ lương nào được Quản trị gửi để đối chiếu.")
        return
    sel = st.selectbox("Kỳ lương", pub, format_func=lambda k: per_label(k) + (" 🔒 đã chốt" if D[k].get("locked") else " (đang đối chiếu)"))
    PD = D[sel]
    st.caption(f"Bản Quản trị gửi lúc {fmt_ts(PD.get('published_at', ''))}. Tải file, gửi từng Field đối chiếu; sai sót báo lại Quản trị để chỉnh và gửi lại.")
    _show_snapshot(PD["result"], lead=MY_LEAD, key=f"lead_{sel}")


# =====================================================================
# Main
# =====================================================================
def analyze(P, label, scope=None):
    scope = stores if scope is None else scope
    only_l2 = label == "Lần 2"
    cps_m = store_matrix(P, scope, "CPS", CPS_ITEMS, only_l2)
    # DTV lấy theo file raw: chỉ tính cửa hàng DTV có plan Trade DTV trong raw của đợt này.
    # Tháng nào raw không có plan DTV (ví dụ tháng 11) thì DTV = 0/0 và không cộng vào KPI tổng của các team.
    dtv_codes = set(P.loc[(P["Nghiệp vụ"] == "Trade") & (P["Hệ thống"] == "DTV"), "store"])
    dtv_scope = scope[scope["Mã cửa hàng"].isin(dtv_codes)] if not scope.empty else scope
    if only_l2 or not dtv_codes:
        dtv_m = store_matrix(P.iloc[0:0], scope.iloc[0:0], "DTV", DTV_ITEMS)
    else:
        dtv_m = store_matrix(P, dtv_scope, "DTV", DTV_ITEMS)
    my_m = mystery_matrix(P, scope) if not only_l2 else mystery_matrix(P.iloc[0:0], scope.iloc[0:0])
    return cps_m, dtv_m, my_m, lead_summary(P, scope, cps_m, dtv_m, my_m)


def render_round(file_bytes, fname, label):
    bundle = compute_all(file_bytes, label, stores, DEFAULT_MAX, CAMPUS_KW, APP_VERSION)
    P = bundle["P"]
    if P.empty:
        st.error(f"File {fname} không có dữ liệu '{label}' trong cột Chấm. "
                 f"Các giá trị Chấm tìm thấy: {bundle['rounds'] or 'không có cột Chấm'}")
        st.stop()
    if IS_ADMIN and not FLAGS_OK:
        st.warning("File store_master.csv trên GitHub là bản cũ (thiếu cột Mystery / L2). "
                   "Hãy upload lại store_master.csv bản mới để số liệu Mystery và Lần 2 đúng.")
    if label == "Lần 2":  # Lần 2 chỉ có Trade Audit (CPS) và Audit Plus: không Mystery, CAMPUS, DTV
        P = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & (P["Hệ thống"] == "CPS")].reset_index(drop=True)
    P = mark_returned(add_overdue(P))
    unres = unresolved_stores(P, OVR) if IS_ADMIN else pd.DataFrame()
    IVc = check_audience(bundle["IV"], staff, ALLOWED_KW)
    scope = stores
    if ROLE == "lead":  # Lead chỉ thấy plan thuộc cửa hàng của mình
        P = P[P["Lead"] == MY_LEAD].reset_index(drop=True)
        scope = stores[stores["Lead"] == MY_LEAD]
        if not IVc.empty and "Lead" in IVc.columns:
            IVc = IVc[IVc["Lead"] == MY_LEAD]
    elif ROLE == "field":  # Field chỉ thấy plan do mình thực hiện (và tiến độ các cửa hàng được giao)
        P_all = P
        P = P[P["Field name"].fillna("").apply(norm).isin(MY_NAMES)].reset_index(drop=True)
        if not IVc.empty and "field_name" in IVc.columns:
            IVc = IVc[IVc["field_name"].fillna("").apply(norm).isin(MY_NAMES)]
        wrong, low = split_notices(IVc)
        G = gap_scope(round_gap_df(GAP_DAYS))
        bell(wrong, low, P[P["Quá hạn"]], pd.DataFrame(), pd.DataFrame(), f"{fname}|{label}|{ROLE}|{USER['email']}", G, names_bad(IVc))
        field_home(P, P_all, IVc, label, G)
        return
    bundle = {**bundle, "P": P, "IV": IVc, "fb": file_bytes}
    wrong, low = split_notices(IVc)
    over = P[P["Quá hạn"]]
    resets = pd.DataFrame(pending_resets()) if IS_ADMIN else pd.DataFrame()
    G = gap_scope(round_gap_df(GAP_DAYS))
    gviol = G[G["Tình trạng"] == GAP_VIOL] if len(G) else pd.DataFrame()
    n_gv = int(gviol["Mã cửa hàng"].nunique()) if len(gviol) else 0
    bell(wrong, low, over, unres, resets, f"{fname}|{label}|{ROLE}|{MY_LEAD}", G, names_bad(IVc))
    cps_m, dtv_m, my_m, ls = analyze(P, label, scope)
    camp = campus_matrix(P)
    l2 = label == "Lần 2"
    trade = P[P["Nghiệp vụ"] == "Trade"]
    _when = st.session_state.get(f"{'l2' if l2 else 'l1'}_saved")
    plan = [("📊 Tổng quan", lambda: safe(tab_overview, P, cps_m, dtv_m, my_m, ls, label, len(wrong), len(low), len(over), len(unres), len(resets), n_gv)),
            ("🏬 CPS – 4 hạng mục", lambda: safe(tab_trade, cps_m, CPS_ITEMS, "CPS", "cps", int((trade["Hệ thống"] == "CPS").sum()), label))]
    if not l2:  # DTV, Mystery, CAMPUS chỉ có ở Lần 1
        plan.append(("🏪 DTV", lambda: safe(tab_trade, dtv_m, DTV_ITEMS, "DTV", "dtv", int((trade["Hệ thống"] == "DTV").sum()), label)))
    plan.append(("➕ Plus 1–5", lambda: safe(tab_plus, P)))
    if not l2:
        plan.append(("🕵️ Mystery", lambda: safe(tab_mystery, my_m, P, bundle["sheets"])))
        plan.append(("🎓 CAMPUS", lambda: safe(tab_campus, camp, P)))
    plan.append((f"⏱️ Khoảng cách L1–L2" + (f" ({n_gv})" if n_gv else ""), lambda: safe(tab_gap, G, f"r{label}")))
    plan += [("🎤 Trả bài Plus", lambda: safe(tab_interviews, bundle["IV"])),
             ("⚠️ Bị từ chối", lambda: safe(tab_reject, P, file_bytes, f"{fname}" + (f", lưu lúc {_when}" if _when else ""))),
             ("👥 Nhân sự Field", lambda: safe(tab_field_staff, P)),
             ("📨 Yêu cầu bổ sung", lambda: safe(tab_requests, P))]
    if ROLE == "lead":
        plan.append(("💰 Lương team", lambda: safe(tab_salary_lead)))
    if IS_ADMIN:
        plan += [("🧭 Phân luồng Lead", lambda: safe(tab_routing, P, unres)),
                 ("📈 Hiệu suất QC", lambda: safe(tab_qc, P)),
                 ("💰 Lương", lambda: safe(tab_salary)),
                 ("🧪 Kiểm tra dữ liệu", lambda: safe(tab_validation, P, bundle, label)),
                 ("🔐 Tài khoản", lambda: safe(tab_accounts, P))]
    for tb, (_, fn) in zip(st.tabs([p[0] for p in plan]), plan):
        with tb:
            fn()
    if IS_ADMIN and time.time() - st.session_state.get("_mrec", 0) > 3600:  # ghi chỉ số ngày cho xu hướng (tối đa 1 lần / giờ)
        st.session_state["_mrec"] = time.time()
        try:
            _rr = report_rounds()
            if _rr:
                _mo = report_month(_rr)
                record_metrics(_mo, report_frame(_rr, _jload(REPORT_FILE, {}).get(_mo, {})))
        except Exception:  # noqa: BLE001
            pass


# =====================================================================
# Báo cáo tháng cho CEO: deadline, đúng hạn / trễ, tỷ lệ sai sót theo 3 hạng mục, team, nhân sự, QC, xu hướng
# =====================================================================
REPORT_FILE = DATA_DIR / "report_config.json"     # mốc deadline theo tháng (Quản trị nhập)
METRIC_FILE = DATA_DIR / "metrics_history.json"   # ảnh chụp chỉ số theo ngày -> không mất khi data hoàn thành 100%
DL_KEYS = [("L1", "Trade Audit + Plus · Lần 1"), ("L2", "Trade Audit + Plus · Lần 2"),
           ("KHBM", "Khách hàng bí mật (Mystery, CAMPUS)"), ("DTV", "Trade Audit DTV")]
HM3 = ["Trade Audit", "Trade Audit Plus", "Mystery"]
HM3_COLORS = {"Trade Audit": "#2e90fa", "Trade Audit Plus": "#06aed4", "Mystery": "#f79009"}
DL_LABEL = {"ONTIME": "✅ Đúng hạn", "LATE": "⏰ Up trễ", "OVERDUE": "🚨 Quá hạn chưa up", "PENDING": "⏳ Chưa đến hạn", "NODL": "— Chưa có deadline"}


def _jload(p, default):
    try:
        return json.loads(Path(p).read_text("utf-8")) if Path(p).exists() else default
    except Exception:  # noqa: BLE001
        return default


def _jsave(p, d):
    with _log_lock():
        DATA_DIR.mkdir(exist_ok=True)
        tmp = Path(p).with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), "utf-8")
        tmp.replace(p)
    persist(p)


def today_hcm():
    return pd.Timestamp.now(tz="Asia/Ho_Chi_Minh").tz_localize(None).normalize()


def report_rounds():
    """Raw hai đợt của dashboard cho báo cáo: Lần 1 đầy đủ (Trade, Plus, Mystery, CAMPUS); Lần 2 Trade + Plus CPS."""
    out = {}
    for label, pre in (("Lần 1", "l1"), ("Lần 2", "l2")):
        b = st.session_state.get(f"{pre}_bytes")
        if b is None:
            continue
        P = compute_all(b, label, stores, DEFAULT_MAX, CAMPUS_KW, APP_VERSION)["P"]
        if P.empty:
            continue
        if label == "Lần 2":
            P = P[P["Nghiệp vụ"].isin(["Trade", "Plus"]) & (P["Hệ thống"] == "CPS")]
        out[label] = mark_returned(add_overdue(P.reset_index(drop=True)), update=False)
    return out


def report_month(rounds):
    dts = [P["Ngày dữ liệu"].max() for P in rounds.values() if "Ngày dữ liệu" in P.columns and len(P)]
    dts = [d for d in dts if pd.notna(d)]
    return (max(dts) if dts else today_hcm()).strftime("%Y-%m")


def report_frame(rounds, dl, today=None):
    """Một dòng / plan của tháng (Lần 1 + Lần 2) kèm hạng mục (3 nhóm), deadline áp dụng và tình trạng so với deadline."""
    today = today if today is not None else today_hcm()
    frames = []
    for label, P in rounds.items():
        x = P.copy()
        if label == "Lần 2":
            x = x[x["Nghiệp vụ"] != "Mystery"]
        x["Đợt"] = label
        frames.append(x)
    if not frames:
        return pd.DataFrame()
    A = pd.concat(frames, ignore_index=True)
    A["HM"] = np.select([A["Nghiệp vụ"].eq("Trade"), A["Nghiệp vụ"].eq("Plus")], ["Trade Audit", "Trade Audit Plus"], "Mystery")
    key = np.select([A["Nghiệp vụ"].eq("Mystery"), A["Nghiệp vụ"].eq("Trade") & A["Hệ thống"].eq("DTV"), A["Đợt"].eq("Lần 2")],
                    ["KHBM", "DTV", "L2"], "L1")
    A["_dl"] = key
    dmap = {k: pd.to_datetime(v, errors="coerce") for k, v in (dl or {}).items() if v}
    A["Deadline"] = pd.to_datetime(pd.Series(key, index=A.index).map(dmap), errors="coerce")
    th = pd.to_datetime(A["th_date"], errors="coerce").dt.normalize()
    up, has = A["Đã up"].astype(bool), A["Deadline"].notna()
    late = up & has & th.notna() & (th > A["Deadline"])
    A["_dlst"] = np.select([~has, up & ~late, late, ~up & (today > A["Deadline"])], ["NODL", "ONTIME", "LATE", "OVERDUE"], "PENDING")
    A["Trễ (ngày)"] = np.where(late, (th - A["Deadline"]).dt.days, np.where(A["_dlst"].eq("OVERDUE"), (today - A["Deadline"]).dt.days, 0))
    A["Người thực hiện"] = A["Field name"].map(clean_name).replace("", "(chưa gán)")
    return A


def kstats(g):
    """Chỉ số chuẩn của một nhóm plan."""
    n = len(g)
    if n == 0:
        return {"Plan giao": 0}
    up = int(g["Đã up"].sum())
    has = int((g["_dlst"] != "NODL").sum())
    ontime, late, over = int((g["_dlst"] == "ONTIME").sum()), int((g["_dlst"] == "LATE").sum()), int((g["_dlst"] == "OVERDUE").sum())
    ever = int((g["Từng bị trả về"] if "Từng bị trả về" in g.columns else g["Bị từ chối"]).sum())
    qc = int(g["Hoàn thành"].sum())
    return {"Plan giao": n, "Đã up": up, "% đã up": pct(up, n), "Đúng hạn": ontime, "Up trễ": late, "Quá hạn chưa up": over,
            "% đúng hạn": pct(ontime, has) if has else np.nan, "QC đã duyệt": qc, "% QC duyệt": pct(qc, up),
            "Chờ QC": int((g["_st"] == "WAIT_QC").sum()), "Đang bị trả về": int(g["Bị từ chối"].sum()),
            "Từng bị trả về": ever, "Tỷ lệ sai sót %": pct(ever, up)}


def kgroup(A, by, label=None):
    if A is None or A.empty:
        return pd.DataFrame()
    rows = []
    for k, g in A.groupby(by, sort=False):
        k = k if isinstance(k, tuple) else (k,)
        rows.append({**dict(zip(by, k)), **kstats(g)})
    out = pd.DataFrame(rows)
    if "Lead" in by:
        out = out.assign(_r=out["Lead"].map(lead_rank)).sort_values(["_r"] + [b for b in by if b != "Lead"]).drop(columns="_r")
    if label:
        out = out.rename(columns={by[0]: label})
    return out.reset_index(drop=True)


def staff_stats(A):
    if A is None or A.empty:
        return pd.DataFrame()
    rows = []
    for nm, g in A.groupby("Người thực hiện"):
        rows.append({"Nhân sự": nm, "Team": g["Lead"].mode().iloc[0] if len(g) else "", "Số cửa hàng": g["store"].nunique(), **kstats(g)})
    return pd.DataFrame(rows).sort_values(["Up trễ", "Quá hạn chưa up", "Tỷ lệ sai sót %"], ascending=False).reset_index(drop=True)


def qc_stats(A, ref=None):
    """Hiệu suất QC viên trên các plan Field đã up: duyệt / từ chối / chờ, tồn đọng và thời gian xử lý."""
    if A is None or A.empty:
        return pd.DataFrame()
    f = A[A["Field done"]].copy()
    if f.empty:
        return pd.DataFrame()
    ref = ref if ref is not None else pd.to_datetime(f["Ngày update"], errors="coerce").max()
    ref = (ref if pd.notna(ref) else today_hcm()).normalize()
    f["QC viên"] = f["auditor"].replace("", "(chưa giao QC viên)") if "auditor" in f.columns else "(chưa rõ)"
    th = pd.to_datetime(f["th_date"], errors="coerce")
    done = f["QC"].eq("DONE") | f["Bị từ chối"]
    f["_age"] = (ref - th).dt.days.clip(lower=0)
    f["_ttr"] = (pd.to_datetime(f["Ngày update"], errors="coerce").dt.normalize() - th).dt.days.clip(lower=0)
    rows = []
    for q, g in f.groupby("QC viên"):
        w = g[~done.loc[g.index]]
        p_ = g[done.loc[g.index]]
        rows.append({"QC viên": q, "Plan nhận (Field đã up)": len(g), "Đã duyệt": int(g["QC"].eq("DONE").sum()),
                     "Từ chối": int(g["Bị từ chối"].sum()), "Chờ chấm": len(w), "% đã xử lý": pct(len(p_), len(g)),
                     "Tỷ lệ từ chối %": pct(int(g["Bị từ chối"].sum()), len(p_)) if len(p_) else np.nan,
                     "Thời gian xử lý TB (ngày)": round(float(p_["_ttr"].mean()), 1) if len(p_) and p_["_ttr"].notna().any() else np.nan,
                     "Tồn lâu nhất (ngày)": int(w["_age"].max()) if len(w) and w["_age"].notna().any() else 0,
                     "Cửa hàng phụ trách": g["store"].nunique()})
    return pd.DataFrame(rows).sort_values("Chờ chấm", ascending=False).reset_index(drop=True)


def store_load(A):
    """Số plan và khối lượng QC trên mỗi cửa hàng, theo team."""
    if A is None or A.empty:
        return pd.DataFrame()
    rows = []
    for ld, g in A.groupby("Lead"):
        n_st = g["store"].nunique()
        rows.append({"Team": ld, "Số cửa hàng": n_st, "Số plan": len(g), "Plan / cửa hàng": round(len(g) / n_st, 1) if n_st else np.nan,
                     "Đã up / cửa hàng": round(g["Đã up"].sum() / n_st, 1) if n_st else np.nan,
                     "QC duyệt / cửa hàng": round(g["Hoàn thành"].sum() / n_st, 1) if n_st else np.nan,
                     "Chờ QC / cửa hàng": round((g["_st"] == "WAIT_QC").sum() / n_st, 2) if n_st else np.nan})
    return pd.DataFrame(rows).assign(_r=lambda d: d["Team"].map(lead_rank)).sort_values("_r").drop(columns="_r").reset_index(drop=True)


def attention_items(A, team_tab, staff_tab, qc_tab, gap_viol=0, hist=None):
    """Danh sách điểm cần chú ý cho CEO: (mức độ, nội dung). Mức: 'bad' đỏ, 'warn' cam."""
    out = []
    if A is None or A.empty:
        return out
    tot = kstats(A)
    if tot.get("Quá hạn chưa up"):
        g = A[A["_dlst"] == "OVERDUE"].groupby("Lead").size().sort_values(ascending=False)
        out.append(("bad", f"{tot['Quá hạn chưa up']} plan đã quá deadline mà Field chưa up · nhiều nhất: "
                    + ", ".join(f"{k} ({v})" for k, v in g.head(3).items())))
    if tot.get("Up trễ"):
        out.append(("warn", f"{tot['Up trễ']} plan Field up sau deadline ({pct(tot['Up trễ'], tot['Đã up']):.1f}% số plan đã up)."))
    for _, r in team_tab.iterrows():
        if not pd.isna(r.get("% đúng hạn")) and r["% đúng hạn"] < 80 and r["Plan giao"] >= 10:
            out.append(("bad" if r["% đúng hạn"] < 60 else "warn", f"Team {r['Team']}: chỉ {r['% đúng hạn']:.0f}% plan hoàn thành đúng deadline."))
        if not pd.isna(r.get("Tỷ lệ sai sót %")) and r["Tỷ lệ sai sót %"] >= 10 and r["Đã up"] >= 10:
            out.append(("bad" if r["Tỷ lệ sai sót %"] >= 15 else "warn", f"Team {r['Team']}: tỷ lệ sai sót {r['Tỷ lệ sai sót %']:.1f}% (từ 10% trở lên)."))
    hm = kgroup(A, ["HM"])
    if len(hm):
        w = hm.sort_values("Tỷ lệ sai sót %", ascending=False).iloc[0]
        if not pd.isna(w["Tỷ lệ sai sót %"]) and w["Tỷ lệ sai sót %"] >= 5:
            out.append(("warn", f"Hạng mục sai nhiều nhất: {w['HM']} ({w['Tỷ lệ sai sót %']:.1f}% plan đã up từng bị QC trả về)."))
    if len(staff_tab):
        bad_s = staff_tab[(staff_tab["Đã up"] >= 5) & (staff_tab["Tỷ lệ sai sót %"] >= 15)]
        if len(bad_s):
            out.append(("warn", f"{len(bad_s)} nhân sự Field có tỷ lệ sai sót từ 15%: "
                        + ", ".join(f"{r['Nhân sự']} ({r['Tỷ lệ sai sót %']:.0f}%)" for _, r in bad_s.head(4).iterrows())))
    if len(qc_tab):
        wq = int(qc_tab["Chờ chấm"].sum())
        old = qc_tab[qc_tab["Tồn lâu nhất (ngày)"] > 3]
        if wq:
            out.append(("bad" if len(old) else "warn", f"QC còn {wq} plan chờ chấm" + (
                f"; tồn quá 3 ngày ở: " + ", ".join(f"{r['QC viên']} ({r['Tồn lâu nhất (ngày)']} ngày)" for _, r in old.head(3).iterrows()) if len(old) else ".")))
    if gap_viol:
        out.append(("bad", f"{gap_viol} cửa hàng up Lần 2 khi chưa đủ {GAP_DAYS} ngày sau Lần 1."))
    if hist and len(hist) >= 2:
        ks = sorted(hist)
        a, b = hist[ks[0]].get("_all", {}), hist[ks[-1]].get("_all", {})
        if a.get("err") is not None and b.get("err") is not None and b["err"] - a["err"] >= 2:
            out.append(("warn", f"Tỷ lệ sai sót đang tăng: {a['err']:.1f}% ({ks[0][8:]}/{ks[0][5:7]}) → {b['err']:.1f}% ({ks[-1][8:]}/{ks[-1][5:7]})."))
    if not any(lv == "bad" for lv, _ in out) and not out:
        out.append(("ok", "Chưa có chỉ số nào vượt ngưỡng cảnh báo."))
    return sorted(out, key=lambda x: {"bad": 0, "warn": 1, "ok": 2}[x[0]])


def _small(s):
    return {"up": s.get("% đã up"), "ontime": s.get("% đúng hạn"), "err": s.get("Tỷ lệ sai sót %"), "qc": s.get("% QC duyệt"),
            "late": s.get("Up trễ", 0), "over": s.get("Quá hạn chưa up", 0), "wait": s.get("Chờ QC", 0), "n": s.get("Plan giao", 0)}


def record_metrics(month, A):
    """Lưu ảnh chụp chỉ số của ngày hôm nay (mỗi ngày giữ bản mới nhất). Dữ liệu này dùng vẽ xu hướng và giữ lại tỷ lệ sai sót
    của tháng kể cả khi raw đã hoàn thành 100% hoặc được thay bằng tháng mới."""
    if A is None or A.empty or MODE == "payroll":
        return _jload(METRIC_FILE, {})
    clean = lambda d: {k: (None if (isinstance(v, float) and math.isnan(v)) else (round(float(v), 2) if v is not None else None))  # noqa: E731
                       for k, v in d.items()}
    snap = {"_all": clean(_small(kstats(A)))}
    for ld, g in A.groupby("Lead"):
        snap[ld] = clean(_small(kstats(g)))
    for hm, g in A.groupby("HM"):
        snap["_hm:" + hm] = clean(_small(kstats(g)))
    H = _jload(METRIC_FILE, {})
    day = today_hcm().strftime("%Y-%m-%d")
    if H.get(month, {}).get(day) != snap:
        H.setdefault(month, {})[day] = snap
        if len(H) > 18:  # giữ 18 tháng gần nhất
            for k in sorted(H)[:-18]:
                H.pop(k, None)
        _jsave(METRIC_FILE, H)
    return H


def trend_frame(H, month, key="_all"):
    rows = [{"Ngày": pd.Timestamp(d), **{k: v for k, v in s.get(key, {}).items()}} for d, s in sorted(H.get(month, {}).items())]
    return pd.DataFrame(rows)


# ---------- Xuất PowerPoint báo cáo tháng (python-pptx, biểu đồ gốc của PowerPoint) ----------
PPT_C = {"brand": "D70018", "ink": "101828", "muted": "667085", "tint": "F4F5F7", "line": "E4E7EC", "ok": "12B76A",
         "warn": "F79009", "bad": "F04438", "blue": "2E90FA", "teal": "06AED4", "purple": "7A5AF8", "grey": "98A2B3", "white": "FFFFFF"}


def _nz(v, nd=1):
    try:
        f = float(v)
        return None if math.isnan(f) else round(f, nd)
    except (TypeError, ValueError):
        return None


def _p(v, nd=0):
    f = _nz(v, nd)
    return "—" if f is None else (f"{f:.{nd}f}%")


def build_month_ppt(rep):
    """rep: dict chỉ số tháng (xem month_report). Trả về bytes của file .pptx."""
    from pptx import Presentation
    from pptx.chart.data import CategoryChartData
    from pptx.dml.color import RGBColor
    from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
    from pptx.util import Inches, Pt

    rgb = lambda k: RGBColor.from_string(PPT_C.get(k, k))  # noqa: E731
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]
    FONT = "Arial"

    def text(sl, x, y, w, h, s, size=14, bold=False, color="ink", align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, name="Text"):
        tb = sl.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tb.name = name
        tf = tb.text_frame
        tf.word_wrap, tf.vertical_anchor = True, anchor
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        lines = s if isinstance(s, list) else [s]
        for i, ln in enumerate(lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = align
            r = p.add_run()
            r.text = str(ln)
            r.font.size, r.font.bold, r.font.name = Pt(size), bold, FONT
            r.font.color.rgb = rgb(color)
        return tb

    def title(sl, t, sub=None):
        text(sl, 0.5, 0.35, 12.3, 0.6, t, 28, True, "ink", name="Title")
        if sub:
            text(sl, 0.5, 0.95, 12.3, 0.35, sub, 13, False, "muted", name="Subtitle")

    def notes(sl, s):
        sl.notes_slide.notes_text_frame.text = s

    def card(sl, x, y, w, h, fill="tint"):
        shp = sl.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        shp.adjustments[0] = 0.08
        shp.fill.solid()
        shp.fill.fore_color.rgb = rgb(fill)
        shp.line.fill.background()
        shp.shadow.inherit = False
        return shp

    def kpi(sl, x, y, w, h, value, label, color="ink"):
        card(sl, x, y, w, h)
        text(sl, x + 0.18, y + 0.15, w - 0.36, 0.65, value, 28, True, color, name="KPI value")
        text(sl, x + 0.18, y + 0.82, w - 0.36, h - 0.9, label, 11, False, "muted", name="KPI label")

    def table(sl, df, x, y, w, col_w=None, size=11, row_h=0.32, pct_cols=(), hdr="ink"):
        rows, cols = len(df) + 1, len(df.columns)
        shp = sl.shapes.add_table(rows, cols, Inches(x), Inches(y), Inches(w), Inches(row_h * rows))
        tb = shp.table
        tb.first_row = True
        cw = col_w or [w / cols] * cols
        for j, c in enumerate(cw):
            tb.columns[j].width = Inches(c)
        for i in range(rows):
            tb.rows[i].height = Inches(row_h)
            for j, col in enumerate(df.columns):
                cell = tb.cell(i, j)
                if i == 0:
                    v = col
                else:
                    raw = df.iloc[i - 1, j]
                    v = _p(raw, 1 if "sai" in col.lower() else 0) if col in pct_cols else ("—" if raw is None or (isinstance(raw, float) and math.isnan(raw)) else (f"{int(raw):,}".replace(",", ".") if isinstance(raw, (int, np.integer)) or (isinstance(raw, float) and float(raw).is_integer()) else str(raw)))
                cell.text = ""
                p = cell.text_frame.paragraphs[0]
                numeric_col = len(df) and pd.api.types.is_numeric_dtype(df[col])
                p.alignment = PP_ALIGN.RIGHT if (j > 0 and (numeric_col or col in pct_cols)) else PP_ALIGN.LEFT
                r = p.add_run()
                r.text = str(v)
                r.font.size, r.font.name, r.font.bold = Pt(size), FONT, i == 0
                r.font.color.rgb = rgb("white" if i == 0 else "ink")
                cell.margin_left = cell.margin_right = Inches(0.06)
                cell.margin_top = cell.margin_bottom = Inches(0.02)
                cell.vertical_anchor = MSO_ANCHOR.MIDDLE
                cell.fill.solid()
                cell.fill.fore_color.rgb = rgb(hdr if i == 0 else ("white" if i % 2 else "tint"))
        return shp

    def chart(sl, kind, cats, series, x, y, w, h, colors, ttl=None, fmt='0"%"', legend=True, labels=True, maxv=None, label_pos=None):
        cd = CategoryChartData()
        cd.categories = [str(c) for c in cats]
        stacked = kind in (XL_CHART_TYPE.COLUMN_STACKED, XL_CHART_TYPE.BAR_STACKED)
        for nm, vals in series:
            cd.add_series(nm, [None if (stacked and not _nz(v)) else _nz(v) for v in vals])
        gf = sl.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd)
        ch = gf.chart
        ch.font.size, ch.font.name = Pt(11), FONT
        ch.font.color.rgb = rgb("muted")
        ch.has_title = bool(ttl)
        if ttl:
            ch.chart_title.text_frame.text = ttl
            for p in ch.chart_title.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size, r.font.bold, r.font.name = Pt(14), True, FONT
                    r.font.color.rgb = rgb("ink")
        ch.has_legend = legend and len(series) > 1
        if ch.has_legend:
            ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.BOTTOM, False
            ch.legend.font.size = Pt(11)
        plot = ch.plots[0]
        if kind in (XL_CHART_TYPE.COLUMN_CLUSTERED, XL_CHART_TYPE.BAR_CLUSTERED):
            plot.gap_width, plot.overlap = 60, -10
        if kind in (XL_CHART_TYPE.COLUMN_STACKED, XL_CHART_TYPE.BAR_STACKED):
            plot.gap_width, plot.overlap = 60, 100
        if labels:
            plot.has_data_labels = True
            dl = plot.data_labels
            dl.number_format, dl.number_format_is_linked = fmt, False
            dl.font.size, dl.font.name = Pt(10), FONT
            dl.font.color.rgb = rgb("white" if label_pos == XL_LABEL_POSITION.CENTER else "ink")
            if label_pos is not None:
                dl.position = label_pos
        for s, c in zip(plot.series, colors):
            if kind == XL_CHART_TYPE.LINE_MARKERS:
                s.format.line.color.rgb = rgb(c)
                s.format.line.width = Pt(2.5)
                s.smooth = False
                s.marker.format.fill.solid()
                s.marker.format.fill.fore_color.rgb = rgb(c)
            else:
                s.format.fill.solid()
                s.format.fill.fore_color.rgb = rgb(c)
        va = ch.value_axis
        va.has_major_gridlines = True
        va.major_gridlines.format.line.color.rgb = rgb("line")
        va.format.line.fill.background()
        va.tick_labels.font.size = Pt(10)
        va.tick_labels.number_format, va.tick_labels.number_format_is_linked = fmt, False
        if maxv is not None:
            va.maximum_scale, va.minimum_scale = maxv, 0
        ca = ch.category_axis
        ca.tick_labels.font.size = Pt(11)
        ca.format.line.color.rgb = rgb("line")
        return gf

    tot, teams, month = rep["total"], rep["teams"], rep["month_label"]

    # ---------- Slide 1: một trang tổng quan ----------
    s1 = prs.slides.add_slide(blank)
    title(s1, f"Báo cáo dự án Audit CellphoneS · {month}",
          f"Dữ liệu đến {rep['data_date']} · Lần 1 + Lần 2 · Trade Audit, Trade Audit Plus, Mystery · "
          + f"{tot.get('Plan giao', 0):,} plan".replace(",", "."))
    ks = [(_p(tot.get("% đã up")), "Plan Field đã up", "ink"),
          (_p(tot.get("% đúng hạn")), "Hoàn thành đúng deadline", "ok" if (_nz(tot.get("% đúng hạn")) or 0) >= 80 else "bad"),
          (f"{tot.get('Up trễ', 0):,}".replace(",", "."), "Plan up trễ deadline", "warn" if tot.get("Up trễ") else "ink"),
          (f"{tot.get('Quá hạn chưa up', 0):,}".replace(",", "."), "Quá deadline chưa up", "bad" if tot.get("Quá hạn chưa up") else "ink"),
          (_p(tot.get("Tỷ lệ sai sót %"), 1), "Tỷ lệ sai sót (QC trả về)", "bad" if (_nz(tot.get("Tỷ lệ sai sót %")) or 0) >= 10 else "ink"),
          (f"{tot.get('Chờ QC', 0):,}".replace(",", "."), "Plan chờ QC chấm", "warn" if tot.get("Chờ QC") else "ink")]
    kw, gap = (12.333 - 5 * 0.2) / 6, 0.2
    for i, (v, lb, c) in enumerate(ks):
        kpi(s1, 0.5 + i * (kw + gap), 1.5, kw, 1.35, v, lb, c)
    text(s1, 0.5, 3.15, 7.6, 0.35, "Kết quả theo team (Lần 1 + Lần 2)", 16, True, name="Section")
    tt = teams[["Team", "Plan giao", "% đã up", "% đúng hạn", "Up trễ", "Quá hạn chưa up", "Tỷ lệ sai sót %", "% QC duyệt"]].copy()
    tt = tt.rename(columns={"Quá hạn chưa up": "Quá hạn", "Tỷ lệ sai sót %": "% sai sót"})
    tt = tt.rename(columns={"% QC duyệt": "% QC"})
    table(s1, tt.head(6), 0.5, 3.6, 7.6, [1.95, 0.85, 0.8, 1.05, 0.7, 0.8, 0.8, 0.65], 11, 0.36,
          pct_cols=("% đã up", "% đúng hạn", "% sai sót", "% QC"))
    hmt1 = rep["hm"].set_index("HM")
    hm_list = [h for h in HM3 if h in hmt1.index]
    if hm_list:
        y_hm = 3.6 + 0.36 * (min(len(tt), 6) + 1) + 0.3
        if y_hm + 1.05 <= 7.1:
            wv = (7.6 - 0.2 * (len(hm_list) - 1)) / len(hm_list)
            for i, h in enumerate(hm_list):
                r = hmt1.loc[h]
                v = _nz(r["Tỷ lệ sai sót %"])
                card(s1, 0.5 + i * (wv + 0.2), y_hm, wv, 1.0)
                text(s1, 0.68 + i * (wv + 0.2), y_hm + 0.12, wv - 0.36, 0.45, _p(v, 1), 22, True, "bad" if (v or 0) >= 10 else "ink", name="HM error")
                text(s1, 0.68 + i * (wv + 0.2), y_hm + 0.6, wv - 0.36, 0.35, f"Sai sót {h}", 11, False, "muted", name="HM label")
    card(s1, 8.45, 3.15, 4.38, 3.85)
    text(s1, 8.7, 3.3, 3.9, 0.35, "Cần chú ý", 16, True, name="Attention title")
    yy = 3.8
    for lv, msg in rep["attention"][:5]:
        dot = s1.shapes.add_shape(MSO_SHAPE.OVAL, Inches(8.72), Inches(yy + 0.07), Inches(0.14), Inches(0.14))
        dot.fill.solid()
        dot.fill.fore_color.rgb = rgb({"bad": "bad", "warn": "warn"}.get(lv, "ok"))
        dot.line.fill.background()
        short = msg if len(msg) <= 120 else msg[:117] + "…"
        text(s1, 8.98, yy, 3.7, 0.62, short, 11, False, "ink", name="Attention item")
        yy += 0.63
    notes(s1, "Tỷ lệ đã up = plan Field đã upload / plan được giao. Đúng deadline = plan up đến hết ngày deadline / plan có deadline. "
              "Tỷ lệ sai sót = plan từng bị QC trả về / plan đã up (kể cả plan đã bổ sung xong).")

    # ---------- Slide 2: team theo Lần 1 / Lần 2 ----------
    s2 = prs.slides.add_slide(blank)
    title(s2, "Hiệu quả từng team theo Lần 1 và Lần 2", "Tỷ lệ hoàn thành đúng deadline của mỗi đợt; bảng bên phải là số liệu chi tiết")
    tr = rep["team_round"]
    tn = list(teams["Team"])
    ser = []
    for rd in ("Lần 1", "Lần 2"):
        d = tr[tr["Đợt"] == rd].set_index("Team")
        if len(d):
            ser.append((f"{rd} · % đúng hạn", [d["% đúng hạn"].get(t) for t in tn]))
    chart(s2, XL_CHART_TYPE.COLUMN_CLUSTERED, tn, ser, 0.5, 1.5, 6.3, 5.5, ["brand", "ink"], "% hoàn thành đúng deadline", maxv=100,
          label_pos=XL_LABEL_POSITION.OUTSIDE_END)
    t2 = tr[["Team", "Đợt", "Plan giao", "% đã up", "% đúng hạn", "Up trễ", "Tỷ lệ sai sót %"]].rename(
        columns={"Tỷ lệ sai sót %": "% sai", "Plan giao": "Plan", "% đã up": "% up", "% đúng hạn": "% đúng hạn", "Up trễ": "Trễ"})
    table(s2, t2.head(12), 7.1, 1.6, 5.73, [1.6, 0.65, 0.55, 0.6, 0.95, 0.5, 0.88], 11, 0.38, pct_cols=("% up", "% đúng hạn", "% sai"))
    notes(s2, "Lần 1 / Lần 2 là hai đợt chấm của tháng. Mystery tính ở Lần 1.")

    # ---------- Slide 3: sai sót theo 3 hạng mục ----------
    s3 = prs.slides.add_slide(blank)
    title(s3, "Tỷ lệ sai sót theo 3 hạng mục", "Plan đã up từng bị QC trả về / plan đã up · tính cả plan đã bổ sung xong")
    th = rep["team_hm"]
    ser = []
    for hm in HM3:
        d = th[th["HM"] == hm].set_index("Team")
        if len(d):
            ser.append((hm, [d["Tỷ lệ sai sót %"].get(t) for t in tn]))
    chart(s3, XL_CHART_TYPE.COLUMN_CLUSTERED, tn, ser, 0.5, 1.5, 8.6, 5.5, ["blue", "teal", "warn"], "% sai sót theo team và hạng mục",
          fmt='0.0"%"', label_pos=XL_LABEL_POSITION.OUTSIDE_END)
    hmt = rep["hm"].set_index("HM")
    for i, hm in enumerate([h for h in HM3 if h in hmt.index]):
        r = hmt.loc[hm]
        kpi(s3, 9.45, 1.5 + i * 1.85, 3.38, 1.6, _p(r["Tỷ lệ sai sót %"], 1),
            f"{hm}: {int(r['Từng bị trả về'])}/{int(r['Đã up'])} plan đã up bị trả về",
            "bad" if (_nz(r["Tỷ lệ sai sót %"]) or 0) >= 10 else "ink")

    # ---------- Slide 4: deadline ----------
    s4 = prs.slides.add_slide(blank)
    title(s4, "Tiến độ so với deadline", "Số plan đúng hạn, up trễ, quá hạn chưa up theo team")
    dsr = rep["dl_team"]
    tr_ = tn[::-1]
    ser = [(lb, [dsr.loc[t, k] if t in dsr.index else 0 for t in tr_]) for k, lb in
           (("ONTIME", "Đúng hạn"), ("LATE", "Up trễ"), ("OVERDUE", "Quá hạn chưa up"), ("PENDING", "Chưa đến hạn"))]
    ser = [x for x in ser if any(v for v in x[1])]
    chart(s4, XL_CHART_TYPE.BAR_STACKED, tr_, ser, 0.5, 1.5, 7.4, 5.5, ["ok", "warn", "bad", "grey"], "Số plan theo tình trạng deadline",
          fmt="0", label_pos=XL_LABEL_POSITION.CENTER)
    dh = rep["dl_hm"]
    dh = dh[[c for c in dh.columns if c == "Hạng mục · đợt" or dh[c].sum() > 0]]
    table(s4, dh, 8.2, 1.6, 4.63, [1.75] + [(4.63 - 1.75) / max(len(dh.columns) - 1, 1)] * (len(dh.columns) - 1), 11, 0.4)
    text(s4, 8.2, 1.6 + 0.4 * (len(dh) + 1) + 0.25, 4.63, 1.6,
         [f"Deadline áp dụng: {rep['dl_text']}", "Up trễ = ngày thực hiện sau deadline. Quá hạn = đã qua deadline mà Field chưa up."], 11, False, "muted",
         name="Deadline note")

    # ---------- Slide 5: nhân sự ----------
    s5 = prs.slides.add_slide(blank)
    title(s5, "Nhân sự Field cần theo dõi", "Xếp theo số plan up trễ, quá hạn và tỷ lệ sai sót")
    stf = rep["staff"]
    if len(stf):
        top = stf.head(12)[["Nhân sự", "Team", "Plan giao", "% đã up", "Up trễ", "Quá hạn chưa up", "Tỷ lệ sai sót %"]].rename(
            columns={"Quá hạn chưa up": "Quá hạn", "Tỷ lệ sai sót %": "% sai sót"})
        table(s5, top, 0.5, 1.5, 7.5, [2.0, 1.75, 0.8, 0.8, 0.65, 0.75, 0.75], 10, 0.36, pct_cols=("% đã up", "% sai sót"))
        e = stf[stf["Đã up"] >= 5].sort_values("Tỷ lệ sai sót %", ascending=False).head(8)
        if len(e):
            chart(s5, XL_CHART_TYPE.BAR_CLUSTERED, list(e["Nhân sự"])[::-1], [("% sai sót", list(e["Tỷ lệ sai sót %"])[::-1])],
                  8.3, 1.5, 4.53, 5.5, ["bad"], "Sai sót cao nhất (≥ 5 plan up)", fmt='0.0"%"', legend=False,
                  label_pos=XL_LABEL_POSITION.OUTSIDE_END)
    else:
        text(s5, 0.5, 1.6, 12, 0.5, "Chưa có dữ liệu nhân sự.", 14)

    # ---------- Slide 6: QC ----------
    s6 = prs.slides.add_slide(blank)
    title(s6, "Hiệu suất QC", "Khối lượng, tồn đọng, thời gian xử lý của từng QC viên và số plan trên mỗi cửa hàng")
    qc = rep["qc"]
    if len(qc):
        q8 = qc.head(8)
        chart(s6, XL_CHART_TYPE.BAR_STACKED, list(q8["QC viên"])[::-1],
              [("Đã duyệt", list(q8["Đã duyệt"])[::-1]), ("Từ chối", list(q8["Từ chối"])[::-1]), ("Chờ chấm", list(q8["Chờ chấm"])[::-1])],
              0.5, 1.5, 6.2, 5.5, ["ok", "bad", "warn"], "Plan theo QC viên", fmt="0", label_pos=XL_LABEL_POSITION.CENTER)
        qt = q8[["QC viên", "Chờ chấm", "% đã xử lý", "Thời gian xử lý TB (ngày)", "Tồn lâu nhất (ngày)"]].rename(
            columns={"Thời gian xử lý TB (ngày)": "Xử lý TB", "Tồn lâu nhất (ngày)": "Tồn lâu", "% đã xử lý": "% xử lý"})
        table(s6, qt, 7.0, 1.6, 5.83, [2.05, 0.95, 0.95, 0.95, 0.93], 11, 0.36, pct_cols=("% xử lý",))
        text(s6, 7.0, 1.6 + 0.36 * (len(qt) + 1) + 0.05, 5.83, 0.3, "Xử lý TB, Tồn lâu: tính bằng ngày", 10, False, "muted", name="QC note")
        sl_ = rep["store_load"]
        if len(sl_):
            y0 = 1.6 + 0.36 * (len(qt) + 1) + 0.5
            table(s6, sl_[["Team", "Số cửa hàng", "Plan / cửa hàng", "QC duyệt / cửa hàng"]].rename(
                columns={"Số cửa hàng": "Cửa hàng", "Plan / cửa hàng": "Plan / CH", "QC duyệt / cửa hàng": "QC duyệt / CH"}),
                7.0, y0, 5.83, [2.05, 1.1, 1.3, 1.38], 11, 0.36)
    else:
        text(s6, 0.5, 1.6, 12, 0.5, "Chưa có dữ liệu QC.", 14)

    # ---------- Slide 7: xu hướng ----------
    s7 = prs.slides.add_slide(blank)
    title(s7, "Xu hướng trong tháng", "Ảnh chụp chỉ số mỗi ngày dashboard được mở · giữ lại kể cả khi dữ liệu đã hoàn thành 100%")
    tf_ = rep["trend"]
    if len(tf_) >= 2:
        cats = [d.strftime("%d/%m") for d in tf_["Ngày"]]
        chart(s7, XL_CHART_TYPE.LINE_MARKERS, cats, [("% đã up", list(tf_["up"])), ("% đúng hạn", list(tf_["ontime"])),
                                                     ("% QC duyệt", list(tf_["qc"]))],
              0.5, 1.5, 8.2, 5.5, ["ink", "ok", "blue"], "Tiến độ (%)", maxv=100, labels=False)
        chart(s7, XL_CHART_TYPE.LINE_MARKERS, cats, [("% sai sót", list(tf_["err"]))], 9.0, 1.5, 3.83, 5.5, ["bad"], "Tỷ lệ sai sót (%)",
              fmt='0.0"%"', legend=False, labels=False)
    else:
        text(s7, 0.5, 1.7, 12, 1.0, ["Chưa đủ dữ liệu xu hướng (cần ít nhất 2 ngày ghi nhận).",
                                     "App tự lưu chỉ số mỗi ngày khi Quản trị mở dashboard."], 14, False, "muted")
    buf = io.BytesIO()
    prs.save(buf)
    return buf.getvalue()


def month_report(rounds, dl):
    A = report_frame(rounds, dl)
    month = report_month(rounds)
    if A.empty:
        return {"A": A, "month": month}
    teams = kgroup(A, ["Lead"], "Team")
    team_round = kgroup(A, ["Lead", "Đợt"], "Team")
    team_hm = kgroup(A, ["Lead", "HM"], "Team")
    hm = kgroup(A, ["HM"])
    hm = hm.assign(_o=hm["HM"].map({h: i for i, h in enumerate(HM3)})).sort_values("_o").drop(columns="_o").reset_index(drop=True)
    staff = staff_stats(A)
    qc = qc_stats(A)
    dl_team = A.groupby(["Lead", "_dlst"]).size().unstack(fill_value=0).reindex(columns=["ONTIME", "LATE", "OVERDUE", "PENDING", "NODL"], fill_value=0)
    dh = A.groupby(["HM", "Đợt", "_dlst"]).size().unstack(fill_value=0).reindex(columns=["ONTIME", "LATE", "OVERDUE", "PENDING"], fill_value=0).reset_index()
    dh = dh.assign(_o=dh["HM"].map({h: i for i, h in enumerate(HM3)})).sort_values(["_o", "Đợt"]).drop(columns="_o")
    dl_hm = pd.DataFrame({"Hạng mục · đợt": dh["HM"] + " · " + dh["Đợt"].str.replace("Lần ", "L"), "Đúng hạn": dh["ONTIME"].values,
                          "Up trễ": dh["LATE"].values, "Quá hạn": dh["OVERDUE"].values, "Chưa đến hạn": dh["PENDING"].values})
    G = round_gap_df(GAP_DAYS)
    gapv = int(G.loc[G["Tình trạng"] == GAP_VIOL, "Mã cửa hàng"].nunique()) if len(G) else 0
    H = record_metrics(month, A)
    dts = [P["Ngày dữ liệu"].max() for P in rounds.values() if "Ngày dữ liệu" in P.columns]
    dts = [d for d in dts if pd.notna(d)]
    names = dict(DL_KEYS)
    dl_text = "; ".join(f"{names[k].split(' (')[0]}: {pd.Timestamp(v):%d/%m}" for k, v in dl.items() if v) or "chưa nhập"
    y, m = month.split("-")
    return {"A": A, "month": month, "month_label": f"Tháng {m}/{y}", "total": kstats(A), "teams": teams, "team_round": team_round,
            "team_hm": team_hm, "hm": hm, "staff": staff, "qc": qc, "store_load": store_load(A), "dl_team": dl_team, "dl_hm": dl_hm,
            "gap": gapv, "hist": H, "trend": trend_frame(H, month), "dl_text": dl_text,
            "data_date": max(dts).strftime("%d/%m/%Y") if dts else today_hcm().strftime("%d/%m/%Y"),
            "attention": attention_items(A, teams, staff, qc, gapv, H.get(month))}


DL_COLORS = {"Đúng hạn": "#12b76a", "Up trễ": "#f79009", "Quá hạn chưa up": "#f04438", "Chưa đến hạn": "#98a2b3", "Chưa có deadline": "#d0d5dd"}
KPCT = ["% đã up", "% đúng hạn", "% QC duyệt", "Tỷ lệ sai sót %"]


PREV_PPT = DATA_DIR / "prev_month_report.pptx"   # slide báo cáo THÁNG TRƯỚC (Quản trị nạp một lần mỗi tháng)
MONTH_XLSX = DATA_DIR / "report_month.xlsx"       # file Report CellphoneS YYYYMM.xlsx của THÁNG HIỆN TẠI (nếu không dùng raw dashboard)


@st.cache_data(show_spinner="Đang đọc báo cáo tháng trước...", max_entries=2)
def pr_read_prev(b):
    import partner_report as pr
    return pr.parse_prev_ppt(b)


@st.cache_data(show_spinner="Đang tính chỉ số tháng hiện tại (file lớn có thể mất 30–60 giây)...", max_entries=2)
def pr_compute(parts, month, source, only_qc, region_items):
    import partner_report as pr
    frames = pr.merge_frames([pr.load_audit(b) for b in parts])
    if "trade" not in frames and "trade_boc" not in frames:
        raise ValueError("Không đọc được sheet Trade Audit có cột Result (Yes/No). " + " ".join(frames.get("missing", [])))
    return pr.compute_metrics(frames, month or None, source, only_qc_done=only_qc, region_map=dict(region_items))


def partner_report_ui():
    import partner_report as pr
    _v = getattr(pr, "__version__", None)
    if _v:
        st.caption(f"Phiên bản module báo cáo đối tác: {_v}")
    else:
        st.error("File partner_report.py trên GitHub là BẢN CŨ (chỉ ra 11–12 slide). Hãy upload lại partner_report.py mới nhất rồi Reboot app.")
    section("📑 Báo cáo đối tác có so sánh với tháng trước",
            "Nạp slide báo cáo tháng trước; hệ thống tự lấy dữ liệu tháng hiện tại, tính cùng công thức và xuất PPT 33 slide kèm cột so sánh")
    c1, c2 = st.columns(2)
    with c1:
        up = st.file_uploader("① Slide báo cáo tháng trước (.pptx, đúng mẫu đã gửi đối tác)", type=["pptx"], key="pr_prev_up")
        if up is not None and st.session_state.get("_pr_prev_sig") != (up.name, up.size):
            DATA_DIR.mkdir(exist_ok=True)
            PREV_PPT.write_bytes(up.getvalue())
            persist(PREV_PPT)
            st.session_state["_pr_prev_sig"] = (up.name, up.size)
            st.session_state.pop("pr_out", None)
        prev = None
        if PREV_PPT.exists():
            try:
                prev = pr_read_prev(PREV_PPT.read_bytes())
            except Exception as e:  # noqa: BLE001
                st.error(f"Không đọc được slide tháng trước: {e}")
        if prev and prev.get("rates"):
            st.success(f"Đã đọc báo cáo tháng {prev['month']}: " + " · ".join(f"{k} {v * 100:.1f}%" for k, v in prev["rates"].items()))
        elif PREV_PPT.exists():
            st.warning("Đọc được file nhưng không thấy bảng KPI / xu hướng. Hãy dùng đúng file báo cáo đối tác (có slide TREND VIEW).")
        else:
            st.info("Chưa có slide tháng trước. Nạp file ở trên (ví dụ NEXUS_CellphoneS_Monthly_Audit_Report_10_2026.pptx).")
    with c2:
        src = st.radio("② Dữ liệu tháng hiện tại", ["Raw đang nạp trên dashboard (Lần 1 + Lần 2)", "File Report Excel của tháng"],
                       key="pr_src", help="Raw dashboard chỉ dùng được nếu có cột Result (Yes/No) ở sheet Trade Audit. Nếu không, nạp file Report CellphoneS YYYYMM.xlsx.")
        parts, source = [], ""
        if src.startswith("Raw"):
            parts = [b for b in (st.session_state.get("l1_bytes"), st.session_state.get("l2_bytes")) if b]
            source = "raw Lần 1 + Lần 2 trên dashboard"
            st.caption(f"Đang có {len(parts)} file raw." if parts else "Chưa có raw trên dashboard.")
        else:
            upx = st.file_uploader("File Report CellphoneS YYYYMM.xlsx", type=["xlsx"], key="pr_xlsx_up")
            if upx is not None and st.session_state.get("_pr_x_sig") != (upx.name, upx.size):
                DATA_DIR.mkdir(exist_ok=True)
                MONTH_XLSX.write_bytes(upx.getvalue())
                persist(MONTH_XLSX)
                st.session_state["_pr_x_sig"] = (upx.name, upx.size)
                st.session_state["_pr_x_name"] = upx.name
                st.session_state.pop("pr_out", None)
            if MONTH_XLSX.exists():
                parts = [MONTH_XLSX.read_bytes()]
                source = st.session_state.get("_pr_x_name") or "report_month.xlsx"
                st.caption(f"Đang dùng: {source} ({MONTH_XLSX.stat().st_size / 1e6:.1f}MB)")
        month = st.text_input("Tháng báo cáo (MM.YYYY, để trống để tự suy ra từ tên Plan)", "", key="pr_month", placeholder="11.2026")
        only_qc = st.checkbox("Chỉ tính plan QC đã duyệt (khuyến nghị cho báo cáo đối tác)", True, key="pr_onlyqc")
    if st.button("🧾 Tạo báo cáo đối tác (PPT 33 slide)", type="primary", key="pr_go", disabled=not parts):
        try:
            reg_items = tuple((str(a), str(b)) for a, b in zip(stores["Mã cửa hàng"], stores["Miền"]) if str(b).strip())  # Miền theo DS cửa hàng
            cur = pr_compute(tuple(parts), month.strip(), source, only_qc, reg_items)
            if prev and cur.get("month") and prev.get("month") == cur["month"]:
                st.warning(f"Slide tháng trước ghi {prev['month']} trùng với tháng hiện tại: kiểm tra lại file đã nạp.")
            with st.spinner("Đang tạo slide..."):
                st.session_state["pr_out"] = (cur, pr.build_partner_ppt(cur, prev or {}, month.strip() or None))
        except Exception as e:  # noqa: BLE001
            st.session_state.pop("pr_out", None)
            st.error(f"Không tạo được báo cáo: {e}")
    got = st.session_state.get("pr_out")
    if got:
        cur, data = got
        mm = (cur.get("month") or "").split(".")
        fname = f"NEXUS_CellphoneS_Monthly_Audit_Report_{mm[0]}_{mm[1]}.pptx" if len(mm) == 2 else "NEXUS_CellphoneS_Monthly_Audit_Report.pptx"
        for w in cur.get("warnings", []):
            st.warning(w)
        pr_ = (prev or {}).get("rates", {})
        rows = []
        for k, lab in (("trade", "Trade Audit"), ("plus", "Trade Plus"), ("mystery", "Mystery CPS"), ("dtv", "DTV Trade")):
            blk = cur.get(k)
            v = blk["rate"] if blk else None
            rows.append({"KPI": lab, "Tháng trước": None if pr_.get(k) is None else pr_[k] * 100, "Tháng này": None if v is None else v * 100,
                         "MoM (điểm %)": None if (v is None or pr_.get(k) is None) else (v - pr_[k]) * 100})
        show_df(pd.DataFrame(rows), column_config={c: st.column_config.NumberColumn(format="%.1f") for c in ("Tháng trước", "Tháng này", "MoM (điểm %)")})
        st.download_button(f"📥 Tải {fname}", data=data, file_name=fname, key="pr_dl", type="primary",
                           mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")


def ceo_view():
    rounds = report_rounds()
    H_all = _jload(METRIC_FILE, {})
    if not rounds:
        welcome("Lần 1 / Lần 2")
        if H_all:
            section("Lịch sử chỉ số các tháng đã lưu")
            _ceo_trend(H_all, None)
        return
    month = report_month(rounds)
    y, m = month.split("-")
    RC = _jload(REPORT_FILE, {})
    dl = dict(RC.get(month, {}))
    with st.expander(f"🗓️ Deadline tháng {m}/{y} (để tính plan trễ / đúng hạn)" + ("" if any(dl.values()) else " · CHƯA NHẬP"),
                     expanded=not any(dl.values())):
        st.caption("Plan có ngày thực hiện SAU ngày deadline là up trễ. Đã qua deadline mà chưa up là quá hạn.")
        cs = st.columns(4)
        new = {}
        for c, (k, lab) in zip(cs, DL_KEYS):
            v = pd.to_datetime(dl.get(k), errors="coerce")
            d = c.date_input(lab, value=None if pd.isna(v) else v.date(), format="DD/MM/YYYY", key=f"dl_{month}_{k}")
            new[k] = d.isoformat() if d else ""
        if st.button("💾 Lưu deadline", type="primary", key=f"dl_save_{month}"):
            RC[month] = new
            _jsave(REPORT_FILE, RC)
            st.rerun()
    rep = month_report(rounds, dl)
    if rep["A"].empty:
        st.info("Chưa có plan nào trong dữ liệu.")
        return
    tot = rep["total"]
    section(f"Cần chú ý · {rep['month_label']}", f"Dữ liệu đến {rep['data_date']} · deadline: {rep['dl_text']}")
    for lv, msg in rep["attention"]:
        (st.error if lv == "bad" else st.warning if lv == "warn" else st.success)(("🔴 " if lv == "bad" else "🟠 " if lv == "warn" else "✅ ") + msg)
    cards = [kpi_card("Plan giao (L1 + L2)", f"{tot['Plan giao']:,}".replace(",", "."), "3 hạng mục"),
             kpi_card("Field đã up", _p(tot["% đã up"]), f"{tot['Đã up']:,} plan".replace(",", "."), tot["% đã up"]),
             kpi_card("Đúng deadline", _p(tot["% đúng hạn"]), "trên plan có deadline", tot["% đúng hạn"]),
             kpi_card("Up trễ", tot["Up trễ"], "plan up sau deadline", None, bad=bool(tot["Up trễ"])),
             kpi_card("Quá hạn chưa up", tot["Quá hạn chưa up"], "đã qua deadline", None, bad=bool(tot["Quá hạn chưa up"])),
             kpi_card("Tỷ lệ sai sót", _p(tot["Tỷ lệ sai sót %"], 1), f"{tot['Từng bị trả về']} plan từng bị trả về", None,
                      bad=bool((_nz(tot["Tỷ lệ sai sót %"]) or 0) >= 10)),
             kpi_card("QC đã duyệt", _p(tot["% QC duyệt"]), "trên plan đã up", tot["% QC duyệt"]),
             kpi_card("Chờ QC chấm", tot["Chờ QC"], "plan Field đã up", None, bad=bool(tot["Chờ QC"]))]
    st.markdown('<div class="kpi-row compact">' + "".join(cards) + "</div>", unsafe_allow_html=True)
    T = st.tabs(["🏁 Team & đợt", "⏰ Deadline", "⚠️ Sai sót 3 hạng mục", "👥 Nhân sự Field", "🔎 QC", "📈 Xu hướng", "📥 Báo cáo PPT"])
    tn = list(rep["teams"]["Team"])
    with T[0]:
        show_df(rep["teams"], column_config=PCT_CFG(KPCT))
        a, b = st.columns(2)
        with a:
            tr = rep["team_round"]
            fig = px.bar(tr, x="Team", y="% đúng hạn", color="Đợt", barmode="group", text_auto=".0f", title="% hoàn thành đúng deadline · Lần 1 vs Lần 2",
                         color_discrete_map={"Lần 1": "#d70018", "Lần 2": "#101828"}, category_orders={"Team": tn})
            show_chart(fig)
        with b:
            fig = px.bar(tr, x="Team", y="% đã up", color="Đợt", barmode="group", text_auto=".0f", title="% Field đã up · Lần 1 vs Lần 2",
                         color_discrete_map={"Lần 1": "#d70018", "Lần 2": "#101828"}, category_orders={"Team": tn})
            show_chart(fig)
        section("Chi tiết team × đợt × hạng mục")
        show_df(kgroup(rep["A"], ["Lead", "Đợt", "HM"], "Team"), height=420, column_config=PCT_CFG(KPCT))
        with st.expander("KPI cửa hàng đủ hạng mục theo đợt (như CEO View cũ)"):
            frames = []
            for label, P in rounds.items():
                ls = analyze(P, label)[3]
                ls.insert(0, "Đợt", label)
                frames.append(ls)
            if frames:
                show_df(pd.concat(frames, ignore_index=True), column_config=PCT_CFG(["% CPS", "% DTV", "% Mystery", "% Plus", "% KPI tổng (CPS+DTV+Mystery)"]))
    with T[1]:
        if not any(dl.values()):
            st.warning("Chưa nhập deadline của tháng nên chưa tính được plan trễ / đúng hạn. Nhập ở mục 🗓️ Deadline phía trên.")
        dt = rep["dl_team"].rename(columns={k: v.split(" ", 1)[1] for k, v in DL_LABEL.items()}).reset_index().rename(columns={"Lead": "Team"})
        long = dt.melt(id_vars="Team", var_name="Tình trạng", value_name="Số plan")
        fig = px.bar(long, x="Team", y="Số plan", color="Tình trạng", barmode="stack", text_auto=True, title="Plan theo tình trạng deadline",
                     color_discrete_map=DL_COLORS, category_orders={"Team": tn})
        show_chart(fig)
        show_df(rep["dl_hm"])
        A = rep["A"]
        lt = A[A["_dlst"].isin(["LATE", "OVERDUE"])].sort_values("Trễ (ngày)", ascending=False)
        section(f"Plan up trễ / quá hạn ({len(lt)})")
        if len(lt):
            out = pd.DataFrame({"Team": lt["Lead"], "Mã cửa hàng": lt["store"], "Đợt": lt["Đợt"], "Hạng mục": lt["HM"], "Tên plan": lt["Tên Plan"],
                                "Người thực hiện": lt["Người thực hiện"], "Deadline": lt["Deadline"].dt.strftime("%d/%m/%Y"),
                                "Ngày thực hiện": pd.to_datetime(lt["th_date"], errors="coerce").dt.strftime("%d/%m/%Y").fillna("chưa up"),
                                "Tình trạng": lt["_dlst"].map(DL_LABEL), "Trễ (ngày)": lt["Trễ (ngày)"].astype(int)})
            show_df(out, height=400)
            dl_button(out, "Plan_tre_deadline", f"Plan_tre_deadline_{month}.xlsx", "dl_ceo_late")
        else:
            st.success("Không có plan nào trễ deadline.")
    with T[2]:
        hm = rep["hm"]
        st.markdown('<div class="kpi-row compact">' + "".join(
            kpi_card(f"Sai sót · {r['HM']}", _p(r["Tỷ lệ sai sót %"], 1), f"{r['Từng bị trả về']}/{r['Đã up']} plan đã up", None,
                     bad=bool((_nz(r["Tỷ lệ sai sót %"]) or 0) >= 10)) for _, r in hm.iterrows()) + "</div>", unsafe_allow_html=True)
        th = rep["team_hm"]
        fig = px.bar(th, x="Team", y="Tỷ lệ sai sót %", color="HM", barmode="group", text_auto=".1f", title="Tỷ lệ sai sót theo team và hạng mục (%)",
                     color_discrete_map=HM3_COLORS, category_orders={"Team": tn, "HM": HM3})
        show_chart(fig)
        show_df(th, column_config=PCT_CFG(KPCT))
        st.caption("Tỷ lệ sai sót = plan Field đã up từng bị QC trả về / plan đã up. App lưu lịch sử trả bài và chỉ số mỗi ngày lên GitHub, "
                   "nên tỷ lệ này vẫn giữ khi plan đã được bổ sung xong hoặc dữ liệu đạt 100%.")
    with T[3]:
        stf = rep["staff"]
        tsel = st.selectbox("Team", ["Tất cả"] + tn, key="ceo_staff_team")
        v = stf if tsel == "Tất cả" else stf[stf["Team"] == tsel]
        a, b = st.columns(2)
        with a:
            e = v[v["Đã up"] >= 5].sort_values("Tỷ lệ sai sót %", ascending=False).head(12)
            if len(e):
                show_chart(px.bar(e, x="Nhân sự", y="Tỷ lệ sai sót %", color="Team", text_auto=".1f", title="Tỷ lệ sai sót cao nhất (từ 5 plan đã up)"))
        with b:
            lv = v.assign(_l=v["Up trễ"] + v["Quá hạn chưa up"]).sort_values("_l", ascending=False).head(12)
            lv = lv[lv["_l"] > 0]
            if len(lv):
                show_chart(px.bar(lv.melt(id_vars="Nhân sự", value_vars=["Up trễ", "Quá hạn chưa up"], var_name="Loại", value_name="Số plan"),
                                  x="Nhân sự", y="Số plan", color="Loại", barmode="stack", text_auto=True, title="Plan trễ / quá hạn nhiều nhất",
                                  color_discrete_map={"Up trễ": "#f79009", "Quá hạn chưa up": "#f04438"}))
        show_df(v, height=420, column_config=PCT_CFG(KPCT))
        dl_button(v, "Nhan_su_Field", f"Nhan_su_Field_{month}.xlsx", "dl_ceo_staff")
    with T[4]:
        qc = rep["qc"]
        if qc.empty:
            st.info("Chưa có plan nào Field up để QC.")
        else:
            a, b = st.columns([3, 2])
            with a:
                show_chart(px.bar(qc.melt(id_vars="QC viên", value_vars=["Đã duyệt", "Từ chối", "Chờ chấm"], var_name="Kết quả", value_name="Số plan"),
                                  x="QC viên", y="Số plan", color="Kết quả", barmode="stack", text_auto=True, title="Khối lượng và tồn đọng từng QC viên",
                                  color_discrete_map={"Đã duyệt": "#12b76a", "Từ chối": "#f04438", "Chờ chấm": "#f79009"}))
            with b:
                show_chart(px.bar(qc, x="QC viên", y="Thời gian xử lý TB (ngày)", text_auto=".1f", title="Thời gian xử lý trung bình (ngày)",
                                  color_discrete_sequence=["#7a5af8"]))
            show_df(qc, column_config=PCT_CFG(["% đã xử lý", "Tỷ lệ từ chối %"]))
            section("Số plan và khối lượng QC trên mỗi cửa hàng")
            show_df(rep["store_load"])
    with T[5]:
        _ceo_trend(rep["hist"], month)
    with T[6]:
        st.caption("File PowerPoint 7 slide: (1) tổng quan một trang kèm điểm cần chú ý, (2) team theo Lần 1 / Lần 2, (3) sai sót 3 hạng mục, "
                   "(4) deadline, (5) nhân sự Field, (6) QC, (7) xu hướng. Biểu đồ là biểu đồ gốc của PowerPoint, sửa được trực tiếp.")
        safe(partner_report_ui)
        try:
            import pptx  # noqa: F401
            ok_pptx = True
        except ImportError:
            ok_pptx = False
            st.error("Máy chủ chưa có thư viện python-pptx. Thêm một dòng `python-pptx` vào file requirements.txt trên GitHub rồi Reboot app.")
        if ok_pptx and st.button("🧾 Tạo file báo cáo PPT", type="primary", key="ceo_ppt_btn"):
            with st.spinner("Đang tạo slide..."):
                st.session_state["ceo_ppt"] = (month, build_month_ppt(rep))
        got = st.session_state.get("ceo_ppt")
        if got and got[0] == month:
            st.download_button(f"📥 Tải báo cáo {rep['month_label']} (.pptx)", data=got[1], file_name=f"Bao_cao_Audit_CellphoneS_{month}.pptx",
                               mime="application/vnd.openxmlformats-officedocument.presentationml.presentation", key="ceo_ppt_dl")


def _ceo_trend(H, month):
    months = sorted(H, reverse=True)
    if not months:
        st.info("Chưa có lịch sử chỉ số. App tự lưu mỗi ngày khi Quản trị mở CEO View.")
        return
    mm = st.selectbox("Tháng", months, index=months.index(month) if month in months else 0, format_func=lambda k: f"Tháng {k[5:]}/{k[:4]}",
                      key="ceo_trend_month")
    keys = sorted({k for d in H[mm].values() for k in d if not k.startswith("_")}, key=lead_rank)
    who = st.selectbox("Phạm vi", ["Toàn dự án"] + keys + [f"Hạng mục: {h}" for h in HM3], key="ceo_trend_who")
    key = "_all" if who == "Toàn dự án" else ("_hm:" + who.split(": ", 1)[1] if who.startswith("Hạng mục") else who)
    tf = trend_frame(H, mm, key)
    if len(tf) < 2:
        st.info("Cần ít nhất 2 ngày ghi nhận để vẽ xu hướng. App lưu chỉ số mỗi ngày Quản trị mở CEO View.")
        if len(tf):
            show_df(tf)
        return
    lab = {"up": "% đã up", "ontime": "% đúng hạn", "qc": "% QC duyệt", "err": "Tỷ lệ sai sót %"}
    a, b = st.columns([3, 2])
    with a:
        l1 = tf.melt(id_vars="Ngày", value_vars=["up", "ontime", "qc"], var_name="Chỉ số", value_name="%")
        l1["Chỉ số"] = l1["Chỉ số"].map(lab)
        fig = px.line(l1, x="Ngày", y="%", color="Chỉ số", markers=True, title=f"Tiến độ · {who}",
                      color_discrete_map={"% đã up": "#101828", "% đúng hạn": "#12b76a", "% QC duyệt": "#2e90fa"})
        fig.update_yaxes(range=[0, 105])
        show_chart(fig)
    with b:
        fig = px.line(tf, x="Ngày", y="err", markers=True, title=f"Tỷ lệ sai sót % · {who}", color_discrete_sequence=["#f04438"])
        show_chart(fig)
    if who == "Toàn dự án" and keys:
        rows = [{"Ngày": pd.Timestamp(d), "Team": k, "% đúng hạn": s.get(k, {}).get("ontime"), "Tỷ lệ sai sót %": s.get(k, {}).get("err")}
                for d, s in sorted(H[mm].items()) for k in keys]
        tdf = pd.DataFrame(rows)
        c1, c2 = st.columns(2)
        with c1:
            show_chart(px.line(tdf, x="Ngày", y="% đúng hạn", color="Team", markers=True, title="% đúng hạn theo team"))
        with c2:
            show_chart(px.line(tdf, x="Ngày", y="Tỷ lệ sai sót %", color="Team", markers=True, title="Tỷ lệ sai sót theo team"))


if MODE == "payroll":
    if GH:
        _gk, _gt = gh_status()
        if _gk == "warn":
            st.warning(_gt)
    if not (st.session_state.get("l1_bytes") or st.session_state.get("l2_bytes")):
        st.info("Chưa có raw. Quản trị nạp raw Lần 1 / Lần 2 ở dashboard chính, app này tự nhận trong khoảng 1 phút.")
    if IS_ADMIN:
        safe(tab_salary)
    elif ROLE == "lead":
        safe(tab_salary_lead)
    else:
        st.info("App này dùng để tính lương cho Quản trị và Lead. Xem tiến độ công việc ở dashboard chính"
                + (f": {DASHBOARD_URL}" if DASHBOARD_URL else "."))
elif view == "📊 CEO VIEW":
    safe(ceo_view)
else:
    pre, label = ("l1", "Lần 1") if view == "📌 LẦN 1" else ("l2", "Lần 2")
    b = st.session_state.get(f"{pre}_bytes")
    if b is None:
        if IS_ADMIN:
            welcome(label)
        else:
            st.info(f"Chưa có dữ liệu đợt {label}. Liên hệ quản trị để cập nhật dữ liệu.")
    else:
        render_round(b, st.session_state.get(f"{pre}_name"), label)
