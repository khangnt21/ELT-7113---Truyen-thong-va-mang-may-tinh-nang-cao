# -*- coding: utf-8 -*-
"""
Dựng 4G_LTE_slides.pptx (16:9) từ nội dung beamer S1–S13 + backup.
- Text: native PowerPoint (chỉnh sửa được)
- Hình TikZ: PNG 200 DPI từ figs/ (cùng mã nguồn với beamer)
"""
import os
import re

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

BASE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(BASE, "figs")
OUT = os.path.join(BASE, "4G_LTE_slides.pptx")

# ---- bảng màu đồng bộ beamer/report ----
UETC = RGBColor(0, 82, 155)
LTEGREEN = RGBColor(0, 120, 60)
LTEBLUE = RGBColor(20, 90, 160)
LTEORANGE = RGBColor(210, 110, 20)
LTERED = RGBColor(180, 40, 40)
GRAYBOX = RGBColor(242, 242, 242)
WHITE = RGBColor(255, 255, 255)
BLACK = RGBColor(20, 20, 20)
GRAY = RGBColor(110, 110, 110)

FONT = "Arial"
SW, SH = 13.333, 7.5
TOTAL = 18

prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)


# ---------------- helpers ----------------
def blank():
    return prs.slides.add_slide(prs.slide_layouts[6])


def _runs(p, text, size, color=BLACK, bold=False, italic=False):
    """Thêm runs vào paragraph; **...** = in đậm."""
    parts = re.split(r"\*\*(.+?)\*\*", text)
    for i, part in enumerate(parts):
        if not part:
            continue
        r = p.add_run()
        r.text = part
        f = r.font
        f.name = FONT
        f.size = Pt(size)
        f.bold = bold or (i % 2 == 1)
        f.italic = italic
        f.color.rgb = color


def _hanging(p, marl=228600):
    pPr = p._p.get_or_add_pPr()
    pPr.set("marL", str(marl))
    pPr.set("indent", str(-marl))


def title_bar(slide, text):
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0,
                                 Inches(SW), Inches(0.72))
    bar.fill.solid()
    bar.fill.fore_color.rgb = UETC
    bar.line.fill.background()
    bar.shadow.inherit = False
    tf = bar.text_frame
    tf.margin_left = Inches(0.38)
    tf.margin_right = Inches(1.6)   # chừa chỗ cho ptag
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.name = FONT
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = WHITE


def ptag(slide, person, t):
    w, h = 1.18, 0.34
    sh = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        Inches(SW - w - 0.14), Inches(0.11), Inches(w), Inches(h))
    sh.adjustments[0] = 0.28
    sh.fill.solid()
    sh.fill.fore_color.rgb = LTEGREEN
    sh.line.fill.background()
    sh.shadow.inherit = False
    tf = sh.text_frame
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.0)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = f"{person} • {t}"
    r.font.name = FONT
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = WHITE


def footer(slide, n):
    tb = slide.shapes.add_textbox(Inches(SW - 3.6), Inches(SH - 0.38),
                                  Inches(3.4), Inches(0.3))
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.RIGHT
    r = p.add_run()
    r.text = f"4G LTE — ELT 7113   {n}/{TOTAL}"
    r.font.name = FONT
    r.font.size = Pt(10)
    r.font.color.rgb = GRAY


def bullets(slide, x, y, w, h, items, size=14, gap=8):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = 0
    for i, it in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(gap)
        _hanging(p)
        r = p.add_run()
        r.text = "•  "
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = True
        r.font.color.rgb = UETC
        _runs(p, it, size)


