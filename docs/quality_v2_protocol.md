# Protocol vòng hai — quality-v2

Đăng ký ngày2026-11-30, sửa eligibility ngày2026-12-01 trước confirmation lock. Confirmation thực của quality-v2-confirm-02 mở08:54:39 và hoàn tất09:23:09 ngày2026-12-01; audit cuối09:47 đạt. Không có cải thiện chất lượng được xác nhận theo tiêu chí đã đăng ký; không đổi protocol/model/rule sau test. Đọc `quality_v2_final_report.md`, `quality_v2_handoff.md` và `KE_HOACH_NANG_CHAT_LUONG_NGHIEN_CUU.md`.

Cập nhật eligibility trước confirmation ngày2026-12-01: nguồn mới chỉ nhận JPEG/PNG đúng định dạng Pillow xác minh và PDF/OGG/WebM đúng magic signature như importer v1. Metadata MIME có thể khác actual container: exclude, không convert/retag theo kết quả model; ghi ID/declared type/actual format/hash. Một MPO khai báo JPEG đã bị loại, acquisition220 còn219 nguồn/nhóm đủ điều kiện; fixed split109 validation/110 confirmation. Thay đổi này thực hiện sau lỗi prepare run01 nhưng trước bất kỳ confirmation feature/score nào; run02 mới giữ code/config hash nhất quán, không sửa lock cũ.

## Bảo toàn và phân vùng

V1 code/feature semantics, run `partial-real-full-01`, snapshot, model và ZIP cũ giữ nguyên. V2 đặt module trong subpackage `dt083.quality_v2` để không đổi code hash glob cấp trên của v1. Bản tham chiếu hash đọc-only tại `runs/quality-v2-development-audit-01/results/baseline_reference.json`. ZIP v2 phải tên riêng. Không dùng công cụ package v1 để ghi đè gói đã nghiệm thu.

Toàn bộ 150 nguồn v1 là development/train đã được xem; mọi phân tích FP/FN từ đó là hậu nghiệm. Nguồn mới đối chiếu work/source/group/SHA, image dHash <=4 và shared aligned chunks 64 KiB với toàn bộ v1, đồng thời nhóm trong corpus mới trước phân vùng. Mục tiêu thêm >=200 nhóm: khoảng 100 validation, 100 confirmation. Source thiếu/sai provenance, known encryption và positive ratio làm tròn 0 phải có exclusions.

Partition cố định trước feature/model: train dùng v1, validation/confirmation mới xếp theo salted SHA256 group ID, cân bằng định dạng khi có thể, cùng group luôn đi cùng partition. Confirmation chỉ metadata audit/hash được truy cập trước lock; selection/training không được loader cung cấp feature/nhãn confirmation. Đổi seed không tạo holdout mới. Nếu chưa đủ nguồn, kết quả chỉ exploratory và không đánh dấu R06/R07 đạt.

## Ma trận đã khai báo

64 KiB, 256 KiB budget, margin 0, uniform positions v1. Original/GZIP, ratios 0/5/10/25/50/100%, head/middle/scattered cho partial; không nhân controls 0 và full 100 theo layout. AES-GCM metadata/private ngoài classifier, kiểm tra round-trip và bytes ngoài vùng; seed chỉ điều khiển vùng/vị trí, không key/nonce. Seed chính 42; seed 123/2026 chỉ sensitivity của model RNG trên cùng partition. Mọi đầu ra phải có task/schema/model ID v2, không sửa bundle v1.

E0 gồm B0/B1/M1/M2 bundle v1 seed 42 (sensitivity dùng bundle seed tương ứng), threshold và k=1 cũ. E1 giữ nguyên các bundle đó, RF grid 0.30..0.95 bước 0.05 cộng 1.00; B0 grid quantiles q=0..1 bước 0.01 lấy chỉ từ train/development score, cộng nextafter(max,+inf) để biểu diễn no-alert candidate. Grid được xuất trước selection; không lấy quantile confirmation.

Targets 5% primary và 10% phụ. File alert là >=k positive segments, k in {1,2}, score>=threshold; tệp không đủ một đoạn là inconclusive, positives inconclusive tính miss. Trọng số primary: mỗi source group ngang nhau, trong group mỗi source ngang nhau, mỗi base ngang nhau, mỗi layout trong ratio ngang nhau; recall ratio 5/10 được lấy trung bình đều. Original/GZIP FPR kiểm riêng bằng cùng source weighting; joint control FPR là trung bình đều hai control. Candidate khả thi khi FPR hai control đều <=target. Trong feasible chọn primary recall cao nhất, rồi total-positive ratio-macro recall, joint FPR thấp, candidate ID ổn định. Thiếu lớp/ratio/control phải dừng rõ; không có feasible candidate trả trạng thái riêng, không nới target. No-alert candidate recall=0 được hiển thị nguyên trạng.

