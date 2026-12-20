# Trạng thái thực nghiệm và bàn giao

## Quality-v2 nghiệm thu — 2026-12-01, từ09:47 (+07:00)

**R01–R09 đã có bằng chứng hoàn tất nghiên cứu**, với kết quả âm: không xác nhận E2 cải thiện soE1. Pipeline thực kết thúc confirmation/benchmark09:23, report/package tự động09:25, audit cuối09:47. Run chính `quality-v2-confirm-02`; [báo cáo](quality_v2_final_report.md), [nghiệm thu/tái lập](quality_v2_handoff.md), [kế hoạch](KE_HOACH_NANG_CHAT_LUONG_NGHIEN_CUU.md).

- 219 new groups sau loại1 MPO,109 validation/110 confirmation, audit đối chiếu toàn150 nguồn v1;75 train/75 unused v1. Primary seed42, targets5/10%,36 E2 bundles và16 rules khóa trước test.
- 49280 confirmation predictions,195552 trace reads,24640 benchmark jobs. Primary recall E1=8.33%, E2=5.15%; delta=-3.18pp, paired group CI95%[-5.53;-1.06]pp (2000 reps). E1 FPR original2.73%/GZIP6.36%; E2 1.82%/4.55%. Không bảo đảm FPR quần thể5% và không tuning sau test.
- 102 tests đạt trong cả .venv/.venv-repro. Full validation replay585984 scores/96 selected decisions đạt; fresh smoke/replay sau import fix và receipt resume đạt. Final audit kiểm6132 file/16800 training-segment round-trips, weights/labels/cohorts/budget/metrics/CI/benchmark và mọi v1 reference hashes.
- Gói mới `results/DT083_quality_v2_quality-v2-confirm-02.zip`, verification tại `results/quality-v2-confirm-02_package_verification.json`; loại khóa/private/raw/third-party corpus bytes, ZIP v1 giữ nguyên. Nguồn thứ hai ngoài Commons, calibration và sampling thông minh là hướng tiếp theo, không phải kết quả đã đo.

Các mục đang chạy/BLOCKED bên dưới giữ lịch sử trước nghiệm thu; không phải trạng thái hiện tại.

## V2 tiếp tục sau sửa import — 2026-12-01, từ08:41 (+07:00)

Đã tải đủ220/220 nguồn mới. Supervisor cũ dừng khi importer phát hiện một tệp ảnh actual MPO có metadata JPEG, chưa mở confirmation. Đã thêm content-format preflight/exclusion riêng v2, giữ nguyên v1; chạy tiếp bằng `quality-v2-confirm-02`, log tại `runs/quality-v2-acquisition-01/supervisor-20261201.log` và `.err.log`.

R03 đã đạt source audit:219 new groups sau loại1 MPO,109 validation/110 confirmation; train75 nhóm v1 và unused75, partitions không giao source/group/hash. Run01 lỗi được giữ để audit. R04/R05 đang chạy lại trên validation mới trước lock, **chưa có kết quả confirmation v2** tại thời điểm cập nhật này. Các số21/220 ở mục lịch sử buổi tối bên dưới đã được giải quyết.

## Quality-v2 đang triển khai — 2026-11-30, buổi tối (+07:00)

Đây là kế hoạch nghiên cứu mới, tách khỏi nghiệm thu vòng một bên dưới. **Chưa mở confirmation v2; chưa có kết luận cải thiện được xác nhận.** Đọc [kế hoạch vòng hai](KE_HOACH_NANG_CHAT_LUONG_NGHIEN_CUU.md), [protocol](quality_v2_protocol.md), [báo cáo development](quality_v2_development_report.md) và [hướng dẫn](quality_v2_usage.md).