def para_text(slide, x, y, w, h, text, size=13, color=BLACK, italic=False,
              align=PP_ALIGN.LEFT, bold=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = 0
    for i, line in enumerate(text.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(4)
        _runs(p, line, size, color=color, italic=italic, bold=bold)
    return tb


def block(slide, x, y, w, header, body, head_size=13, body_size=12.5,
          header_color=UETC, body_h=0.6):
    hdr = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y),
                                 Inches(w), Inches(0.34))
    hdr.fill.solid()
    hdr.fill.fore_color.rgb = header_color
    hdr.line.fill.background()
    hdr.shadow.inherit = False
    tf = hdr.text_frame
    tf.margin_left = Inches(0.14)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = header
    r.font.name = FONT
    r.font.size = Pt(head_size)
    r.font.bold = True
    r.font.color.rgb = WHITE

    bod = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x),
                                 Inches(y + 0.34), Inches(w), Inches(body_h))
    bod.fill.solid()
    bod.fill.fore_color.rgb = GRAYBOX
    bod.line.color.rgb = RGBColor(200, 200, 200)
    bod.line.width = Pt(0.75)
    bod.shadow.inherit = False
    tf = bod.text_frame
    tf.margin_left = Inches(0.14)
    tf.margin_right = Inches(0.1)
    tf.margin_top = Inches(0.06)
    tf.margin_bottom = Inches(0.04)
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    for i, line in enumerate(body.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(2)
        _runs(p, line, body_size)
    return bod


def pic(slide, name, top=None, left=None, width=None, height=None,
        center_x=False):
    path = os.path.join(FIGS, name)
    kw = {}
    if width:
        kw["width"] = Inches(width)
    if height:
        kw["height"] = Inches(height)
    p_ = slide.shapes.add_picture(path, Inches(left or 0), Inches(top or 0), **kw)
    if center_x:
        p_.left = int((prs.slide_width - p_.width) / 2)
    return p_


def handover(slide, text, y=6.92):
    para_text(slide, 1.0, y, SW - 2.0, 0.4, text, size=13,
              color=LTEGREEN, italic=True, align=PP_ALIGN.CENTER)


def set_cell(cell, text, size=12, bold=False, color=BLACK, fill=None,
             align=PP_ALIGN.LEFT):
    cell.vertical_anchor = MSO_ANCHOR.MIDDLE
    cell.margin_left = Inches(0.08)
    cell.margin_right = Inches(0.06)
    cell.margin_top = cell.margin_bottom = Inches(0.03)
    if fill is not None:
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
    tf = cell.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = align
    _runs(p, text, size, color=color, bold=bold)


# ================= TITLE =================
s = blank()
para_text(s, 0.8, 1.75, SW - 1.6, 1.0, "Mạng 4G (LTE)", size=44,
          color=UETC, bold=True, align=PP_ALIGN.CENTER)
para_text(s, 0.8, 2.85, SW - 1.6, 0.6,
          "Chuẩn giao thức  •  Kiến trúc mạng  •  Chồng giao thức tại mỗi node",
          size=19, color=BLACK, align=PP_ALIGN.CENTER)
ln = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(4.67), Inches(3.65),
                        Inches(4.0), Inches(0.045))
ln.fill.solid()
ln.fill.fore_color.rgb = LTEGREEN
ln.line.fill.background()
ln.shadow.inherit = False
para_text(s, 0.8, 3.95, SW - 1.6, 0.4, "Nhóm 1", size=17,
          color=BLACK, bold=True, align=PP_ALIGN.CENTER)
para_text(s, 0.8, 4.45, SW - 1.6, 0.4,
          "ELT 7113 — Truyền thông và mạng máy tính nâng cao", size=14,
          color=GRAY, align=PP_ALIGN.CENTER)
para_text(s, 0.8, 4.9, SW - 1.6, 0.4, "Hà Nội, 12/2026", size=14,
          color=GRAY, align=PP_ALIGN.CENTER)

# ================= S0 — BẢN ĐỒ BÀI NÓI =================
s = blank()
title_bar(s, "S0 — Bản đồ bài nói: tổng quát và phạm vi trình bày")
ptag(s, "A", "0:30")
pic(s, "fig00_overview.png", top=0.82, height=5.55, center_x=True)
para_text(s, 0.9, 6.55, SW - 1.8, 0.4,
          "Khối xám mờ = chỉ nhắc qua; khối viền màu + tag = phần trình bày chính "
          "(tag: người • slide).", size=12, italic=True, align=PP_ALIGN.CENTER)
footer(s, 2)

