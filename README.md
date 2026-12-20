# DT083 — Phát hiện ransomware bằng entropy theo đoạn tệp

Dự án kiểm tra liệu các đặc trưng thống kê có phân biệt được đoạn tệp đã nén với đoạn mã hóa và liệu mô hình có nhận ra tệp chỉ bị mã hóa một phần. Phần tái lập chạy nhánh Random Forest từ CSV của tác giả. Phần mở rộng đo recall, báo nhầm và chi phí đọc trên các bản sao dữ liệu công khai được biến đổi có kiểm soát.

**[Mở danh mục 10 hình và 17 bảng](docs/bao-cao/DANH_MUC.md)** · [Số liệu và hướng dẫn tái lập](docs/bao-cao/) · [Đối chiếu bài báo](docs/paper_mapping.md)

Để kiểm tra các bảng kết quả ngay sau khi tải mã nguồn, chạy `python scripts/verify_report.py` từ thư mục gốc với Python 3.12. Lệnh này sử dụng thư viện chuẩn, không tải dữ liệu.

> **Phạm vi an toàn:** Đây không phải công cụ phát hiện ransomware. Dự án không tải hoặc chạy mã độc, không quét máy, không xóa tệp và không dừng tiến trình.

## Tổng quan

- Tạo corpus tổng hợp có thể tái lập bằng các cấu hình smoke và full.
- Tính đặc trưng trên các đoạn dữ liệu và đánh giá nhiều biến thể mô hình.
- Tách dữ liệu theo nhóm mẫu để hạn chế rò rỉ giữa các tập.
- Ghi lại metric, phân tích lỗi và benchmark trong thư mục của từng lần chạy.
- Cung cấp CLI cho toàn pipeline hoặc từng bước riêng.

Riêng nhánh tổng hợp sử dụng **12 nhóm mẫu thủ tục**; nhiều tệp biến thể trong cùng nhóm không phải là các nguồn độc lập. Kết quả của nhánh này chỉ phản ánh corpus tổng hợp và không đại diện cho tệp thực hay khả năng phát hiện ransomware.

## Yêu cầu

- Python 3.12 trở lên.
- Windows PowerShell cho các lệnh ví dụ bên dưới.

Các phiên bản phụ thuộc được khóa trong [`requirements-lock.txt`](requirements-lock.txt). Cấu hình thí nghiệm nằm trong [`configs/`](configs/).

## Cài đặt

Chạy từ thư mục gốc của repository:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

## Chạy thử

Smoke kiểm tra pipeline với corpus nhỏ:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run.py pipeline --config configs/smoke.json --run smoke-01
```

Chạy cấu hình full bằng tên lần chạy mới:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run.py pipeline --config configs/full.json --run full-01
```

Kết quả được ghi vào `runs/<run-name>/`. Hãy dùng tên mới cho mỗi lần chạy; chương trình không ghi đè một số manifest hoặc dữ liệu đã tạo.

Có thể thực thi từng giai đoạn bằng các lệnh `prepare`, `derive`, `split`, `extract`, `train`, `benchmark` và `report`. Ví dụ:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run.py prepare --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py derive --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py split --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py extract --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py train --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py benchmark --config configs/full.json --run full-01
.\.venv\Scripts\python.exe -X utf8 scripts/run.py report --config configs/full.json --run full-01
```

## Chạy kiểm thử

```powershell
.\.venv\Scripts\python.exe -X utf8 -m pytest -q
```

## Demo

Sau khi chạy pipeline, thay `REPLACE_WITH_FILE_NAME.bin` bằng tên tệp có trong `data/source` hoặc `data/derived` của lần chạy đó:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run.py demo --config configs/full.json --run full-01 --file data/derived/REPLACE_WITH_FILE_NAME.bin --model M2 --seed 42 --kib 64 --policy interior
```

Demo chỉ đọc dữ liệu trong thư mục lần chạy đã chọn. Điểm số là đầu ra của mô hình, không phải xác suất một tệp là ransomware. Không tải model `joblib` từ nguồn không tin cậy.

## Kết quả và tài liệu

Các kết quả sinh tự động được lưu trong `runs/<run-name>/`, bao gồm metric, dự đoán, cấu hình đã khóa, benchmark và báo cáo. Thư mục `runs/` cùng dữ liệu và kết quả cục bộ được loại khỏi Git theo [`.gitignore`](.gitignore); không đưa khóa mô phỏng, dữ liệu tải về hoặc artifact máy cục bộ vào commit.

- [Kiến trúc](docs/architecture.md)
- [Đặc trưng](docs/features.md)
- [Dataset card](docs/dataset_card.md)
- [Quy trình tái lập](docs/reproduction_card.md)
- [Quy trình nghiên cứu](docs/research_protocol.md)
- [Phân tích lỗi](docs/error_analysis.md)
- [Môi trường và an toàn](docs/environment_and_safety.md)
- [Trạng thái dự án](docs/STATUS.md)
- [Hướng dẫn chạy chi tiết](HUONG_DAN_CHAY_CHUONG_TRINH.md)

## Giới hạn và giấy phép

Pipeline gốc phân loại đoạn **đã nén / mã hóa mô phỏng** trên dữ liệu tổng hợp. Pipeline nghiên cứu mới bổ sung quyết định cấp tệp mã hóa một phần trên corpus tổng hợp và nguồn public thật, dùng biến đổi mã hóa có kiểm soát. Cả hai đều không đánh giá ransomware thực hoặc hành vi tiến trình. Không diễn giải metric của đoạn/tệp mô phỏng thành tỷ lệ bảo vệ ransomware.

Repository hiện chưa khai báo giấy phép tổng thể. Nội dung và dữ liệu tham khảo bên thứ ba có điều khoản riêng; cần kiểm tra nguồn và giấy phép tương ứng trước khi sử dụng hoặc phân phối lại.
## Thử nghiệm mã hóa một phần

Hai lệnh sau tạo dữ liệu tổng hợp và kiểm tra lại dự đoán trên cùng dữ liệu đã lưu. Chọn tên mới nếu đã có thư mục chạy trùng tên.

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_smoke.json --run partial-smoke-new
.\.venv\Scripts\python.exe -X utf8 scripts/replay_partial.py --run partial-smoke-new
```

Với dữ liệu Commons, cần khôi phục nguồn, chạy v1 thăm dò rồi chạy v1 đầy đủ trước khi dùng quality-v2. [Hướng dẫn từng bước](docs/bao-cao/README.md) có lệnh tải theo mã băm, chạy từng vòng và tái lập nhánh tác giả. Xem [phương pháp v1](docs/partial_encryption_protocol.md), [kết quả v1](docs/partial_final_report.md) và [hồ sơ v1](docs/partial_handoff.md).

## Kết quả xác nhận quality-v2

Trên 110 nhóm mới, recall chính của E1 đạt 8,33% và E2 đạt 5,15%. Chênh lệch E2 − E1 là −3,18 điểm phần trăm. Thí nghiệm chưa xác nhận cải thiện. Các nguồn vẫn thuộc Wikimedia Commons, nên chưa có kết luận về khả năng áp dụng cho bộ dữ liệu khác.

Xem [thiết kế](docs/quality_v2_protocol.md), [báo cáo kết quả](docs/quality_v2_final_report.md) và [kiểm tra lại](docs/quality_v2_handoff.md). Các tệp ZIP nêu trong nhật ký nghiên cứu là bản lưu cục bộ.
