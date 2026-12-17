# OpenFlow 1.0 + POX Controller — Dàn ý dự án P2

> **Học phần:** ELT 7113 — Truyền thông và mạng máy tính nâng cao (UET — VNU)
> **Nhóm:** 3 người · **Dự án:** P2 (sau dự án P1 — Mạng 4G LTE)
> **Trạng thái tài liệu:** dàn ý làm việc — dùng chung cho cả 3 thành viên.

Tài liệu này thay cho bản "master prompt" cũ. Mọi khẳng định kỹ thuật trong đây đều kèm **đường dẫn
file + số dòng** hoặc **số trang trong PDF đặc tả**, để nhóm tra lại được bất cứ lúc nào.
Khi viết báo cáo/slides, **không được nêu khẳng định nào không có dấu trích dẫn** — mệnh đề chưa
kiểm chứng thì ghi rõ "cần xác minh cục bộ" theo danh sách ở §6.

---

## §0. Thông tin dự án

### 0.1. Đề bài (nguyên văn)

> 1. Phân tích được đặc điểm, các bản tin sử dụng trong OpenFlow
> 2. Phân tích được các mô-đun tổ chức trong SDN Controller
> 3. Viết được chương trình mô phỏng với topology gồm 12 host, 3 switch và 1 controller, dùng Wireshark
>    để phân tích trao đổi gói tin giữa các node trong mặt phẳng dữ liệu và mặt phẳng điều khiển,
>    đọc được các flow entry trong switch.

### 0.2. Cấu trúc thư mục

```
ELT 7113 - Truyen thong va mang may tinh nang cao/
├── P1_4G/                     ← dự án 4G LTE (đã nộp)
└── P2_overflow/              ← dự án này
    ├── notes.md               ← tài liệu này
    ├── openflow-spec-v1.0.0-cookieenhancements.pdf   ← NGUỒN CHÍNH cho OpenFlow 1.0
    ├── pox/                   ← repo POX (gar-experimental, commit 5f82461)
    ├── openflow/              ← repo ONF extensibility (spec 1.6) — XEM CẢNH BÁO Ở §0.4
    └── wireshark/             ← repo Wireshark (chỉ để tra tên filter, không sửa)
```

### 0.3. Nguồn tham khảo

| # | Nguồn | Vai trò | Ghi chú |
|---|---|---|---|
| S1 | `openflow-spec-v1.0.0-cookieenhancements.pdf` | **Nguồn chính cho OpenFlow 1.0** | "OpenFlow Switch Specification Version 1.0.0 (Wire Protocol 0x01)", 17/09/2010, 43 trang |
| S2 | `pox/pox/openflow/libopenflow_01.py` | Cấu trúc message + match field | POX `gar-experimental` |
| S3 | `pox/pox/openflow/of_01.py` | Vòng đời kết nối, handshake, tổ chức event | |
| S4 | `pox/pox/openflow/discovery.py` | LLDP topology discovery | |
| S5 | `pox/pox/forwarding/l2_learning.py` | Logic học L2 + cài flow entry | |
| S6 | `pox/pox/openflow/__init__.py` | Định nghĩa event (PacketIn, ConnectionUp…) | |
| S7 | `pox/pox/core.py`, `pox/pox/boot.py` | Component registry, cơ chế auto-load | |
| S8 | `pox/pox/lib/revent/revent.py` | Event bus (`addListeners`, `raiseEvent`) | |
| S9 | `wireshark/epan/dissectors/packet-openflow.c`, `packet-openflow_v1.c` | Tên filter, cổng TCP | Chỉ đọc |
| S10 | `openflow/` (repo ONF) | ⚠️ **KHÔNG dùng làm nguồn OF 1.0** | Xem §0.4 |

### 0.4. ⚠️ Cảnh báo quan trọng về repo `openflow/`

Repo `openflow/` **không phải** đặc tả OpenFlow 1.0. Bằng chứng:

| Bằng chứng | Nội dung |
|---|---|
| `openflow/include/openflow/openflow.h:70` | `#define OFP_VERSION   0x07` → OpenFlow **1.6** |
| `openflow/of-switch/specification.tex` | đặc tả phiên bản **1.6.0-rc1** |
| `openflow/Wire-Protocol/openflow.proto:2` | "Work in progress protocol buffer specification of OpenFlow **1.1**" |
| `openflow/.git` | repo `OpenNetworkingFoundation/extensibility` |

→ **Chỉ dùng `openflow/` để tránh nhầm lẫn.** Mọi trích dẫn về OpenFlow 1.0 phải lấy từ S1.
Repo này hữu ích để **đối chiếu**: ví dụ `openflow.h:76` định nghĩa `OFP_TCP_PORT 6653`, khớp với
hằng số Wireshark — dùng để giải thích vì sao lịch sử có hai cổng.

### 0.5. Môi trường demo

| Thành phần | Yêu cầu | Ghi chú |
|---|---|---|
| Hệ điều hành | Linux (VM của nhóm) | Ubuntu 22.04 |
| Mininet | ≥ 2.3.0 | `mn -c` để dọn sạch topo cũ trước khi chạy lại |
| Open vSwitch | ≥ 2.x | Trong VM thường **không có** kernel module → dùng `datapath='user'` |
| POX | Python 3 | Từ bản "gar" POX chính thức cần Python 3 (`pox/README.md:10-11`) |
| Capture | `tcpdump` + Wireshark/`tshark` | Cần quyền root |

> **Lưu ý WSL2:** OVS kernel module không chạy được trong WSL2 → bắt buộc userspace datapath.
> Nếu demo trên WSL2 thì hiệu năng và độ ổn định kém hơn VM; **khuyến nghị chạy trên VM**.

---

## §1. Yêu cầu đề bài → sản phẩm → người phụ trách

| Yêu cầu | Phần nội dung | Sản phẩm cụ thể | Người |
|---|---|---|---|
| **1.** Đặc điểm & các bản tin OpenFlow | **Phần A** (§2) | Báo cáo §A + slide A1–A5 | **A** |
| **2.** Tổ chức mô-đun trong SDN controller | **Phần B** (§3) | Báo cáo §B + slide B1–B5 | **B** |
| **3.** Mô phỏng 12 host/3 switch/1 controller + Wireshark + flow entry | **Phần C** (§4) | Báo cáo §C + slide C1–C6 + script lab | **C** |
| Cả 3 | Tổng kết, so sánh, hỏi đáp | Slide S0 (mở đầu) + S13 (kết luận) | C |

---

## §2. Phần A — Đặc điểm và các bản tin trong OpenFlow 1.0

> Nguồn: S1 (đặc tả) + S2/S3 (POX). Mọi dòng dưới đây đã đối chiếu với file thật.

### A.1. Ba nhóm bản tin

Đặc tả OF 1.0 §4.1 (tr.10): *"The OpenFlow protocol supports three message types, controller-to-switch,
asynchronous, and symmetric, each with multiple sub-types."*

| | **Controller-to-Switch** | **Asynchronous** | **Symmetric** |
|---|---|---|---|
| Khởi động bởi | Controller | Switch | Cả hai |
| Mục đích | Quản lý / giám sát trạng thái switch | Báo sự kiện mạng & thay đổi trạng thái switch | Không cần yêu cầu trước |
| Trích dẫn | S1 §4.1.1, tr.10 | S1 §4.1.2, tr.11 | S1 §4.1.3, tr.11 |
| Bản tin con | Features Request/Reply, Get/Set Config Request/Reply, **Flow Mod**, Port Mod, Packet Out, **Barrier Request/Reply**, Stats Request/Reply, Queue Config | **Packet In**, **Flow Removed**, Port Status, Error | **Hello**, **Echo Request/Reply**, Vendor |

**Ba điểm cần lưu ý khi trình bày (dễ bị trượt):**

