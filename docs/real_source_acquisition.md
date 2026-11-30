# Nhập nguồn thực và điều kiện chạy full

Ngày: 2026-11-30 (Asia/Saigon). Đây là phần tiếp tục T07. Trạng thái tải thực tế được ghi trong `runs/partial-acquisition-20261130/`, không suy từ danh sách metadata rằng byte đã tải thành công.

**Cập nhật nghiệm thu buổi chiều:** đã tải/kiểm chứng đủ 150/150 files, 98,758,674 byte; pilot 25 và full 125 nguồn/nhóm không giao nhau đã chạy xong. Full 64 KiB/256 KiB budget, 3 seeds đủ mọi stage lúc 16:06; báo cáo/tái lập ở [partial_final_report](partial_final_report.md) và [partial_handoff](partial_handoff.md). Đoạn trạng thái buổi sáng dưới đây giữ để truy nguyên sự cố tải, không phải trạng thái hiện tại.

Tại phiên bàn giao buổi sáng: 16/150 file đã kiểm chứng (11,471,567 byte, đều JPEG), importer kiểm chứng 16 nguồn/16 nhóm tại `partial-real-import-check-01`. HTTP 429 lặp lại, Retry-After 600 giây; lúc đó đã dừng tải và quy định không thử lại trước 09:33 (+07:00). Sau khi khởi động lại, tiến trình tuân thủ Retry-After và hoàn thành acquisition lúc 13:56. `partition` từ chối khi acquisition chưa đủ; pilot/full chỉ bắt đầu sau khi đủ byte kiểm chứng.

## Hợp đồng nhập

`source_import.py` chỉ nhập các file có trong manifest JSONL được chỉ định. Mỗi dòng có `source_id`, `source_group_id`, `path`, `sha256`, `size_bytes`, `source_type`, `source_url`, `license`, `license_url`, `access_date`, `work_id`, `creator`, `encryption_status`. Path tương đối với manifest, phải nằm bên trong thư mục chứa manifest; kiểm tra checksum/kích thước trước khi sao chép vào `runs/<run>/data/source`.

Các ID chỉ gồm chữ/số/gạch ngang/gạch dưới. JPEG/PNG được kiểm tra format và giải mã bằng Pillow; PDF/OGG/WebM kiểm tra magic bytes. Tệp `known_encrypted` bị loại có ghi nhận; `unknown` được giữ với diễn giải nhãn chỉ nói về biến đổi mô phỏng, không phải ground truth về mọi loại mã hóa tự nhiên.

Gộp nhóm theo declared group, work ID, SHA256 chính xác, image dHash Hamming <=4 và chia sẻ aligned chunk 64 KiB. Loại bản sao SHA nhưng giữ liên kết nhóm bắc cầu với bản còn lại. Lưu duplicate/exclusion logs, inventory, provenance và manifest đầu vào. Heuristic có thể gộp quá mức hoặc bỏ sót near-duplicate, không chứng minh độc lập ngữ nghĩa.

## Danh sách tải có giới hạn

