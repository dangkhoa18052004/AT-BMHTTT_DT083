"""Generate final descriptive tables/figures from the locked full artifacts."""
import argparse
import json
import sys
from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from dt083.common import confined, dump_json, sha256

ROOT=Path(__file__).resolve().parents[1]


def table(frame, columns, formats=None):
    formats=formats or {}
    lines=['| '+' | '.join(columns)+' |','| '+' | '.join('---' for _ in columns)+' |']
    for row in frame.to_dict('records'):
        lines.append('| '+' | '.join(formats.get(k,lambda v:str(v))(row[k]) for k in columns)+' |')
    return '\n'.join(lines)


def write(run):
    root=confined(ROOT/'runs',run)
    test=root/'results/test'
    destination=root/'results/final_review'
    destination.mkdir(parents=True,exist_ok=True)
    summary=pd.read_csv(test/'metrics_summary.csv')
    metrics=pd.read_csv(test/'file_metrics.csv')
    predictions=pd.read_csv(test/'file_predictions.csv')
    subgroups=pd.read_csv(test/'subgroup_metrics.csv')
    cohorts=pd.read_csv(test/'cohort_metrics.csv')
    timing=pd.read_csv(test/'benchmark_summary.csv')
    ci=pd.read_csv(test/'confidence_intervals.csv')
    resources=json.loads((root/'results/resource_summary.json').read_text())
    chosen=summary.loc[summary.sampler=='uniform'].set_index('model_id')
    adaptive=summary.loc[summary.sampler=='adaptive'].set_index('model_id')
    rows=[]
    for name in ['B0','B1','M1','M2']:
        f,a=chosen.loc[name],adaptive.loc[name]
        rows.append(dict(model=name,recall=f"{f.recall_mean:.4f} ± {f.recall_std:.4f}",
            FPR=f"{f.fpr_mean:.4f} ± {f.fpr_std:.4f}",
            F1=f"{f.f1_mean:.4f} ± {f.f1_std:.4f}",
            uniform_KiB=f.mean_bytes_read_mean/1024,adaptive_KiB=a.mean_bytes_read_mean/1024,
            byte_saved_pct=100*(1-a.mean_bytes_read_mean/f.mean_bytes_read_mean)))
    main=pd.DataFrame(rows)
    main.to_csv(destination/'main_comparison.csv',index=False)
    ratio=subgroups.loc[(subgroups.grouping=='requested_ratio')&(subgroups.sampler=='uniform')].copy()
    ratio['ratio']=pd.to_numeric(ratio.value)
    ratio=ratio.loc[ratio.ratio>0].groupby(['model_id','ratio']).recall.agg(['mean','std']).reset_index()
    ratio.to_csv(destination/'recall_by_ratio.csv',index=False)
    control=cohorts.loc[cohorts.cohort.str.startswith('negative_')&(cohorts.sampler=='uniform')].groupby(['model_id','cohort']).fpr.agg(['mean','std']).reset_index()
    control.to_csv(destination/'control_fpr.csv',index=False)
    latency=timing.loc[timing.sampler.isin(['uniform','adaptive'])].groupby(['model_id','sampler'])[
        ['end_to_end_median_ms','end_to_end_p95_ms','classifier_prediction_median_ms']].mean().reset_index()
    latency.to_csv(destination/'latency_summary.csv',index=False)
    figures=destination/'figures'
    figures.mkdir(exist_ok=True)
    fig,ax=plt.subplots(figsize=(7,4.3))
    for name,part in ratio.groupby('model_id'):
        ax.errorbar(part.ratio*100,part['mean'],yerr=part['std'],marker='o',capsize=3,label=name)
    ax.set(xlabel='Requested encrypted percentage of file',ylabel='File alert recall (mean ± sample SD)',ylim=(0,1.05))
    ax.grid(alpha=.2);ax.legend();fig.tight_layout();fig.savefig(figures/'recall_by_ratio.png',dpi=160);plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,4.3))
    pivot=control.pivot(index='model_id',columns='cohort',values='mean')
    pivot.plot.bar(ax=ax,rot=0)
    ax.set(xlabel='Segment classifier',ylabel='File false alert rate (mean across seeds)',ylim=(0,.45))
    ax.legend(['GZIP control','Original control']);fig.tight_layout();fig.savefig(figures/'control_fpr.png',dpi=160);plt.close(fig)
    error=pd.read_csv(test/'error_cases.csv')
    error=error.loc[error.sampler=='uniform'].groupby(['model_id','diagnostic']).size().reset_index(name='observations')
    error.to_csv(destination/'error_breakdown.csv',index=False)
    example=pd.read_csv(test/'error_cases.csv').query("sampler=='uniform'").sort_values(['split_seed','model_id','variant_id']).groupby(['model_id','diagnostic']).head(2)
    example[['split_seed','model_id','variant_id','source_type','base_transform','requested_ratio','layout','diagnostic','actual_bytes_read']].to_csv(destination/'error_examples.csv',index=False)
    per_policy=metrics.groupby(['model_id','sampler'])[['recall','fpr','mean_bytes_read']].mean().reset_index()
    per_policy.to_csv(destination/'all_policy_means.csv',index=False)
    ci.to_csv(destination/'paired_group_ci.csv',index=False)
    precision=metrics.loc[metrics.sampler=='uniform'].groupby('model_id').precision.mean()
    fmts={k:lambda v:f'{v:.2f}' for k in ['uniform_KiB','adaptive_KiB','byte_saved_pct']}
    ratio_table=ratio.pivot(index='model_id',columns='ratio',values='mean').reset_index().rename(columns={.05:'5%',.1:'10%',.25:'25%',.5:'50%',1.0:'100%'})
    ratio_markdown=table(ratio_table,['model_id','5%','10%','25%','50%','100%'],{k:lambda v:f'{v:.4f}' for k in ['5%','10%','25%','50%','100%']})
    control_markdown=table(control,['model_id','cohort','mean','std'],{'mean':lambda v:f'{v:.4f}','std':lambda v:f'{v:.4f}'})
    latency_markdown=table(latency,['model_id','sampler','end_to_end_median_ms','end_to_end_p95_ms','classifier_prediction_median_ms'],{k:lambda v:f'{v:.3f}' for k in ['end_to_end_median_ms','end_to_end_p95_ms','classifier_prediction_median_ms']})
    report=f'''# Báo cáo cuối: phát hiện mã hóa một phần và chiến lược lấy mẫu

Ngày nghiệm thu: 2026-11-30, Asia/Saigon. Run chính: `{run}`. Phạm vi nghiệm thu: 64 KiB/đoạn, budget 256 KiB/tệp, ba seed 42/123/2026. Các size 128/256 KiB và budget bổ sung được hoãn trước test, theo ưu tiên kiểm soát quy mô; chưa có kết quả để kết luận cho các chiều đó.

## Câu hỏi và dữ liệu

RQ1: model phân loại đoạn suy giảm thế nào khi chỉ một phần tệp bị mã hóa? RQ2: sampler thay đổi recall/FPR thế nào với cùng giới hạn byte? RQ3: stopping thích ứng có giảm chi phí mà giữ quyết định không?

Đã tải/kiểm chứng 150 tệp Commons, 98,758,674 byte, gồm 30 JPEG/PNG/PDF/audio OGG/video WebM mỗi loại. Metadata có URL mô tả, tác giả, license và ngày truy cập; checksum máy chủ SHA1 và SHA256 cục bộ. Đây là convenience sample theo kết quả tìm kiếm, MIME, license và kích thước 300–1024 KiB, không phải mẫu ngẫu nhiên đại diện. Không phân phối byte bên thứ ba trong submission.

Pilot riêng 25 nguồn/25 nhóm; full 125 nguồn/125 nhóm, mỗi định dạng 25 nguồn. Group được xây trước split bằng declared group/work ID, SHA256, image dHash và chunk 64 KiB; heuristic không chứng minh độc lập ngữ nghĩa tuyệt đối. Pilot/full không giao source/group/work/hash. Mỗi seed full có 75 train/25 validation/25 test groups; hợp test của ba seed có 65 nguồn duy nhất, không được coi ba seed là ba dataset độc lập.

Original và GZIP tạo hai base. Ratios 0/5/10/25/50/100%; head/middle/scattered chỉ cho ratio trung gian, control 0 và full 100% không nhân layout. Full có 3.500 biến thể và 6.250 nonce khác nhau; AES-256-GCM thay đúng `floor(ratio*size)` byte, tag/nonce/AAD/khóa ngoài classifier. Round-trip toàn tệp và byte ngoài vùng khớp nguồn. Trạng thái mã hóa tự nhiên có thể unknown: nhãn chỉ nói có biến đổi mã hóa mô phỏng.

## Phương pháp và khóa trước test

Baseline mới được train trên compressed/encrypted segments của split mới, giữ nhiệm vụ huấn luyện cũ. B0 dùng entropy; B1 RF entropy; M1 năm thống kê; M2 thêm recompression. RF 100 cây, max depth 10, n_jobs=1. Segment threshold chọn validation; aggregation grid 1/2 positive chọn bằng uniform file validation F1 với tie rule đã khai báo. Cả 12 model/seed bundles chọn rule một positive, dùng chung cho mọi sampler. Không dùng test chọn model/rule/vị trí.

Head/uniform/random/adaptive cùng margin 0 và budget 256 KiB; head không đồng nhất với legacy start. Legacy start/interior tối đa hai đoạn và legacy interior margin 4096, chỉ đối chiếu hành vi lịch sử. Uniform và adaptive có cùng thứ tự offset tại budget này; adaptive đọc ít nhất hai đoạn rồi dừng nếu positive, không dừng sớm âm tính. Không feature cache/quét toàn tệp miễn phí. Mọi read phục vụ quyết định được tính. Model chỉ nhận feature allowlist, không ID/path/ratio/layout/overlap/nhãn.

Lock chứa hashes config/code/environment/corpus/splits/models/rules; audit 484.562 observed segment rows không có hash giao split. Toàn bộ 50.400 predictions dùng cùng cohort trong mỗi seed/size/budget; mỗi model/sampler/seed có 700 file, 650 positive và 50 negative. Prevalence thiết kế 92,86%, vì thế precision cao không tương đương triển khai thực. Không có inconclusive trong full; subset GZIP ở seed 2026 có 14 file chỉ đủ một đoạn, được báo riêng.

## Kết quả chính

Các số ± là sample SD qua ba seed, **không phải CI**. Fixed reference là uniform; adaptive có cùng recall/FPR/F1 do mọi prediction trùng nhau.

{table(main,['model','recall','FPR','F1','uniform_KiB','adaptive_KiB','byte_saved_pct'],fmts)}

Precision trung bình uniform từ {precision.min():.4f} đến {precision.max():.4f} ở prevalence rất cao nói trên; xem `file_metrics.csv` để đọc TP/FP/FN/TN, n_positive/n_negative. Primary recall tính positive inconclusive là miss; eligible/decided cohorts được báo thêm, không thay mẫu số.

## RQ1: tỷ lệ mã hóa và lỗi

{ratio_markdown}

Recall full encryption đạt 1 trên cohort đã chọn nhưng giảm rõ ở tỷ lệ thấp. Lỗi âm tính gồm không chạm vùng mã hóa và classifier không nhận ra đoạn đã chạm. File được chạm chỉ vài byte mã hóa vẫn có thể không đủ bằng chứng; diagnostic `classifier_miss` không chứng minh lỗi riêng thuật toán học máy. Các trường hợp cụ thể có variant IDs trong `error_examples.csv`; `error_breakdown.csv` là observations qua seeds, không phải số nguồn độc lập. Recall theo layout/source type/base có đầy đủ ở `subgroup_metrics.csv`.

FPR đối chứng tách riêng, mean qua ba seed:

{control_markdown}

GZIP làm khó hơn original. FPR tổng quan sát 12,67–23,33% và recall 50,21–58,87% cho uniform; đây chưa phải chất lượng phù hợp kết luận phát hiện ransomware thực. Không tuyên bố vượt bài báo vì corpus/feature/protocol khác.

## RQ2/RQ3: vị trí và stopping

Head/random/uniform cùng giới hạn byte, nhưng byte thực đọc có thể thấp hơn vì size và stopping. Head có mean recall nhỉnh hơn uniform trong cohort này; FPR cũng thay đổi. Báo toàn bộ sampler/seed trong `all_policy_means.csv` và `file_metrics.csv`, không chọn lại policy sau test. Legacy có giới hạn hai đoạn/miền khác nên không dùng chênh lệch đó làm bằng chứng nhân quả cho stopping.

Ablation tắt stopping chính là uniform đi hết cùng chuỗi vị trí. Cả 12 tổ hợp model/seed có **0 prediction disagreements**, recall delta=0. Adaptive giảm byte trung bình 21,93–26,15% tùy model. Đây là thích ứng số mẫu, không phải vị trí thông minh, không tăng khả năng phát hiện.

Group bootstrap paired 1000 replicates/seed, 25 groups mỗi test seed. Recall-delta CI [0,0] vì prediction giống nhau theo thiết kế; không chứng minh tương đương mọi phân bố ngoài mẫu. CI byte saved riêng từng seed nằm trong `paired_group_ci.csv`; không pool observations trùng nguồn qua seeds thành IID. Ví dụ M1 seed 42: 53.645,90 byte saved/tệp, CI95% [45.407,09; 63.853,13].

## Benchmark và tài nguyên

Đọc byte thật, feature theo yêu cầu, shuffle jobs có sampling seed qua hai repeat; 100.800 file inference benchmark. Hai warm-up files, 1 I/O thread, 1 feature thread, RF n_jobs=1; OS cache uncontrolled/thường warm. Model load/checksum nằm ngoài inference; open/stat/offsets/read/features/predict/stopping ở trong. Cột dưới là **mean của median/p95 từng seed**, không phải pooled quantile và không phải CI:

{latency_markdown}

Máy i7-13650HX/Windows 11/Python 3.12.7; CPU benchmark 1047,67s, RSS trước/sau 324.313.088/327.544.832 byte, không phải peak. Không kiểm soát/ghi lịch sử tải nền hoặc game, nên không biết ảnh hưởng mức tranh chấp tài nguyên theo thời gian. Median/p95 không phải cam kết latency triển khai.

Full span prepare→report {resources['observed_stage_span_seconds']:.2f}s (~120,10 phút), gồm copy workspace/hash/commit; stage select riêng 4659,77s. Dữ liệu derived {resources['derived_bytes']:,} byte; steady run khoảng 2,81GB trước thêm review/snapshot. Dự báo pilot 5770,84s compute upper-bound-scaled đã không dự báo chính xác full span; công bố cả estimate và số đo, không thay estimate thành số thực.

## Nghiệm thu và tái lập

`final_review/verification.json` độc lập kiểm tra source/variant/model/protocol/output hashes, giải mã từng vùng, byte ngoài vùng, nonce, recompute metrics/CI, cohort/budget/trace counts, benchmark decision consistency. Bản snapshot source code ở `final_review/source_snapshot` và SHA manifest giữ revision chạy để replay sau khi repository thay đổi.

Tests cuối: 86 passed ở cả `.venv` và `.venv-repro`, JUnit `results/tests-final.xml`/`tests-final-fresh.xml`. Pilot replay bằng môi trường thứ hai: 3.360 predictions/10.721 reads trùng semantic outputs và scores tolerance 1e-12. Smoke mới từ môi trường thứ hai: `partial-handoff-fresh-20261130`; đọc progress/replay artifact của run đó. Resume full đã đạt; không overwrite test predictions.

Các lệnh tái lập và kiểm tra gói ở `docs/partial_handoff.md`. Submission giữ code/config/report/model nội bộ và metadata nguồn, bỏ khóa/private/recovery và byte bên thứ ba. Replay đúng corpus cần giữ dữ liệu cục bộ hoặc tải lại đúng URL/hash; corpus rebuild dùng AES key/nonce mới sẽ có checksum/score khác, chỉ split/vùng/cấu hình tái lập theo seed. Nếu nguồn ngoài không còn byte đúng hash thì không được gọi rebuild đó là replay.

## Hạn chế và kết luận trong phạm vi đã đo

Mẫu tiện lợi một nguồn Commons, giới hạn size/license và chỉ 125 work IDs cho full; định nhóm gần trùng là heuristic. Các phép mã hóa mô phỏng không đại diện hành vi ransomware, không có process/watcher/driver. Prevalence nhân tạo, threshold tối ưu F1 thay vì mục tiêu deployment FPR; chưa calibration RF. Chỉ 64 KiB và một budget; không có kết luận so sánh size hoặc budget curve. Chưa có early negative stop/vị trí thích ứng thông minh. Các chiều mở rộng này là công việc sau phạm vi 64 KiB đã chốt trước test, không dùng test hiện tại để tuning rồi tuyên bố holdout độc lập.

Kết luận RQ1: các model segment mất nhiều recall khi chỉ một tỷ lệ nhỏ byte bị mã hóa. RQ2: sampler tạo trade-off recall/FPR trên cohort, chưa có policy vượt trội toàn diện. RQ3: stopping đơn giản tiết kiệm byte và giảm thời gian trong benchmark này, giữ nguyên quyết định so với fixed uniform; không cải thiện chất lượng phân loại. Bằng chứng phù hợp cho nghiên cứu lấy mẫu và kiểm chứng pipeline, không đủ để tuyên bố hệ thống bảo vệ ransomware thực tế.
'''
    (destination/'FINAL_REPORT.md').write_text(report,encoding='utf-8')
    # Repository report is a requested project deliverable, not a regenerated run stage.
    (ROOT/'docs/partial_final_report.md').write_text(report,encoding='utf-8')
    inputs={str(p.relative_to(root)):sha256(p.read_bytes()) for p in [test/'file_predictions.csv',test/'file_metrics.csv',
        test/'metrics_summary.csv',test/'confidence_intervals.csv',test/'subgroup_metrics.csv',test/'cohort_metrics.csv',
        test/'benchmark_summary.csv',test/'error_cases.csv',root/'results/resource_summary.json']}
    dump_json(destination/'report_sources.json',dict(run=run,inputs=inputs,
        aggregation='Mean/sample SD across split seeds; CI separate by seed; latency table mean of per-seed quantiles',
        no_model_or_threshold_changes=True))
    print(f'Final report written: {destination}/FINAL_REPORT.md')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--run',required=True)
    write(p.parse_args().run)
