# Kịch bản nói — Nhóm 1 (ELT 7113, Mạng 4G)

> Kịch bản lời nói cho từng slide, khớp đồng hồ trong notes.md mục 1.5.
> Quy ước: **[chỉ …]** = chỉ dẫn diễn tả; **(≈0:xx)** = mốc thời gian tích luỹ từ đầu slide.

---

## S4 — Kiến trúc EPS: E-UTRAN + EPC
**Người: A · Thời lượng: 1:30 · Tag slide: A • 1:30**

**[Mở — 0:00 → 0:10]**
> Trước khi đi vào chi tiết, đây là hình nền chung của cả nhóm: kiến trúc mạng
> 4G, tên gọi đầy đủ là **EPS** — Evolved Packet System. Cả bài hôm nay chúng
> tôi sẽ quay lại hình này nhiều lần, nên mọi người giữ nó trong đầu.

**[Chỉ hàng trên: E-UTRAN — 0:10 → 0:35]**
> Nhìn từ trên xuống: **[chỉ khối "Người dùng"]** người dùng cầm **UE** — chính
> là chiếc điện thoại của chúng ta. **[chỉ mũi tên xuống]** Điện thoại nối lên
> trạm gốc **eNodeB** qua giao diện vô tuyến **Uu** — đây là đường vô tuyến
> duy nhất trong hình; mọi đường còn lại đều là dây cáp, là mạng IP.
> **[chỉ mũi tên X2]** Hai trạm gốc nối trực tiếp với nhau bằng interface
> **X2** — sau này sẽ thấy handover đi đường này, không cần vòng qua lõi mạng.
>
> Và điểm cách mạng của 4G nằm ngay đây: **[vẽ vòng tay quanh eNodeB]** trong
> 3G, giữa trạm phát và lõi mạng có một "bộ não" trung gian tên **RNC**; sang
> 4G, bộ não đó bị **hấp thụ hết vào eNodeB** — không còn tầng trung gian.
> Đây chính là cụm từ "kiến trúc phẳng" mà các slide sau sẽ nhắc lại.

**[Chỉ vùng EPC — 0:35 → 1:00]**
> **[chỉ khung EPC]** Từ trạm gốc xuống lõi mạng **EPC** có **hai loại đường**:
> **[chỉ nét đứt S1-MME]** đường nét đứt **S1-MME** mang *tín hiệu điều khiển*
> — thiết lập kết nối, chuyển vùng — đi vào **MME**, hãy tạm nhớ là "bộ điều
> hành kết nối" của lõi; **[chỉ đường S1-U]** còn đường **S1-U** mang *dữ liệu
> thật* của người dùng đi vào **SGW** — tổng đài chuyển gói của lõi mạng.

**[Chuỗi EPC → Internet — 1:00 → 1:20]**
> **[chỉ HSS]** MME tra thông tin thuê bao ở **HSS** qua **S6a**. **[chỉ SGW →
> PGW]** Dữ liệu chảy tiếp SGW → **PGW** — cổng ra của nhà mạng. **[chỉ PCRF]**
> PGW hỏi chính sách QoS và quy tắc tính cước của **PCRF** qua **Gx** — lật
> phim, xem video 4K hay gói cơ bản đều được áp giá khác nhau ở đây. **[chỉ
> mũi tên SGi]** Và ra Internet qua **SGi**.

**[Chốt — 1:20 → 1:30]**
> Chốt bằng một câu: **điện thoại chỉ nói chuyện với trạm gốc**; từ trạm gốc
> trở đi, gói tin đi trên một mạng IP thuần — đó là ý nghĩa của chữ **all-IP**.
> Slide sau: đặt kiến trúc này cạnh 2G và 3G để thấy "bộ não" đã di chuyển
> thế nào.

**Ghi chú tập luyện:**
- Điểm dễ quên: nhấn rõ **hai loại đường** S1-MME (điều khiển, nét đứt) vs
  S1-U (dữ liệu) — đây là chi tiết hay bị hỏi.
- Không giải thích sâu HSS/PCRF (chỉ nhắc chức năng 1 cụm từ) — khối này xám
  trong bản đồ S0, sâu hơn để Q&A.
- Câu chốt phải trôi, không vội — nó là cầu sang S5.
