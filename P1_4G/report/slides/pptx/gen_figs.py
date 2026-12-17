# -*- coding: utf-8 -*-
"""Sinh 13 file .tex standalone cho các hình TikZ (từ mã nguồn slides sA/sB/sC)."""
import os

BASE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(BASE, "figs")
os.makedirs(FIGS, exist_ok=True)

PREAMBLE = r"""\documentclass[border=8pt]{standalone}
\usepackage{fontspec}
\setmainfont{Arial}
\setsansfont{Arial}
\usepackage{tikz}
\usetikzlibrary{shapes.geometric,arrows.meta,positioning,fit,calc,backgrounds}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usepackage[table,dvipsnames]{xcolor}
\definecolor{uetc}{RGB}{0,82,155}
\definecolor{ltegreen}{RGB}{0,120,60}
\definecolor{lteblue}{RGB}{20,90,160}
\definecolor{lteorange}{RGB}{210,110,20}
\definecolor{ltered}{RGB}{180,40,40}
\definecolor{graybox}{RGB}{242,242,242}
\begin{document}
"""

def fig(name, body):
    with open(os.path.join(FIGS, name + ".tex"), "w", encoding="utf-8") as f:
        f.write(PREAMBLE + body + "\n\\end{document}\n")

# ---------- fig01: timeline (S1) ----------
fig("fig01_timeline", r"""
\begin{tikzpicture}[
  gen/.style={rectangle,rounded corners=3pt,draw=uetc,fill=uetc!8,
              minimum width=2.1cm,minimum height=1.2cm,align=center,font=\small},
  era/.style={font=\scriptsize\itshape,text=black!60,align=center},
  arr/.style={-{Stealth[length=2.5mm]},line width=1.2pt,uetc}
]
\node[gen] (g1) {1G\\1980s};
\node[gen,right=0.6cm of g1] (g2) {2G\\1991};
\node[gen,right=0.6cm of g2] (g3) {3G\\2001};
\node[gen,right=0.6cm of g3,fill=ltegreen!14,draw=ltegreen,line width=1.4pt] (g4) {\textbf{4G}\\2009};
\node[gen,right=0.6cm of g4,draw=black!45,dashed] (g5) {5G\\2018};
\draw[arr] (g1)--(g2); \draw[arr] (g2)--(g3);
\draw[arr] (g3)--(g4); \draw[arr] (g4)--(g5);
\node[era,below=0.12cm of g1] {Analog};
\node[era,below=0.12cm of g2] {Thoại số\\CS};
\node[era,below=0.12cm of g3] {Mobile data\\CS+PS};
\node[era,below=0.12cm of g4] {Mobile broadband\\\textbf{all-IP}};
\node[era,below=0.12cm of g5] {eMBB/URLLC\\mMTC};
\end{tikzpicture}""")

# ---------- fig02: chuẩn (S2) ----------
fig("fig02_standard", r"""
\begin{tikzpicture}[
  std/.style={rectangle,rounded corners=3pt,draw=black!50,fill=graybox,minimum height=0.95cm,align=center,font=\small},
  lte/.style={rectangle,rounded corners=3pt,draw=ltegreen,fill=ltegreen!10,minimum height=0.95cm,align=center,font=\small,line width=1.2pt},
  arr/.style={-{Stealth[length=2.2mm]},line width=0.9pt,black!60}
]
\node[std,minimum width=4.2cm] (itu) {ITU — IMT-Advanced\\(yêu cầu ``4G thật'': 100 Mbps / 1 Gbps)};
\node[lte,below=0.8cm of itu,xshift=-2.35cm,minimum width=3.6cm] (r8) {3GPP Release 8 (2008)\\LTE — all-IP, OFDMA};
\node[lte,below=0.8cm of itu,xshift=2.35cm,minimum width=3.6cm] (r10) {3GPP Release 10 (2011)\\LTE-Advanced — +CA, +MIMO};
\node[std,below=0.6cm of r8,minimum width=3.6cm,draw=black!35] (wmx) {WiMAX 802.16\\đối thủ — đã thua};
\node[std,below=0.6cm of r10,minimum width=3.6cm,draw=ltegreen!70,fill=ltegreen!6] (ok) {Đạt chuẩn IMT-Advanced\\(được gọi ``4G thật'')};
\draw[arr] (itu.south) -- ++(0,-0.25) -| (r8.north);
\draw[arr] (itu.south) -- ++(0,-0.25) -| (r10.north);
\draw[arr,dashed,black!45] (wmx.north) -- (r8.south);
\draw[arr,ltegreen!70!black] (r10) -- (ok);
\end{tikzpicture}""")