- R01/R02 có bằng chứng: hashes toàn run/ZIP v1 giữ nguyên; phân tích hậu nghiệm8400 uniform file observations và kiểm byte thật3443 segments, feature/overlap/error/k1-k2 tables có truy nguyên.
- E0/E1/E2 có CLI/schema riêng dưới dt083.quality_v2; threshold selection theo FPR5/10%, bank mixed cutoff25/50%, matched A/B/C caps/groups và class/group/source weights. Smoke03/fresh01 và pilot01 là exploratory trên nguồn cũ, phải chạy lại selection trên validation mới.
- **101 tests đạt ở cả hai venv**, JUnit results/tests-quality-v2-development*.xml. Replay smoke v2 có8960 score rows/32 selected decisions khớp tolerance1e-12, mọi reference v1 hashes không đổi. V1 full resume vẫn đạt; không ghi đè ZIP v1 đã nghiệm thu.
- Pilot cũ30 train/15 validation groups đã đo fit/score/search/resources. Target5 có E1 primary recall0.02778, E2 0.05556; target10 E2 kém E1. Đây không phải confirmation và0/15 FP không chứng minh population FPR0.
- Plan acquisition220 files mới, exclude toàn150 v1; tải21/220 tại19:18. Collector/supervisor **đang chạy nền**, HTTP429 chờ600s đúng Retry-After. Trạng thái live: runs/quality-v2-acquisition-01/status.json, collector.log và supervisor.log. Chưa đủ200 groups sau near-duplicate audit nên R03 chưa DONE, R06/R07 chưa nghiệm thu.
- Supervisor tự nối tiếp development/lock/confirmation/report/package khi acquisition và gates đạt; lỗi/thiếu nguồn/lock mismatch dừng rõ. Package v2 tên riêng, loại keys/private/raw bytes; package development không đồng nghĩa bàn giao confirmation cuối.

## Nghiệm thu T07–T10 — 2026-11-30, sau 16:06 (+07:00)

**Đã hoàn tất pipeline và bàn giao cho ma trận 64 KiB/đoạn, budget 256 KiB/tệp, ba seed 42/123/2026 đã khóa trước test.** Báo cáo chính: [partial_final_report](partial_final_report.md); hướng dẫn kiểm tra/tái lập: [partial_handoff](partial_handoff.md). Các cập nhật BLOCKED/16 file dưới đây là lịch sử trước khi downloader hoàn tất.

- Nguồn thực: 150 Commons files/98,758,674 byte đã kiểm chứng; pilot 25 và full 125 nguồn/nhóm không giao nhau, JPEG/PNG/PDF/OGG/WebM.
- Full `partial-real-full-01` đủ 7 stage: 3.500 biến thể, 50.400 predictions, 159.176 sample reads, 100.800 benchmark jobs. Final review recompute metrics/paired group CI, giải mã toàn corpus và kiểm model/config/source/output hashes/cohort/budget đều đạt; 6.250 nonces không trùng. Artifact `results/final_review/verification.json` trong run.
- Uniform recall mean 0.5021–0.5887 và FPR 0.1267–0.2333; adaptive giữ nguyên predictions, giảm byte trung bình 21.93–26.15%. Prevalence nhân tạo 92.86%; không quảng bá precision hay kết quả như ransomware detection thực tế.
- 86 tests cuối đạt cả hai venv; fresh smoke `partial-handoff-fresh-20261130`/resume/replay đạt; pilot thực replay độc lập đạt 3.360 predictions/10.721 reads. `results/tests-final*.xml`, `final_environment.json` và replay artifacts là bằng chứng.
- ZIP và checksum: `results/DT083_submission.zip`, `submission_sha256.txt`; CRC/per-entry hashes/required docs/model provenance/key and third-party corpus byte exclusion kiểm ở `submission_verification.json`.

Các size 128/256 KiB, budget khác, calibration và vị trí adaptive thông minh chưa nghiên cứu, đã hoãn trước test theo scope kiểm soát quy mô. Không coi ba seed là ba dataset độc lập. Không có tiến trình train còn cần cho ma trận đã nghiệm thu; không commit/push.

## Cập nhật nguồn thực — 2026-11-30