# ================= S1 =================
s = blank()
title_bar(s, "S1 — Mạng di động 4G: bối cảnh và định tuyến bài")
ptag(s, "A", "0:45")
pic(s, "fig01_timeline.png", top=1.15, height=2.05, center_x=True)
block(s, 1.5, 3.75, 10.3, "Đề bài của nhóm",
      "Chuẩn giao thức  •  kiến trúc mạng  •  chồng giao thức tại mỗi node "
      "— trọng tâm **L1 vật lý, L2 liên kết dữ liệu, L3 mạng**, soi theo khung "
      "phân lớp OSI/TCP-IP đã học.", body_size=14, body_h=0.85)
footer(s, 4)

# ================= S2 =================
s = blank()
title_bar(s, "S2 — Chuẩn 4G: ITU đặt yêu cầu, 3GPP hiện thực")
ptag(s, "A", "1:00")
pic(s, "fig02_standard.png", top=0.95, height=3.5, center_x=True)
bullets(s, 0.9, 4.75, 11.5, 1.9, [
    "Mục tiêu: **150–300 Mbps DL / 75 Mbps UL** (LTE, tuỳ category) → "
    "**~1 Gbps** (LTE-A); băng linh hoạt **1.4–20 MHz**; FDD/TDD.",
    "“4G” trên điện thoại = LTE hoặc LTE-A; “4G+” = LTE-A + carrier aggregation.",
], size=14)
footer(s, 4)

# ================= S3 =================
s = blank()
title_bar(s, "S3 — Vì sao cần 4G: 2G CS → 3G CS+PS → all-IP tất yếu")
ptag(s, "A", "0:45")
bullets(s, 0.55, 1.15, 6.9, 5.4, [
    "**2G GSM (1991)**: thoại số **circuit-switched** — mỗi cuộc gọi độc quyền "
    "1 khe thời gian (TDMA) trong kênh 200 kHz (FDMA). Data ~9.6 kbps.",
    "**3G UMTS (2001)**: **DS-CDMA** băng 5 MHz; data 384 kbps → 42 Mbps "
    "(HSPA+). Nhưng kiến trúc **hai miền CS + PS** song song.",
    "**2007+ smartphone**: data tăng cấp số nhân, đường data vẫn “ghé” công "
    "tắc thoại → nặng, trễ, đắt vận hành.",
], size=15, gap=14)
pic(s, "fig03_csps.png", top=1.45, left=8.5, width=4.55)
footer(s, 5)

# ================= S4 =================
s = blank()
title_bar(s, "S4 — Kiến trúc EPS: E-UTRAN + EPC (hình nền chung của nhóm)")
ptag(s, "A", "1:30")
pic(s, "fig04_eps.png", top=0.9, height=4.45, center_x=True)
para_text(s, 0.8, 5.55, SW - 1.6, 0.7,
          "eNodeB gộp hết chức năng vô tuyến (không RNC)  •  MME điều khiển  •  "
          "SGW/PGW chuyển gói  •  HSS thuê bao  •  PCRF chính sách/QoS",
          size=13.5, align=PP_ALIGN.CENTER)
footer(s, 6)

# ================= S5 =================
s = blank()
title_bar(s, "S5 — So sánh kiến trúc: “bộ não” dời về phía radio")
ptag(s, "A", "0:45")
pic(s, "fig05_arch3.png", top=0.95, height=2.5, center_x=True)
bullets(s, 0.9, 3.85, 11.5, 2.4, [
    "Ít bước trung gian → **latency giảm**; handover trực tiếp qua **X2**; "
    "thêm cell không cần nâng cấp controller.",
    "Toàn bộ chức năng RNC của 3G bị **“hấp thụ” vào eNodeB** — kiến trúc phẳng.",
], size=14.5, gap=10)
handover(s, "Kiến trúc đã rõ → phần B mổ xẻ chồng giao thức trên từng node.")
footer(s, 7)

