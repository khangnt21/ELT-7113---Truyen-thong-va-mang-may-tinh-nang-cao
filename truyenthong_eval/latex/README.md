# Báo cáo LaTeX: OpenFlow 1.0 và POX

Mở `main.pdf` để xem bản đã biên dịch. `main.tex` là tệp nguồn chính,
viết bằng UTF-8 và biên dịch bằng **XeLaTeX** hoặc **Tectonic**.
Các hình minh họa dùng TikZ/PGFPlots, không phụ thuộc ảnh bên ngoài.

## Thông tin cần tự bổ sung

Sửa `metadata.tex` để điền tên trường, khoa, giảng viên, lớp, thành viên,
mã học viên và ngày nộp. Đây là thông tin chưa được cung cấp;
các kết quả kỹ thuật đã được điền bằng dữ liệu thực đo.

## Nội dung

- Mục tiêu, OpenFlow 1.0, các mô-đun POX và thuật toán học MAC.
- Topology đầy đủ, địa chỉ 12 host, DPID và cổng của ba switch.
- Môi trường thực tế, cách thiết lập và thứ tự chạy kịch bản.
- DPID/phiên TCP/frame bắt tay được trích từ PCAP.
- Frame ARP/ICMP, bản tin điều khiển liên quan tại s2 và cơ chế xử lý frame đầu.
- Kết quả ping, RTT, pingall, timeout, bộ đếm và các giới hạn thực nghiệm.
- Phụ lục dữ liệu, mã topology, lệnh trình diễn và tài liệu tham khảo.

Các hình TikZ là sơ đồ giải thích được dựng từ mã và bằng chứng,
không giả làm ảnh chụp Wireshark. Báo cáo giữ nguyên bộ đếm đo được là
1 rồi 4; không thay bằng giá trị kỳ vọng 6. Các lỗi phân tích DNS trong
log POX và giới hạn cỡ mẫu RTT cũng được nêu rõ.

## Nguồn số liệu

Lần chạy: `../results/20261218-101151-157387/`, ngày 18/12/2026.
Thư mục `evidence/` chứa bản sao PCAP, log, dump, JSON và mã đang dùng.
`SHA256SUMS` ghi SHA-256 để đối chiếu bản sao:

```bash
cd /home/manh/truyenthong/latex
sha256sum -c SHA256SUMS
```

Các bảng frame, bắt tay, mốc thời gian, bộ đếm và số bản tin ICMP được
sinh bởi `extract_evidence.py`. Bộ trích xuất chỉ dùng thư viện chuẩn
Python 3; các frame trong báo cáo tính từ 1 trong từng PCAP gốc.
Số stream bắt đầu từ 0 theo kết nối xuất hiện đầu tiên. Stream 0 là phiên
kiểm tra của Mininet; ba switch thuộc stream 1, 3, 2 theo thứ tự s1, s2, s3.

Có thể tái sinh các bảng từ bộ kết quả gốc trong dự án bằng:

```bash
python3 extract_evidence.py
```

Lệnh này chỉ đọc bộ kết quả đã lưu và cập nhật bản sao/bảng, không chạy
lại mô phỏng. `generated/decoded_evidence.json` lưu toàn bộ kết quả giải mã;
`generated/checks.json` lưu các tập sự kiện được dùng khi viết báo cáo.
Nội dung phân tích và bảng RTT trong `main.tex` gắn với đúng lần chạy
nêu trên; đổi sang bộ kết quả khác cần kiểm tra lại toàn bộ nội dung.

## Biên dịch

Nếu có XeLaTeX hoặc Tectonic trên PATH:

```bash
python3 build.py
```

Hoặc chạy XeLaTeX ba lần để hoàn thiện mục lục và tham chiếu:

```bash
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

Có thể chỉ định Tectonic ở vị trí khác:

```bash
TECTONIC=/path/to/tectonic python3 build.py
```

Trên Overleaf, tải toàn bộ thư mục này lên, chọn `main.tex` làm Main document
và **XeLaTeX** làm Compiler. Không cần tải các PCAP lên để biên dịch;
giữ `generated/`, `figures/`, `metadata.tex` và `evidence/code/topology_sdn.py`.
Không cần BibTeX, shell escape, Pygments hay quyền sudo để biên dịch báo cáo.