# ---------- fig03: CS/PS -> all-IP (S3) ----------
fig("fig03_csps", r"""
\begin{tikzpicture}[
  dom/.style={rectangle,rounded corners=3pt,draw=black!50,minimum height=0.8cm,align=center,font=\scriptsize},
  arr/.style={-{Stealth[length=2.2mm]},line width=1.0pt}
]
\node[dom,minimum width=3.6cm,fill=ltered!8] (cs2) at (0,1.0) {2G: CS domain\\(thoại)};
\node[dom,minimum width=3.6cm,fill=graybox] (ps2) at (0,0) {2G: PS vá thêm\\(GPRS/EDGE)};
\node[dom,minimum width=3.6cm,fill=ltered!8] (cs3) at (0,-1.15) {3G: CS domain\\(thoại)};
\node[dom,minimum width=3.6cm,fill=graybox] (ps3) at (0,-2.15) {3G: PS domain\\(data)};
\node[dom,minimum width=3.9cm,fill=ltegreen!12,draw=ltegreen,line width=1.1pt] (ip4) at (0,-3.5) {\textbf{4G: all-IP} — thoại = VoLTE\\(chỉ còn PS)};
\draw[arr] (cs2.south) -- (ps2.north);
\draw[arr] (cs3.south) -- (ps3.north);
\draw[arr,ltegreen!70!black] (ps3.south) -- (ip4.north);
\draw[arr,ltered!60!black] (cs3.west) -- ++(-0.45,0) |- (ip4.west) node[pos=0.4,left,font=\tiny\itshape,text=ltered!70!black] {CS bị bỏ hẳn};
\end{tikzpicture}""")

