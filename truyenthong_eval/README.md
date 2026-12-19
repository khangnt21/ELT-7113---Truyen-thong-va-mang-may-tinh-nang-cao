# Mô phỏng OpenFlow 1.0 và POX

Kịch bản bám theo `Bao_cao_OpenFlow10_POX.docx`: 12 host, ba switch nối chuỗi,
controller tại `127.0.0.1:6633`, ứng dụng `forwarding.l2_learning` sẵn có.
MAC của h12 là `02:00:00:00:00:0c`.

## Lấy mã nguồn từ GitHub

POX được lưu dưới dạng Git submodule, ghim tại commit
`5f82461e01f8822bd7336603b361bff4ffbd2380` đã dùng trong thí nghiệm.
Khi clone dự án, thêm `--recurse-submodules`. Nếu đã clone mà thư mục
`pox/` chưa có mã nguồn, chạy:

```bash
git submodule update --init --recursive
```

## Báo cáo và kết quả đã lưu

- [Báo cáo PDF](latex/main.pdf), [nguồn LaTeX](latex/main.tex) và
  [hướng dẫn biên dịch](latex/README.md).
- [Gói nguồn cho Overleaf](latex/overleaf.zip).
- [Kết quả thí nghiệm](results/20261218-101151-157387/): PCAP, log, dump
  flow và JSON. Pingall của lần chạy này đạt 132/132, mất gói 0%.
- Các hình minh họa được vẽ bằng TikZ/PGFPlots. Thông tin hành chính
  trên bìa có thể sửa trong [metadata.tex](latex/metadata.tex).

POX là dự án của [noxrepo](https://github.com/noxrepo/pox), có giấy phép
Apache 2.0; xem `pox/LICENSE` và `pox/NOTICE` sau khi lấy submodule.

## Chạy

Máy hiện cài Mininet 2.2.2 cho **Python 2**, còn POX dùng **Python 3**.
Trình chạy tự chọn interpreter có Mininet; không cần đổi mã nguồn POX.

Nếu đang mở một lab Mininet khác dùng s1/s2/s3, gõ `exit` trong CLI của lab đó
để dừng lab trước. Kịch bản sẽ từ chối chạy khi phát hiện các interface này;
không tự dọn hoặc xóa mạng đang tồn tại.

```bash
cd /home/manh/truyenthong
python3 run_simulation.py --check
sudo /usr/bin/python3 run_simulation.py
```

Nhập mật khẩu sudo trực tiếp trong terminal nếu được yêu cầu.
Mỗi lần chạy tạo thư mục riêng trong `results/` và tự dừng mạng cùng các
tiến trình POX/tcpdump do lần chạy đó tạo ra khi kết thúc bình thường.

## Dữ liệu thu được

- `environment.json`: phiên bản hệ điều hành, Mininet, OVS, Python và commit POX.
- `control.pcap`: bắt trên `lo`, bắt đầu trước POX/Mininet để giữ phần bắt tay.
- `data.pcap`: bắt ARP/ICMP trên `s1-eth5`.
- `summary.json`: mốc thời gian UTC và epoch, kết quả ping, các flow ICMP chiều
  h1 → h12 và bộ đếm theo từng giai đoạn, kết quả pingall.
- Các tệp `*.flows.txt`: dump cả ba switch trước ping, sau ping đầu, sau năm
  ping liên tiếp, sau 12 giây chờ, sau ping lại.
- `*-ports.txt`, `pox.log`, `mininet.log`, các tệp kết quả ping và log tcpdump.

Pingall chạy sau các thí nghiệm timeout và kiểm tra 132 cặp host có hướng.
Các số liệu chỉ được tạo khi chạy thực tế. `status: completed` cho biết kịch bản
đã chạy xong; cần đọc tỷ lệ mất gói và các bằng chứng để đánh giá kết quả.

## Mở bằng chứng

Mở hai tệp PCAP bằng Wireshark. Bộ lọc điều khiển là `tcp.port == 6633`;
nếu cần, dùng Decode As để giải mã OpenFlow. Lọc `openflow_v1` và `tcp.stream`
để đối chiếu FEATURES_REPLY/DPID của từng switch.
Bộ lọc dữ liệu theo báo cáo:

```text
arp || (icmp && ip.addr == 10.0.0.1 && ip.addr == 10.0.0.12)
```

Cổng chiều đi dự kiến: s1 `1 → 5`, s2 `5 → 6`, s3 `5 → 4`.
Idle timeout 10 giây và hard timeout 30 giây lấy trực tiếp từ ứng dụng POX;
cần dùng dump thực tế để kết luận flow đã hết hạn và bộ đếm thay đổi thế nào.

## Chạy tương tác

Mở hai terminal riêng, dừng các lab khác trước:

```bash
python3 pox/pox.py log.level --DEBUG openflow.of_01 --address=127.0.0.1 --port=6633 forwarding.l2_learning
```

```bash
sudo /usr/bin/python2 topology_sdn.py
```

Trên máy có Mininet cho Python 3, dùng interpreter Python 3 thay Python 2.