# ================= S6 =================
s = blank()
title_bar(s, "S6 — Chồng giao thức tại mỗi node: RRC “hạ” xuống eNodeB")
ptag(s, "B", "1:00")
pic(s, "fig06_stack.png", top=0.85, height=3.35, center_x=True)
bullets(s, 0.9, 4.45, 11.5, 2.4, [
    "User plane: **IP → PDCP → RLC → MAC → PHY**; control plane: + **NAS** "
    "(UE↔MME), **RRC** (UE↔eNodeB); lõi mạng bọc **GTP-U/UDP/IP**.",
    "Map OSI: PHY = L1; MAC/RLC/PDCP ≈ L2; RRC = “L3 vô tuyến”; IP = L3.",
], size=14, gap=8)
footer(s, 8)

# ================= S7 =================
s = blank()
title_bar(s, "S7 — L1: ba cách chia sẻ phổ — TDMA → CDMA → OFDMA")
ptag(s, "B", "1:15")
pic(s, "fig07_ma.png", top=1.0, height=2.4, center_x=True)
bullets(s, 0.9, 3.75, 11.5, 2.6, [
    "Downlink: **OFDMA** — subcarrier 15 kHz, cấp phát theo **PRB mỗi 1 ms** "
    "→ đặt mỗi user vào đúng chỗ phổ mà kênh của nó tốt nhất.",
    "Uplink: **SC-FDMA** — “OFDMA phát single-carrier”: **PAPR thấp** hơn "
    "→ **tiết kiệm pin** điện thoại (trạm gốc dùng OFDMA thoải mái vì có điện lưới).",
], size=14, gap=10)
footer(s, 9)

# ================= S8 =================
s = blank()
title_bar(s, "S8 — L1: khung radio và lưới tài nguyên (PRB)")
ptag(s, "B", "1:15")
pic(s, "fig08_frame.png", top=0.85, height=1.9, center_x=True)
pic(s, "fig09_prb.png", top=3.4, left=1.15, height=1.5)
bullets(s, 7.0, 3.45, 5.7, 2.2, [
    "12 subcarrier × 15 kHz = **180 kHz**",
    "Băng 1.4→20 MHz = **6→100 RB**",
    "Scheduler “xếp hình” RB cho từng user **mỗi 1 ms**",
], size=14.5, gap=9)
footer(s, 10)

# ================= S9 =================
s = blank()
title_bar(s, "S9 — L1: AMC, MIMO, CA — và kênh vật lý trong 1 dòng")
ptag(s, "B", "0:45")
pic(s, "fig10_amc.png", top=0.9, left=0.7, width=5.9)
para_text(s, 0.55, 4.75, 6.3, 1.6,
          "**AMC**: sóng tốt → 64QAM (nhiều bit); sóng xấu → QPSK (chắc) — "
          "cùng ý rate adaptation đã học ở WiFi, eNodeB quyết mỗi 1 ms theo "
          "báo cáo CQI.", size=12.5)
bullets(s, 7.15, 0.95, 5.7, 3.0, [
    "**Turbo code** (FEC) + HARQ ở MAC.",
    "**MIMO** 2×2/4×4: nhiều ăng-ten = nhiều dòng dữ liệu song song "
    "→ 2×2 + 64QAM + 20 MHz = 150 Mbps.",
    "**CA (LTE-A)**: gộp tới 5 carrier → 100 MHz → ~1 Gbps.",
    "**FDD/TDD**: tách tần số / tách thời gian.",
], size=13.5, gap=7)
block(s, 7.15, 4.35, 5.7, "Kênh vật lý — 1 dòng",
      "PDSCH = data DL • PDCCH = lệnh • PRACH = “gõ cửa” • PSS/SSS = đồng bộ "
      "lúc bật máy — chi tiết để Q&A.", body_size=12, body_h=0.85)
handover(s, "L1 xong → phần C đi lên: L2, L3 và đường về Internet.")
footer(s, 11)

# ================= S10 =================
s = blank()
title_bar(s, "S10 — L2: MAC / RLC / PDCP")
ptag(s, "C", "1:15")
block(s, 0.5, 0.95, 7.1, "MAC — đáy L2",
      "**Scheduler** proportional fair mỗi 1 ms • **HARQ**: gói sai → NACK → "
      "truyền lại được **hợp nhất** với bản đầu (soft combining), vòng ~8 ms "
      "• random access (RACH).", body_size=12.5, body_h=0.95)
