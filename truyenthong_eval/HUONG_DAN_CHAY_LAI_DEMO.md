# Hướng dẫn chạy lại demo OpenFlow 1.0 + POX (theo WSL) và đối chiếu bằng chứng

Tài liệu này dẫn từng bước, **tất cả lệnh đều copy–paste được**. Toàn bộ môi trường
thí nghiệm chạy trong **WSL2 (Ubuntu 22.04)**; Windows chỉ dùng để mở Wireshark
GUI và đọc file `main.pdf` của báo cáo.

Mục tiêu:

1. **Chạy lại** thí nghiệm (Mininet 12 host + 3 switch + POX controller).
2. **Phân tích** file PCAP bằng `tshark` ngay trong WSL.
3. **Mở Wireshark GUI** trên Windows để chụp ảnh minh hoạ.
4. **Đối chiếu** từng số liệu với báo cáo [latex/main.pdf](latex/main.pdf).

> **Hai lần chạy đã có sẵn trong repo**
>
> | Thư mục kết quả | Môi trường | Vai trò |
> |---|---|---|
> | `results/20261218-101151-157387/` | Ubuntu 20.04, Mininet 2.2.2, OVS 2.13.8 (kernel module) | **Lần chạy gốc của báo cáo** — mọi số liệu trích dẫn trong `main.pdf` lấy từ đây |
> | `results/20261219-231836-106941/` | WSL Ubuntu 22.04, Mininet 2.3.0, OVS 2.17.12 (user space) | **Lần chạy trên WSL, đã kiểm chứng** — tài liệu này dùng làm số liệu tham chiếu |
>
> Số frame, RTT và số bản tin điều khiển **không giống nhau** giữa hai lần chạy —
> đó là bình thường. Thứ **phải** giống là: cấu trúc bản tin, thứ tự loại bản tin,
> giá trị DPID, hành động `output:X`, và xu hướng bộ đếm `1 → 4 → hết hạn → 1`.

---

## Mục lục

