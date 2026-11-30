# Kết quả triển khai mã hóa một phần

Ngày đo đầu: 2026-11-29; cập nhật cuối 2026-11-30, Asia/Saigon. Các bảng bên dưới giữ lịch sử synthetic. **Kết quả nguồn thực và nghiệm thu T07–T10 cho ma trận 64 KiB/256 KiB budget đã hoàn tất**, xem [báo cáo cuối](partial_final_report.md) và [bàn giao](partial_handoff.md). Trạng thái 16/150/BLOCKED bên dưới là lịch sử buổi sáng, đã được giải quyết.

## Cập nhật triển khai buổi sáng 2026-11-30 (lịch sử)

Importer nguồn thực, grouping duplicate/near-duplicate và full admission gate đã có. Metadata plan có 150 file/98.76 MB; mới tải kiểm chứng 16 JPEG/11,471,567 byte do HTTP 429/Retry-After 600 giây lặp lại. Import-check thực có 16 nguồn/16 nhóm, chỉ kiểm tra dữ liệu, chưa có kết quả model trên nguồn thực. Xem `docs/real_source_acquisition.md` và `runs/partial-acquisition-20261130/acquisition_status.json`.

86 tests đạt trong hai môi trường. `partial-smoke-20261130-01` đủ 7 stage trên revision mới; resume/replay đạt 300 predictions/678 reads, audit đoạn mandatory đạt. CSV mới dùng `n_negative`/`n_positive`; báo cáo mới nhận diện corpus kind đúng. `cohort_metrics.csv`, `benchmark_summary.csv` và `stopping_ablation.csv` bổ sung cohort chỉ một đoạn, đối chứng âm riêng và ablation tắt stopping. Không sửa hay ép lock lịch sử dùng code mới.

## Bằng chứng kỹ thuật

- Baseline mới `runs/baseline-before-partial-01`: 60 nguồn, 12 nhóm, 300 derivatives, 594 segment rows, 24 evaluations. Audit nguồn/hash/group/model lock/cùng test IDs đạt. Kết quả `runs/full` cũ được giữ nguyên.
- 80 tests đạt trong `.venv` và `.venv-repro`; JUnit tại `results/tests-partial.xml` và `results/tests-partial-fresh.xml`. Dependency lock không thay đổi.
- `runs/partial-smoke-03`: đủ 7 stage, 60 nguồn/12 nhóm, 300 biến thể; 420 nonce không trùng, round-trip và checksum nguồn đạt.
- Replay smoke đọc lại cùng corpus và model: 300 file predictions, 678 segment reads; prediction/stop reason/byte counts giống hệt, scores sai số tuyệt đối tối đa 1e-12. Xem `results/replay_verification.json` của run.
- Resume smoke không nhân đôi hoặc thay đổi predictions. Kiểm thử riêng bao phủ ngắt stage, retry trong workspace cô lập và từ chối model bị sửa.
- Audit hash đoạn hậu kiểm đạt: smoke 1.789 rows, pilot 32.222 rows quan sát từ baseline train/validation và partial validation/test; không có hash giao split. Artifact `results/segment_leakage_audit.json` trong từng run.

## Smoke — 64 KiB, budget 256 KiB, seed 42

Mỗi model/sampler có 75 file test, gồm 15 negatives và 60 positives, từ 3 template groups. 25/75 file inconclusive vì thiếu byte cho một đoạn. Trên mẫu số tất cả đầu vào:

| Model | Sampler | Recall | FPR | Byte đọc trung bình |
| --- | --- | --- | --- | --- |
| B0 | uniform | 0.2000 | 0/15 | 157286.40 |
| B0 | adaptive | 0.2000 | 0/15 | 138936.32 |
| M1 | uniform | 0.2000 | 0/15 | 157286.40 |
| M1 | adaptive | 0.2000 | 0/15 | 138936.32 |

Adaptive tiết kiệm 11.67% byte trung bình so với fixed uniform với cùng cảnh báo trên cohort này. Recall tỷ lệ 10% là 2/45 = 4.44%; ratio 100% là 10/15 = 66.67%, đã tính positive inconclusive là miss. Điều này cho thấy baseline nhận diện đoạn mã hóa toàn bộ suy giảm mạnh trên tệp mã hóa ít byte. Không có bằng chứng cải thiện chất lượng từ adaptive stopping.