# ---------- fig04: kiến trúc EPS (S4) ----------
fig("fig04_eps", r"""
\begin{tikzpicture}[
  ue/.style={rectangle,rounded corners=4pt,draw=black!55,fill=graybox,minimum width=1.4cm,minimum height=0.9cm,align=center,font=\small},
  enb/.style={rectangle,rounded corners=4pt,draw=ltegreen,fill=ltegreen!10,minimum width=2.2cm,minimum height=1.0cm,align=center,font=\small,line width=1.1pt},
  core/.style={rectangle,rounded corners=4pt,draw=uetc,fill=uetc!8,minimum width=1.7cm,minimum height=0.9cm,align=center,font=\small},
  inet/.style={rectangle,rounded corners=4pt,draw=black!40,fill=black!4,minimum width=2.3cm,minimum height=0.9cm,align=center,font=\small},
  pl/.style={-{Stealth[length=2.4mm]},line width=1.0pt,black!65},
  ctr/.style={-{Stealth[length=2.4mm]},line width=0.9pt,black!45,dashed}
]
\node[ue] (ue1) {UE};
\node[ue,right=2.0cm of ue1] (ue2) {UE};
\node[enb,below=1.0cm of ue1,xshift=1.0cm] (enb1) {eNodeB A};
\node[enb,below=1.0cm of ue2,xshift=1.0cm] (enb2) {eNodeB B};
\draw[pl] (ue1.south) -- (enb1.140);
\draw[pl] (ue2.south) -- (enb2.140);
\draw[pl] (enb1) -- (enb2) node[midway,above,font=\scriptsize\itshape] {X2};
\node[core,below=1.55cm of enb1,xshift=-0.15cm] (mme) {MME};
\node[core,right=0.8cm of mme] (sgw) {SGW};
\node[core,right=0.8cm of sgw] (pgw) {PGW};
\node[core,right=0.8cm of pgw] (pcrf) {PCRF};
\node[core,left=0.8cm of mme,minimum width=1.4cm] (hss) {HSS};
\draw[ctr] (enb1.south) -- ++(0,-0.45) -| (mme.north);
\draw[pl] (enb1.south) -- ++(0,-0.45) -| (sgw.north);
\draw[pl] (enb2.south) -- ++(0,-0.45) -| (sgw.north);
\node[font=\scriptsize\itshape,text=black!45] at ($(enb1.south)+(-0.6,-0.25)$) {S1-MME};
\node[font=\scriptsize\itshape,text=black!45] at ($(enb1.south)+(0.6,-0.25)$) {S1-U};
\draw[ctr] (hss.east) -- (mme.west) node[midway,above,font=\scriptsize\itshape] {S6a};
\draw[ctr] (mme.east) -- (sgw.west) node[midway,above,font=\scriptsize\itshape] {S11};
\draw[ctr] (pgw.east) -- (pcrf.west) node[midway,above,font=\scriptsize\itshape] {Gx};
\node[inet,below=1.4cm of pgw] (inet) {Internet / IMS};
\draw[pl] (pgw) -- (inet) node[midway,right,font=\scriptsize\itshape] {SGi};
\begin{scope}[on background layer]
\node[fit=(ue1)(ue2),inner sep=5pt,draw=black!30,rounded corners=4pt] (fitue) {};
\node[font=\scriptsize\bfseries,text=black!55,above=0.12cm of fitue] {Người dùng};
\node[fit=(enb1)(enb2),inner sep=6pt,draw=ltegreen!60,rounded corners=4pt] (fitran) {};
\node[fit=(hss)(pcrf),inner sep=8pt,draw=uetc!55,rounded corners=4pt] (fitcore) {};
\end{scope}
\node[font=\scriptsize\bfseries,text=ltegreen,rotate=90,anchor=south] at ($(fitran.west)+(-0.12,0)$) {E-UTRAN};
\node[font=\scriptsize\bfseries,text=uetc,rotate=90,anchor=south] at ($(fitcore.west)+(-0.12,0)$) {EPC};
\end{tikzpicture}""")

# ---------- fig05: kiến trúc 3 thế hệ (S5) ----------
fig("fig05_arch3", r"""
\begin{tikzpicture}[
  n/.style={rectangle,rounded corners=3pt,draw=black!55,fill=graybox,minimum width=2.5cm,minimum height=0.85cm,align=center,font=\small},
  brain/.style={n,draw=ltered!75,line width=1.2pt,fill=ltered!8},
  arr/.style={-{Stealth[length=2.2mm]},line width=0.9pt,black!55}
]
\node[n]  (bts) at (0,1.6) {BTS};
\node[brain] (bsc) at (3.0,1.6) {BSC};
\node[n]  (msc) at (6.0,1.6) {MSC};
\draw[arr] (bts)--(bsc); \draw[arr] (bsc)--(msc);
\node[font=\small\bfseries,text=black!60,anchor=west] at (-1.9,1.6) {2G};
\node[font=\tiny\itshape,text=ltered] at (3.0,1.05) {``bộ não'' tập trung};
\node[n]  (nb) at (0,0.2) {NodeB};
\node[brain] (rnc) at (3.0,0.2) {RNC};
\node[n]  (gsn) at (6.0,0.2) {SGSN};
\draw[arr] (nb)--(rnc); \draw[arr] (rnc)--(gsn);
\node[font=\small\bfseries,text=black!60,anchor=west] at (-1.9,0.2) {3G};
\node[font=\tiny\itshape,text=ltered] at (3.0,-0.35) {vẫn tập trung};
\node[brain,draw=ltegreen,fill=ltegreen!10] (enb) at (1.5,-1.2) {eNodeB\\(RRC + scheduler + HARQ)};
\node[n]  (epc) at (5.2,-1.2) {EPC};
\draw[arr] (enb)--(epc);
\node[font=\small\bfseries,text=black!60,anchor=west] at (-1.9,-1.2) {4G};
\node[font=\tiny\itshape,text=ltegreen!60!black] at (1.5,-1.78) {bộ não nằm ngay tại trạm gốc};
\end{tikzpicture}""")