block(s, 0.5, 2.5, 7.1, "RLC — giữa L2",
      "**TM** (broadcast control) / **UM** (VoIP — chậm còn hơn trễ) / "
      "**AM** (data, có ARQ) + segmentation.", body_size=12.5, body_h=0.75)
block(s, 0.5, 3.85, 7.1, "PDCP — đỉnh L2",
      "**ROHC**: header 40 → ~3 byte (tiết kiệm ~20% băng cho VoLTE) • "
      "mã hoá • integrity (control plane).", body_size=12.5, body_h=0.75)
pic(s, "fig11_harq.png", top=1.0, left=8.25, width=4.4)
para_text(s, 8.05, 4.45, 4.8, 0.6,
          "HARQ — khác ARQ: hợp nhất với FEC, không bỏ gói", size=11.5,
          italic=True, align=PP_ALIGN.CENTER)
footer(s, 12)

# ================= S11 =================
s = blank()
title_bar(s, "S11 — L3: all-IP, EPS bearer, QoS, handover")
ptag(s, "C", "1:15")
pic(s, "fig12_bearer.png", top=0.95, width=10.6, center_x=True)
bullets(s, 0.9, 3.3, 11.5, 3.6, [
    "**Bearer**: **default** (attach, non-GBR, mọi lưu lượng thường) vs "
    "**dedicated** (dịch vụ cần QoS riêng — VoLTE: GBR).",
    "**QCI**: 9 lớp chuẩn (priority, delay budget, loss) — eNodeB không "
    "đàm phán từng luồng.",
    "Lõi mạng: gói IP bọc **GTP-U tunnel**, nhận diện bằng **TEID** — "
    "“IP là thư, GTP-U/TEID là túi chuyển phát có mã tracking”.",
    "Di chuyển: **handover X2** (forward gói, không mất) + **PGW anchor** "
    "→ IP của bạn không đổi khi đi tàu.",
], size=14, gap=9)
footer(s, 13)

# ================= S12 =================
s = blank()
title_bar(s, "S12 — Hạn chế của 4G → 5G đã cân nhắc gì?")
ptag(s, "C", "1:00")
rows = [
    ("Hạn chế 4G", "5G giải quyết bằng"),
    ("Latency 15–50 ms (chưa đủ xe tự lái)",
     "**URLLC** ~1 ms: mini-slot, numerology linh hoạt"),
    ("Băng tối đa 20 MHz, phổ < 6 GHz",
     "mmWave + carrier tới **400 MHz**"),
    ("~10⁵ thiết bị/km² (thiếu cho IoT)",
     "**mMTC** tới 10⁶/km²"),
    ("Một khuôn cho mọi dịch vụ",
     "3 use case: **eMBB / URLLC / mMTC**"),
    ("EPC tập trung, khó “cắt riêng”",
     "**5GC**: SBA, **slicing, MEC**"),
]
tbl = s.shapes.add_table(6, 2, Inches(0.6), Inches(0.95),
                         Inches(12.1), Inches(3.7)).table
tbl.columns[0].width = Inches(5.9)
tbl.columns[1].width = Inches(6.2)
for i, (c0, c1) in enumerate(rows):
    tbl.rows[i].height = Inches(0.62 if i == 0 else 0.6)
    if i == 0:
        set_cell(tbl.cell(i, 0), c0, size=13.5, bold=True, color=WHITE, fill=UETC)
        set_cell(tbl.cell(i, 1), c1, size=13.5, bold=True, color=WHITE, fill=UETC)
    else:
        set_cell(tbl.cell(i, 0), c0, size=13)
        set_cell(tbl.cell(i, 1), c1, size=13)
block(s, 0.6, 5.15, 12.1, "Quy luật",
      "Mỗi hạn chế của 4G trở thành một yêu cầu thiết kế của 5G — "
      "mỗi thế hệ sinh ra để chữa “bệnh” của thế hệ trước.",
      body_size=13, body_h=0.62)
footer(s, 14)