Đã có importer provenance/checksum/magic, exact/near-duplicate grouping trước split và collector danh sách tải giới hạn. Plan Commons có 150 file/98,758,674 planned bytes thuộc JPEG/PNG/PDF/OGG/WebM. Đã kiểm chứng tải **16 JPEG/11,471,567 byte**, prepare `partial-real-import-check-01` cho **16 nguồn/16 nhóm**. Chưa chạy pilot/full nguồn thực; T07 đang BLOCKED bởi HTTP 429 lặp lại, Retry-After 600 giây. Trạng thái và thời điểm retry trong `runs/partial-acquisition-20261130/acquisition_status.json`; hướng dẫn tiếp tục tại [nguồn thực](real_source_acquisition.md).

**86 tests đạt ở cả .venv và .venv-repro**, JUnit `results/tests-real-import.xml` và `tests-real-import-fresh.xml`. Smoke revision mới `partial-smoke-20261130-01` đủ 7 stage, resume/replay đạt; 300 predictions/678 reads, audit mandatory không giao hash qua split. Có cohort một đoạn/nhiều đoạn, FPR control riêng, benchmark summary và stopping ablation. Field counts mới là `n_negative`/`n_positive`; toàn bộ kết quả model đã báo cáo hiện vẫn thuộc synthetic.

Full gate đã triển khai: >=100 nguồn/nhóm, >=4 họ định dạng, pilot thực hoàn tất, không giao source/group/work/hash với full, matching segment size. Không có bằng chứng đủ điều kiện chỉ từ metadata plan; không đánh dấu T07–T10 hoàn thành.

## Cập nhật nghiên cứu mã hóa một phần — 2026-11-29

Đã triển khai CLI `scripts/run_partial.py` và các module corpus/sampling/file inference/evaluation/reporting mới. T01–T06 có smoke tích hợp và bằng chứng; T07 đang thực hiện pilot tổng hợp, phần nguồn thực và nghiên cứu chính thức chưa hoàn tất. Đọc [kết quả mới](partial_encryption_results.md), [protocol](partial_encryption_protocol.md) và [bảng tiến độ](KE_HOACH_PHAT_TRIEN.md).

80 tests đạt ở `.venv` và `.venv-repro` (`results/tests-partial*.xml`). `partial-smoke-03` có 60 nguồn/12 nhóm/300 biến thể, kiểm tra nguồn/round-trip/nonce/hash đạt; replay 300 predictions/678 reads giống semantic outputs và score trong tolerance 1e-12. Pilot `partial-pilot-01` dùng 50 nguồn tổng hợp/10 nhóm/1400 biến thể. Các số lịch sử phía dưới thuộc pipeline segment-level cũ, không đổi thành kết quả nghiên cứu file-level.


Tài liệu này sinh từ artifact đã lưu; không tự điền kết quả chưa đo. Các đường dẫn tương đối với DT083.

## Đã triển khai

CLI từng bước và pipeline; nguồn tổng hợp TXT/CSV/PDF/PNG/JPEG; manifest/SHA256; group split; nén ZIP/GZIP/BZIP2/AES-GCM, round-trip; sáu feature; B0/B1/M1/M2; validation threshold/model lock; subgroup/error/speed artifacts; demo; tài liệu tiếng Việt và gói nộp không kèm reference upstream/khóa.

## Dữ liệu đã thực sự tải/tạo

Tải PDF bài báo, notebook/code để đọc, năm ZIP feature CSV, metadata Zenodo. Commit 7645cacfb304aa8666f109cba758a3933c579819, SHA256 từng file trong references/downloads.json; mọi download đều thành công. Không tải/chạy malware. Không tải raw archive Zenodo và không có nguồn public trong corpus kiểm soát.

- **smoke**: 60 source files / 12 template groups; 18002344 byte source; 300 derivatives; 594 segment rows gồm original/size/policy; 24 model/seed/size/policy evaluations.
- **full**: 360 source files / 12 template groups; 438613171 byte source; 1800 derivatives; 17109 segment rows gồm original/size/policy; 72 model/seed/size/policy evaluations.