# ---------- fig06: stack 3 thế hệ (S6) ----------
fig("fig06_stack", r"""
\begin{tikzpicture}[
  cell/.style={rectangle,draw=black!50,line width=0.4pt,minimum width=2.15cm,minimum height=0.42cm,align=center,font=\tiny,inner sep=1pt},
  rrc/.style={cell,fill=lteorange!25},
  lte/.style={cell,fill=ltegreen!15},
  nod/.style={rectangle,draw=black!65,fill=white,line width=0.7pt,rounded corners=2pt,align=center,font=\tiny\bfseries,minimum height=0.38cm,inner sep=2pt},
  arr/.style={-{Stealth[length=1.8mm]},line width=0.7pt,black!55}
]
\node[font=\scriptsize\bfseries,text=black!60] at (-2.3,0.7) {3G};
\node[nod,minimum width=2.15cm] (ue3) at (0,0) {UE};
\node[rrc,above=0.1cm of ue3]  (ue3rrc) {RRC};
\node[cell,above=0cm of ue3rrc](ue3l2) {PDCP/RLC/MAC};
\node[cell,above=0cm of ue3l2] (ue3l1) {L1: WCDMA};
\node[nod,minimum width=2.15cm] (nb) at (3.1,0) {NodeB};
\node[cell,above=0.1cm of nb]  (nbl1) {L1 WCDMA};
\node[nod,minimum width=2.15cm,draw=ltered!75,line width=1.1pt] (rnc) at (6.2,0) {RNC};
\node[rrc,above=0.1cm of rnc]  (rncrrc) {\textbf{RRC}};
\node[cell,above=0cm of rncrrc](rncl2) {PDCP/RLC/MAC};
\draw[arr] (ue3)--(nb); \draw[arr] (nb)--(rnc);
\node[font=\tiny\itshape,text=ltered] at (6.2,-0.55) {RRC ở controller tập trung};
\node[font=\large,text=ltegreen!70!black] at (8.6,0.6) {$\Longrightarrow$};
\node[font=\tiny\itshape,text=ltegreen!60!black,align=center] at (8.6,0.05) {LTE\\(phẳng hoá)};
\node[font=\scriptsize\bfseries,text=black!60] at (-2.3,-2.5) {4G};
\node[nod,minimum width=2.15cm] (ue4) at (0,-2.9) {UE};
\node[cell,above=0.1cm of ue4]  (ue4nas) {IP / NAS};
\node[rrc,above=0cm of ue4nas]  (ue4rrc) {RRC};
\node[lte,above=0cm of ue4rrc]  (ue4l2) {PDCP/RLC/MAC};
\node[cell,above=0cm of ue4l2]  (ue4l1) {L1: OFDMA/SC-FDMA};
\node[nod,minimum width=2.15cm,draw=ltegreen,line width=1.1pt] (enb) at (3.1,-2.9) {eNodeB};
\node[rrc,above=0.1cm of enb]   (enbrrc) {\textbf{RRC}};
\node[lte,above=0cm of enbrrc]  (enbl2) {PDCP/RLC/MAC};
\node[cell,above=0cm of enbl2]  (enbl1) {L1: OFDMA/SC-FDMA};
\draw[arr] (ue4)--(enb);
\node[font=\tiny\itshape,text=ltegreen!60!black] at (3.1,-3.45) {RRC về ngay trạm gốc};
\node[nod,minimum width=2.5cm] (epc) at (6.2,-2.9) {EPC};
\node[cell,above=0.1cm of epc,minimum width=2.5cm] (epc2) {SGW/PGW: GTP-U};
\node[cell,above=0cm of epc2,minimum width=2.5cm] (epc1) {MME: NAS, S1-AP};
\draw[arr] (enb.east) -- (epc.west) node[midway,above,font=\tiny\itshape] {S1};
\end{tikzpicture}""")