| Mục | Nội dung | Cần môi trường |
|---|---|---|
| [0](#mục-0-chuẩn-bị-wsl) | Chuẩn bị WSL + cài gói | Mới |
| [1](#mục-1-chạy-thí-nghiệm) | Chạy thí nghiệm, lấy kết quả | Mới |
| [2](#mục-2-đọc-kết-quả-dòng-lệnh) | Đọc `summary.json`, log ping, dump flow | Chỉ cần kết quả |
| [3](#mục-3-phân-tích-pcap-với-tshark) | Lọc PCAP bằng `tshark` | Chỉ cần kết quả |
| [4](#mục-4-mở-wireshark-gui-trên-windows) | Mở GUI, chụp ảnh | Chỉ cần kết quả |
| [5](#mục-5-đối-chiếu-từng-bảng-trong-báo-cáo) | Đối chiếu với `main.pdf` | Chỉ cần kết quả |
| [6](#mục-6-xử-lý-sự-cố) | Xử lý sự cố | — |

**Bạn đang ở bước nào?**

- Đã có sẵn thư mục kết quả và chỉ muốn hiểu/đối chiếu → **Mục 2**.
- Muốn chạy lại thí nghiệm từ đầu → **Mục 0** → **Mục 1**.
- Muốn chụp ảnh Wireshark → **Mục 4**.

---

## Mục 0. Chuẩn bị WSL

### 0.1. Kiểm tra WSL đã có

Mở **Windows Terminal** (PowerShell) và gõ:

```powershell
wsl -l -v
```

Kỳ vọng — dòng `Ubuntu-22.04` có `Running` hoặc `Stopped` và phiên bản `2`:

```
  NAME            STATE           VERSION
* Ubuntu-22.04    Running         2
```

Nếu chưa có Ubuntu 22.04:

```powershell
wsl --install -d Ubuntu-22.04
```

> Bắt buộc **WSL2** (Version = 2). WSL1 không có systemd và không tạo được
> network namespace cho Mininet.

### 0.2. Biến môi trường dùng chung

Mọi lệnh sau đây dùng hai biến:

- `WSL` — cách gọi WSL từ PowerShell, chạy bằng quyền root (không cần mật khẩu).
- `LAB` — đường dẫn tới thư mục dự án **trong WSL** (nằm trên ổ `/mnt/c`).

Trong **PowerShell**, đặt biến cho cả phiên làm việc:

```powershell
$env:WSL = "wsl -d Ubuntu-22.04 -u root -e bash -lc"
$env:LAB = "/mnt/c/Users/Khang/Documents/..UET/5. Master/ELT 7113 - Truyen thong va mang may tinh nang cao/truyenthong_eval"
```

Kiểm tra biến đã đúng:

```powershell
$env:WSL "ls '$env:LAB' | head -5"
```

Kỳ vọng in ra danh sách file trong thư mục dự án (`latex`, `results`, `pox`, ...).
Nếu `$env:WSL` không chạy, bạn đang ở **cmd.exe** — hãy mở **Windows Terminal →
PowerShell**.

> **Vì sao dùng `-u root`?** User mặc định của WSL (`ussim`) cần mật khẩu cho
> `sudo`, và `sudo -n` sẽ báo *"a password is required"*. Chạy thẳng bằng
> `-u root` là cách nhanh và không vướng mật khẩu.
>
> **Vì sao `-e bash -lc`?** `-e` chạy lệnh, `-l` đăng nhập (nạp `/etc/profile`),
> `-c` truyền chuỗi lệnh. Cần cả ba để `PATH` và biến môi trường của root đầy đủ.

### 0.3. Cài các gói cần thiết

Trong **PowerShell** (lệnh dài, copy nguyên khối):

```powershell
$env:WSL "apt-get update -qq && apt-get install -y -qq mininet openvswitch-switch tcpdump wireshark tshark git python3 python3-pip && echo INSTALL_DONE"
```

Kỳ vọng: chạy vài phút rồi in ra `INSTALL_DONE`.

> **Không cần `python2`.** Mininet 2.3.0 của Ubuntu 22.04 chạy được trên
> Python 3, nên `run_simulation.py` tự chọn `/usr/bin/python3`. (Trên Ubuntu
> 20.04 với Mininet 2.2.2 mới cần cả Python 2.)

Kiểm tra phiên bản:

```powershell
$env:WSL "python3 --version; mn --version; ovs-vsctl --version | head -1; tshark --version | head -1"
```

Kỳ vọng:

```
Python 3.10.12
2.3.0
ovs-vsctl (Open vSwitch) 2.17.12
TShark (Wireshark) 3.6.2
```

### 0.4. Khởi động Open vSwitch

Trong WSL, gói `openvswitch-switch` có systemd unit nhưng unit **không đăng ký
được** (`systemctl is-active openvswitch-vswitchd` → `inactive`). Hãy dùng script
`ovs-ctl` chính thức của gói — lệnh này **idempotent**, chạy lại nhiều lần cũng
không sao:

```powershell
$env:WSL "/usr/share/openvswitch/scripts/ovs-ctl start --system-id=random"
```

Kỳ vọng (nếu OVS đã chạy sẽ báo *"already running"* — vẫn ổn):

```
ovsdb-server is already running
ovs-vswitchd is already running
Enabling remote OVSDB managers
```

Kiểm tra OVS đã sống:

```powershell
$env:WSL "ovs-vsctl show"
```

Kỳ vọng: in ra bảng `Open_vSwitch`, **không** có dòng lỗi. Nếu có lỗi
`could not connect`, xem Mục 6.

> **Làm sao biết OVS dùng user-space datapath (`netdev`)?** WSL không nạp được
> kernel module OVS, nên OVS phải chạy datapath trong user space. Kiểm tra:
>
> ```powershell
> $env:WSL "ovs-vsctl list-br"
> ```
>
> Kết quả rỗng là đúng (chưa có bridge nào). Khi thí nghiệm chạy, Mininet tự tạo
> bridge với `datapath_type=netdev`. Bạn **không** cần cấu hình gì thêm.

### 0.5. Đưa mã nguồn vào WSL

Mã nguồn nên nằm trong hệ thống file Linux (`/opt/lab`) thay vì `/mnt/c/...`
vì Mininet cần tạo network namespace và hiệu năng trên ổ đĩa Windows rất chậm.

```powershell
$env:WSL "mkdir -p /opt/lab && cp -r '$env:LAB/pox' '$env:LAB/run_simulation.py' '$env:LAB/topology_sdn.py' '$env:LAB/stages.py' /opt/lab/ && git -C /opt/lab/pox checkout --quiet 5f82461e01f8822bd7336603b361bff4ffbd2380 && git -C /opt/lab/pox rev-parse HEAD"
```

Kỳ vọng — dòng cuối là commit POX:

```
5f82461e01f8822bd7336603b361bff4ffbd2380
```

> **Nếu bạn chưa có thư mục `pox/`** (đã `.gitignore` nên `git clone` sẽ không có
> sẵn), clone trực tiếp trong WSL:
>
> ```powershell
> $env:WSL "git clone https://github.com/noxrepo/pox.git /opt/lab/pox && git -C /opt/lab/pox checkout --quiet 5f82461e01f8822bd7336603b361bff4ffbd2380"
> ```
>
> POX thuộc về [noxrepo](https://github.com/noxrepo/pox), giấy phép Apache 2.0.

### 0.6. Kiểm tra điều kiện trước khi chạy

```powershell
$env:WSL "cd /opt/lab && python3 run_simulation.py --check"
```

Kỳ vọng:

```
Mininet interpreter: /usr/bin/python3
Prerequisites OK. Running the experiment requires sudo.
```

`--check` xác nhận: có interpreter import được Mininet, đủ `ovs-vsctl` /
`ovs-ofctl` / `tcpdump` / `ping`, có `pox/pox.py`, cổng 6633 chưa bị chiếm, và
**không** có interface `s1`/`s2`/`s3` nào đang tồn tại.

> Nếu báo `Existing lab uses s1, s2, s3` → đang có lab Mininet khác chạy. Vào CLI
> lab đó và gõ `exit` để dừng (script **cố tình không tự xoá** mạng của người
> khác).
>
> Nếu báo cổng 6633 bị chiếm:
>
> ```powershell
> $env:WSL "ss -lptn 'sport = :6633'"
> ```

---

## Mục 1. Chạy thí nghiệm

### 1.1. Lệnh chạy

```powershell
$env:WSL "cd /opt/lab && python3 run_simulation.py"
```

Script tự động:

1. Ghi `environment.json` (phiên bản OS, Mininet, OVS, Python, commit POX).
2. Bật `tcpdump` trên `lo`, lọc `tcp port 6633` → `control.pcap`.
3. Khởi động POX: `pox.py log.level --DEBUG openflow.of_01 --address=127.0.0.1
   --port=6633 forwarding.l2_learning` → `pox.log`.
4. Chạy `topology_sdn.py` dựng mạng 12 host / 3 switch và làm thí nghiệm →
   `mininet.log` + dữ liệu.
5. Tự dừng mạng và các tiến trình con khi kết thúc.

Kết quả in ra màn hình:

```
Mininet interpreter: /usr/bin/python3
Evidence directory: /opt/lab/results/20261219-231836-106941
Pingall: {"loss_percent": 0.0, "lost": 0, "received": 132, "sent": 132}
Finished. PCAPs, flow dumps, timestamps and logs: /opt/lab/results/20261219-231836-106941
```

**Số thư mục kết quả có dấu timestamp** — mỗi lần chạy tạo một thư mục riêng,
không ghi đè lần cũ.

> **Nếu `ovs-vswitchd` chết giữa chừng** (hay xảy ra sau khi WSL sleep):
> chạy lại `ovs-ctl start` ở Mục 0.4 rồi chạy lại lệnh trên.

### 1.2. Các tệp sinh ra

```
results/<timestamp>/
├── environment.json              # phiên bản môi trường
├── control.pcap                  # bắt trên lo, lọc tcp port 6633
├── data.pcap                     # bắt trên s1-eth5, lọc arp or icmp
├── summary.json                  # mốc thời gian, kết quả ping, bộ đếm theo giai đoạn
├── pox.log  mininet.log  control-capture.log  data-capture.log
├── baseline-{s1,s2,s3}.flows.txt           # dump flow trước mọi lượt ping
├── first_ping-{s1,s2,s3}.flows.txt         # dump ngay sau lượt ping đầu
├── next_ping-{s1,s2,s3}.flows.txt          # dump sau năm ping tiếp
├── after_idle-{s1,s2,s3}.flows.txt         # dump sau 12 giây chờ
├── after_timeout_ping-{s1,s2,s3}.flows.txt # dump sau lượt ping lại
├── first_ping.txt  next_ping.txt  after_timeout_ping.txt
└── {s1,s2,s3}-ports.txt                     # danh sách cổng của từng switch
```

### 1.3. Lấy kết quả về Windows

Để mở bằng Wireshark GUI trên Windows, copy thư mục kết quả sang `/mnt/c`:

```powershell
$env:WSL "cp -r /opt/lab/results/<TIMESTAMP> '$env:LAB/results/'"
```

Thay `<TIMESTAMP>` bằng thư mục script vừa in ra, ví dụ:

```powershell
$env:WSL "cp -r /opt/lab/results/20261219-231836-106941 '$env:LAB/results/'"
```

Kiểm tra trên Windows:

```powershell
Get-ChildItem "$env:LAB\results"
```

> **Hoặc dùng script có sẵn** `lab.sh` để làm gọn Mục 0.4 → 1.3:
>
> ```powershell
> $env:WSL "bash '$env:LAB/lab.sh' run"
> $env:WSL "bash '$env:LAB/lab.sh' fetch"
> ```

### 1.4. Thời gian chạy

Toàn bộ kịch bản mất khoảng **15 giây**:

| Giai đoạn | Thời lượng |
|---|---|
| Bắt tay switch ↔ POX | ~0,3 s |
| Ping đầu (1 gói) | ~0,07 s |
| Năm ping tiếp | ~0,84 s |
| Chờ hết idle timeout | 12 s |
| Ping lại sau timeout | ~0,08 s |
| Pingall 132 cặp | ~2,9 s |

Có giới hạn 10 phút; nếu vượt, script dừng và báo lỗi.

---

## Mục 2. Đọc kết quả dòng lệnh

> **Mục 2–5 không cần chạy lại thí nghiệm.** Chỉ cần có sẵn thư mục kết quả.
> Bắt đầu bằng cách mở một terminal WSL riêng:
>
> Trong **Windows Terminal**, chọn tab **Ubuntu-22.04** (không phải PowerShell).
> Bạn sẽ ở trong bash của WSL. Kiểm tra:
>
> ```bash
> cd "/mnt/c/Users/Khang/Documents/..UET/5. Master/ELT 7113 - Truyen thong va mang may tinh nang cao/truyenthong_eval"
> export RUN=results/20261219-231836-106941
> ls "$RUN"/control.pcap "$RUN"/data.pcap "$RUN"/summary.json
> ```
>
> Từ đây trở đi, mọi lệnh viết cho **bash trong WSL** (không cần `$env:WSL`).
> Nếu bạn vẫn muốn chạy từ PowerShell, bọc mỗi lệnh:
> `$env:WSL "cd '$env:LAB' && <lệnh>"`.

Trong tài liệu này, `RUN` trỏ tới **lần chạy trên WSL**
(`20261219-231836-106941`). Đổi sang lần chạy gốc chỉ cần:

```bash
export RUN=results/20261218-101151-157387
```

### 2.1. `summary.json` — bảng tổng quan

```bash
python3 -m json.tool "$RUN/summary.json" | head -40
```

Các trường quan trọng:

| Trường | Kỳ vọng (WSL) |
|---|---|
| `status` | `"completed"` |
| `pingall` | `{"sent": 132, "received": 132, "lost": 0, "loss_percent": 0.0}` |
| `pings.first_ping` | `{"sent": 1, "received": 1}` |
| `pings.next_ping` | `{"sent": 5, "received": 5}` |
| `pings.after_timeout_ping` | `{"sent": 1, "received": 1}` |
| `stages` | 11 mốc thời gian (baseline → completed) |

**Đọc `stages` như thế nào?** Mốc `baseline` là thời điểm bắt đầu đo, các mốc
`*_start` / `*_end` là ranh giới từng lượt ping. Mốc `idle_wait_start` →
`idle_wait_end` là khoảng chờ 12 giây — đây là mốc để biết **flow ICMP đã hết
hạn** vì `idle_timeout=10` giây.

Xem toàn bộ mốc thời gian (cột giữa là **epoch** — dùng để lọc PCAP ở Mục 3.4):

```bash
python3 stages.py "$RUN/summary.json"
```

Kỳ vọng (lần chạy WSL):

```
baseline                 1797697121.957006  2026-12-19T16:18:41.957038Z
first_ping_start         1797697122.017520  2026-12-19T16:18:42.017523Z
first_ping_end           1797697122.082560  2026-12-19T16:18:42.082563Z
next_ping_start          1797697122.082902  2026-12-19T16:18:42.082903Z
next_ping_end            1797697122.921562  2026-12-19T16:18:42.921566Z
idle_wait_start          1797697122.922051  2026-12-19T16:18:42.922051Z
idle_wait_end            1797697134.479170  2026-12-19T16:18:54.479178Z
after_timeout_ping_start 1797697134.480431  2026-12-19T16:18:54.480441Z
after_timeout_ping_end   1797697134.553395  2026-12-19T16:18:54.553399Z
pingall_start            1797697134.554186  2026-12-19T16:18:54.554191Z
completed                1797697137.496391  2026-12-19T16:18:57.496395Z
```

### 2.2. Log ping — RTT

```bash
cat "$RUN"/first_ping.txt "$RUN"/next_ping.txt "$RUN"/after_timeout_ping.txt
```

| Lượt | RTT trung bình (WSL) | RTT lần chạy gốc | Ghi chú |
|---|---|---|---|
| Ping đầu | **31,982 ms** | 11,819 ms | Chậm: gói đầu phải đi lên controller hai lần (ARP + ICMP) |
| Năm ping tiếp | **0,371 ms** | 0,169 ms | Nhanh: switch dùng flow đã có, không cần controller |
| Ping sau timeout | **27,213 ms** | 9,165 ms | Chậm lại: flow đã hết hạn, phải cài lại |

> **Vì sao RTT ở WSL cao hơn gấp đôi?** OVS chạy **user space** (`netdev`)
> trong WSL nên xử lý gói chậm hơn OVS kernel module trên Ubuntu 20.04. Đây
> là khác biệt môi trường, **không** phải khác biệt về nguyên lý. Báo cáo dùng
> số liệu của lần chạy gốc.

**Vì sao lượt đầu chậm hơn 100 lần?** Ở lượt đầu, bảng flow còn trống
(`baseline-*.flows.txt` chỉ có `NXST_FLOW reply (xid=0x4):` — không có rule nào).
Mọi gói không khớp rule đều phải được gửi lên controller dưới dạng `PACKET_IN`,
POX xử lý rồi trả `FLOW_MOD` để cài rule. Từ lượt thứ hai trở đi, switch khớp
rule có sẵn và chuyển tiếp tại chỗ.

**Vì sao lượt sau timeout lại chậm (~27 ms) chứ không chậm hơn nữa?** Vì lượt
đầu còn phải xử lý cả ARP lẫn ICMP ở tầng controller, còn lượt này chỉ mất
công cài lại rule ICMP — bảng ARP đã có sẵn từ trước.

### 2.3. Dump bảng flow — bằng chứng quan trọng nhất

**Trước mọi lượt ping — bảng trống:**

```bash
cat "$RUN/baseline-s1.flows.txt"
```

Kỳ vọng:

```
NXST_FLOW reply (xid=0x4):
```

**Sau lượt ping đầu:**

```bash
cat "$RUN/first_ping-s2.flows.txt"
```

Kỳ vọng — ba rule mới (ARP reply, ICMP chiều đi, ICMP chiều về):

```
NXST_FLOW reply (xid=0x4):
 cookie=0x0, duration=0.022s, table=0, n_packets=1, n_bytes=42, idle_timeout=10, hard_timeout=30, idle_age=0, priority=65535,arp,in_port=6,...,arp_op=2 actions=output:5
 cookie=0x0, duration=0.019s, table=0, n_packets=1, n_bytes=98, idle_timeout=10, hard_timeout=30, idle_age=0, priority=65535,icmp,in_port=5,...,nw_src=10.0.0.1,nw_dst=10.0.0.12,...,icmp_type=8,icmp_code=0 actions=output:6
 cookie=0x0, duration=0.015s, table=0, n_packets=1, n_bytes=98, idle_timeout=10, hard_timeout=30, idle_age=0, priority=65535,icmp,in_port=6,...,nw_src=10.0.0.12,nw_dst=10.0.0.1,...,icmp_type=0,icmp_code=0 actions=output:5
```

**Đọc từng trường của một dòng dump:**

| Trường | Ý nghĩa | Vì sao quan trọng |
|---|---|---|
| `n_packets` | số gói đã khớp rule | Đo hiệu quả của flow |
| `n_bytes` | tổng byte đã khớp | ICMP = 98 byte (khớp `frame.len` trong PCAP) |
| `idle_timeout=10` | giây | Khớp cấu hình ứng dụng POX |
| `hard_timeout=30` | giây | Khớp cấu hình ứng dụng POX |
| `idle_age` | giây kể từ lần khớp gần nhất | Sau 12 s chờ, `idle_age=7` → rule đã hết hạn |
| `duration` | tuổi của rule | |
| `in_port` | cổng vào | Khớp với sơ đồ cổng trong báo cáo |
| `actions=output:X` | hành động | Chỉ ra cổng ra |
| `icmp_type=8` | Echo Request | `8` = request, `0` = reply |
| `nw_src` / `nw_dst` | IP nguồn/đích | 10.0.0.1 = h1, 10.0.0.12 = h12 |

**Các số đo ở s2 cần nhớ:**

```
s2: ARP reply  in_port=6 → output:5
s2: ICMP đi   in_port=5 → output:6
s2: ICMP về   in_port=6 → output:5
```

Đối chiếu với sơ đồ cổng trong báo cáo: **s2 cổng 5 nối với s1, cổng 6 nối với
s3**. Gói đi từ h1 (phía s1) đi vào s2 qua cổng 5 → đi ra cổng 6 về phía s3. Chiều
ngược thì ngược lại. Đây là bằng chứng trực tiếp cho Bảng "Cổng chiều đi".

**Sau 12 giây chờ:**

```bash
cat "$RUN/after_idle-s2.flows.txt"
```

Kỳ vọng — **không còn rule ICMP h1↔h12**, chỉ còn rule ARP:

```
... arp,in_port=6,...,arp_op=2 actions=output:5
... arp,in_port=5,...,arp_op=1 actions=output:6
```

Điểm cần hiểu đúng: **chỉ flow ICMP khảo sát hết hạn**, không phải toàn bộ bảng
flow rỗng và không phải mạng mất kết nối. Rule ARP vẫn còn vì trong 12 giây chờ
vẫn có ARP phát sinh (bảng ARP của các host khác).

**Sau lượt ping lại:**

```bash
cat "$RUN/after_timeout_ping-s2.flows.txt"
```

Kỳ vọng — có lại rule ICMP với `n_packets=1`, `duration` nhỏ (vừa được cài),
cùng rule ARP cũ với `idle_age=7` (tức rule ARP đã 7 giây không khớp gói nào).

**So sánh nhanh bộ đếm ICMP trên cả ba switch:**

```bash
for s in s1 s2 s3; do
  echo "== $s"
  grep -h 'icmp.*nw_src=10.0.0.1,nw_dst=10.0.0.12' "$RUN/first_ping-$s.flows.txt" \
    | grep -o 'n_packets=[0-9]*'
  grep -h 'icmp.*nw_src=10.0.0.1,nw_dst=10.0.0.12' "$RUN/next_ping-$s.flows.txt" \
    | grep -o 'n_packets=[0-9]*'
done
```

Kỳ vọng: `n_packets=1` (sau lượt đầu) rồi `n_packets=4` (sau năm ping) — **trên
cả ba switch**, giống hệt lần chạy gốc.

> **Vì sao là 4 mà không phải 5 hay 6?** Đây là điểm tinh tế nhất trong báo cáo
> và là nơi học sinh hay sai. Tổng số request gửi đi là 6 (1 lượt đầu + 5 lượt
> tiếp), nhưng bộ đếm chỉ lên 4. Lý do: OVS gán số liệu datapath vào rule
> OpenFlow qua luồng **revalidator**, chạy nền; dump ngay sau khi ping kết thúc
> có thể chưa phản ánh gói mới nhất. PCAP tại liên kết s1--s2 cho thấy **đủ sáu
> cặp ICMP**, nên **không có gói nào bị mất** — chênh lệch nằm ở thời điểm lấy
> số đếm, không phải ở việc mất gói. Báo cáo giữ nguyên số 4 và nêu rõ đây là
> giới hạn phép đo, chưa được kiểm chứng độc lập.

### 2.4. Cổng của switch

```bash
cat "$RUN/s2-ports.txt"
```

Cho biết ánh xạ cổng vật lý ↔ cổng OpenFlow của từng switch. Báo cáo dùng bảng
này làm "Bảng ánh xạ cổng".

Dòng đầu của tệp còn chứa DPID và năng lực của switch — tiện để đối chiếu với
FEATURES_REPLY trong PCAP:

```
OFPT_FEATURES_REPLY (xid=0x2): dpid:0000000000000002
n_tables:254, n_buffers:0
capabilities: FLOW_STATS TABLE_STATS PORT_STATS QUEUE_STATS ARP_MATCH_IP
```

`n_buffers:0` khớp trường `n_buffers` của frame FEATURES_REPLY trong
`control.pcap`. Tệp cổng cũng cho thấy ánh xạ cổng thật: s2 có
`1(s2-eth1)` … `4(s2-eth4)`, `5(s2-eth5)`, `6(s2-eth6)` — cổng 5 nối về s1,
cổng 6 nối về s3.

---

## Mục 3. Phân tích PCAP với tshark

`tshark` là bản dòng lệnh của Wireshark — dùng để lọc nhanh và lấy số liệu để
đối chiếu, rồi mới mở GUI để chụp ảnh.

> Trong WSL đã cài `tshark` 3.6.2 — dùng luôn bản này, không cần bản Windows.
> Các field dùng trong tài liệu (`openflow_1_0.type`, `openflow.version`,
> `openflow.datapath_id`, `openflow.n_buffers`, `openflow.reason`,
> `openflow.buffer_id`, `openflow.in_port`, `openflow.idle_timeout`,
> `openflow.hard_timeout`, `openflow.output_port`) đều có trong cả bản 3.6 lẫn
> bản 4.6.

### 3.1. Xem các field OpenFlow mà tshark biết

```bash
tshark -G fields | grep -i "openflow" | awk -F'\t' '{print $3}' | head -40
```

Danh sách đầy đủ:

```bash
tshark -G fields | grep -i "openflow"
```

> **Cảnh báo tên field.** Field loại bản tin là `openflow_1_0.type` (**không**
> phải `openflow.type`). Nếu gõ sai, tshark sẽ báo:
>
> ```
> tshark: "openflow.type" is not a valid protocol or protocol field.
> ```

### 3.2. Bắt tay: HELLO và FEATURES_REPLY

```bash
tshark -r "$RUN/control.pcap" -Y "openflow_1_0.type==0" \
    -T fields -e frame.number -e openflow.version
```

Kỳ vọng (lần chạy WSL):

```
22	0x01
25	0x01
27	0x01
```

**Ý nghĩa:** ba frame HELLO, tương ứng ba switch. `Version: 0x01` xác nhận
OpenFlow 1.0 — đúng phiên bản báo cáo mô tả.

```bash
tshark -r "$RUN/control.pcap" -Y "openflow_1_0.type==6" \
    -T fields -e frame.number -e openflow.datapath_id -e openflow.n_buffers
```

Kỳ vọng:

```
32	0x0000000000000001	0
37	0x0000000000000003	0
42	0x0000000000000002	0
```

**Đối chiếu với báo cáo:**

| Frame (WSL) | Frame (gốc) | DPID | Switch |
|---|---|---|---|
| 32 | 35 | `0x0000000000000001` | s1 |
| 37 | 40 | `0x0000000000000003` | s3 |
| 42 | 44 | `0x0000000000000002` | s2 |

DPID được cấu hình trong `topology_sdn.py`:
`self.addSwitch('s%d' % n, dpid='%016x' % n)` → s1 = `...01`, s2 = `...02`,
s3 = `...03`.

> **Cảnh báo quan trọng:** thứ tự **frame** (32 → 37 → 42) **không** trùng thứ tự
> **switch** (s1 → s3 → s2), và cũng không trùng thứ tự log. Switch kết nối tới
> controller theo thứ tự nào là ngẫu nhiên. **Chỉ dựa vào DPID** để nhận diện
> switch. Báo cáo nêu rõ điều này ở mục 6.1.

### 3.3. Bốn frame đầu của `data.pcap`

```bash
tshark -r "$RUN/data.pcap" -T fields -e frame.number -e frame.time_epoch \
    -e eth.src -e eth.dst -e arp.opcode -e icmp.type -e ip.src -e ip.dst \
    | head -4
```

Kỳ vọng (lần chạy WSL):

```
1	1797697122.027385000	02:00:00:00:00:01	ff:ff:ff:ff:ff:ff	1
2	1797697122.035254000	02:00:00:00:00:0c	02:00:00:00:00:01	2
3	1797697122.039610000	02:00:00:00:00:01	02:00:00:00:00:0c		8	10.0.0.1	10.0.0.12
4	1797697122.055126000	02:00:00:00:00:0c	02:00:00:00:00:01		0	10.0.0.12	10.0.0.1
```

**Đọc từng frame:**

| Frame | Loại | MAC nguồn → đích | Ý nghĩa |
|---|---|---|---|
| 1 | ARP opcode 1 (request) | `02:00:00:00:00:01` → broadcast | h1 hỏi "ai là 10.0.0.12?" |
| 2 | ARP opcode 2 (reply) | `02:00:00:00:00:0c` → `...01` | h12 trả lời, cung cấp MAC của mình |
| 3 | ICMP type 8 (Echo Request) | `...01` → `...0c` | h1 hỏi đáp |
| 4 | ICMP type 0 (Echo Reply) | `...0c` → `...01` | h12 trả lời |

MAC của h12 là `02:00:00:00:00:0c` — đúng theo `mac='02:00:00:00:00:%02x' % n`
với n = 12 = `0x0c`.

**Mốc thời gian quan trọng:** frame 3 (Echo Request đi) lúc `...122.039610`,
frame 4 (Echo Reply về) lúc `...122.055126`. Chênh lệch:

```
122.055126 - 122.039610 = 0.015516 s = 15,516 ms
```

Con số này **lớn hơn 5,122 ms** ghi trong báo cáo — vì OVS ở WSL chạy user
space nên chậm hơn. Nhưng bản chất giống hệt: đây **không phải** RTT mà ping
đo được ở h1 (31,982 ms). **Vì sao khác nhau?** Vì đây là hai điểm quan sát
khác nhau: PCAP bắt ở liên kết s1--s2 (giữa switch, không phải ở host), và
khoảng đo chỉ tính chiều đi. RTT ping đo ở h1 phải gồm cả thời gian gửi request
đi qua s1, xử lý ở controller cho lần đầu, rồi quay về.

### 3.4. Đếm bản tin điều khiển theo từng lượt

Đây là cách tái tạo Bảng "Số bản tin cho riêng ICMP h1--h12". Trước hết lấy
mốc thời gian epoch của các giai đoạn (xem Mục 2.1):

```bash
python3 stages.py "$RUN/summary.json"
```

**Lượt ping đầu** (khoảng `first_ping_start` → `first_ping_end`):

```bash
tshark -r "$RUN/control.pcap" \
    -Y "openflow_v1 && icmp && ip.addr==10.0.0.1 && ip.addr==10.0.0.12 \
        && frame.time_epoch>=1797697121.9 && frame.time_epoch<=1797697122.2" \
    -T fields -e frame.number -e openflow_1_0.type
```

> **Mốc epoch ở trên là của lần chạy WSL này.** Khi bạn chạy lại thí nghiệm,
> epoch sẽ khác — hãy lấy lại từ `python3 stages.py "$RUN/summary.json"` rồi
> thay vào hai số trong điều kiện lọc. Cửa sổ nên rộng hơn một chút (bao trọn
> cả `first_ping_start` và `first_ping_end`).

Kỳ vọng — 12 dòng, đi theo cặp (báo gói lên controller, rồi cài rule):

```
549	10
551	14,18,13
553	10
555	14,18,13
557	10
559	14,18,13
561	10
563	14,18,13
565	10
567	14,18,13
569	10
571	14,18,13
```

Đọc cột thứ hai (mã loại bản tin): `10` = `PACKET_IN`, `14` = `FLOW_MOD`,
`18` = `BARRIER_REQUEST`, `13` = `PACKET_OUT`.

Tức là: **6 `PACKET_IN`** và **6 `FLOW_MOD`** cho lượt đầu, mỗi `FLOW_MOD` đi kèm
một `BARRIER_REQUEST` và một `PACKET_OUT` trong cùng frame.

**Giải thích con số 6:** một Echo Request đi qua **ba** switch, và một Echo Reply
đi qua **ba** switch. Mỗi lần frame đi vào switch không có rule khớp → switch báo
lên controller (`PACKET_IN`), POX cài rule (`FLOW_MOD`). Tổng 3 + 3 = 6 bản tin
mỗi loại.

> **Vì sao mỗi `FLOW_MOD` lại đi kèm `BARRIER_REQUEST` và `PACKET_OUT`?** Vì
> lần đầu switch **không lưu đệm** frame (OVS không có buffer), nên POX phải đính
> kèm toàn bộ nội dung gói vào `PACKET_OUT` và yêu cầu xử lý lại qua
> `OFPP_TABLE` sau khi cài rule. `ofp_flow_mod.pack()` của POX tự ghép ba bản
> tin này vào cùng một TCP segment. **Không thể đếm "mỗi frame = một lệnh
> OpenFlow"** — đây là điểm báo cáo nhấn mạnh ở mục 6.3.

**Lượt năm ping tiếp** — không có bản tin nào cho ICMP khảo sát:

```bash
tshark -r "$RUN/control.pcap" \
    -Y "openflow_v1 && icmp && ip.addr==10.0.0.1 && ip.addr==10.0.0.12 \
        && frame.time_epoch>=1797697122.2 && frame.time_epoch<=1797697123.0" \
    -T fields -e frame.number
```

Kỳ vọng: **rỗng** — switch tự chuyển tiếp bằng rule có sẵn, không cần controller.

> Cửa sổ epoch ở đây là `next_ping_start` → `next_ping_end`. Nếu bạn lọc quá
> rộng, bạn sẽ thấy bản tin của các lượt khác — hãy căn theo
> `python3 stages.py "$RUN/summary.json"`.

**Lượt ping sau timeout** — 6 `PACKET_IN` và 6 `FLOW_MOD` quay lại:

```bash
tshark -r "$RUN/control.pcap" \
    -Y "openflow_v1 && icmp && ip.addr==10.0.0.1 && ip.addr==10.0.0.12 \
        && frame.time_epoch>=1797697134.3" \
    -T fields -e frame.number -e openflow_1_0.type | head -12
```

Kỳ vọng:

```
644	10
645	14,18,13
648	10
649	14,18,13
652	10
653	14,18,13
656	10
658	14,18,13
660	10
662	14,18,13
664	10
666	14,18,13
```

Frame 644 là `PACKET_IN` báo gói đi vào s2, frame 645 là `FLOW_MOD` cài rule lại.
Đối chiếu với mục 6.4 của báo cáo: *"Riêng s2, request được báo tại frame 880,
cài rule tại frame 881; reply được báo tại frame 892, cài rule tại frame 894."*
(số frame của lần chạy gốc).

> **Frame 645 mang nhiều bản tin** (`14,18,13` = FLOW_MOD + BARRIER_REQUEST +
> PACKET_OUT). Đây là đặc điểm quan trọng: **không thể đếm "mỗi frame = một
> lệnh OpenFlow"**. POX gộp `FLOW_MOD` với `BARRIER_REQUEST` và `PACKET_OUT` vào
> cùng một TCP segment. Báo cáo giải thích điều này ở mục 6.3 và vẽ sơ đồ
> tuần tự (Hình 8).

### 3.5. Xem các frame cụ thể mà báo cáo trích dẫn

**Frame `PACKET_IN` — báo gói lên controller vì không khớp rule:**

```bash
tshark -r "$RUN/control.pcap" -Y "frame.number==549" -V 2>/dev/null \
    | grep -E "Type: OFPT|Buffer Id|Reason:"
```

Kỳ vọng:

```
    Type: OFPT_PACKET_IN (10)
    Buffer Id: 0xffffffff
    Reason: No matching flow (table-miss flow entry) (0)
```

**Ý nghĩa:** `reason = 0` là `OFPR_NO_MATCH` — switch không tìm thấy rule nào
khớp nên phải báo gói lên controller. `buffer_id = 0xffffffff` (`-1`) nghĩa là
**OVS không giữ gói trong buffer**; POX phải đính kèm nguyên nội dung gói vào
`PACKET_OUT` để xử lý lại. Đây là nền tảng của giải thích ở mục 6.3.

**Frame `FLOW_MOD` — cài rule mới:**

```bash
tshark -r "$RUN/control.pcap" -Y "frame.number==551" -V 2>/dev/null \
    | sed -n '/OFPT_FLOW_MOD/,/OFPT_BARRIER/p'
```

Kỳ vọng:

```
    Type: OFPT_FLOW_MOD (14)
    Wildcards: 0
    In port: 1
    Ethernet source address: 02:00:00:00:00:01
    Ethernet destination address: 02:00:00:00:00:0c
    Dl type: 2048
    IP protocol: 1
    Source Address: 10.0.0.1
    Destination Address: 10.0.0.12
    Command: New flow (0)
    Idle time-out: 10
    hard time-out: 30
    Priority: 32768
    Buffer Id: 0xffffffff
    Out port: 65535
```

**Ý nghĩa:** rule được cài với `idle_timeout=10`, `hard_timeout=30` (đúng cấu
hình ứng dụng POX), match `nw_src=10.0.0.1 → nw_dst=10.0.0.12` (đúng cặp
h1↔h12). `Out port: 65535` = `OFPP_ANY` — hành động thật nằm trong phần
`PACKET_OUT` đi kèm (output `65529` = `OFPP_TABLE`, tức bảng flow).

Xem hành động `PACKET_OUT` đi kèm:

```bash
tshark -r "$RUN/control.pcap" -Y "frame.number==551" -V 2>/dev/null \
    | grep -A6 "Actions length"
```

Kỳ vọng:

```
    Actions length: 8
    Actions type: Output to switch port (0)
    Action length: 8
    Output port: 65529
```

**Kiểm tra chiều đi trên từng switch** (in_port → cổng ra của 6 `FLOW_MOD`
của lượt đầu):

```bash
for f in 551 555 559 563 567 571; do
  echo -n "frame $f: "
  tshark -r "$RUN/control.pcap" -Y "frame.number==$f" -V 2>/dev/null \
    | sed -n '/OFPT_FLOW_MOD/,/OFPT_BARRIER/p' \
    | grep -E "^    (In port:|Source Address:|Destination Address:)" \
    | tr '\n' ' '; echo
done
```

Kỳ vọng:

```
frame 551: In port: 1   Source Address: 10.0.0.1   Destination Address: 10.0.0.12
frame 555: In port: 5   Source Address: 10.0.0.1   Destination Address: 10.0.0.12
frame 559: In port: 5   Source Address: 10.0.0.1   Destination Address: 10.0.0.12
frame 563: In port: 4   Source Address: 10.0.0.12  Destination Address: 10.0.0.1
frame 567: In port: 6   Source Address: 10.0.0.12  Destination Address: 10.0.0.1
frame 571: In port: 5   Source Address: 10.0.0.12  Destination Address: 10.0.0.1
```

**Ý nghĩa:** 3 frame đầu là chiều đi (h1 → h12), đi qua lần lượt **s1** (nhận ở
cổng 1), **s2** (nhận ở cổng 5), **s3** (nhận ở cổng 5); 3 frame sau là chiều về
(h12 → h1), đi qua lần lượt **s3** (nhận ở cổng 4), **s2** (nhận ở cổng 6),
**s1** (nhận ở cổng 5).

Đối chiếu với sơ đồ cổng trong báo cáo: s1 cổng 1→5, s2 cổng 5→6, s3 cổng 5→4
(theo chiều đi của gói h1 → h12). Cụ thể:

| Switch | Chiều đi (h1 → h12) | Chiều về (h12 → h1) |
|---|---|---|
| s1 | in_port 1 → out_port 5 | in_port 5 → out_port 1 |
| s2 | in_port 5 → out_port 6 | in_port 6 → out_port 5 |
| s3 | in_port 5 → out_port 4 | in_port 4 → out_port 5 |

Cột "out_port" này đúng với dump flow ở Mục 2.3 — kiểm tra chéo bằng:

```bash
for s in s1 s2 s3; do
  echo "== $s"
  grep 'icmp' "$RUN/next_ping-$s.flows.txt" \
    | sed 's/.*priority=[0-9]*,//;s/,vlan_tci.*nw_src=/ /;s/,nw_tos.*actions=/ -> /'
done
```

Kỳ vọng:

```
== s1
icmp,in_port=1 10.0.0.1,nw_dst=10.0.0.12 -> output:5
icmp,in_port=5 10.0.0.12,nw_dst=10.0.0.1 -> output:1
== s2
icmp,in_port=5 10.0.0.1,nw_dst=10.0.0.12 -> output:6
icmp,in_port=6 10.0.0.12,nw_dst=10.0.0.1 -> output:5
== s3
icmp,in_port=5 10.0.0.1,nw_dst=10.0.0.12 -> output:4
icmp,in_port=4 10.0.0.12,nw_dst=10.0.0.1 -> output:5
```

### 3.6. Đếm số frame

```bash
tshark -r "$RUN/control.pcap" | wc -l   # WSL: 3677  | gốc: 3896
tshark -r "$RUN/data.pcap"    | wc -l   # WSL:  240  | gốc:  233
```

Báo cáo ghi "3.896 frame" và "233 frame" — lấy từ lần chạy gốc. Lần chạy WSL
có 3.677 và 240 do OVS user-space xử lý khác nhau.

### 3.7. Bảng tổng hợp loại bản tin trong `control.pcap`

```bash
tshark -r "$RUN/control.pcap" -T fields -e openflow_1_0.type \
    | sort | uniq -c | sort -rn
```

Kỳ vọng (lần chạy WSL):

```
   1042 10        # PACKET_IN
    896            # (không phải OpenFlow — TCP điều khiển)
    665 19        # STATS_REPLY
    662 14,18,13  # FLOW_MOD + BARRIER_REQUEST + PACKET_OUT
    372 13        # PACKET_OUT
     19 12        # PORT_STATUS
      3 9         # GET_CONFIG_REQUEST
      3 6         # FEATURES_REPLY
      3 5,16      # FEATURES_REQUEST + STATS_REQUEST
      3 17        # STATS_REPLY (NXST_FLOW)
      3 14,18     # FLOW_MOD + BARRIER_REQUEST
      3 0         # HELLO
      2 13,13,13  # PACKET_OUT x3 trong một frame
      1 13,13     # PACKET_OUT x2 trong một frame
```

Cột `14,18,13` là **một** frame chứa ba bản tin — nhắc lại điểm quan trọng ở
Mục 3.4.

> **Vì sao có tới 1.042 `PACKET_IN`?** Vì ngoài cặp h1↔h12 được khảo sát,
> lượt `pingall` cuối cùng tạo ra **132 cặp** gói giữa 12 host — mỗi cặp đều
> phải đi qua controller hai lần khi bảng flow còn trống. Báo cáo chỉ đếm riêng
> ICMP của h1↔h12 (6 bản tin mỗi lượt), nên các con số ở đây lớn hơn nhiều —
> đó là bình thường.

---

## Mục 4. Mở Wireshark GUI trên Windows

### 4.1. Mở file

Cần copy kết quả về Windows trước (Mục 1.3), rồi mở **PowerShell**:

```powershell
cd "C:\Users\Khang\Documents\..UET\5. Master\ELT 7113 - Truyen thong va mang may tinh nang cao\truyenthong_eval"
.\tools\wsp\App\Wireshark\Wireshark.exe -r .\results\20261219-231836-106941\control.pcap
```

> **PowerShell cần dấu `.\` ở trước đường dẫn.** Ghi `tools\...` mà không có
> `.\` sẽ báo *"is not recognized as the name of a cmdlet"*. Cũng phải đứng đúng
> thư mục `truyenthong_eval` thì đường dẫn tương đối mới đúng.
>
> Nếu đã cài Wireshark hệ thống, dùng:
>
> ```powershell
> wireshark -r .\results\20261219-231836-106941\control.pcap
> ```

Hoặc mở Wireshark rồi **File → Open File…**

Mở **hai tab** cùng lúc: `control.pcap` và `data.pcap`.

### 4.2. Bộ lọc hiển thị theo từng tệp

| Tệp | Bộ lọc | Dùng để |
|---|---|---|
| `control.pcap` | `tcp.port == 6633` | xem toàn bộ kênh điều khiển |
| `control.pcap` | `openflow_v1` | lọc riêng bản tin OpenFlow 1.0 |
| `control.pcap` | `openflow_v1 && openflow_1_0.type==6` | chỉ FEATURES_REPLY |
| `data.pcap` | `arp` | xem trao đổi ARP |
| `data.pcap` | `icmp && ip.addr == 10.0.0.1 && ip.addr == 10.0.0.12` | xem ICMP h1↔h12 |

Bộ lọc đầy đủ theo báo cáo:

```text
arp || (icmp && ip.addr == 10.0.0.1 && ip.addr == 10.0.0.12)
```

### 4.3. Decode As nếu Wireshark không tự nhận OpenFlow

Wireshark chỉ đoán OpenFlow 1.0 qua **heuristic trên cổng 6633**. Nếu cột
Protocol hiện `TCP` thay vì `OpenFl...`:

1. Bấm chuột phải vào một frame → **Decode As…**
2. Chọn `TCP port 6633` ở cột *Decode As* → đổi *Current* thành `OpenFlow 1.0`
3. Bấm **Apply**

### 4.4. Đọc cây chi tiết một frame

Bấm vào một frame, phần dưới hiển thị cây phân giải. Mở rộng **OpenFlow 1.0**
bằng phím mũi tên phải, hoặc **Shift+→** để mở rộng toàn bộ nhánh.

**Đọc frame 22 (`control.pcap`) — HELLO:**

- `OpenFlow 1.0` → `Version: 1.0 (0x01)`
- `Type: OFPT_HELLO`
- `Transaction ID: 6`

Đây là **Hình 4** trong báo cáo (ảnh `shots/hinh3_hello.png`).

**Đọc frame 32 (`control.pcap`) — FEATURES_REPLY:**

- `Type: OFPT_FEATURES_REPLY`
- `Datapath unique ID: 0x0000000000000001` → đây là **s1**
- `n_buffers: 0`

Đây là **Hình 5** (`shots/hinh3_features.png`).

**Đọc 4 frame đầu (`data.pcap`):**

- Frame 1: `Who has 10.0.0.12? Tell 10.0.0.1` → **Hình 6**
- Frame 2: `10.0.0.12 is at 02:00:00:00:00:0c`
- Frame 3: `Echo (ping) request id=0x6b7f, seq=1/256`
- Frame 4: `Echo (ping) reply id=0x6b7f, seq=1/256`

Hình 6 và Hình 7 (`shots/hinh4_arp.png`, `shots/hinh4_icmp.png`) là hai ảnh
cùng chụp `data.pcap` — một ảnh cho phần ARP, một ảnh cho phần ICMP.

> **Lưu ý về identifier ICMP.** `id=0x6b7f` = 27535 ở lần chạy WSL (lần chạy
> gốc là `0x50a4` = 20644). Giá trị này **giống nhau** giữa request và reply của
> cùng một cặp, nhưng **đổi ở mỗi lượt ping mới**. Khi phân tích nhiều lượt
> phải phân biệt bằng identifier và thời gian, không chỉ dựa vào `seq` — vì mỗi
> tiến trình ping mới lại bắt đầu từ `seq=1`.
>
> Kiểm tra bằng tshark:
>
> ```bash
> tshark -r "$RUN/data.pcap" -Y "icmp.type==8" \
>     -T fields -e frame.number -e frame.time_epoch -e icmp.ident -e icmp.seq
> ```
>
> Kỳ vọng (lần chạy WSL):
>
> ```
> 3	1797697122.039610000	27535	1
> 5	1797697122.085888000	26718	1
> 7	1797697122.286282000	26718	2
> 9	1797697122.487554000	26718	3
> 11	1797697122.691817000	26718	4
> 13	1797697122.895859000	26718	5
> 17	1797697134.489399000	5651	1
> ```
>
> Frame 3 là lượt ping **đầu** (identifier khác), frames 5–13 là lượt **năm ping
> tiếp** (identifier `26718` giống nhau, `seq` tăng 1→5), frame 17 là lượt **sau
> timeout** (identifier `5651`).

### 4.5. Đo thời gian giữa hai frame

Bấm chuột phải frame → **Time Display Format** → **Seconds Since Beginning of
Capture**, hoặc dùng `tshark -T fields -e frame.time_epoch` như ở Mục 3.3.

### 4.6. Đếm frame theo khoảng thời gian

Bấm chuột phải vào **mốc thời gian** của một frame → **Set/Unset Time Reference**,
rồi chọn frame cuối cùng → **Set Time Reference**. Wireshark sẽ hiện khoảng cách
giữa hai mốc ở góc trên bên phải. Đây là cách kiểm tra "12 giây chờ" và
"15,516 ms" (hoặc "5,122 ms" ở lần chạy gốc) nhanh nhất.

---

## Mục 5. Đối chiếu từng bảng trong báo cáo

Bảng tra nhanh: cột "Bảng trong báo cáo" trỏ tới số mục trong `latex/main.pdf`.

### Bảng 4 — DPID và ánh xạ cổng switch

Đọc ở Mục 2.4 (`cat "$RUN/s1-ports.txt"` và tương tự). Đối chiếu cổng mà báo cáo
ghi: s1 cổng 1→5, s2 cổng 5→6, s3 cổng 5→4 (theo chiều đi của gói h1 → h12).

### Bảng 6 — Phiên bản môi trường

```bash
python3 -m json.tool "$RUN/environment.json"
```

Kỳ vọng (lần chạy WSL):

```
os             : PRETTY_NAME="Ubuntu 22.04.5 LTS" ...
mininet        : 2.3.0
ovs            : ovs-vsctl (Open vSwitch) 2.17.12 / DB Schema 8.3.0
python_pox     : Python 3.10.12
python_mininet : Python 3.10.12
pox_commit     : 5f82461e01f8822bd7336603b361bff4ffbd2380
```

Lần chạy gốc (trong báo cáo): Ubuntu 20.04.6 LTS, Mininet 2.2.2, Open vSwitch
2.13.8 (DB Schema 8.2.0), Python 3.8.10 cho POX, Python 2.7.18 cho Mininet,
cùng commit POX.

### Bảng 9 — Bắt tay và nhận diện switch

| Nguồn | Cách đọc | Kỳ vọng (lần chạy gốc) |
|---|---|---|
| Bảng 9 (trang ~8) | `tshark -Y "openflow_1_0.type==6" -e frame.number -e openflow.datapath_id` | s1: frame 35, DPID `...01`, cổng TCP 57234; s2: frame 44, DPID `...02`, cổng 57248; s3: frame 40, DPID `...03`, cổng 57246 |

HELLO của từng switch (lần chạy gốc): s1 = frame 22, s3 = frame 24, s2 = frame 26.
Trên WSL: HELLO ở 22 / 25 / 27, FEATURES_REPLY ở 32 / 37 / 42 — **cùng thứ tự
DPID**.

### Bảng 10 — Bốn frame của lượt ping đầu

Đọc ở Mục 3.3. Đối chiếu thời gian với Bảng 10 trong báo cáo (UTC+7):
frame 1 = 10:11:56,777563; frame 2 = 10:11:56,780774; frame 3 = 10:11:56,782648;
frame 4 = 10:11:56,787770.

### Bảng 11 — Các bản tin của s2 liên quan lượt ping đầu

Đọc ở Mục 3.5. Kỳ vọng các frame chính (lần chạy gốc): 702 (PACKET_IN ARP),
703 (PACKET_OUT flood), 711 (PACKET_IN ARP reply), 712 (FLOW_MOD), 721 (PACKET_IN
ICMP đi), 723 (FLOW_MOD output:6), 733 (PACKET_IN ICMP về), 735 (FLOW_MOD
output:5).

Trên WSL, 6 `FLOW_MOD` của lượt đầu nằm ở frames 551, 555, 559, 563, 567, 571
(Mục 3.5) — cùng cấu trúc, chỉ khác số thứ tự.

### Bảng 12 — Số bản tin điều khiển theo từng lượt

Đọc ở Mục 3.4. Kỳ vọng:

| Lượt | PACKET_IN | FLOW_MOD | PACKET_OUT |
|---|---|---|---|
| Ping đầu | 6 | 6 | 6 |
| Năm ping tiếp | 0 | 0 | 0 |
| Ping sau timeout | 6 | 6 | 6 |

### Bảng 13 — Bộ đếm flow ICMP

Đọc ở Mục 2.3. Kỳ vọng trên cả ba switch: `n_packets` = 1 (sau lượt đầu) → 4
(sau năm ping) → hết hạn → 1 (sau lượt ping lại).

### Bảng 14 — Kết quả ping

Đọc ở Mục 2.2. Kỳ vọng (lần chạy gốc): 1/1 (11,819 ms), 5/5 (0,169 ms), 1/1
(9,165 ms). Trên WSL: 1/1 (31,982 ms), 5/5 (0,371 ms), 1/1 (27,213 ms).

### Hình 8 — Sơ đồ tuần tự tại s2

Dựng lại bằng cách đọc PCAP theo thứ tự 702 → 703 → 711 → 712 → 721 → 723 →
733 → 735 (Mục 3.5).

---

## Mục 6. Xử lý sự cố

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `ovs-vsctl: could not connect` | OVS chưa chạy (hay sau khi WSL sleep) | `$env:WSL "/usr/share/openvswitch/scripts/ovs-ctl start --system-id=random"` |
| `Existing lab uses s1, s2, s3` | Lab Mininet khác đang chạy | Vào CLI lab đó, gõ `exit` |
| `Missing program: tcpdump` | Chưa cài tcpdump | `$env:WSL "apt-get install -y tcpdump"` |
| `No interpreter can import Mininet` | Mininet không tương thích Python nào trong máy | Cài `mininet` (bản Ubuntu 22.04 chạy Python 3) |
| `Run: sudo /usr/bin/python3 run_simulation.py` | Chạy không có quyền root | Dùng `wsl -u root` (Mục 0.2) |
| `POX did not listen within 10 seconds` | POX lỗi khi khởi động | Đọc `pox.log` trong thư mục kết quả |
| `Mininet failed; see .../mininet.log` | Lỗi khi dựng mạng | Đọc `mininet.log` |
| `Control capture failed` | tcpdump không chạy được (thiếu quyền) | Chạy lại bằng `-u root` |
| `tshark: "openflow.type" is not a valid field` | Sai tên field | Dùng `openflow_1_0.type`; xem `tshark -G fields \| grep openflow` |
| Không thấy cột `OpenFl...` trong Wireshark | Heuristic không nhận cổng 6633 | Dùng **Decode As…** (Mục 4.3) |
| `wsl: ... is not recognized` | Đang ở cmd.exe, hoặc `$env:WSL` chưa đặt | Mở PowerShell, đặt `$env:WSL` lại (Mục 0.2) |
| `sudo: a password is required` | `sudo` trong WSL cần mật khẩu user | Dùng `wsl -d Ubuntu-22.04 -u root -e bash -lc "..."` |

### Nếu Mininet vẫn lỗi trong WSL

Dựng tay mạng tối thiểu bằng OVS để kiểm tra phần "bắt tay" (không tái tạo được
sơ đồ 12 host / 3 switch và các số liệu trong báo cáo):

```bash
ovs-vsctl --may-exist add-br br0 -- set bridge br0 datapath_type=netdev
ovs-vsctl --if-exists del-br br0
```

Nếu cần số liệu khớp tuyệt đối với báo cáo, hãy chạy trên **Ubuntu 20.04** với
OVS kernel module.

---

## Phụ lục A — Script `lab.sh` (gộp Mục 0.4 → 1.3)

File `lab.sh` trong thư mục dự án gộp các bước cài/khởi động/chạy/lấy kết quả:

```powershell
$env:WSL "bash '$env:LAB/lab.sh' setup"    # cài gói (Mininet, OVS, tshark, ...)
$env:WSL "bash '$env:LAB/lab.sh' start"    # khởi động OVS + đồng bộ mã nguồn vào /opt/lab
$env:WSL "bash '$env:LAB/lab.sh' check"    # kiểm tra điều kiện (tương đương --check)
$env:WSL "bash '$env:LAB/lab.sh' run"      # chạy thí nghiệm
$env:WSL "bash '$env:LAB/lab.sh' fetch"    # copy kết quả về Windows
$env:WSL "bash '$env:LAB/lab.sh' status"   # xem trạng thái
```

---

## Phụ lục B — Bản đồ từng bước

```
[Mục 0]  chuẩn bị WSL           →  apt-get install ... ; ovs-ctl start
[Mục 1]  chạy thí nghiệm        →  cd /opt/lab && python3 run_simulation.py
[Mục 2]  đọc kết quả dòng lệnh  →  summary.json, *.flows.txt, *.txt
[Mục 3]  lọc PCAP bằng tshark   →  tshark -r ... -Y ...
[Mục 4]  mở GUI Wireshark       →  Decode As, mở rộng cây OpenFlow
[Mục 5]  đối chiếu với báo cáo  →  latex/main.pdf
[Mục 6]  xử lý sự cố
```