Collector dùng API `imageinfo` của Commons: [tài liệu API](https://www.mediawiki.org/wiki/API:Imageinfo), [MIME và filesize search](https://www.mediawiki.org/wiki/Help:CirrusSearch#File_properties_search). Giới hạn hiện tại: 30 nguồn cho mỗi JPEG/PNG/PDF/audio OGG/video WebM, 300–1024 KiB/file. Đây là 5 định dạng thuộc 4 họ image/document/audio/video. Metadata chọn được 150 file, tổng planned bytes **98,758,674**; lượng byte thực nhận phải kiểm tra file/manifest sau fetch.

Chỉ chọn metadata license Public domain/CC0/CC BY/CC BY-SA, có creator và URL giấy phép. Lưu metadata gốc từ API, URL mô tả từng file, tác giả, attribution HTML, timestamp upload, ngày truy cập, server SHA1 và SHA256 cục bộ. Metadata nguồn không được coi là kiểm chứng pháp lý tuyệt đối. Không đóng gói byte bên thứ ba; `redistribution_allowed=false` cho bản sao nghiên cứu cục bộ.

Danh sách là mẫu tiện lợi theo kết quả tìm kiếm và giới hạn kích thước, không phải mẫu ngẫu nhiên đại diện toàn bộ tài liệu thực. OGG có thể bao gồm lời phát âm ngắn; PNG có thể gồm biểu đồ và ảnh chụp màn hình. Không mở/phát nội dung để chọn theo hiệu năng model.

```powershell
# Mọi lệnh chạy từ root repository.
.\.venv\Scripts\python.exe -X utf8 scripts/collect_commons.py discover
.\.venv\Scripts\python.exe -X utf8 scripts/collect_commons.py fetch
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py prepare --config configs/partial_source_inventory.json --run partial-source-inventory-01
.\.venv\Scripts\python.exe -X utf8 scripts/collect_commons.py partition --inventory-run partial-source-inventory-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_pilot.json --run partial-real-pilot-01 --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_pilot.json --run partial-real-pilot-01
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_full.json --run partial-real-full-01 --dry-run
.\.venv\Scripts\python.exe -X utf8 scripts/run_partial.py pipeline --config configs/partial_real_full.json --run partial-real-full-01
```

`discover` dùng metadata cache khi tiếp tục nhưng từ chối ghi đè acquisition plan đã chốt; dùng thư mục mới để có danh sách khác. `fetch` kiểm tra lại file đã có và chỉ tải file còn thiếu. HTTP 429 phải chờ theo `Retry-After`; không đổi endpoint/tài khoản để vượt giới hạn. Nếu fetch có lỗi, chưa partition hoặc gọi byte đó là đã thu thập.

Có thể dùng `scripts/continue_real_study.py --fetch-after 2026-11-30T09:33:00+07:00` để lần lượt fetch → inventory → whole-group partition → pilot → dry-run/disk allowance → full → analysis. Script dừng nếu một gate thất bại; không ghi đè run đã có. Khi một stage/run của lần sau đã tồn tại, tiếp tục bằng lệnh CLI `--resume` tương ứng thay vì chạy lại wrapper từ đầu.

## Pilot và holdout

Trước khi mở kết quả model, chạy importer cho toàn bộ manifest để định nhóm duplicate/near-duplicate. Partition chọn 5 file đầu mỗi định dạng theo SHA256 salted work ID cho pilot và đưa **cả nhóm liên quan** vào pilot; các nhóm còn lại dành riêng full. Lưu hash hai manifest và rule phân hoạch. Không đưa lại nguồn/group/work/hash của pilot vào full.

Full admission yêu cầu ít nhất 100 sources, 100 declared groups, 4 họ định dạng, pilot nguồn thực đủ mọi stage và audit đoạn đạt; size full phải có pilot tương ứng. Rule/hyperparameter grid vẫn khai báo trước. Source bytes được hash/kiểm tra ngoài inference, model chỉ train/validation trên split riêng trong full corpus. Segment audit baseline + tất cả partial validation candidate + test được tích hợp bắt buộc trước xuất metrics test; giao hash qua split phải làm stage thất bại.

Ma trận mới `partial_real_full.json` ưu tiên 64 KiB, budget 256 KiB, 3 seed 42/123/2026, 4 model, 6 sampler, original/GZIP, ratios 0/5/10/25/50/100%. Chưa mở test cho 128/256 KiB: cần pilot và resource gate riêng. Đây là thu hẹp chiều size/budget trước test theo thứ tự kiểm soát quy mô trong kế hoạch.

Dry-run không đọc corpus bytes hoặc predictions test: chỉ đọc manifest và progress/config/inventory của pilot nếu có. Storage allowance tính từ size metadata; estimate time dùng tổng compute stage pilot nhân tỷ lệ job upper bounds, công bố giả định cùng phân bố size/throughput và chưa tính workspace copy. Không gọi estimate là tốc độ inference hay cam kết thời gian.

Code đã thay đổi làm lock của run cũ không khớp revision hiện tại. Không sửa lock lịch sử để ép resume; dùng run mới hoặc replay bằng đúng revision đã tạo run đó.