# ---------- fig07: TDMA/CDMA/OFDMA (S7) ----------
fig("fig07_ma", r"""
\begin{tikzpicture}[
  cell/.style={rectangle,draw=black!50,line width=0.5pt,minimum width=0.55cm,minimum height=0.42cm,inner sep=0pt},
  lab/.style={font=\scriptsize,align=center}
]
\begin{scope}
  \node[lab,font=\small\bfseries] at (1.4,1.9) {2G: TDMA (200 kHz)};
  \foreach \i/\c in {0/uetc!30,1/uetc!8,2/uetc!8,3/uetc!30,4/uetc!8,5/uetc!8,6/uetc!8,7/uetc!8} {
    \node[cell,fill=\c] at (\i*0.58,1.15) {};
  }
  \node[lab] at (1.75,0.42) {mỗi user 1 khe thời gian\\→ lãng phí khi im lặng};
\end{scope}
\begin{scope}[xshift=5.0cm]
  \node[lab,font=\small\bfseries] at (1.4,1.9) {3G: DS-CDMA (5 MHz)};
  \foreach \i in {0,...,7} { \node[cell,fill=ltegreen!25] at (\i*0.58,1.15) {}; }
  \node[lab] at (1.75,0.42) {mọi user chồng lên nhau,\\tách bằng code → kiểm soát công suất khó};
\end{scope}
\begin{scope}[xshift=10.0cm]
  \node[lab,font=\small\bfseries] at (1.65,2.15) {4G: OFDMA (tới 20 MHz)};
  \foreach \i in {0,...,7} {
    \foreach \j/\c in {0/uetc!8,1/uetc!8,2/uetc!28,3/uetc!8,4/uetc!14,5/uetc!8} {
      \node[cell,fill=\c] at (\i*0.58,-0.45+\j*0.36) {};
    }
  }
  \draw[->,black!60,line width=0.7pt] (-0.3,-0.55) -- (-0.3,1.65) node[midway,left,font=\scriptsize] {f};
  \draw[->,black!60,line width=0.7pt] (-0.3,-0.55) -- (4.9,-0.55) node[midway,below,font=\scriptsize] {t};
  \node[lab] at (1.65,-1.35) {lưới thời gian × tần số:\\scheduler gán từng ô};
\end{scope}
\end{tikzpicture}""")

# ---------- fig08: khung radio (S8 trên) ----------
fig("fig08_frame", r"""
\begin{tikzpicture}[
  sbox/.style={rectangle,draw=black!50,line width=0.6pt,minimum width=1.14cm,minimum height=0.78cm,align=center,font=\scriptsize,inner sep=1pt},
  slot/.style={rectangle,draw=black!45,line width=0.5pt,minimum height=0.55cm,align=center,font=\tiny,inner sep=1pt},
  lbl/.style={font=\scriptsize\itshape,text=black!60}
]
\node[lbl,anchor=west] at (0,1.6) {radio frame — 10 ms};
\foreach \i in {0,...,9} {
  \node[sbox,fill=uetc!12] (sf\i) at (0.67+\i*1.18,0.9) {sf \i\\1 ms};
}
\draw[black!55,line width=0.9pt] (0.1,0.48) rectangle (12.1,1.3);
\draw[-{Stealth[length=2.2mm]},black!55,line width=0.9pt] (1.85,0.48) -- (1.85,-0.25)
  node[midway,right,font=\scriptsize\itshape,text=black!55] {phóng to};
\node[slot,minimum width=5.7cm,fill=ltegreen!14] (sl0) at (3.1,-0.68) {slot 0 — 0.5 ms};
\node[slot,minimum width=5.7cm,fill=ltegreen!14] (sl1) at (9.0,-0.68) {slot 1 — 0.5 ms};
\draw[black!45,line width=0.5pt] (0.2,-0.97) rectangle (11.9,-0.39);
\foreach \i in {1,...,6} {
  \draw[black!45,line width=0.4pt] ($(sl0.south west)+(\i*0.814,0)$) -- ($(sl0.north west)+(\i*0.814,0)$);
}
\node[lbl,font=\tiny] at (3.1,-1.25) {7 ký hiệu OFDM (CP thường)};
\end{tikzpicture}""")