1. **Barrier Request/Reply thuộc nhóm controller-to-switch, KHÔNG phải symmetric.**
   Đặc tả OF 1.0 xếp Barrier trong §4.1.1 "Controller-to-Switch" (tr.10) — *"Barrier request/reply
   messages are used by the controller to ensure message dependencies have been met."*
   POX phân loại song song: `libopenflow_01.py:3709` → `@openflow_c_message("OFPT_BARRIER_REQUEST", 18)`
   và `:3674` → `@openflow_s_message("OFPT_BARRIER_REPLY", 19, ...)`.
   *(Ở OpenFlow 1.3+ Barrier mới chuyển sang symmetric — nhưng bài này là 1.0.)*
2. **Hello và Echo là symmetric** (S1 §4.1.3, tr.11). Hello trao đổi lúc mở kết nối; Echo kiểm tra
   độ trễ/băng thông/sống của kết nối.
3. **POX dùng chính decorator `openflow_c_message` / `openflow_s_message` / `openflow_sc_message` để
   phân loại** → đây là cầu nối đẹp giữa đặc tả và mã nguồn, nên dùng nó trong slide.

### A.2. Bảng mã bản tin OpenFlow 1.0 (đọc từ S2)

| Mã | Tên | Nhóm | | Mã | Tên | Nhóm |
|---|---|---|---|---|---|---|
| 0 | HELLO | sc | | 11 | FLOW_REMOVED | s |
| 1 | ERROR | s | | 12 | PORT_STATUS | s |
| 2 | ECHO_REQUEST | sc | | 13 | PACKET_OUT | c |
| 3 | ECHO_REPLY | sc | | 14 | FLOW_MOD | c |
| 4 | VENDOR | sc | | 15 | PORT_MOD | c |
| 5 | FEATURES_REQUEST | c | | 16 | STATS_REQUEST | c |
| 6 | FEATURES_REPLY | s | | 17 | STATS_REPLY | s |
| 7 | GET_CONFIG_REQUEST | c | | 18 | BARRIER_REQUEST | c |
| 8 | GET_CONFIG_REPLY | s | | 19 | BARRIER_REPLY | s |
| 9 | SET_CONFIG | c | | 20 | QUEUE_GET_CONFIG_REQUEST | c |
| 10 | PACKET_IN | s | | 21 | QUEUE_GET_CONFIG_REPLY | s |

`c` = controller→switch, `s` = switch→controller, `sc` = hai chiều.

### A.3. Flow entry — cấu trúc

**Định nghĩa trong đặc tả** (S1 §3, Table 1, tr.2):
*"A flow entry consists of header fields, counters, and actions."*

| Thành phần | Nội dung | Trích dẫn |
|---|---|---|
| **Header fields** | Tập trường để match gói tin; mỗi trường mang một giá trị cụ thể hoặc **ANY** (wildcard) | S1 §3.1, tr.3–4 |
| **Counters** | Bộ đếm cập nhật khi có gói khớp: số gói/nhóm, số byte, thời lượng | S1 §3.2, Table 4, tr.5 |
| **Actions** | 0 hoặc nhiều hành động áp dụng cho gói khớp. **Nếu không có hành động forward → gói bị drop** | S1 §3.3, tr.6 |

**Phân biệt quan trọng — trường nào thuộc flow entry, trường nào thuộc message:**

| Trường | Thuộc | Ý nghĩa | Trích dẫn |
|---|---|---|---|
| match / header fields | **Flow entry** | 12-tuple + wildcard | S1 §3.1; S2 `ofp_match_data` |
| counters | **Flow entry** | cập nhật khi gói khớp | S1 §3.2 |
| actions | **Flow entry** | forward/drop/modify | S1 §3.3 |
| `priority` | **Thông số khi cài** (`OFPT_FLOW_MOD`) | switch copy vào bảng | S1 §4.6; S2 `ofp_flow_mod.priority` |
| `idle_timeout` / `hard_timeout` | **Thông số khi cài** | switch copy vào bảng | S1 §4.6, §4.7 tr.15 |
| `cookie` / `cookie_mask` | **Thông số khi cài** | "Opaque controller-issued identifier" | S1 §4.6, tr.26–27 |
| `command`, `buffer_id`, `out_port`, `flags` | **Chỉ có trong message** | không lưu trong entry | S1 §4.6 |

> **Cách trình bày đúng:** *"Flow entry trong bảng của switch = match + priority + counters + timeouts +
> actions. Nhưng theo định nghĩa trong đặc tả OF 1.0, entry được đặc tả gồm 3 thành phần
> header fields / counters / actions; còn priority, timeout và cookie là các thông số controller chỉ
> định trong message `OFPT_FLOW_MOD` và switch sao chép vào bảng khi cài."*

### A.4. 12-tuple và cơ chế wildcard

Đặc tả (S1 §3.1, tr.3): *"The fields in the OpenFlow **12-tuple** are listed in Table 2."*

Đối chiếu 12 trường giữa đặc tả và POX (`S2:4467-4480`, `ofp_match_data`):

| # | Tên POX | Trường trong đặc tả (Table 2, tr.3–4) | Bit | Wildcard mask |
|---|---|---|---|---|
| 1 | `in_port` | Ingress Port | impl. dependent | `OFPFW_IN_PORT` |
| 2 | `dl_src` | Ethernet source address | 48 | `OFPFW_DL_SRC` |
| 3 | `dl_dst` | Ethernet destination address | 48 | `OFPFW_DL_DST` |
| 4 | `dl_vlan` | VLAN id | 12 | `OFPFW_DL_VLAN` |
| 5 | `dl_vlan_pcp` | VLAN priority | 3 | `OFPFW_DL_VLAN_PCP` |
| 6 | `dl_type` | Ethernet type | 16 | `OFPFW_DL_TYPE` |
| 7 | `nw_tos` | IP ToS bits | 8 | `OFPFW_NW_TOS` |
| 8 | `nw_proto` | IP protocol | 8 | `OFPFW_NW_PROTO` |
| 9 | `nw_src` | IP source address | 32 | `OFPFW_NW_SRC_ALL` |
| 10 | `nw_dst` | IP destination address | 32 | `OFPFW_NW_DST_ALL` |
| 11 | `tp_src` | TCP/UDP source port | 16 | `OFPFW_TP_SRC` |
| 12 | `tp_dst` | TCP/UDP destination port | 16 | `OFPFW_TP_DST` |

**Cơ chế wildcard:** mỗi trường có 1 bit mask tương ứng. Bit = 1 nghĩa là **bỏ qua** trường đó
(wildcard → khớp mọi giá trị). Bit = 0 nghĩa là so khớp chính xác.
POX biểu diễn bằng 1 số nguyên `wildcards` (`S2:1045` khởi tạo = `OFPFW_ALL`, tức wildcard tất cả).
→ Cho phép **một flow entry khớp nhiều lớp lưu lượng** (ví dụ chỉ khớp `dl_dst` = địa chỉ multicast
để bắt cả nhóm).

**Quy tắc ưu tiên** (S1 tr.9):
- Entry khớp chính xác (không wildcard) **luôn có ưu tiên cao nhất**.
- Các entry có wildcard **phải có priority**; số lớn hơn → ưu tiên cao hơn.
  Trường hợp bằng nhau, switch được tự do chọn thứ tự.
- *Nối vào demo:* `discovery` cài flow bắt LLDP với `priority = 65000` (S4:264) — **cao hơn**
  `OFP_DEFAULT_PRIORITY = 0x8000 = 32768` (S2:4463) mà `l2_learning` dùng. Cần thiết vì nếu không,
  flow của `l2_learning` có thể bắt LLDP trước và chặn discovery.

### A.5. Actions

Đặc tả S1 §3.3 (tr.6) phân **Required** và **Optional**:

| Action | Loại | Ý nghĩa |
|---|---|---|
| **OUTPUT** với port vật lý | Required | Gửi ra cổng vật lý |
| **ALL** | Required | Gửi ra mọi cổng trừ cổng vào |
| **CONTROLLER** | Required | Vùi bản tin rồi gửi tới controller |
| **LOCAL** | Required | Gửi tới stack mạng nội bộ của switch |
| **TABLE** | Required | Thực hiện tiếp action trong bảng (chỉ dùng cho Packet-Out) |
| **IN_PORT** | Required | Gửi lại ra cổng đã vào |
| FLOOD | Optional | Flood tới tất cả cổng |
| NORMAL | Optional | Chuyển mạng như bridge/switch thông thường (chỉ switch hỗ trợ L2/L3) |