Nguồn số liệu: `runs/partial-smoke-03/results/test/file_metrics.csv`, `subgroup_metrics.csv`, `file_predictions.csv`. Hình: `figures/quality_cost.png`. Resource summary: 18,002,344 byte source, 90,011,720 byte derived; span prepare→report 63.71 giây, gồm workspace copy/hash/commit và tác động chạy đồng thời. Đây không phải detection latency.

## Pilot tổng hợp — 64 KiB, budget 256 KiB, seed 42

`runs/partial-pilot-01`: 50 nguồn từ 10 template groups, 1.400 biến thể original/GZIP, ratios 0/5/10/25/50/100%, ba layout cho ratio trung gian. Bốn model và sáu sampler. Test gồm 280 file mỗi model/sampler, từ 2 groups, trong đó 260 positives và 20 negatives. Đây là prevalence do thiết kế, không phải prevalence thực tế. Uniform/adaptive có 40% inconclusive.

| Model | Uniform recall | Adaptive recall | Uniform mean bytes | Adaptive mean bytes |
| --- | --- | --- | --- | --- |
| B0 | 0.219231 | 0.219231 | 131072.00 | 110006.86 |
| B1 | 0.234615 | 0.234615 | 131072.00 | 109304.69 |
| M1 | 0.234615 | 0.234615 | 131072.00 | 109070.63 |
| M2 | 0.234615 | 0.234615 | 131072.00 | 109070.63 |

FPR quan sát là 0/20 ở cả bốn model và mọi sampler; không suy ra FPR thật bằng 0. Adaptive tiết kiệm khoảng 16.1–16.8% byte so với uniform; đây là lợi ích dừng sớm trên cùng chuỗi vị trí, không phải chọn vị trí thông minh. Legacy có miền/giới hạn mẫu khác và chỉ là đối chiếu hành vi cũ.

Nguồn: `runs/partial-pilot-01/results/test/file_metrics.csv`, `subgroup_metrics.csv`, `paired_comparisons.csv`, `confidence_intervals.csv`, `error_cases.csv`. Group bootstrap 1000 replicates chỉ có 2 nhóm test: CI có thể hẹp/thoái hóa, không chứng minh tổng quát hóa. Bảng benchmark đọc thật và protocol nằm trong cùng thư mục test; đọc `resource_summary.json` để phân biệt chi phí toàn run và timing inference. Span prepare→report đo được 390.29 giây, gồm workspace copy/hash/commit; derived bytes 347,409,832. Không coi span này là detection latency hoặc dự báo cho nguồn thực.

Trong CSV metrics, các trường `n_compressed`/`n_encrypted` được kế thừa từ helper cũ, tương ứng **số negative/positive theo nhãn mô phỏng cấp tệp**; negative bao gồm original control và GZIP control. Không diễn giải `n_compressed` là số archive trong bảng file-level. `fpr` đã đổi tên từ helper segment-level.

## Phần còn thiếu tại phiên buổi sáng (đã xử lý ở báo cáo cuối)

Importer provenance/license, duplicate/near-duplicate grouping và audit đoạn bắt buộc đã bổ sung ngày 2026-11-30. Còn thiếu corpus thực đủ >=100 nguồn/4 họ định dạng (tải đang bị HTTP 429), pilot thực, test chính thức 3 seed và size mở rộng trên cohort chung. Config full nguồn thực chỉ được chạy khi vượt admission gate; config full synthetic cũ tiếp tục bị từ chối ngoài dry-run. Dry-run không tự điền time estimate khi chưa có pilot phù hợp nguồn/size đó.

T07 cần tải đủ danh sách nguồn đã chốt, nhập toàn inventory và tách whole groups pilot/full trước model outputs. T08–T10 cần holdout thực mới, lock trước test, benchmark trong điều kiện tài nguyên đã khai báo, báo cáo cuối và tái lập lại trên corpus đó. Không dùng các nguồn đã xem kết quả pilot để khẳng định một thiết kế sửa sau đó được đánh giá độc lập.