# ---------- fig09: PRB grid (S8 dưới-trái) ----------
fig("fig09_prb", r"""
\begin{tikzpicture}[
  cell/.style={rectangle,draw=black!50,line width=0.5pt,minimum width=0.5cm,minimum height=0.38cm,inner sep=0pt},
  lbl/.style={font=\scriptsize,text=black!65,align=center}
]
\foreach \i in {0,...,4} {
  \foreach \j/\c in {0/white,1/uetc!12,2/uetc!12,3/uetc!12,4/white,5/white,6/uetc!12,7/white} {
    \node[cell,fill=\c] at (\i*0.5,\j*0.38) {};
  }
}
\draw[lteorange,line width=1.2pt,rounded corners=2pt] (0.5,0.38) rectangle (2.0,1.52);
\node[lbl,lteorange!80!black,anchor=west] at (2.25,1.15) {\textbf{1 PRB} = 12 subcarrier × 0.5 ms};
\node[lbl,anchor=west] at (2.25,0.55) {đơn vị xếp lịch\\mỗi 1 ms (TTI)};
\end{tikzpicture}""")

# ---------- fig10: AMC (S9 trái, pgfplots) ----------
fig("fig10_amc", r"""
\begin{tikzpicture}
\begin{axis}[
  width=9.5cm,height=6.2cm,
  xlabel={\small SNR (dB)},ylabel={\small bit/s/Hz},
  xmin=0,xmax=25,ymin=0,ymax=5,
  xtick={0,10,20},ytick={0,2,4},
  grid=major,grid style={black!12},
  legend style={font=\scriptsize,at={(0.03,0.95)},anchor=north west},
  tick label style={font=\scriptsize},label style={font=\small}
]
\addplot[draw=lteblue,line width=1.2pt,mark=*,mark size=1.4pt] coordinates {
  (0,0.9) (3,0.9) (5,1.1) (8,1.7) (11,2.3) (14,2.9) (17,3.6) (20,4.2) (23,4.5) (25,4.6)};
\addlegendentry{AMC: đổi điều chế theo SNR}
\addplot[draw=ltered,line width=1.1pt,dashed] coordinates {(0,0.9) (25,0.9)};
\addlegendentry{cố định QPSK}
\end{axis}
\end{tikzpicture}""")

# ---------- fig11: HARQ (S10 phải) ----------
fig("fig11_harq", r"""
\begin{tikzpicture}[
  ent/.style={rectangle,draw=black!50,fill=graybox,rounded corners=2pt,minimum width=1.9cm,minimum height=0.6cm,align=center,font=\scriptsize},
  msg/.style={-{Stealth[length=2mm]},line width=0.9pt,black!65},
  ok/.style={msg,ltegreen!70!black},
  bad/.style={msg,ltered!70!black},
  lab/.style={font=\tiny,text=black!60,align=center}
]
\node[ent] (ue) at (0,0) {UE};
\node[ent] (enb) at (4.3,0) {eNodeB};
\draw[dashed,black!30] (0,-3.0) -- (0,0.45);
\draw[dashed,black!30] (4.3,-3.0) -- (4.3,0.45);
\draw[msg] (0.1,-0.45) -- (4.2,-0.45) node[midway,above,lab] {truyền gói};
\draw[bad] (4.2,-1.1) -- (0.1,-1.1) node[midway,above,lab] {sai → NACK (~8 ms)};
\draw[msg,lteorange!85!black] (0.1,-1.75) -- (4.2,-1.75) node[midway,above,lab] {truyền lại — \textbf{hợp nhất}};
\draw[ok] (4.2,-2.5) -- (0.1,-2.5) node[midway,above,lab] {đúng → ACK};
\end{tikzpicture}""")