Đặc tả nhấn mạnh: *"If no forward actions are present, the packet is dropped."*
→ **Đây là điểm hay để kết nối sang demo:** `l2_learning` khi không biết cổng đích thì **flood**
(bằng `OFPP_FLOOD`), chứ không cài flow rỗng — vì flow rỗng sẽ drop gói.

---

## §3. Phần B — Tổ chức mô-đun trong SDN controller (POX)

### B.1. Kiến trúc: event bus + plugin

POX **không phải** một controller khổng lồ, mà là **một event bus + tập plugin**.

| Khái niệm | Cơ chế | Trích dẫn |
|---|---|---|
| Component registry | `core.register(name, obj)` / `core.registerNew(cls)` đăng ký component vào `core.components` | S7 `core.py:469-484`, `:486-505` |
| Event bus | `EventMixin.raiseEventNoErrors(e)` ném event tới mọi listener đã đăng ký | S8 `revent.py` |
| Đăng ký listener | `addListeners(sink)` → `autoBindEvents()` — **tự động** gắn các hàm `_handle_<TênEvent>` của object vào event tương ứng | S8 `revent.py:489`, `:508` |
| Sự kiện mẫu | `PacketIn`, `ConnectionUp`, `FeaturesReceived`, `ConnectionDown`, `FlowRemoved`, `PortStatus`, `BarrierIn`, `ErrorIn` | S6 `openflow/__init__.py` |

**Điểm hay để nói trong slide:** nhờ cơ chế tự động gắn theo tên hàm, một component mới chỉ cần
viết `def _handle_PacketIn(self, event)` là xong — không cần đăng ký thủ công từng event.
Đây chính là "kiến trúc plugin" của POX.

### B.2. Vòng đời kết nối controller ↔ switch (đọc từ S3)

| Bước | Sự kiện / hành động | Trích dẫn |
|---|---|---|
| 1 | Controller nhận kết nối TCP, gửi **HELLO** | S3 `of_01.py:783` |
| 2 | Controller gửi **FEATURES_REQUEST** | S3 `of_01.py:223` |
| 3 | Switch trả **FEATURES_REPLY** → `of_01.py:381` raise `FeaturesReceived` | S3 `of_01.py:381-388` |
| 4 | Controller gửi **BARRIER_REQUEST** để chốt thứ tự message | S3 `of_01.py:363` |
| 5 | `_finish_connecting`: log **`"connected"`**, raise **ConnectionUp** | S3 `of_01.py:376`, `:381` |
| 6 | `l2_learning` bắt `ConnectionUp` → tạo `LearningSwitch` cho switch đó, log `"Connection %s"` | S5 `l2_learning.py:192-197` |
| 7 | `discovery` bắt `ConnectionUp` → cài flow bắt LLDP (priority 65000), gửi LLDP ra tất cả cổng | S4 `discovery.py:315-320`, `:295-313` |

**Chuỗi bản tin dự kiến thấy trong Wireshark:**
```
HELLO → HELLO → FEATURES_REQUEST → FEATURES_REPLY → BARRIER_REQUEST → BARRIER_REPLY
      → PACKET_IN → FLOW_MOD → (PACKET_OUT nếu flood) → ECHO_REQUEST/REPLY → …
```

> **Bẫy khi demo:** log `"installing flow for ..."` của `l2_learning` là mức **DEBUG**
> (S5 `l2_learning.py:166`). Mặc định POX chỉ in INFO → **phải chạy POX ở chế độ verbose**
> (`--verbose` hoặc `POXLOG=debug`) nếu muốn thấy dòng này. Không thấy dòng log ≠ không cài flow.

### B.3. Bốn mô-đun chính

| Mô-đun | Vai trò | Hành vi quan sát được | Trích dẫn |
|---|---|---|---|
| `openflow.of_01` | **Khung giao thức**: nhận/gửi message OpenFlow 1.0, chuyển message → event | Log `"connected"`; raise `ConnectionUp`, `PacketIn`, `FeaturesReceived` | S3 |
| `openflow.discovery` | **Khám phá topology bằng LLDP**: gửi LLDP định kỳ ra các cổng, nghe LLDP để dựng đồ thị link | Tạo flow bắt LLDP priority 65000; log `"Installing flow for %s"` | S4:264, `:295-320` |
| `forwarding.l2_learning` | **Quyết định chuyển mạng**: học MAC → cổng, cài flow entry dựa trên các trường header mà `from_packet()` nhận diện | Log `"installing flow for %s.%i -> %s.%i"`; `"Port for %s unknown -- flooding"` | S5:156, `:166` |
| `openflow.keepalive` | **Giữ kết nối sống**: gửi ECHO định kỳ, đóng nếu không phản hồi | `launch(interval=20, timeout=3)` → ECHO mỗi 20s | S3 `keepalive.py:55` |

### B.4. Phân biệt framework component và user-defined component

Đây là **yêu cầu bắt buộc** của đề bài (yêu cầu 2). Cần trình bày rõ ranh giới:

| Nhóm | Thành phần | Lý do xếp vào nhóm |
|---|---|---|
| **Framework của POX** (do "lõi" POX cung cấp) | `pox/core.py` | Registry component, quản lý vòng đời, cơ chế `call_when_ready` |
| | `pox/lib/revent/` | Event bus — hạ tầng giao tiếp giữa các component |
| | `pox/lib/packet/` | Thư viện parse gói tin (Ethernet/IP/TCP/ICMP/ARP…) — `l2_learning` dùng `packet.src`, `packet.dst`, `packet.type` |
| | `pox/openflow/libopenflow_01.py` | Cấu trúc & đóng gói message OpenFlow 1.0 (tự sinh từ `openflow.h`) |
| | `pox/openflow/of_01.py` | Hiện thực giao thức: kết nối, handshake, nhận/gửi message, sinh event |
| **User-defined / application component** (logic nghiệp vụ mạng) | `pox/forwarding/l2_learning.py` | Quyết định *chuyển mạng* — đây là "ứng dụng" điều khiển switch, không thuộc giao thức |
| | `pox/openflow/discovery.py` | Quyết định *khám phá topology* — logic mạng, không thuộc giao thức |
| | `pox/forwarding/topo_proactive.py` | Định tuyến chủ động theo topology — logic mạng |
| | `pox/openflow/spanning_tree.py` | Tính spanning tree — logic mạng |
| | `pox/host_tracker/host_tracker.py` | Theo dõi vị trí host — logic mạng |