# ================= S13 =================
s = blank()
title_bar(s, "S13 — Tổng kết: đi một gói IP từ UE ra Internet")
ptag(s, "C", "1:00")
pic(s, "fig13_ip.png", top=1.0, width=11.6, center_x=True)
para_text(s, 1.0, 2.25, 11.5, 0.45,
          "**UE:** IP → PDCP (nén+mã hoá) → RLC → MAC → PHY    (↓ vô tuyến)",
          size=13)
para_text(s, 1.0, 2.72, 11.5, 0.45,
          "**eNodeB → lõi:** gỡ lớp vô tuyến, bọc **GTP-U/UDP/IP** tới P-GW",
          size=13)
block(s, 0.9, 3.5, 11.5, "Ba điểm mang về",
      "**1.** 4G = **all-IP + phẳng**: CS biến mất, RNC “hấp thụ” vào eNodeB.\n"
      "**2.** L1 là nơi cách mạng: **TDMA→CDMA→OFDMA + AMC + MIMO**.\n"
      "**3.** Hạn chế 4G = đặc tả yêu cầu của **5G**.",
      body_size=13.5, body_h=1.35)
para_text(s, 0.9, 5.35, 11.5, 0.5,
          "Hướng phát triển: LTE-A Pro → 5G NR. Xin cảm ơn — mời câu hỏi!",
          size=13, italic=True, align=PP_ALIGN.CENTER)
footer(s, 15)

# ================= BACKUP S14 =================
s = blank()
title_bar(s, "S14 — (dự phòng) Bảng tổng hợp 2G → 5G")
data = [
    ("", "2G GSM", "3G UMTS", "4G LTE", "5G NR"),
    ("Năm", "1991", "2001", "2009", "2018"),
    ("Đa truy nhập", "TDMA/FDMA", "DS-CDMA", "OFDMA/SC-FDMA", "OFDMA (numerology)"),
    ("Điều chế", "GMSK", "QPSK", "QPSK→64QAM", "tới 256QAM"),
    ("Băng kênh", "200 kHz", "5 MHz", "1.4–20 MHz", "5–400 MHz"),
    ("MIMO", "—", "(HSPA+)", "2×2–4×4", "massive MIMO"),
    ("Peak DL", "9.6 kbps", "384 kbps", "150–300 Mbps", "10–20 Gbps"),
    ("Chuyển mạch", "CS", "CS + PS", "all-IP", "all-IP"),
    ("Node truy nhập", "BTS→BSC", "NodeB→RNC", "eNodeB (phẳng)", "gNB (CU/DU)"),
    ("Lõi mạng", "MSC/HLR", "MSC+SGSN/GGSN", "MME/SGW/PGW/HSS", "5GC (SBA)"),
    ("Latency UP", "~100+ ms", "50–100 ms", "15–50 ms", "~1 ms"),
]
tbl = s.shapes.add_table(11, 5, Inches(0.35), Inches(0.95),
                         Inches(12.6), Inches(5.6)).table
tbl.columns[0].width = Inches(1.9)
for j in range(1, 5):
    tbl.columns[j].width = Inches(2.675)
for i, row in enumerate(data):
    tbl.rows[i].height = Inches(0.5)
    for j, val in enumerate(row):
        if i == 0:
            set_cell(tbl.cell(i, j), val, size=11.5, bold=True, color=WHITE,
                     fill=UETC, align=PP_ALIGN.CENTER if j else PP_ALIGN.LEFT)
        else:
            bold = (j == 3)
            set_cell(tbl.cell(i, j), val, size=11, bold=bold,
                     fill=GRAYBOX if i % 2 == 0 else WHITE)
footer(s, 16)