E2 M1/M2, RF hyperparameters v1, nhãn overlap>=25% chính hoặc >=50% phụ; positive overlap thấp hơn cutoff loại fitting, không gán âm. Một bank đoạn train có overlap 0, 0.125, 0.25, 0.375, 0.50, 0.75, 1.0; truth chỉ dùng label/audit. Bank và số đoạn/group được khóa trước fitting. Ablation A full-encryption+compressed negatives; B thêm original negatives; C thêm mixed positives. Mỗi A/B/C có cùng group/total cap, dùng deterministic selection; các ô không đủ mẫu phải ghi missing và không bù bằng nguồn khác. Mỗi group tổng weight=1, trong group hai lớp mỗi lớp 0.5 khi đủ lớp; `class_weight=None` để không cân bằng lớp hai lần. Đăng ký số đoạn fit mặc định 16/group và không quá 16/source. So E2/E1 đều được chọn bằng validation cùng FPR target.

Primary candidate E2 lựa chọn M1/M2/C/overlap cutoff/seed42 bằng validation; E1 lựa chọn B0/B1/M1/M2 seed42 bằng cùng rule. Ghi mọi model/ablation/target/seed, không chọn best seed sau confirmation. Primary contrast E2–E1 tại target5%, uniform. Nếu E2 infeasible hoặc không hơn development, E1 được giữ làm output chính và E2 vẫn báo kết quả âm; không mở vô hạn model grid.

## Selection, lock và timing

Được score-cache validation fixed uniform một lần để tìm threshold; thời gian này là selection cost, không phải inference latency. Features không đổi. Lock hash code/config/feature schema/environment, source partitions/manifests/old reference, model bundles, selected candidates/grid, weights và primary contrast trước confirmation. Loader confirmation từ chối thiếu/mismatch lock; không append/overwrite predictions theo rule mới. Resume chỉ dùng stage DONE khớp inputs/code/outputs.

Benchmark ứng viên đã khóa đọc byte thật và feature theo yêu cầu, không score-cache, có warm-up/shuffle/repeats, CPU/RSS, OS-cache limitation. Adaptive chỉ áp dụng k-positive đơn điệu và cùng offsets; stop>=2 segments và đủ positives. Equality fixed/adaptive là invariant, không chứng minh tăng recall.

## Bất định và kết luận

Paired group bootstrap 2000 replicates, RNG seed20261130; nguồn/group giữ trọn mọi variants. Báo paired primary-recall delta và FPR delta riêng original/GZIP/joint, FPR observed và upper uncertainty. Với zero FP, bootstrap suy biến không chứng minh zero population FPR: thêm group-any-false-alert rate và exact binomial Clopper–Pearson CI (giả định groups độc lập). Không gọi group CI là file-FPR CI.

Chỉ xác nhận cải thiện khi primary paired recall CI hoàn toàn >0, observed confirmation FPR từng control <=5% và công bố toàn bộ FPR trade-off/uncertainty; mốc thực tiễn +5 percentage points chỉ dùng đánh giá, không lựa dữ liệu. Nếu CI rộng thì kết luận chưa đủ bằng chứng population FPR. Seed/model/subgroup/target10 là secondary exploratory. PR/ROC và prevalence scenarios 1/5/10% dùng mô tả sau lock, không chỉnh threshold từ confirmation. Zero observed FPR không được gọi precision scenario100% là bảo đảm.

Mọi thay đổi protocol tiếp theo phải ghi trước confirmation. Môi trường tái lập và artifacts resource pilot ghi từ run thật, không cam kết giờ hoàn tất. R01–R09 chỉ DONE có bằng chứng; nghiên cứu còn thiếu nguồn xác nhận phải được ghi chưa hoàn thành.

## V?n h?nh hi?n t?i

Collector m?i ch?n metadata 220 file (44 m?i JPEG/PNG/PDF/OGG/WebM), lo?i ID/work/server hash c?a to?n b? v1 tr??c fetch. Sau t?i c?n ph?i near-duplicate audit theo byte; 220 file d? ki?n kh?ng ??ng ngh?a c? >=200 nh?m ?? ?i?u ki?n. Ti?n tr?nh t?i ghi collector.log/status.json v? tu?n th? Retry-After. Supervisor ch? ch?y development/lock/confirmation n?u acquisition ho?n t?t v? gates ngu?n/weights/code ??t; l?i ho?c thi?u nh?m d?ng r?, kh?ng ??nh d?u confirmation ho?n t?t. Ngu?n ngo?i Commons ch?a c?, ph?i ghi gi?i h?n chuy?n mi?n.
