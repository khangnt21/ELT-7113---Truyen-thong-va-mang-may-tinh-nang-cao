# Giải thích tường tận thí nghiệm SDN: OpenFlow 1.0 + POX Controller

> Tài liệu này viết cho người **mới hoàn toàn** — không cần biết trước gì về SDN.
> Đi theo thứ tự mục 1 → 8, đừng nhảy cóc. Mỗi mục trả lời một câu hỏi:
> **cái gì, tại sao, và output nghĩa là gì.**

---

## Mục lục

| Mục | Câu hỏi được trả lời |
|---|---|
| [1](#1-bức-tranh-lớn-sdn-là-gì) | Thí nghiệm này chứng minh điều gì? |
| [2](#2-các-nhân-vật-trong-vở-diễn) | Mininet, OVS, POX, tcpdump là gì? |
| [3](#3-sơ-đồ-mạng-ta-sẽ-dựng) | Mạng 12 host / 3 switch dựng thế nào? |
| [4](#4-nguyên-lý-cốt-lõi-controller-trộm-được-gì) | Vì sao có controller thì mạng vẫn chạy được? |
| [5](#5-diễn-biến-chính-từng-stage) | Từng stage trong thí nghiệm diễn ra ra sao? |
| [6](#6-đọc-output-mỗi-file-nói-lên-điều-gì) | Mỗi file output nói lên điều gì? |
| [7](#7-bảng-liên-kết-số-liệu-giữa-các-stage) | Số liệu stage trước "biến thành" gì ở stage sau? |
| [8](#8-ba-bài-học-rút-ra-từ-thí-nghiệm) | Rút ra được ba bài học gì? |

---

## 1. Bức tranh lớn: SDN là gì?

### 1.1. Mạng truyền thống — mỗi router/switch tự nghĩ

Hãy tưởng tượng một thành phố mà **mỗi ngã tư có một người gác cửa riêng**,
và mỗi người tự lập bản đồ, tự quyết định "xe từ đây đi hướng nào". Đó là
mạng truyền thống: mỗi switch/router chứa **cả hai chức năng**:

- **Data plane (mặt phẳng dữ liệu)** — cơ bắp: nhận gói, tra bảng, chuyển tiếp. Nhanh.
- **Control plane (mặt phẳng điều khiển)** — bộ óc: chạy giao thức định tuyến (OSPF, STP, ...), tính ra rule. Chậm, phức tạp, và **không liên quan gì đến cơ bắp**.

Vì bộ óc bị nhét vào mỗi hộp phần cứng, muốn đổi cách mạng hành xử bạn phải
cấu hình từng hộp một — đau khổ với mạng lớn.

### 1.2. SDN — tách bộ óc ra khỏi cơ bắp

**SDN (Software-Defined Networking)** làm đúng một việc: **tách control plane
ra khỏi switch, đưa lên một phần mềm riêng gọi là controller**. Switch chỉ còn
cơ bắp — "không biết gì, chỉ hỏi" — và nói chuyện với controller qua một
giao diện chuẩn hoá. Với OpenFlow, giao diện đó gồm các bản tin như:

- `PACKET_IN` — switch: "Tôi nhận được gói mà bảng của tôi không biết xử lý, anh controller xử lý giùm."
- `FLOW_MOD` — controller: "Đây, cài rule này vào bảng flow, lần sau tự xử."
- `PACKET_OUT` — controller: "Còn gói này anh trả lại em, em chuyển tiếp theo chỉ dẫn này đi."

Người ta gọi mỗi rule trong bảng là một **flow entry** (mục dòng chảy): nó khớp
với gói theo các tiêu chí (IP nguồn/đích, MAC, cổng vào, loại giao thức...) và
ra **hành động** (output ra cổng nào, drop, flood...).

### 1.3. Thí nghiệm này chứng minh điều gì?

Thí nghiệm dựng một mạng SDN mini **đúng theo mô hình trên**, rồi làm một
kịch bản rất đời thường: **hai máy ping nhau, nhiều lần, có nghỉ giữa chừng**.
Qua đó ta quan sát được **trọn vòng đời của một flow entry**:

```
   bảng trống  →  gói đầu đi vòng qua controller, rule được cài
                →  các gói sau đi thẳng, controller không bị làm phiền
                →  im lặng quá lâu, rule hết hạn và bị xoá
                →  gói tiếp theo lại phải đi vòng qua controller
```

Toàn bộ quá trình được **quay phim lại bằng PCAP** và **chụp bảng flow từng
thời điểm**, để ta tự tay kiểm chứng — không tin lời nói ai.

---

## 2. Các nhân vật trong vở diễn

### 2.1. Mininet — "phòng thí nghiệm trong một máy"

Mininet tạo ra **mạng giả lập bằng các tiến trình Linux thật**:

- **Host** (`h1`…`h12`) = một tiến trình bash đặt trong **network namespace**
  riêng. Namespace là tính năng của Linux kernel cho phép mỗi nhóm tiến trình
  có **bộ card mạng, bảng routing, bảng ARP riêng** — như thể là máy riêng.
- **Link** (dây mạng) = cặp **veth** (virtual ethernet): một ống nối hai đầu,
  đầu này nằm trong namespace của host, đầu kia cắm vào switch. Gói gửi vào
  một đầu sẽ ra đúng ở đầu kia — như dây mạng thật.
- **Switch** = tiến trình Open vSwitch (xem dưới), có cổng được đánh số.

Host trong Mininet là **Linux thật**: `ping`, `tcpdump`, `arp` chạy đúng như
máy thật. Chỉ khác: toàn bộ nằm trong **một** máy, không cần thiết bị nào.

### 2.2. Open vSwitch (OVS) — switch của ta

OVS là switch mềm đời thực (dùng cả trong data center lẫn cloud). Nó giữ
**bảng flow** — đúng khái niệm flow entry của OpenFlow. Trong thí nghiệm:

- OVS được cấu hình là **OpenFlow switch** nói chuyện với controller ở
  `127.0.0.1:6633` (localhost — POX chạy ngay trên cùng máy).
- `datapath_type=netdev` (bắt buộc trong WSL): OVS xử lý gói trong **user
  space** thay vì kernel module, vì WSL không nạp được module kernel. Chậm
  hơn một chút, nhưng cơ chế OpenFlow **giống hệt**.

### 2.3. POX — bộ óc của mạng (controller)

POX là controller OpenFlow viết bằng Python. Thí nghiệm dùng module
`forwarding.l2_learning` — ứng dụng mẫu kinh điển, hoạt động như **switch học
địa chỉ MAC** mà bạn từng học trong môn mạng:

1. Nhận `PACKET_IN` từ switch, đọc **MAC nguồn** và **cổng vào** → nhớ vào
   bảng: "MAC này ở cổng đó."
2. Đọc **MAC đích**: biết cổng ra → gửi `FLOW_MOD` cài rule cho chiều đó +
   `PACKET_OUT` đẩy gói hiện tại đi. Chưa biết → flood ra mọi cổng.
3. Với gói ARP và IP, rule được cài **chặt theo từng cặp** (match cả MAC lẫn
   IP, cả loại gói `arp` hay `icmp`) với `idle_timeout=10`, `hard_timeout=30`.

Điểm mấu chốt: **POX không định tuyến gì cả** — nó chỉ trả lời từng câu hỏi
của switch. Toàn bộ "trí thông minh" nằm ở chỗ: cài rule đúng để gói sau
không cần hỏi lại.

### 2.4. tcpdump + PCAP — camera giám sát

`tcpdump` bắt gói ra file `.pcap` (dạng "băng hình" của mạng, Wireshark đọc
được). Thí nghiệm đặt **hai camera**:

| Camera | Bắt ở đâu | Lọc gì | Đáp ứng câu hỏi |
|---|---|---|---|
| `control.pcap` | interface `lo` | `tcp port 6633` | Switch nói gì với controller? |
| `data.pcap` | `s1-eth5` | `arp or icmp` | Gói dữ liệu đi qua liên kết s1–s2 ra sao? |

Tách hai kênh là ý quan trọng: **kênh điều khiển** (bản tin OpenFlow) và
**kênh dữ liệu** (ARP/ICMP của host) là hai chuyện khác nhau, và bằng chứng
tốt nhất là xem chúng riêng biệt.

### 2.5. Ba script Python — vị trí của mỗi file

| File | Vai trò |
|---|---|
| [run_simulation.py](run_simulation.py) | **Đạo diễn**: kiểm tra điều kiện, ghi `environment.json`, bật camera, khởi động POX, gọi script Mininet, dọn dẹp |
| [topology_sdn.py](topology_sdn.py) | **Diễn viên chính**: dựng topo, chạy kịch bản ping từng stage, dump flow, ghi `summary.json` |
| [stages.py](stages.py) | **Người đọc tài liệu**: in ra bảng mốc thời gian của `summary.json` để lọc PCAP |

`lab.sh` chỉ là vỏ bọc bash gọn lại các bước: `setup` → `start` → `check` →
`run` → `fetch`.

---

## 3. Sơ đồ mạng ta sẽ dựng

### 3.1. Topo

Xem hàm `build()` trong [topology_sdn.py:23-34](topology_sdn.py#L23-L34):

```
                POX controller (c0, 127.0.0.1:6633)
                   ▲        ▲        ▲
                   │        │        │   ← kênh OpenFlow (TCP 6633)
                ┌──┴──┐  ┌──┴──┐  ┌──┴──┐
                │ s1  │  │ s2  │  │ s3  │
                └┬┬┬┬─┘  └┬┬┬┬─┘  └┬┬┬┬─┘
                 ││││     ││││     ││││
                h1-4    h5-8    h9-12

   Liên kết giữa các switch:
     s1:5 ──── s2:5        (cổng 5 của s1 nối cổng 5 của s2)
     s2:6 ──── s3:5        (cổng 6 của s2 nối cổng 5 của s3)
```

- **12 host**, chia 3 nhóm 4 máy, mỗi nhóm cắm vào một switch ở cổng 1–4.
- IP: `10.0.0.n/24` (h1 = `10.0.0.1`, ..., h12 = `10.0.0.12`) — cùng một subnet,
  nên host **không cần router**, chỉ cần switch đẩy gói tới nhau.
- MAC gán **tĩnh, đẹp đẽ để đọc**: h12 = `02:00:00:00:00:0c` (12 hệ hex = `0c`).
- DPID (định danh switch) gán tĩnh: s1 = `...01`, s2 = `...02`, s3 = `...03`.
  **Bắt buộc gán tĩnh** vì khi switch kết nối tới controller, thứ tự ngẫu nhiên —
  chỉ DPID mới cho biết frame PCAP này thuộc switch nào.

### 3.2. Vì sao chọn cặp h1 ↔ h12 làm "khán giả chính"?

h1 nằm ở **s1** (đầu bên trái), h12 ở **s3** (đầu bên phải). Gói giữa chúng
phải đi qua **cả ba switch** — vòng đời flow entry sẽ hiện ra ở mọi switch,
không chỉ một. Nếu chọn hai host cùng switch thì chỉ có một switch có chuyện
gì để xem.

### 3.3. Cấu hình switch đáng nhớ

Từ dòng `addSwitch(...)` ([topology_sdn.py:25-26](topology_sdn.py#L25-L26)):

- `protocols='OpenFlow10'` — ép dùng **OpenFlow 1.0** (không fallback sang 1.3).
- `failMode='secure'` — **khi mất controller, switch KHÔNG tự flood**: mọi gói
  không khớp rule bị **drop**. Đây là chế độ "khiêm tốn" đúng nghĩa SDN:
  switch không có ý kiến riêng.

---

## 4. Nguyên lý cốt lõi: controller "trộm" được gì?

Trước khi vào kịch bản, hãy hình dung **một gói đi thế nào** — đây là phần
quan trọng nhất của cả tài liệu.

### 4.1. Bảng flow trống — gói không có đường đi

Một switch OpenFlow quyết định số phận của **mọi gói** bằng cách tra bảng flow.
Bảng trống = **không có rule nào khớp** = gói bị drop (vì `failMode='secure'`).
Thế thì mạng mới dựng xong làm sao ping nổi? Bằng cơ chế `table-miss`:

```
┌────────┐  PACKET_IN   ┌─────────┐  FLOW_MOD + PACKET_OUT  ┌────────┐
│ switch │─────────────▶│ POX     │────────────────────────▶│ switch │
│ "tôi   │  gói gốc     │ "để tôi │  rule mới + "gói của    │ "ok,   │
│ không  │  đính kèm    │  nhìn   │  anh đây, chuyển tiếp   │  em làm│
│ biết"  │              │  xem"   │  đi, và nhớ cài rule!"  │  ngay" │
└────────┘              └─────────┘                         └────────┘
```

Chi phí của "không biết" là **một vòng lên controller**: delay tăng mạnh
(lần đầu ~32 ms trong WSL), băng thông controller bị xài. Nhưng nó **chỉ xảy
ra một lần cho mỗi chiều gói** — vì POX đồng thời cài rule. Từ gói thứ hai,
switch tự quyết định trong microsecond (RTT còn ~0,4 ms).

### 4.2. Rule được cài "chặt" thế nào?

Một `FLOW_MOD` của POX cho chiều h1→h12 khớp **rất nhiều trường cùng lúc**
(bạn sẽ thấy trong PCAP ở Mục 6.3):

```
match: in_port + eth_src + eth_dst + dl_type=0x0800(IP) + nw_proto=1(ICMP)
       + nw_src=10.0.0.1 + nw_dst=10.0.0.12 + icmp_type=8
action: output:cổng-đi-tới
timeout: idle_timeout=10s, hard_timeout=30s
```

Chặt như vậy là **cố ý**: mỗi chiều, mỗi loại gói (ARP vs ICMP), mỗi cặp host
có rule riêng — nên việc đếm rule và bộ đếm `n_packets` trở nên **rất sạch**:
một rule ICMP h1→h12 trên s2 đếm đúng số Echo Request đi qua cổng đó, không
lẫn gói nào khác.

### 4.3. Hai đồng hồ đo thời gian chết của rule

Mỗi rule có hai đồng hồ, đến giờ nào xoá nấy:

| Đồng hồ | Ý nghĩa | Giá trị trong thí nghiệm |
|---|---|---|
| `idle_timeout` | Không có gói nào khớp rule trong N giây → xoá | **10 s** |
| `hard_timeout` | Dù có gói hay không, sống tối đa N giây → xoá | **30 s** |

Thí nghiệm **tận dụng `idle_timeout` để làm bài học**: nghỉ 12 giây (> 10)
→ rule ICMP chắc chắn hết hạn → ping lại thấy "chậm lại như lần đầu". Đây là
cách chứng minh "cơ chế cache của SDN có tuổi thọ", không phải lời hứa suông.

---

## 5. Diễn biến chính: từng stage

Toàn bộ kịch bản nằm trong hàm `experiment()` ([topology_sdn.py:48-143](topology_sdn.py#L48-L143)).
Mỗi stage đều gọi `mark()` — **ghi mốc thời gian vào `summary.json`** — và
`dump()` — **lưu bảng flow của cả 3 switch ra file**. Nhờ vậy mọi kết quả
đều có "ảnh trước / ảnh sau" để đối chiếu.

Trước stage đầu tiên, script còn làm hai việc nền:

- **Tắt IPv6** trên 12 host ([topology_sdn.py:95-97](topology_sdn.py#L95-L97)) —
  nếu không, Linux gửi đủ thứ (Router Solicitation, ICMPv6...) làm PCAP bẩn,
  khó phân tích.
- **Bật camera `data.pcap`** trên `s1-eth5` (liên kết s1–s2), lọc `arp or icmp`.

### Stage 0 — `baseline`: bức ảnh lúc bắt đầu

```
mark('baseline'); dump('baseline')
```

**Làm gì:** ghi mốc thời gian + chụp bảng flow **trước khi có bất kỳ ping nào**.

**Output kỳ vọng:** `baseline-s1.flows.txt`, `baseline-s2.flows.txt`,
`baseline-s3.flows.txt` — mỗi file chỉ có một dòng `NXST_FLOW reply (xid=0x4):`
và **không dòng rule nào**.

**Ý nghĩa:** bằng chứng điểm xuất phát là "mạng biết PATH TRẮNG". Mọi rule
xuất hiện sau này đều do lượt ping tạo ra, không phải thứ có sẵn. Đây là
"control group" của thí nghiệm — không có nó, mọi lập luận "rule X do gói Y
tạo ra" đều là phỏng đoán.

*(Kèm theo đó, `s1-ports.txt` … `s3-ports.txt` lưu danh sách cổng + DPID của
mỗi switch — tài liệu tham chiếu cho mọi phân tích cổng sau này.)*

### Stage 1 — `first_ping`: gói đầu tiên đi đường vòng

```
ping('first_ping', 1)     # h1 ping -c 1 10.0.0.12
```

**Làm gì:** h1 gửi **đúng 1** gói ICMP Echo Request tới h12, rồi dump flow.

**Chuyện gì xảy ra "behind the scenes":** ping cần biết MAC của h12 trước →
chuỗi sự kiện là:

1. **ARP Request** (h1 hỏi "ai là 10.0.0.12?") — cũng bị table-miss! Đi lên
   POX, POX **flood** ra mọi cổng (chưa ai học được MAC của h12 ở đâu).
2. **ARP Reply** từ h12 quay về — đi qua 3 switch, mỗi switch lần đầu lại
   PACKET_IN. POX học được: "h12 ở phía sau s3, s2, s1" và cài rule ARP.
3. Bây giờ mới gửi được **ICMP Echo Request** — đi qua 3 switch, mỗi switch
   table-miss lần đầu → PACKET_IN → POX cài rule ICMP chiều đi.
4. **ICMP Echo Reply** quay về — chiều ngược lại, 3 switch lại table-miss →
   6 PACKET_IN/6 FLOW_MOD cho cặp này.

**Output kỳ vọng (đọc từ `first_ping.txt` và `first_ping-s2.flows.txt`):**

- `first_ping.txt`: `1 packets transmitted, 1 received, 0% packet loss`,
  RTT **~32 ms** (WSL) — chậm nhất trong cả thí nghiệm.
- Flow dump của s2 xuất hiện **3 rule mới**: ARP reply (in 6 → out 5),
  ICMP request (in 5 → out 6), ICMP reply (in 6 → out 5), mỗi rule có
  `n_packets=1`.

**Ý nghĩa:** đây là stage **đắt nhất** — trả giá bằng delay để "giáo dục" cả
3 switch. Mọi stage sau chỉ tồn tại để chứng minh: sự giáo dục này **có hiệu
lực** và **có hạn**.

### Stage 2 — `next_ping`: đường đã có, đi nhanh thôi

```
ping('next_ping', 5, '0.2')   # 5 gói, cách nhau 0,2 giây
```

**Làm gì:** h1 ping h12 **5 lần nữa**, cách nhau 200 ms, rồi dump flow.

**Output kỳ vọng:**

- `next_ping.txt`: 5/5 nhận, RTT trung bình **~0,37 ms** — nhanh hơn lần đầu
  **gấp ~85 lần**.
- `next_ping-*.flows.txt`: **không rule mới nào** — đúng bộ rule cũ của
  `first_ping`, nhưng bộ đếm tăng: rule ICMP h1→h12 trên mỗi switch nhảy từ
  `n_packets=1` lên **`n_packets=4`**.
- `control.pcap` trong khoảng thời gian này: **không một bản tin nào** cho
  cặp h1–h12 (kiểm chứng ở Mục 6.2 của [HUONG_DAN_CHAY_LAI_DEMO.md](HUONG_DAN_CHAY_LAI_DEMO.md)).

**Ý nghĩa — trái tim của thí nghiệm:** đây là bằng chứng trực tiếp cho hai
lời hứa của SDN: (1) controller chỉ bị làm phiền khi switch thực sự không
biết; (2) data plane chạy độc lập với control plane, và nhanh hơn hàng chục
lần.

> **Sao 5 gói mà bộ đếm chỉ lên 4, không phải 6?** Tổng cộng đã có 6 request
> (1 + 5). OVS đồng bộ bộ đếm từ datapath nội bộ lên rule OpenFlow qua tiến
> trình nền (`revalidator`) — dump ngay sau ping có thể "lệch nhịp" 2 gói
> cuối. PCAP tại liên kết s1–s2 cho thấy đủ **6 cặp** ICMP đi qua — nghĩa là
> không mất gói nào, chỉ là snapshot `dump-flows` (bản văn bản, không phải ảnh
PNG) chưa kịp cập nhật. Điểm này được ghi rõ
> trong báo cáo như một **giới hạn của phép đo**, không phải lỗi mạng.

### Stage 3 — `idle_wait`: chờ rule chết

```
mark('idle_wait_start'); time.sleep(12); dump('after_idle'); mark('idle_wait_end')
```

**Làm gì:** **không làm gì cả trong 12 giây** (> 10 s = `idle_timeout`), rồi
dump flow.

**Output kỳ vọng — `after_idle-s2.flows.txt`:** các rule ICMP h1↔h12
**biến mất**. Còn lại chủ yếu rule ARP (và rule của các cặp khác nếu pingall
chưa diễn ra — không, pingall diễn ra sau, nên còn đúng rule ARP của cặp
h1–h12, với `idle_age=7`).

**Ý nghĩa:** chứng minh flow entry **không phải vĩnh viễn**. Controller không
cần "gọi dạo" để dọn dẹp — switch tự xoá rule hết hạn. Đây là cơ chế giữ
bảng flow không phình vô hạn trong mạng thật, nơi có hàng triệu flow thoáng qua.

### Stage 4 — `after_timeout_ping`: đặt đồng hồ về zero... không, là chạy lại từ đầu

```
ping('after_timeout_ping', 1)
```

**Làm gì:** ping lại 1 gói sau khi rule đã chết, rồi dump flow.

**Output kỳ vọng:**

- RTT **~27 ms** — chậm lại gần bằng lần đầu, nhưng **hơi nhanh hơn một chút**.
- Flow dump: rule ICMP h1↔h12 **xuất hiện lại** với `n_packets=1`,
  `duration` nhỏ (vừa cài xong). Rule ARP **không** được cài lại — vẫn là rule
  cũ với `idle_age=7`, vì nó chưa hết hạn (12 s < 30 s hard timeout và nó vẫn
  được khớp trong lúc chờ).

**Ý nghĩa — cú "xác nhận chiều ngược":** stage 1 cho thấy rule được tạo khi
chưa có; stage này cho thấy rule hết hạn thì **mạng quay về đúng trạng thái
đầu** — phải trả giá vòng lên controller một lần nữa. Nhưng chú ý sự khác
nhỏ: chỉ chậm ~27 ms chứ không phải ~32 ms, vì **bảng ARP của host vẫn còn**
(h12 vẫn biết MAC h1) nên chỉ cần cài lại rule ICMP, không cần cả ván ARP.

### Stage 5 — `pingall`: mạng cào phẳng toàn bộ

```
mark('pingall_start'); loss = net.pingAll(timeout='2'); mark('completed')
```

**Làm gì:** Mininet bắt **mọi host ping mọi host còn lại** — 12 × 11 = 132
chiều gửi. Rồi ghi `status: completed`.

**Output kỳ vọng:**

```
Pingall: {"loss_percent": 0.0, "lost": 0, "received": 132, "sent": 132}
```

**Ý nghĩa — bài kiểm tra tổng:** các stage trước chỉ tập trung cặp h1–h12.
Pingall chứng minh controller **scale được**: nó phải xử lý PACKET_IN từ
12 host × nhiều switch, học bảng MAC cho toàn mạng, và không rơi gói nào.
Đây cũng là lý do `control.pcap` có tới ~1042 PACKET_IN — vì pingall tạo ra
hàng trăm lần table-miss (xem Mục 6.2).

---

## 6. Đọc output: mỗi file nói lên điều gì?

Thư mục `results/<timestamp>/` có các nhóm file sau. **Quy tắc đọc:** file
nào có tiền tố stage (`baseline-`, `first_ping-`...) là **snapshot văn bản
tại thời
điểm đó**; file không có tiền tố là **băng ghi âm suốt thí nghiệm**.

### 6.1. `summary.json` — bản tường trình tổng

Ba phần, đều do `topology_sdn.py` ghi:

- **`stages`** — danh sách mốc thời gian (epoch + UTC). Đây là "khung cảnh
  quay phim": dùng để **lọc PCAP theo khoảng thời gian**. Ví dụ muốn xem
  bản tin OpenFlow của lượt ping đầu, lấy epoch của `first_ping_start` và
  `first_ping_end`, đặt vào điều kiện `frame.time_epoch` của tshark.
- **`flows`** — với mỗi stage × mỗi switch, số `n_packets` của rule ICMP
  h1→h12. Là con số để lập bảng "bộ đếm theo stage" mà không phải đọc
  file text thô.
- **`pings`** — sent/received từng lượt ping. Kỳ vọng: mọi lượt đều
  `received == sent` và pingall 132/132.

Lệnh in ra cho dễ đọc: `python3 stages.py "$RUN/summary.json"`.

### 6.2. `control.pcap` — băng ghi kênh điều khiển

Đây là file **quan trọng nhất** — bằng chứng mọi tương tác switch ↔ POX.
Đọc bằng tshark (hoặc Wireshark GUI). Ba câu hỏi tiêu biểu:

**"Mỗi switch nói gì khi mới cắm vào?"** — lọc `openflow_1_0.type==0` (HELLO)
và `type==6` (FEATURES_REPLY). FEATURES_REPLY cho biết DPID và năng lực —
đây là lúc controller biết switch nào là switch nào. Trong PCAP, xác nhận
qua DPID, **không** qua thứ tự frame (thứ tự kết nối ngẫu nhiên).

**"Với cặp h1–h12, controller bị làm phiền bao nhiêu lần?"** — lọc theo
khoảng epoch của từng stage + `ip.addr==10.0.0.1 && ip.addr==10.0.0.12`:

| Stage | PACKET_IN | FLOW_MOD | PACKET_OUT |
|---|---|---|---|
| first_ping | 6 | 6 | 6 |
| next_ping | 0 | 0 | 0 |
| after_timeout_ping | 6 | 6 | 6 |

Bảng này là **bản tóm tắt toàn bộ thí nghiệm** — 3 dòng nói đủ cả vòng đời
flow (đọc kỹ ở Mục 7).

**"Một frame có phải một bản tin không?"** — KHÔNG. Đây là bẫy phổ biến nhất.
Một frame TCP mang nhiều bản tin OpenFlow nối tiếp nhau. Thấy tshark in
`14,18,13` nghĩa là frame đó chứa FLOW_MOD(14) + BARRIER_REQUEST(18) +
PACKET_OUT(13). POX gộp thế vì khi OVS không buffer gói (`buffer_id=0xffffffff`)
phải gửi PACKET_OUT kèm nguyên gói, và gói ấy phải được xử lý **sau khi**
rule cài xong — POX gửi cả ba cùng lúc trong một TCP segment. **Đếm bản tin
phải đếm theo loại, không đếm theo frame.**

### 6.3. `data.pcap` — băng ghi kênh dữ liệu

Bắt tại **liên kết s1–s2** — tức là gói phải qua s2 (cặp h1–h12 đều đi ngang
qua đây). 4 frame đầu là "vở kịch mở màn" kinh điển:

| Frame | Loại | Nội dung |
|---|---|---|
| 1 | ARP request | h1 hỏi broadcast: "ai là 10.0.0.12?" |
| 2 | ARP reply | h12 đáp MAC `02:00:00:00:00:0c` |
| 3 | ICMP type 8 | Echo Request h1→h12 |
| 4 | ICMP type 0 | Echo Reply h12→h1 |

File này dùng để **kiểm chứng chéo** bộ đếm flow: nếu rule nói `n_packets=4`
mà PCAP thấy đủ 6 cặp request đi qua → chênh lệch do nhịp đồng bộ OVS,
không phải mất gói. Cũng là nguồn đo thời gian "thật" (khoảng cách giữa
frame request và reply).

### 6.4. `*.flows.txt` — snapshot bảng flow theo stage (bản văn bản của `dump-flows`)

Cấu trúc tên: `<stage>-<switch>.flows.txt`. Mỗi dòng một rule. Đọc một dòng
mẫu (`first_ping-s2.flows.txt`, rule ICMP chiều đi):

```
cookie=0x0, duration=0.019s, table=0, n_packets=1, n_bytes=98,
idle_timeout=10, hard_timeout=30, idle_age=0, priority=65535,
icmp, in_port=5, dl_src=02:00:00:00:00:01, dl_dst=02:00:00:00:00:0c,
nw_src=10.0.0.1, nw_dst=10.0.0.12, icmp_type=8, icmp_code=0
actions=output:6
```

Đọc như đọc một **biên bản tuỳ thân của một dòng gói**:

| Trường | Nghĩa |
|---|---|
| `n_packets` / `n_bytes` | đã khớp bao nhiêu gói / byte — thước đo rule "làm việc giùm controller" |
| `idle_age` | bao nhiêu giây từ lần khớp gần nhất — đồng hồ đếm ngược tới idle timeout |
| `in_port=5` | gói đi vào cổng nào (5 = phía s1) |
| `nw_src` / `nw_dst` | IP nguồn/đích — khớp chính xác cặp h1→h12 |
| `icmp_type=8` | chỉ khớp Echo Request (type 0 = Echo Reply là rule khác) |
| `actions=output:6` | đẩy ra cổng 6 (phía s3) — đúng đường tới h12 |

Đối chiếu với sơ đồ topo: **s2 cổng 5 nối s1, cổng 6 nối s3** → gói từ h1
(cùng phía s1) đi vào cổng 5 và ra cổng 6. Rule "khớp đúng cấu trúc mạng".

### 6.5. `<tên-ping>.txt` — log ping thô

Là nguyên văn output của lệnh `ping` tại h1: RTT từng gói, min/avg/max,
số gói gửi/nhận. Đây là nguồn số liệu RTT cho Bảng "Kết quả ping".

### 6.6. Log phụ

- `pox.log` — log DEBUG của controller: từng PACKET_IN nhận được, từng rule
  cài. Đọc khi PCAP chưa đủ hoặc muốn xem logic POX.
- `mininet.log` — stdout của script Mininet (mỗi `STAGE: ...` in ra đây).
- `environment.json` — phiên bản Ubuntu/Mininet/OVS/Python/POX commit.
  Muốn tái lập thí nghiệm ở nơi khác khớp kết quả, phải bắt đầu từ file này.

---

## 7. Bảng liên kết số liệu giữa các stage

Đây là mục "ghép everything together". Mỗi cột một stage, mỗi dòng một góc
nhìn — và bạn sẽ thấy **một câu chuyện duy nhất** kể bằng năm ngôn ngữ khác
nhau (RTT, rule, bộ đếm, bản tin điều khiển, PCAP).

| Đại lượng | baseline | first_ping | next_ping | after_idle | after_timeout_ping |
|---|---|---|---|---|---|
| **Rule ICMP h1↔h12 trên 3 switch** | không có | 6 rule mới (2 chiều × 3 switch) | giữ nguyên | **biến mất** (idle 10s < 12s chờ) | có lại 6 rule mới |
| **`n_packets` rule ICMP h1→h12** | — | 1 | **4** (đồng bộ lệch, PCAP thấy đủ 6) | — (rule không còn) | 1 |
| **Rule ARP h1↔h12** | không có | cài mới | giữ nguyên | **còn** (chưa hết hạn) | giữ nguyên, `idle_age=7` |
| **RTT (WSL)** | — | ~32 ms | ~0,37 ms | — | ~27 ms |
| **PACKET_IN / FLOW_MOD cho cặp này** | — | 6 / 6 | **0 / 0** | — | 6 / 6 |
| **Trạng thái "trí nhớ" của mạng** | mất trí hoàn toàn | đã học đủ | đã học đủ | **quên phần ICMP**, nhớ phần ARP | đã học lại ICMP |

Đọc bảng theo hàng:

- **Hàng RTT** kể chuyện "đắt—rẻ—đắt": trả giá một lần, rẻ nhiều lần, chết
  cache thì đắt lại (nhưng rẻ hơn chút vì ARP còn sống).
- **Hàng PACKET_IN** kể chuyện **cùng câu chuyện bằng ngôn ngữ của control
  plane**: 6 → 0 → 6 khớp tuyệt đối với RTT chậm → nhanh → chậm. Hai độc lập
  cùng cho một kết luận — đó là lúc bằng chứng vững nhất.
- **Hàng rule** kể chuyện **vòng đời**: sinh (first_ping) → làm việc
  (next_ping) → chết vì im lặng (idle_wait) → tái sinh (after_timeout_ping).
  Rule ARP sống sót vì còn được khớp — minh hoạ rằng idle timeout đo theo
  **từng rule**, không phải theo toàn mạng.

Vì sao luôn là **6 PACKET_IN cho 1 cặp Echo?** Một Echo Request đi qua
s1 → s2 → s3: 3 lần table-miss, 3 PACKET_IN. Echo Reply đi ngược lại qua
s3 → s2 → s1: 3 lần nữa. Tổng 3 + 3 = 6. Con số này **không đổi** dù RTT
đổi — nó chỉ phụ thuộc topo (số switch trên đường đi), và đó là lý do nó
là đại lượng tốt để đối chiếu giữa hai lần chạy khác môi trường.

---

## 8. Ba bài học rút ra từ thí nghiệm

### 8.1. Cache của SDN có hiệu lực thật — nhưng có hạn

Flow entry chính là **cache của data plane**. Lợi ích: gói sau không cần
controller — RTT giảm ~85 lần. Cái giá: cache phải có cơ chế hết hạn, nếu
không bảng flow phình và chứa rule chết. Thí nghiệm cho thấy cả hai mặt
bằng đo lường, không phải bằng lý thuyết.

### 8.2. Đếm bản tin OpenFlow phải đếm theo loại, không theo frame

Một TCP segment có thể chứa nhiều bản tin (FLOW_MOD + BARRIER + PACKET_OUT
trong cùng frame). Ai đếm "mỗi frame là một lệnh" sẽ ra số sai và giải thích
sai. Đây là kỹ năng đọc PCAP bắt buộc khi làm việc với OpenFlow thực tế.

### 8.3. Mỗi đại lượng đo có "điểm quan sát" riêng — đừng trộn lẫn

RTT đo ở host h1 khác với khoảng thời gian đo được ở liên kết s1–s2 (một cái
tính cả chiều về + xử lý controller, một cái chỉ đo chiều đi giữa đường).
Bộ đếm rule của OVS có thể "lệch nhịp" với PCAP vì đồng bộ nền. Không có gì
sai cả — chỉ là **các điểm quan sát khác nhau của cùng một sự kiện**. Việc
của người phân tích là biết từng số liệu đo ở đâu, rồi mới đối chiếu.

---

## Phụ lục: thời gian biểu tóm tắt (~15 giây tổng cộng)

| Giai đoạn | Thời lượng | Việc thật sự đang xảy ra |
|---|---|---|
| Bắt tay switch ↔ POX | ~0,3 s | 3 switch gửi HELLO, nhận FEATURES_REPLY, chờ rule |
| first_ping | ~0,07 s | ARP × 2 chiều + ICMP × 2 chiều, mỗi cái đều table-miss → controller |
| next_ping | ~0,84 s | 5 ping, **không** động tới controller |
| idle_wait | 12 s | Chờ — idle timeout 10s "giết" 6 rule ICMP |
| after_timeout_ping | ~0,08 s | Ping lại — 6 rule ICMP được cài lại qua controller |
| pingall | ~2,9 s | 132 chiều ping, controller xử lý hàng trăm table-miss mới |

---

*Tài liệu này bổ sung cho [HUONG_DAN_CHAY_LAI_DEMO.md](HUONG_DAN_CHAY_LAI_DEMO.md)
(hướng dẫn thao tác) và báo cáo [latex/main.pdf](latex/main.pdf) (số liệu gốc).
Tài liệu này giải thích **nguyên lý**; hai tài liệu kia chỉ **cách làm** và
**con số cụ thể**.*