# ================= BACKUP Q&A =================
s = blank()
title_bar(s, "Dự phòng — 4 câu hỏi vặn và câu trả lời")
qa = [
    ("Vì sao OFDMA ở DL mà SC-FDMA ở UL?",
     "OFDMA có PAPR cao — trạm gốc chịu được (điện lưới); điện thoại chạy pin "
     "→ UL dùng SC-FDMA, PAPR thấp, tiết kiệm pin."),
    ("HARQ khác ARQ ở đâu?",
     "ARQ: sai → bỏ và gửi lại nguyên bản. HARQ: hợp nhất bản sai với bản "
     "truyền lại (soft combining + FEC) → mỗi lần thử tăng xác suất giải mã "
     "đúng, vòng ~8 ms."),
    ("Tại sao 4G bỏ RNC?",
     "RNC tập trung = thêm một bước trung gian (latency), handover phải vòng "
     "qua, thêm cell phải nâng cấp controller. Chức năng của nó “hạ” xuống "
     "eNodeB → phẳng, handover X2 trực tiếp, scheduler quyết ngay tại chỗ "
     "mỗi 1 ms."),
    ("4G có thật 100 Mbps / 1 Gbps?",
     "100 Mbps/1 Gbps là yêu cầu IMT-Advanced. LTE (R8) chưa đạt — LTE-A "
     "(R10, carrier aggregation) mới đạt; con số thương mại là peak lý thuyết "
     "tuỳ category thiết bị (150 Mbps ở category 4)."),
]
tb = s.shapes.add_textbox(Inches(0.7), Inches(0.95), Inches(11.9), Inches(6.1))
tf = tb.text_frame
tf.word_wrap = True
tf.margin_left = tf.margin_right = Inches(0.05)
for i, (q, a) in enumerate(qa):
    pq = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
    pq.space_after = Pt(2)
    pq.space_before = Pt(10 if i else 0)
    _runs(pq, f"{i+1}.  {q}", 14, color=UETC, bold=True)
    pa = tf.add_paragraph()
    pa.space_after = Pt(6)
    _hanging(pa, 274320)
    _runs(pa, "→  " + a, 13)
footer(s, 17)

# ================= BACKUP kênh vật lý =================
s = blank()
title_bar(s, "Dự phòng — kênh vật lý đầy đủ (nếu bị hỏi sâu)")
chan = [
    ("", "Kênh", "Vai trò"),
    ("DL", "PDSCH", "dữ liệu xuống tuyến"),
    ("DL", "PDCCH", "lệnh điều khiển: cấp phát tài nguyên, ACK/NACK ở đâu"),
    ("DL", "PBCH", "thông tin hệ thống căn bản khi UE bật máy"),
    ("UL", "PUSCH", "dữ liệu lên tuyến"),
    ("UL", "PUCCH", "điều khiển lên tuyến (ACK/NACK, CQI)"),
    ("UL", "PRACH", "random access — “gõ cửa” vào mạng"),
    ("Tín hiệu", "PSS/SSS", "đồng bộ khung, nhận diện cell"),
    ("Tín hiệu", "CRS", "reference signal — đo kênh cho AMC"),
]
tbl = s.shapes.add_table(9, 3, Inches(1.2), Inches(0.95),
                         Inches(10.9), Inches(4.4)).table
tbl.columns[0].width = Inches(1.5)
tbl.columns[1].width = Inches(1.9)
tbl.columns[2].width = Inches(7.5)
for i, row in enumerate(chan):
    tbl.rows[i].height = Inches(0.55 if i == 0 else 0.48)
    for j, val in enumerate(row):
        if i == 0:
            set_cell(tbl.cell(i, j), val, size=13, bold=True, color=WHITE,
                     fill=UETC, align=PP_ALIGN.CENTER if j < 2 else PP_ALIGN.LEFT)
        else:
            set_cell(tbl.cell(i, j), val, size=12.5, bold=(j == 1),
                     fill=GRAYBOX if i % 2 == 0 else WHITE)
para_text(s, 1.2, 5.65, 10.9, 0.8,
          "Ánh xạ kênh: logical (DTCH/DCCH/BCCH) → transport "
          "(DL-SCH/UL-SCH/BCH) → physical — cùng một luồng dữ liệu, chỉ đổi "
          "tên gọi qua từng tầng.", size=12.5)
footer(s, 18)

# ---------------- save ----------------
prs.core_properties.title = "Mạng 4G (LTE) — ELT 7113"
prs.core_properties.author = "Nhóm 1"
prs.save(OUT)
print("saved:", OUT, "| slides:", len(prs.slides.__iter__.__self__._sldIdLst))