**Bằng chứng quan hệ phụ thuộc giữa các component:** `topo_proactive.py` tự ghi trong docstring
*"Depends on openflow.discovery"* (S5' `topo_proactive.py:26`) và import trực tiếp
`from pox.openflow.discovery import Discovery` (`topo_proactive.py:40`), dùng
`core.openflow_discovery.install_flow(...)` (`topo_proactive.py:207`).
→ Cho thấy component **nghiệp vụ có thể phụ thuộc vào component nghiệp vụ khác**, trong khi framework
chỉ cung cấp bus + giao thức.

**Cơ chế auto-load** (S7) — câu hỏi hay bị hỏi, cần trả lời chính xác:

| Mô-đun | Có tự động load không? | Bằng chứng |
|---|---|---|
| `openflow.of_01` | **CÓ** | `boot.py:442-449` (`_post_startup`): nếu `core._openflow_wanted` thì gọi `pox.openflow.of_01.launch()` (`boot.py:448`). Cờ `_openflow_wanted` được bật khi component nào đó truy cập `core.openflow` (`core.py:466`, `:658`) |
| `openflow.discovery` | **KHÔNG** | Không có bất kỳ chỗ nào trong `boot.py` gọi `discovery.launch()` (grep "discovery" trong `boot.py` → 0 kết quả). Phải ghi rõ trên dòng lệnh |
| `forwarding.l2_learning` | **KHÔNG** | Tương tự — phải ghi rõ trên dòng lệnh |

### B.5. Thuật toán của `l2_learning` (dựng lại từ docstring + code)

Docstring trong `S5:52-74` mô tả thuật toán; code thực thi ở `S5:150-176`:

| Bước | Quy tắc | Dòng code | Hành vi quan sát được |
|---|---|---|---|
| 1 | Học MAC nguồn → cổng vào | `:150` | `self.macToPort[packet.src] = event.port` |
| 2 | Nếu không transparent và gói là LLDP / Bridge Filtered → **drop** | `:152-156` | `drop()` |
| 3 | Đích multicast → **flood** | `:158-159` | `flood()` |
| 4 | Đích chưa biết → **flood** | `:155-156` | log `"Port for %s unknown -- flooding"` |
| 5 | Đích biết nhưng cùng cổng vào → **drop + cài flow drop 10s** | `:164-167` | `drop(10)` |
| 6 | Còn lại → **cài flow entry** rồi gửi gói | `:168-176` | log `"installing flow for ..."` |

**Đoạn cài flow quan trọng nhất (S5:168-175):**
```python
msg = of.ofp_flow_mod()
msg.match = of.ofp_match.from_packet(packet, event.port)   # ← exact match 12 trường
msg.idle_timeout = 10
msg.hard_timeout = 30
msg.actions.append(of.ofp_action_output(port = port))
msg.data = event.ofp
self.connection.send(msg)
```

**Ba hệ quả phải nói trong demo:**

1. **Không phải flow nào cũng khớp đủ 12 trường.** `ofp_match.from_packet()` (`S2:947-1013`) khởi tạo
   match wildcard toàn bộ rồi bỏ wildcard cho các trường đọc được từ gói:
   - Luôn điền `dl_src`, `dl_dst`, `dl_type`, `dl_vlan`, `dl_vlan_pcp`; điền `in_port` khi được truyền vào.
   - Với IPv4 thêm `nw_src`, `nw_dst`, `nw_proto`, `nw_tos`; với TCP/UDP thêm `tp_src`, `tp_dst`; với ICMP
     thì `tp_src` = ICMP type, `tp_dst` = ICMP code.
   - Với ARP thêm `nw_proto` = opcode, `nw_src`/`nw_dst` = protocol source/destination. Các trường khác
     vẫn wildcard.
2. Với TCP/UDP, exact match trên `tp_src`/`tp_dst` khiến mỗi cặp cổng transport khác nhau có thể tạo
   flow entry khác nhau; kết quả còn tùy các trường match khác. Lý do là match được dựng từ header gói,
   không phải chỉ do học MAC.
3. **`idle_timeout = 10` giây** → flow tự biến mất sau 10 giây không có traffic. Phải ping liên tục
   khi chụp `dump-flows`.

---

## §4. Phần C — Mô phỏng và bằng chứng thực nghiệm

### C.1. Sơ đồ topology đề xuất

```
                      ┌───────────────┐
                      │  c0  (POX)    │
                      └───┬───┬───┬───┘
              OpenFlow     │   │   │     OpenFlow (3 kết nối TCP :6633)
                ┌─────────┘   │   └─────────┐
                │             │             │
               s1 ─────────── s2 ─────────── s3          (xích, truyền dữ liệu)
             / | \           / | \          / | \
            h1 h2 h3 h4      h5 h6 h7 h8    h9 h10 h11 h12
```

Mỗi switch có **4 host** → 12 host, mỗi host 1 cổng truy cập. Controller nối vào **cả 3** switch
→ 3 kết nối OpenFlow riêng, minh hoạ "1 controller điều khiển nhiều switch".

**Vì sao chọn hình xích s1–s2–s3:**
- Mỗi switch có 4 host → đủ 12 host, và mỗi host có 1 cổng truy cập.
- Traffic từ h1 (s1) đến h12 (s3) **phải đi qua 2 switch** → chứng minh được "điều khiển từ xa":
  s1 không biết cổng đích → gửi PacketIn lên controller → controller quyết định → cài flow.
- **Không có vòng lặp** → không lo flood loop, demo ổn định.
- Controller nối vào **cả 3** switch → thấy được 3 kết nối OpenFlow riêng, phù hợp với việc
  minh hoạ "1 controller điều khiển nhiều switch".
> Sơ đồ sẽ vẽ bằng TikZ, tái dùng pipeline `gen_figs.py` của P1
> (`P1_4G/report/slides/pptx/gen_figs.py`) — copy file đó sang P2 rồi thay nội dung hình.

### C.2. Script topo Mininet

**Vị trí đặt file (trong VM Linux):** `~/openflow-lab/topo_12h3s.py`
**Chạy từ:** thư mục chứa file.

```python
# topo_12h3s.py — topology 12 host / 3 switch / 1 controller cho OpenFlow 1.0 + POX
# Chạy:  sudo mn -c && sudo python3 topo_12h3s.py
from mininet.topo import Topo
from mininet.net import Mininet
from mininet.node import RemoteController, OVSSwitch
from mininet.log import setLogLevel
from mininet.cli import CLI

setLogLevel('info')


class SDNTopo(Topo):
    """12 host (h1..h12) - 3 switch (s1..s3) xích - 1 controller (c0)."""

    def build(self):
        # 3 switch nối xích: s1 <-> s2 <-> s3
        s1 = self.addSwitch('s1', datapath='user', failMode='standalone')
        s2 = self.addSwitch('s2', datapath='user', failMode='standalone')
        s3 = self.addSwitch('s3', datapath='user', failMode='standalone')

        self.addLink(s1, s2)
        self.addLink(s2, s3)

        # 4 host cho mỗi switch; subnet /24 chung để host liên lạc L2
        for si, sw in enumerate([s1, s2, s3]):
            for j in range(1, 5):
                host_id = si * 4 + j
                h = self.addHost(f'h{host_id}', ip=f'10.0.0.{host_id}/24')
                self.addLink(h, sw)


def main():
    # port=6633 là cổng MẶC ĐỊNH của POX (of_01.launch(port=6633))
    # → bắt buộc khớp, nếu không sẽ không kết nối được. Xem §6.
    c0 = RemoteController('c0', ip='127.0.0.1', port=6633)

    net = Mininet(topo=SDNTopo(), controller=c0, switch=OVSSwitch)
    net.start()

    CLI(net)
    net.stop()


if __name__ == '__main__':
    main()
```

**Ghi chú kỹ thuật:**
- `datapath='user'` — chỉ dùng khi OVS bản cài hỗ trợ userspace datapath (`netdev`). Nếu VM có kernel
  module OVS ổn định, có thể bỏ tham số hoặc dùng `datapath='kernel'`. **Xác minh** bằng `ovs-vsctl show`.
- `failMode='standalone'` — nếu controller mất kết nối, OVS có thể chuyển sang hành vi standalone;
  trong demo cần chắc controller đã kết nối trước khi ping.
- `RemoteController(port=6633)` — **phải khớp cổng POX** (xem C.3 và cảnh báo ở §6).
- Các host dùng cùng subnet `10.0.0.0/24`, cần thiết cho bài lab L2 không định tuyến.
- `CLI(net)` — cho phép vào shell Mininet; dùng `h1 ping h12`, `sh ovs-ofctl dump-flows s1`.
  Một số bản Mininet cung cấp helper riêng, nhưng `sh` chạy lệnh ở root namespace.

### C.3. Khởi động POX

**Vị trí:** thư mục chứa `pox.py` (repo `P2_overflow/pox`).

```bash
# Trong thư mục pox/
sudo python3 pox.py openflow.discovery forwarding.l2_learning
```

**Giải thích cần nói trong slide:**
- `openflow.of_01` **tự động** được load (S7 `boot.py:442-449`) — không cần ghi.
- `openflow.discovery` **phải ghi rõ** — không có auto-load (§B.4).
- `forwarding.l2_learning` **phải ghi rõ** — đây là component nghiệp vụ do ta chọn.
- Tuỳ chọn thêm `openflow.keepalive` để có ECHO định kỳ trong capture:
  ```bash
  sudo python3 pox.py openflow.discovery forwarding.l2_learning openflow.keepalive
  ```
- Muốn thấy log DEBUG (`"installing flow for ..."`): thêm `--verbose` hoặc đặt `POXLOG=debug`.

**Sau khi khởi động, log POX phải hiện (3 dòng/switch):**
```
connected
Connection <dpid>
Installing flow for <dpid>        ← dòng này của discovery, cần verbose
```

### C.4. Kế hoạch bắt gói tin với Wireshark — **bắt 2 điểm**

> ⚠️ **Điểm mấu chốt của cả phần C:** *không có một điểm bắt đơn lẻ nào nhìn thấy cả hai mặt phẳng.*
>
> - Bắt trên `lo` của máy chạy POX → chỉ thấy **OpenFlow** (TCP 6633). Gói tin host↔host đi trong
>   namespace của Mininet, **không** đi qua `lo` này.
> - Bắt trên veth của host (`h1-eth0`) → chỉ thấy **data plane** (ARP/ICMP/IP). Không thấy OpenFlow.
>
> → Phải bắt **2 file** rồi `mergecap`, hoặc trình bày **2 ảnh đặt cạnh nhau**. Cách 2 ảnh đặt cạnh
> nhau mạnh hơn vì cho thấy **cùng một cú ping**: một bên chỉ có bản tin OpenFlow, bên kia chỉ có ICMP.

**Lệnh (chạy trên Linux VM, root):**

```bash
# ---- Capture 1: MẶT PHẲNG ĐIỀU KHIỂN (trên máy chạy POX) ----
# POX chạy ngay trên máy này, nên traffic controller<->switch đi qua loopback.
# tcpdump dùng cú pháp filter kiểu BPF (không phải display filter của Wireshark).
sudo tcpdump -i lo -s 0 -w control.pcap 'tcp port 6633'

# ---- Capture 2: MẶT PHẲNG DỮ LIỆU ----
# Cách 1 (đơn giản nhất): bắt trên bridge của Mininet ở root namespace.
# Mininet đặt tên bridge trùng tên switch ('s1','s2','s3') — nhưng PHẢI xác minh bằng 'ovs-vsctl show'.
sudo tcpdump -i s1 -s 0 -w data.pcap

# Cách 2: bắt trong namespace của một host (đường đi vào host h1).
# Tên namespace phải xác minh bằng `ip netns list` (Mininet hay tạo 'mn1').
# Bên TRONG namespace host, interface tên 'h1-eth0';
# bên NGOÀI (root namespace) cùng interface đó tên 'mn1-h1-eth0' (không bắt được từ root).
sudo ip netns exec mn1 tcpdump -i h1-eth0 -s 0 -w /tmp/data.pcap

# ---- Gộp thành 1 file cho slide ----
mergecap -w merged.pcap control.pcap data.pcap
```

> **Phân biệt 2 loại filter (hay nhầm):**
> - **Capture filter (BPF)** — dùng cho `tcpdump`: `tcp port 6633`, `icmp`. Chạy *trước* khi ghi, giảm tải.
> - **Display filter** — dùng cho Wireshark: `openflow_v1`, `icmp`. Áp dụng *sau* khi đã bắt.

**Display filter trong Wireshark:**

| Filter | Ý nghĩa |
|---|---|
| `openflow_v1` | **Chỉ bản tin OpenFlow 1.0** — filter chính để dùng |
| `openflow` | Bất kỳ phiên bản OpenFlow (dùng để đối chiếu) |
| `openflow_1_0.type == 10` | Chỉ `OFPT_PACKET_IN` |
| `openflow_1_0.type == 14` | Chỉ `OFPT_FLOW_MOD` |
| `openflow_1_0.type == 0` | Chỉ `OFPT_HELLO` |
| `openflow_1_0.type == 18` | Chỉ `OFPT_BARRIER_REQUEST` |
| `icmp` | Chỉ gói ping ở mặt phẳng dữ liệu |
| `tcp.port == 6633` | Chỉ traffic OpenFlow (dùng khi filter protocol không nhận diện được) |

> ⚠️ **Bẫy tên filter — đã kiểm tra trong source Wireshark:**
> - *Tên protocol* (display filter `openflow_v1`) đăng ký tại
>   `wireshark/epan/dissectors/packet-openflow_v1.c:1610` → `proto_register_protocol("OpenFlow 1.0", "openflow_v1", "openflow_v1")`.
> - *Tên field* lại là **`openflow_1_0.type`** (gạch dưới, không phải `openflow_v1.type`):
>   `packet-openflow_v1.c:1035-1039` → `{ &hf_openflow_1_0_type, { "Type", "openflow_1_0.type", ... } }`.
>
> ⇒ `openflow_v1.type == 14` **không có tác dụng** (filter rỗng, không báo lỗi — rất dễ bị tưởng là sai).
> Phải viết `openflow_1_0.type == 14`.
>
> Field này hiển thị theo **cả số lẫn tên** (đăng ký với `BASE_DEC | BASE_EXT_STRING`), nên có thể dùng:
> `openflow_1_0.type == "OFPT_FLOW_MOD"` — dễ đọc hơn và tự nhiên trong slide.
> Danh sách giá trị 0–21: `packet-openflow_v1.c:200-231`.

*Tên filter đã đối chiếu trong mã nguồn Wireshark (S9):*
`packet-openflow_v1.c:1610` → `proto_register_protocol("OpenFlow 1.0", "openflow_v1", "openflow_v1")`;
`packet-openflow.c:174` → `proto_register_protocol("OpenFlow", "OpenFlow", "openflow")`.

**⚠️ Cảnh báo cổng — bẫy lớn nhất của buổi demo:**

Wireshark (`packet-openflow.c:26-28, :201`):
```c
#define OFP_LEGACY_PORT 6633
#define OFP_IANA_PORT   6653
...
dissector_add_uint_with_preference("tcp.port", OFP_IANA_PORT, openflow_handle);  // chỉ bind chặt 6653
```
Port **6633** (mặc định của POX) **không** được bind chặt — nó chỉ được nhận qua **heuristic
dissector** (`packet-openflow.c:199`, bật mặc định), với điều kiện byte version đầu tiên ∈ [1..5]
(`:129-134`).

⇒ Thực tế: với POX mặc định (6633) **Wireshark vẫn dissect được**. Nhưng nếu không thấy gì →
**Decode As… → TCP port 6633 → OpenFlow**. Ghi rõ việc này trong kịch bản dự phòng.

**Bảng "bản tin nào thấy ở đâu"** (đưa vào slide demo):

| Bản tin | Mặt phẳng điều khiển (`control.pcap`) | Mặt phẳng dữ liệu (`data.pcap`) |
|---|---|---|
| HELLO, FEATURES_REQ/REPLY, BARRIER_REQ/REPLY, ECHO | ✅ | ❌ |
| PACKET_IN, FLOW_MOD, PACKET_OUT, FLOW_REMOVED | ✅ | ❌ |
| ARP request/reply | ❌ | ✅ |
| ICMP echo request/reply (ping) | ❌ | ✅ |
| **Gói tin host → host** | ❌ | ✅ |

### C.5. Đọc flow entry bằng `ovs-ofctl dump-flows`

**Lệnh (chạy trong Mininet CLI, hoặc trên host cụ thể):**

```bash
# Trong Mininet CLI (mở bằng CLI(net)):
ovs-ofctl dump-flows s1

# Hoặc từ shell của host, dùng đường dẫn tới bridge của switch:
ovs-ofctl dump-flows tcp:<bridge-name-of-s1>
```

**Tên bridge OVS:** Mininet đặt tên bridge theo tên switch, nhưng **phải xác minh** bằng
`ovs-vsctl show` (xem §6). Một số phiên bản dùng tên dạng `s1` (bridge `s1`), một số dùng `of12...`.

**Mẫu output (minh hoạ — cần thay bằng output thật của nhóm):**

```
 cookie=0x0, table=0, priority=32768, in_port=1,dl_src=00:00:00:00:00:01,
 dl_dst=00:00:00:00:00:02,dl_type=0x0800,nw_src=10.0.0.1,nw_dst=10.0.0.12,
 nw_proto=1,nw_tos=0,tp_src=0,tp_dst=0,idle_timeout=10,hard_timeout=30,
 actions=output:2
```

**Giải thích từng cột (ánh xạ về OpenFlow 1.0):**

| Cột trong output | Ý nghĩa | Thuộc |
|---|---|---|
| `cookie=0x0` | ID mà controller tự gán — ở đây POX không set nên = 0 | Thông số `OFPT_FLOW_MOD` (S1 §4.6) |
| `table=0` | Bảng flow (OF 1.0 chỉ có 1 bảng) | |
| `priority=32768` | = `OFP_DEFAULT_PRIORITY = 0x8000` (S2:4463); `l2_learning` không set priority | Thông số khi cài |
| `in_port=1` | Cổng vào — trường match đầu tiên của 12-tuple | **Match** (S1 §3.1) |
| `dl_src=…`, `dl_dst=…`, `dl_type=0x0800` | Ethernet source/dest/type | **Match** |
| `nw_src=10.0.1.1`, `nw_dst=10.0.2.2` | IP source/dest | **Match** |
| `nw_proto=1` | IP protocol = 1 (ICMP) | **Match** |
| `nw_tos=0` | IP ToS | **Match** |
| `tp_src=0`, `tp_dst=0` | Với ICMP: `tp_src` = icmp **type**, `tp_dst` = icmp **code** (S2:1004-1006) | **Match** |
| `idle_timeout=10` | Xoá sau 10s không có traffic | Thông số khi cài |
| `hard_timeout=30` | Xoá cứng sau 30s | Thông số khi cài |
| `actions=output:2` | Forward ra cổng 2 | **Action** (S1 §3.3) |
| `n_packets`, `n_bytes`, `duration` | **Counters** — số gói khớp entry này | **Counter** (S1 §3.2) |

1. **Các flow entry học từ gói tin không nhất thiết match đủ 12 trường.**
   `ofp_match.from_packet()` (`S2:947-1013`) khởi tạo match wildcard toàn bộ rồi bỏ wildcard cho các
   trường nó đọc được. Với IPv4/TCP/UDP thường có đủ 12 trường (nếu có `in_port`); với ARP và frame
   khác, một số trường layer 3/4 vẫn wildcard.
2. Với TCP/UDP, exact match trên `tp_src`/`tp_dst` khiến mỗi cặp cổng transport khác nhau có thể tạo
   flow entry khác nhau, tùy các trường còn lại. Với ICMP, POX đặt `tp_src` = type, `tp_dst` = code.
   Vì vậy echo request (type 8) và echo reply (type 0) được match khác nhau.
3. *"Vì sao có nhiều flow entry cho cùng một cặp host?"* → Có entry theo chiều đi, theo từng giao thức
   và theo từng giá trị trường match; một cú ping có thể tạo entry ICMP riêng cho request và reply
   trên mỗi switch trong đường đi.
4. *"Flow entry có `cookie` không?"* → OVS có thể hiển thị cookie, nhưng `cookie` do controller chỉ định
   trong `OFPT_FLOW_MOD` (S1 §4.6), không phải một trong ba thành phần cấu thành entry theo định nghĩa §3.

### C.6. Checklist thí nghiệm

| # | Bước | Lệnh / hành động | Kết quả mong đợi | Triệu chứng khi sai |
|---|---|---|---|---|
| 1 | Dọn topo cũ | `sudo mn -c` | Không còn process cũ | "Cannot find a topology" → chưa có gì để dọn, bỏ qua |
| 2 | Chạy POX | `sudo python3 pox.py openflow.discovery forwarding.l2_learning` | Log `connected` × 3 | `Address already in use` → POX cũ còn chạy, `pkill -f pox.py` |
| 3 | Chạy topo | `sudo python3 topo_12h3s.py` | Mininet CLI mở ra, hiện 12 host + 3 switch | `Cannot find a topology` → sai đường dẫn file |
| 4 | Kiểm tra kết nối OpenFlow | Trong POX log: 3 dòng `connected` | 3 switch đều kết nối | Chỉ 1–2 dòng → lỗi cổng hoặc switch chưa lên |
| 5 | Ping trong cùng switch | `h1 ping h2` | Thành công | `Destination Host Unreachable` → check `ovs-vsctl show` |
| 6 | Ping qua 2 switch | `h1 ping h12` | Thành công **sau ~2 giây** (chờ học + cài flow) | Timeout → kiểm tra flow đã cài ở bước 7 |
| 7 | Xem flow entry | `ovs-ofctl dump-flows s1` | Có entry khớp `10.0.0.1 → 10.0.0.12` | Rỗng → POX chưa load `l2_learning`, hoặc flow đã hết idle timeout |
| 8 | Bật capture | `tcpdump -i lo -w control.pcap 'tcp port 6633'` + capture data plane | 2 file pcap | "No such device" → sai tên interface, xem `ip netns list` |
| 9 | Mở Wireshark | filter `openflow_v1` | Thấy HELLO, FEATURES, BARRIER, PACKET_IN, FLOW_MOD | Không thấy gì → **Decode As… TCP 6633 → OpenFlow** |
| 10 | Mở Wireshark (data plane) | filter `icmp` | Thấy echo request/reply | Rỗng → ping lại *trong lúc* đang capture |
| 11 | Gộp pcap | `mergecap -w merged.pcap control.pcap data.pcap` | 1 file có cả 2 loại | `mergecap: command not found` → cài `wireshark-common` |
| 12 | Đối chiếu chuỗi bản tin | So `control.pcap` với chuỗi §B.2 | Khớp | Lệch → ghi lại chuỗi thật vào báo cáo |

### C.7. Chia sẻ bằng chứng giữa 3 người

Thứ tự làm việc để không bị chặn nhau:

1. **C** dựng topo + xác nhận Mininet chạy được (chưa cần controller có logic).
2. **C** chạy POX, xác nhận log `connected` × 3 + `Installing flow`.
3. **C** ping + `dump-flows` + chụp 2 file pcap → **gửi ảnh Wireshark (đã filter) và ảnh
   dump-flows cho A và B**.
4. **A** gán nhãn từng bản tin trong ảnh Wireshark theo bảng §A.2 (có ảnh thật để đối chiếu).
5. **B** gán nhãn hành vi component dựa trên log POX.
6. Cả 3 rà lại §6, đánh dấu mục nào đã xác minh được.

> **Ảnh cần chụp cho slides** (đặt tên luôn để dễ tìm):
> `A1_handshake.png` (HELLO→FEATURES→BARRIER), `A2_packetin_flowmod.png`,
> `C1_topology.png`, `C2_control_plane.png`, `C3_data_plane.png`,
> `C4_dump_flows_annotated.png`, `C5_merged_compare.png`.

---

## §5. Phân công 3 người và kịch bản trình bày

### 5.1. Phân công

| | **A — Cơ chế giao thức** | **B — Kiến trúc controller** | **C — Thí nghiệm & bằng chứng** |
|---|---|---|---|
| **Nội dung** | §2 (A.1–A.5): 3 nhóm bản tin, bảng mã 0–21, cấu trúc flow entry, 12-tuple + wildcard, actions, quy tắc ưu tiên | §3 (B.1–B.5): event bus + plugin, vòng đời kết nối, 4 mô-đun, bảng framework vs user, thuật toán `l2_learning` | §4 (C.1–C.7): topo 12h3s, script Mininet, lệnh POX, kế hoạch Wireshark 2 điểm, đọc `dump-flows`, checklist |
| **Số slide** | 5 (A1–A5) | 4 (B1–B4) | 5 (C1–C5) |
| **Thí nghiệm phải tự chạy** | Mở `control.pcap`, filter `openflow_v1`, **gán nhãn từng bản tin** theo §A.2 | Đọc log POX ở mức `--verbose`, **đối chiếu từng dòng log với dòng code** trong §B.2–B.5 | Chạy toàn bộ demo, **chụp ảnh** topology/Wireshark/dump-flows |
| **Ý chính cần nói** | *"Tách mặt phẳng điều khiển và dữ liệu nghĩa là ở mức gói tin, bản tin OpenFlow đi một đường, gói tin host đi đường khác. Flow entry chính là luật chuyển mạng mà controller viết vào mặt phẳng dữ liệu."* | *"POX không phải một controller khổng lồ — nó là event bus cộng các plugin. `of_01` hiểu OpenFlow, `discovery` nhìn thấy topology, `l2_learning` ra quyết định chuyển mạng."* | *"Điều cần chứng minh không phải là ping được, mà là: bản tin OpenFlow chỉ tồn tại giữa controller và switch, còn gói tin host đi theo đường của flow table. `dump-flows` cho thấy luật đó trông như thế nào."* |

### 5.2. Timeline trình bày (20–25 phút + 5 phút hỏi đáp)

| Thời gian | Nội dung | Người |
|---|---|---|
| 0:00–1:30 | **C1** — Mở đầu: vì sao SDN, mục tiêu bài, sơ đồ topo 12h3s | C |
| 1:30–6:00 | **A1–A5** — OpenFlow 1.0: 3 nhóm bản tin, bảng mã, flow entry, 12-tuple + wildcard | A |
| 6:00–10:30 | **B1–B4** — POX: event bus, vòng đời kết nối, 4 mô-đun, framework vs user | B |
| 10:30–18:00 | **C2–C5** — Demo: chạy topo, ping, Wireshark 2 mặt phẳng, đọc `dump-flows` | C |
| 18:00–21:00 | **A** tóm tắt cơ chế giao thức (1 phút) + **B** tóm tắt kiến trúc (1 phút) + **C** tóm tắt bằng chứng (1 phút) | A/B/C |
| 21:00–22:00 | Kết luận: SDN tách 2 mặt phẳng ở mức *cơ chế*, không chỉ ở mức *kiến trúc* | C |
| 22:00–27:00 | Hỏi đáp | C |

**Slide dự phòng** (nếu bị hỏi sâu):
- Bảng đầy đủ mã bản tin 0–21 ↔ tên Wireshark ↔ handler POX (§7.1)
- Cấu trúc `struct ofp_flow_mod` đầy đủ (S1 §4.6, tr.26–27)
- Bảng so sánh `openflow.of_01` (khung) vs `forwarding.l2_learning` (nghiệp vụ)
- Chi tiết cơ chế wildcard: `OFPFW_*` bitmask

---

## §6. Danh sách cần xác minh cục bộ

> Mỗi mục: **mệnh đề → lệnh kiểm chứng → quan sát mong đợi**. Trước khi nộp, mục nào chưa kiểm chứng
> thì **không được khẳng định** trong báo cáo — ghi rõ "cần xác minh".

| # | Mệnh đề | Lệnh kiểm chứng | Quan sát mong đợi |
|---|---|---|---|
| V1 | POX lắng nghe cổng 6633 và Mininet kết nối được | `ss -tlnp \| grep 6633` (trên máy POX) | Cổng 6633 đang LISTEN, của tiến trình python |
| V2 | Cổng Mininet ↔ POX đã khớp | `grep -n "port=" topo_12h3s.py` + log POX | `port=6633`; log POX có `connected` × 3 |
| V3 | OVS datapath: user hay kernel? | `ovs-vsctl show` | `datapath_type` hiển thị `netdev` (user) hoặc `system` (kernel) |
| V4 | Tên bridge OVS của switch | `ovs-vsctl show` | Có `bridge s1` (tên có thể khác — dùng đúng tên trong lệnh `dump-flows`) |
| V5 | Cột mặc định của `ovs-ofctl dump-flows` | `ovs-ofctl --version` + `ovs-ofctl dump-flows s1` | Bản OVS mới bỏ cột `n_packets`/`n_bytes` mặc định → dùng `--columns=...` để thêm lại, hoặc `--no-stats` để bỏ |
| V6 | Wireshark dissect được port 6633 không cần Decode As | Mở `control.pcap`, filter `openflow_v1` | Thấy các bản tin OpenFlow; nếu rỗng → dùng **Decode As… → TCP 6633 → OpenFlow** |
| V7 | Tên namespace gốc của Mininet | `ip netns list` | Có `mn1` (tên có thể khác) |
| V8 | Flow thực sự bị xoá sau `idle_timeout=10` | Ping, đợi ~15s, `ovs-ofctl dump-flows s1` | Entry biến mất; `ping` lại thì entry xuất hiện trở lại |
| V9 | `n_packets` tăng khi ping liên tục | Ping liên tục 5s rồi `dump-flows` | `n_packets` > 0 |
| V10 | Chain handshake đúng như §B.2 | Mở `control.pcap`, filter `openflow_v1`, sắp xếp theo thời gian | HELLO→HELLO→FEATURES_REQUEST→FEATURES_REPLY→BARRIER_REQUEST→BARRIER_REPLY |
| V11 | Có PacketIn → FlowMod khi ping qua 2 switch | Filter `openflow_1_0.type == 10` và `== 14` | Có cả hai, và FlowMod đến sau PacketIn |
| V12 | POX chạy được trên Python 3 | `python3 --version` + `sudo python3 pox.py ...` | Không lỗi import; đã kiểm tra POX cần Python 3 (S2 `pox/README.md:10-11`) |
| V13 | `mergecap` có sẵn | `which mergecap` | Có đường dẫn; nếu không → `sudo apt install wireshark-common` |
| V14 | Số lượng flow entry sau khi ping h1↔h12 | `ovs-ofctl dump-flows s1` | **Không cố định số lượng.** Trên mỗi switch có: entry ICMP (theo chiều đi, tách request/reply vì `tp_src`/`tp_dst` khác nhau), entry ARP, và entry LLDP do `openflow.discovery` cài (priority 65000). Ghi lại số thực tế của nhóm vào báo cáo |

---

## §7. Phụ lục tra cứu nhanh

### 7.1. Bảng mã bản tin: OpenFlow 1.0 ↔ Wireshark ↔ POX

| Mã | Tên | Nhóm | POX handler / nơi định nghĩa | Sự kiện POX phát sinh |
|---|---|---|---|---|
| 0 | HELLO | sc | `libopenflow_01.py:4048` (`openflow_sc_message`) | — (bắt đầu phiên) |
| 1 | ERROR | s | `:3988` | `ErrorIn` |
| 2 | ECHO_REQUEST | sc | `:4081` | — (keepalive dùng) |
| 3 | ECHO_REPLY | sc | `:4122` | — |
| 4 | VENDOR | sc | `:4171` | — |
| 5 | FEATURES_REQUEST | c | `:4223` | `FeaturesReceived` (sau khi switch trả lời) |
| 6 | FEATURES_REPLY | s | `:2149` | `FeaturesReceived` |
| 7 | GET_CONFIG_REQUEST | c | `:4259` | `ConfigurationReceived` |
| 8 | GET_CONFIG_REPLY | s | `:4295` | `ConfigurationReceived` |
| 9 | SET_CONFIG | c | `:2223` | — |
| 10 | PACKET_IN | s | `:3746` | **`PacketIn`** |
| 11 | FLOW_REMOVED | s | `:3852` | **`FlowRemoved`** |
| 12 | PORT_STATUS | s | `:3935` | `PortStatus` |
| 13 | PACKET_OUT | c | `:3554` | — |
| 14 | FLOW_MOD | c | `:2267` | — |
| 15 | PORT_MOD | c | `:2410` | — |
| 16 | STATS_REQUEST | c | `:2588` | `RawStatsReply` → `StatsReply` |
| 17 | STATS_REPLY | s | `:2672` | `RawStatsReply` → `StatsReply` |
| 18 | BARRIER_REQUEST | c | `:3709` | — (chờ `BarrierIn`) |
| 19 | BARRIER_REPLY | s | `:3674` | `BarrierIn` |
| 20 | QUEUE_GET_CONFIG_REQUEST | c | `:2481` | — |
| 21 | QUEUE_GET_CONFIG_REPLY | s | `:2522` | — |

Định nghĩa event: `pox/pox/openflow/__init__.py` (lớp `PacketIn`, `ConnectionUp`, `FeaturesReceived`,
`ConnectionDown`, `PortStatus`, `FlowRemoved`, `BarrierIn`, `ErrorIn`, `RawStatsReply`, `StatsReply`).

### 7.2. Bảng "file:line" quan trọng

| File:line | Nội dung |
|---|---|
| `pox/pox/openflow/libopenflow_01.py:4454` | `OFP_VERSION = 0x01` (POX nói chuyện OpenFlow 1.0) |
| `pox/pox/openflow/libopenflow_01.py:4463` | `OFP_DEFAULT_PRIORITY = 0x8000` (32768) |
| `pox/pox/openflow/libopenflow_01.py:4457` | `OFP_DEFAULT_MISS_SEND_LEN = 128` (số byte header gửi lên controller) |
| `pox/pox/openflow/libopenflow_01.py:4467-4480` | `ofp_match_data` — 12 trường match + mask |
| `pox/pox/openflow/libopenflow_01.py:947-1013` | `ofp_match.from_packet()` — dựng exact match |
| `pox/pox/openflow/libopenflow_01.py:1045` | `wildcards` khởi tạo = `OFPFW_ALL` |
| `pox/pox/openflow/libopenflow_01.py:2270-2280` | `ofp_flow_mod.__init__` — `idle_timeout=0`, `hard_timeout=0`, `priority=OFP_DEFAULT_PRIORITY` |
| `pox/pox/openflow/libopenflow_01.py:2314-2354` | `ofp_flow_mod.pack()` — kèm `data` thì tự thêm barrier + packet_out |
| `pox/pox/openflow/of_01.py:1197` | `launch(port=6633, ...)` — cổng mặc định |
| `pox/pox/openflow/of_01.py:783` | gửi HELLO |
| `pox/pox/openflow/of_01.py:223` | gửi FEATURES_REQUEST |
| `pox/pox/openflow/of_01.py:363` | gửi BARRIER_REQUEST |
| `pox/pox/openflow/of_01.py:376` | log `"connected"` |
| `pox/pox/openflow/of_01.py:381` | raise `ConnectionUp` |
| `pox/pox/openflow/discovery.py:264` | `_flow_priority = 65000` |
| `pox/pox/openflow/discovery.py:272` | `_core_name = "openflow_discovery"` |
| `pox/pox/openflow/discovery.py:295-313` | `install_flow()` — cài flow bắt LLDP → CONTROLLER |
| `pox/pox/openflow/discovery.py:315-320` | `_handle_openflow_ConnectionUp` → cài flow khi switch kết nối |
| `pox/pox/openflow/keepalive.py:55` | `launch(interval=20, timeout=3)` |
| `pox/pox/forwarding/l2_learning.py:52-74` | docstring thuật toán 6 bước |
| `pox/pox/forwarding/l2_learning.py:150-176` | code thực thi thuật toán |
| `pox/pox/forwarding/l2_learning.py:169-171` | `from_packet` + `idle_timeout=10` + `hard_timeout=30` |
| `pox/pox/forwarding/l2_learning.py:192-197` | `_handle_ConnectionUp` → tạo `LearningSwitch` |
| `pox/pox/forwarding/topo_proactive.py:26,40` | "Depends on openflow.discovery" + import |
| `pox/pox/core.py:469-505` | `registerNew` / `register` |
| `pox/pox/core.py:466, :658` | bật cờ `_openflow_wanted` |
| `pox/pox/boot.py:442-449` | auto-load `of_01` |
| `pox/pox/lib/revent/revent.py:489, :508` | `addListeners` / `autoBindEvents` |
| `wireshark/epan/dissectors/packet-openflow_v1.c:1610` | filter `openflow_v1` (tên protocol) |
| `wireshark/epan/dissectors/packet-openflow_v1.c:1035-1039` | field `openflow_1_0.type` (⚠️ ≠ `openflow_v1.type`) |
| `wireshark/epan/dissectors/packet-openflow_v1.c:200-231` | bảng giá trị type 0–21 (`OFPT_HELLO` … `OFPT_QUEUE_GET_CONFIG_REPLY`) |
| `wireshark/epan/dissectors/packet-openflow.c:174` | filter `openflow` |
| `wireshark/epan/dissectors/packet-openflow.c:26-28` | cổng 6633 / 6634 / 6653 |
| `wireshark/epan/dissectors/packet-openflow.c:199, :201` | heuristic dissector + bind chặt 6653 |
| `openflow/include/openflow/openflow.h:70` | ⚠️ `OFP_VERSION 0x07` — repo này **không phải** OF 1.0 |

### 7.3. Mốc trang trong đặc tả OpenFlow 1.0 (PDF)

| Trang | Nội dung |
|---|---|
| 1 | Bìa + mục lục giới thiệu |
| 2 | §2 Switch Components; §3 Flow Table; **Table 1** (header fields / counters / actions) |
| 3 | §3.1 Header Fields — **12-tuple**, Table 2 |
| 4 | Table 3 — chi tiết từng trường (bit, áp dụng khi nào, ghi chú) |
| 5 | §3.2 Counters — **Table 4** (per-table / per-flow / per-port / per-queue) |
| 6 | §3.3 Actions — Required (ALL, CONTROLLER, LOCAL, TABLE, IN PORT) vs Optional (FLOOD, NORMAL) |
| 9 | §3.3.1 quy tắc ưu tiên (wildcard entry có priority; số lớn hơn = ưu tiên cao hơn) |
| 10 | §4.1 ba nhóm bản tin; **§4.1.1 Controller-to-Switch** (gồm Barrier) |
| 11 | **§4.1.2 Asynchronous** (Packet-in, Flow-Removed, Port-status, Error); **§4.1.3 Symmetric** (Hello, Echo, Vendor) |
| 13 | §4.5 Flow Mod — lệnh ADD/MODIFY/DELETE, cờ SEND_FLOW_REMOVED, OFPFC_* |
| 14–15 | §4.6 Modify-State; **§4.7 Flow Removal** (idle/hard timeout) |
| 26–27 | §5 Appendix A — `struct ofp_flow_mod` (cookie, cookie_mask, command, idle/hard timeout, priority, buffer_id, out_port, flags) |
| 27–28 | `struct ofp_switch_config`, `OFPC_FRAG_*`; giải thích `miss_send_len` |

---

## §8. Ghi chú cho người viết báo cáo / slides

**Có thể tái dùng nguyên pipeline của P1** (đã hoàn thiện, không cần làm lại):

| Cần dựng | Bản mẫu ở P1_4G | Cách dùng |
|---|---|---|
| Báo cáo LaTeX | `P1_4G/report/report.tex` + `part1..6.tex` | Copy cấu trúc `\input` chia part, dùng lại preamble (fontspec, TikZ, booktabs, bảng màu `uetc`/`ltegreen`) |
| Slides beamer | `P1_4G/report/slides/slides.tex` + `sA/sB/sC.tex` | Copy nguyên khung, đổi nội dung; giữ lệnh `\ptag{A}{0:45}` để gắn tag người trình bày |
| Sinh hình TikZ | `P1_4G/report/slides/pptx/gen_figs.py` | Sinh `.tex` standalone rồi compile ra PDF trong `figs/` |
| Dựng PPTX | `P1_4G/report/slides/pptx/build_pptx.py` | Dùng `python-pptx`, text native (sửa được), hình PNG 200 DPI |
| Kịch bản nói | `P1_4G/report/slides/scripts.md` | Cùng format: `**[chỉ ...]**` = chỉ dẫn diễn tả, `(≈0:xx)` = mốc thời gian |

**Quy tắc khi viết:**
- Mỗi khẳng định kỹ thuật trong báo cáo phải có trích dẫn theo mẫu
  `(S1 §3.1, tr.3)` hoặc `(S5:169)` — **không có trích dẫn thì không viết**.
- Nếu chưa xác minh được → ghi *"cần xác minh cục bộ"* và đưa vào §6.
- Slide có hình/ảnh chụp thật phải được làm **sau** khi chạy demo (xem §C.7).
- Đặc tả dùng đường dẫn tương đối từ gốc `P2_overflow/`.
