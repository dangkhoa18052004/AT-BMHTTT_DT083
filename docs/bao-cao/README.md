# Tài nguyên báo cáo DT083

[Danh mục 10 hình và 17 bảng](DANH_MUC.md) liên kết trực tiếp đến từng mục trong báo cáo Word. Hình 2.1 và 2.2 là sơ đồ. Các hình còn lại biểu diễn số liệu thực nghiệm. Thư mục [hinh](hinh/) có thêm biểu trưng trang bìa. [Các bảng CSV](bang/) giữ dấu phẩy thập phân và cách làm tròn của bản Word.

## Đối chiếu nhanh

Chạy từ thư mục gốc của một bản sao GitHub. Lệnh đầu chỉ cần Python 3.12. Lệnh sau dùng môi trường đã cài theo [README](../../README.md) và chỉ đọc danh mục nguồn trên máy.

```powershell
python scripts/verify_report.py
.\.venv\Scripts\python.exe scripts/restore_commons.py
```

Lệnh thứ nhất kiểm tra mã băm của ba tệp kết quả xác nhận và đối chiếu 11 bảng định lượng từ Bảng 3.1 đến 3.10 và A.1. Sáu bảng còn lại trình bày lý thuyết và thiết kế nghiên cứu.

| Phần | Dữ liệu để kiểm tra | Cách đọc |
| --- | --- | --- |
| Mục 1.1–1.9 | [Đối chiếu với bài báo](../paper_mapping.md), [định nghĩa đặc trưng](../features.md) | Tách kết quả gốc và phần phát triển trên dữ liệu riêng |
| Hình 2.1 và 2.2 | [Vùng mã hóa](../../src/dt083/partial_corpus.py), [vị trí lấy mẫu](../../src/dt083/sampling.py) | Đoạn 64 KiB, tối đa 256 KiB mỗi tệp |
| Hình 3.1 và Bảng 3.1 | [Nhánh tác giả](du-lieu/author/) | Sáu nhóm, năm kích thước, 30 lượt mỗi tổ hợp. Lấy cột f1_mean |
| Bảng 3.2 | [Dữ liệu tổng hợp](du-lieu/tong-hop/) | Lọc segment_kib = 64, policy = interior |
| Hình 3.2–3.4, 3.6 và Bảng 3.3, 3.4, 3.6, A.1 | [Kết quả v1](du-lieu/v1/) | Tổng hợp ba seed 42, 123, 2026. Lấy độ lệch chuẩn mẫu giữa các seed |
| Hình 3.5, 3.7, 3.8 và Bảng 3.5, 3.7–3.10 | [Kết quả v2](du-lieu/v2/) | 110 nhóm xác nhận. Recall chính lấy trung bình hai tỷ lệ 5% và 10%. Số đếm TP, FP, TN, FN bao gồm các tỷ lệ khác |

Các tệp trong `du-lieu` là bản đối chiếu chọn từ kết quả đã chạy. Nhật ký xác nhận ghi cả mã băm của những tệp chỉ lưu cục bộ. Dữ liệu thô, khóa thử nghiệm, thông tin phục hồi và mô hình cục bộ không được phân phối. [Kết quả đánh giá v1](../partial_final_report.md) và [kết quả v2](../quality_v2_final_report.md) giải thích đầy đủ chỉ số và giới hạn.

## Chạy lại trên dữ liệu Commons

Các [danh mục](nguon/) ghi URL nguồn, tác giả, giấy phép, ngày truy cập, kích thước và SHA-256. Nguồn được thu thập ngày 30/11/2026. Tệp pilot.json và full.json ghi cách chia 150 nguồn v1. Trong 220 nguồn v2, một tệp MPO bị loại trước khi chia 109 nhóm validation và 110 nhóm xác nhận.

Chỉ thực hiện phần này khi muốn chạy lại thí nghiệm dài. Dùng một bản sao mới để giữ kết quả cũ. Mỗi lệnh tải lại kiểm tra kích thước và SHA-256. Nếu nhà cung cấp đổi nội dung hoặc gỡ tệp, quy trình có thể dừng. Giữ nguyên danh sách nguồn khi so sánh với báo cáo. Đọc điều khoản sử dụng tại URL giấy phép của từng tệp.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py -X utf8 scripts/restore_commons.py --fetch v1
& $py -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_pilot.json --run partial-real-pilot-01
& $py -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_full.json --run partial-real-full-01
& $py -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_smoke.json --run quality-v2-smoke-new
```

Để tái hiện vòng xác nhận sau khi đã huấn luyện xong v1, dùng tiếp các lệnh sau. V2 cần bộ mô hình seed 42 và tệp chia nhóm trong lần chạy `partial-real-full-01`. Các lệnh sau giữ nguyên cấu hình đã chọn. Kết quả trên tập đã xem chỉ phục vụ tái lập. Một giả thuyết mới cần tập xác nhận mới.

```powershell
& $py -X utf8 scripts/restore_commons.py --fetch v2
& $py -X utf8 scripts/run_quality.py pipeline --config configs/quality_v2_confirm.json --run quality-v2-confirm-rebuild
& $py -X utf8 scripts/run_quality.py lock --config configs/quality_v2_confirm.json --run quality-v2-confirm-rebuild
& $py -X utf8 scripts/run_quality.py confirm --config configs/quality_v2_confirm.json --run quality-v2-confirm-rebuild
```

Mỗi lần tạo biến thể dùng khóa ngẫu nhiên mới nên không thể kỳ vọng bản mã, mô hình hoặc điểm số trùng khớp từng byte. Các lệnh replay trong hồ sơ lịch sử yêu cầu tệp cục bộ của lần chạy tương ứng.

## Nhánh Random Forest của tác giả

Dùng môi trường riêng cho notebook. Phiên bản nguồn được cố định ở [commit 7645cac](https://github.com/francasino/Ransomware_analysis/tree/7645cacfb304aa8666f109cba758a3933c579819). Kiểm tra [mã băm của năm bộ CSV](du-lieu/author/data_checksums.json) khi tải lại. Tác giả giữ quyền đối với các tệp gốc.

```powershell
python -m venv .venv-author
.\.venv-author\Scripts\python.exe -m pip install -r docs/bao-cao/du-lieu/author/requirements-lock.txt
.\.venv\Scripts\python.exe -X utf8 scripts/fetch_references.py
.\.venv-author\Scripts\python.exe -X utf8 scripts/run_author_notebook.py --run author-rf-new
```

## Tài liệu thuyết trình bổ sung

Trên Windows có Times New Roman, chạy `scripts/create_final_presentation.py` bằng Python của môi trường chính để tạo 15 slide từ số liệu trong thư mục này. Nếu cần tạo lời thuyết trình, cài thêm `python-docx` rồi chạy `scripts/create_speaker_script.py`. Hai tiện ích này ghi vào `output/bao_cao_cuoi_ky` và độc lập với các lệnh thí nghiệm.