# ---------- fig12: EPS bearer (S11 trên) ----------
fig("fig12_bearer", r"""
\begin{tikzpicture}[
  seg/.style={rectangle,draw=black!50,rounded corners=3pt,minimum height=0.8cm,align=center,font=\small,inner sep=3pt},
  bear/.style={-{Stealth[length=2.4mm]},line width=1.4pt}
]
\node[seg,minimum width=1.5cm] (ue) at (0,0) {UE};
\node[seg,minimum width=2.0cm] (enb) at (3.1,0) {eNodeB};
\node[seg,minimum width=1.5cm] (sgw) at (6.2,0) {SGW};
\node[seg,minimum width=1.5cm] (pgw) at (8.8,0) {PGW};
\node[seg,minimum width=2.0cm,draw=black!40,fill=black!4] (net) at (11.8,0) {Internet};
\draw[bear,lteblue!85] (ue.north) -- (enb.north) node[midway,above,font=\scriptsize,text=lteblue] {\textbf{radio bearer}};
\draw[bear,ltered!75] (enb.north east) -- (sgw.north west) node[midway,above,font=\scriptsize,text=ltered!70!black] {\textbf{S1 bearer}};
\draw[bear,lteorange!90!black] (sgw.north east) -- (pgw.north west) node[midway,above,font=\scriptsize,text=lteorange!70!black] {\textbf{S5/S8}};
\draw[ltegreen!80!black,line width=1.1pt] ($(ue.north)+(0,0.95)$) -- ($(pgw.north)+(0,0.95)$);
\draw[ltegreen!80!black,line width=1.1pt] ($(ue.north)+(0,0.95)$) -- (ue.north);
\draw[ltegreen!80!black,line width=1.1pt] ($(pgw.north)+(0,0.95)$) -- (pgw.north);
\node[font=\scriptsize\bfseries,text=ltegreen!60!black] at ($(ue.north)!0.5!(pgw.north)+(0,1.2)$)
  {EPS bearer (UE → PGW)};
\end{tikzpicture}""")

# ---------- fig13: đi một gói IP (S13 trên) ----------
fig("fig13_ip", r"""
\begin{tikzpicture}[
  seg/.style={rectangle,rounded corners=3pt,draw=black!55,minimum height=0.75cm,align=center,font=\small},
  arr/.style={-{Stealth[length=2.4mm]},line width=1.1pt,black!65}
]
\node[seg,fill=ltegreen!12,draw=ltegreen,line width=1pt] (ue) at (0,0) {UE};
\node[seg] (enb) at (3.4,0) {eNodeB};
\node[seg] (sgw) at (6.8,0) {SGW};
\node[seg] (pgw) at (9.6,0) {PGW};
\node[seg,draw=black!40,fill=black!4] (net) at (12.7,0) {Internet};
\draw[arr] (ue) -- (enb) node[midway,above,font=\scriptsize] {Uu};
\draw[arr] (enb) -- (sgw) node[midway,above,font=\scriptsize] {S1-U};
\draw[arr] (sgw) -- (pgw) node[midway,above,font=\scriptsize] {S5/S8};
\draw[arr] (pgw) -- (net) node[midway,above,font=\scriptsize] {SGi};
\end{tikzpicture}""")

print("written:", sorted(os.listdir(FIGS)))