## Kiểm thử và tái lập

- Môi trường chính: 28 tests, 0 failures, 0 errors.
- Môi trường mới từ requirements-lock: 28 tests, 0 failures, 0 errors.
- results/verification.json kiểm tra nguồn/dẫn xuất, group/hash leakage, test sets giống nhau và model checksum.
- .venv-repro là môi trường mới độc lập, không dùng system-site-packages; fresh_environment.json ghi đối chiếu lock.
- CSV tham khảo: 5 size × 10 folds × 3 seed = 150 lượt fit/evaluate; giới hạn row split trong author_reference/protocol.json.

## Kết quả corpus kiểm soát — 64 KiB, interior

| model | precision | recall | f1 | fpr_archive | ms/segment read→features→predict |
| --- | --- | --- | --- | --- | --- |
| B0 | 0.8994 ± 0.0138 | 0.9722 ± 0.0172 | 0.9342 ± 0.0029 | 0.0370 ± 0.0062 | 0.410 |
| B1 | 0.8758 ± 0.0150 | 0.9782 ± 0.0034 | 0.9241 ± 0.0091 | 0.0471 ± 0.0066 | 0.559 |
| M1 | 0.9744 ± 0.0094 | 0.9841 ± 0.0225 | 0.9792 ± 0.0159 | 0.0087 ± 0.0030 | 1.714 |
| M2 | 0.9707 ± 0.0062 | 0.9861 ± 0.0191 | 0.9783 ± 0.0121 | 0.0101 ± 0.0020 | 3.232 |

Mean±sample SD ba seed trên cùng corpus, không CI. Các size/policy còn lại trong runs/full/results/RESULTS.md. Chỉ cấp đoạn compressed/encrypted, không phải ransomware detection rates.

## Kết quả tham khảo CSV tác giả

Xem results/author_reference/RESULTS.md. Đây là đường đối chiếu chọn lọc, không bảo đảm độc lập nguồn và không có raw byte speed. Không tuyên bố vượt paper.

## Chi phí full và giới hạn

Whole experiment wall time đã đo: 1870.61 s. Đây bao gồm sinh/nén/mã hóa/train/artifact, không phải detection latency.

| stage | seconds |
| --- | --- |
| prepare | 232.076 |
| derive | 428.497 |
| split | 0.410 |
| extract | 694.692 |
| train | 394.998 |
| benchmark | 117.385 |
| report | 1.950 |

Không còn bước thực thi thiết kế hiện tại bị sandbox chặn sau khi đã chạy ngoài sandbox. Các phần chưa thực hiện: raw Zenodo 6.3 GB; corpus public với 300–600 nguồn độc lập; own 512/1024 KiB; bootstrap group CI; model calibration; partial encryption và file-write/process sensor; báo cáo hoàn chỉnh/slide/video ngoài dàn ý.

360 tệp full chỉ có 12 group. Điều kiện độc lập/đại diện của tài liệu thực chưa đạt. Framework sinh chung vẫn có thể tạo phụ thuộc giữa các họ. Header margin và size filtering có bias, đọc dataset/error cards trước khi diễn giải.

## Lệnh dùng tiếp

Chạy trong DT083:

```powershell
.\.venv\Scripts\python.exe -X utf8 scripts/run.py demo --config configs/full.json --run full --file data/derived/waves_01_png__aesgcm.bin --model M2 --seed 42 --kib 64 --policy interior
.\.venv\Scripts\python.exe -X utf8 scripts/run.py pipeline --config configs/full.json --run full-new
.\.venv\Scripts\python.exe -X utf8 scripts/fetch_zenodo_raw.py
```

Lệnh raw là tùy chọn, chưa được chạy và không tự đưa archive vào training. Để tái tạo gói sau thay đổi artifact: scripts/package_submission.py. Hướng dẫn đầy đủ ở README.md.
