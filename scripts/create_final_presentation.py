r"""Build the final DT083 report from recorded experiment artifacts.

Run: .\.venv\Scripts\python.exe -X utf8 scripts/create_final_presentation.py
Charts are matplotlib outputs from CSV data. Diagrams call project functions.
No screenshots, generated illustrations, or slide rasterization are used.
The local presentation artifact runtime is unavailable, so this portable writer
creates editable text/tables as standard OOXML with the reference slide size.
"""
from pathlib import Path
import sys, json, hashlib, zipfile, math, textwrap
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib import font_manager
from PIL import Image, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
from dt083.partial_corpus import regions_for
from dt083.sampling import candidate_offsets

BUILD = ROOT / 'tmp/final_report_build'
FIG = BUILD / 'figures'
OUT = ROOT / 'output/bao_cao_cuoi_ky'
for p in (BUILD, FIG, OUT): p.mkdir(parents=True, exist_ok=True)
FINAL = OUT / 'DT083_Bao_Cao_Cuoi_Ky_15_Slide.pptx'
FONT = 'Times New Roman'
for name in ['times.ttf','timesbd.ttf','timesi.ttf','timesbi.ttf']:
    font_manager.fontManager.addfont('C:/Windows/Fonts/'+name)
plt.rcParams.update({'font.family':FONT,'font.size':15,'axes.labelsize':16,
                     'axes.titlesize':17,'legend.fontsize':13,'figure.facecolor':'white',
                     'axes.facecolor':'white','text.color':'black','axes.labelcolor':'black',
                     'xtick.color':'black','ytick.color':'black','savefig.facecolor':'white'})
COLORS=['#2166AC','#B2182B','#238443','#7B3294','#D47A00','#111111']
sources={}
def source(p):
    p=ROOT / p
    sources[str(p.relative_to(ROOT)).replace('\\','/')]=hashlib.sha256(p.read_bytes()).hexdigest()
    return p
def csv(p): return pd.read_csv(source(p))
def js(p): return json.loads(source(p).read_text(encoding='utf-8'))
def pct(v,n=2): return f'{v*100:.{n}f}'.replace('.',',')+'%'
def num(v,n=2): return f'{v:.{n}f}'.replace('.',',')
def finish(fig,name):
    fig.savefig(FIG/f'{name}.png',dpi=180,bbox_inches='tight',pad_inches=.14)
    plt.close(fig)
def clean(ax):
    ax.spines[['top','right']].set_visible(False)
    ax.grid(axis='y',alpha=.2,color='black',linestyle=':')
    ax.set_axisbelow(True)

author=csv('docs/bao-cao/du-lieu/author/metrics_summary.csv')
synthetic=csv('docs/bao-cao/du-lieu/tong-hop/metrics_summary.csv')
v1='docs/bao-cao/du-lieu/v1/'
v2='docs/bao-cao/du-lieu/v2/'
ratio=csv(v1+'recall_by_ratio.csv')
fpr=csv(v1+'control_fpr.csv')
policies=csv(v1+'all_policy_means.csv')
main=csv(v1+'main_comparison.csv')
latency=csv(v1+'latency_summary.csv')
quality=csv(v2+'confirmation_metrics.csv').set_index('rule_id')
ci=csv(v2+'paired_group_ci.csv')
audit=js(v2+'verification.json')
v1audit=js(v1+'verification.json')
config=js('configs/partial_real_full.json')
source('src/dt083/sampling.py');source('src/dt083/file_inference.py')
source('src/dt083/partial_corpus.py');source('src/dt083/quality_v2/selection.py')
source('docs/bao-cao/theme.xml')
assert len(author)==30 and (author.folds==30).all()
assert audit['confirmation_complete'] and audit['fixed_adaptive_predictions_identical']
assert not audit['registered_quality_improvement_confirmed']

# 1. Actual RF reproduction, all five segment sizes.
fig,ax=plt.subplots(figsize=(10.5,4.8))
cats=['Binary','Image','MP3','PDF','TXT','Video']
for i,name in enumerate(cats):
    d=author[author.original_category==i].sort_values('segment_kib')
    ax.plot(range(5),d.f1_mean*100,marker=['o','s','^','D','v','P'][i],
            color=COLORS[i],label=name,linewidth=2,markersize=7)
ax.set_xticks(range(5),['64','128','256','512','1024'])
ax.set_xlabel('Kích thước đoạn (KiB)');ax.set_ylabel('F1 trung bình (%)')
ax.set_ylim(90,101);clean(ax);ax.legend(ncol=3,loc='lower right')
finish(fig,'author_f1')

# 2. Synthetic baseline, same test condition in the original midterm deck.
d=synthetic[(synthetic.segment_kib==64)&(synthetic.policy=='interior')].set_index('model').loc[['B0','B1','M1','M2']]
fig,axes=plt.subplots(1,2,figsize=(11,4.4))
for ax,field,title in zip(axes,['f1_mean','fpr_archive_mean'],['F1 lớp mã hóa (%)','Báo nhầm đoạn nén (%)']):
    vals=d[field].to_numpy()*100
    bars=ax.bar(d.index,vals,color=COLORS[:4],width=.56)
    ax.bar_label(bars,labels=[num(x) for x in vals],padding=5,fontsize=15)
    ax.set_title(title);ax.set_ylim(0,110 if field=='f1_mean' else 6);clean(ax)
fig.tight_layout(w_pad=3);finish(fig,'synthetic')

# 3. Diagrams use the actual project algorithm and explicit example inputs.
fig,ax=plt.subplots(figsize=(10.7,4.2))
size=1024*1024
for i,(layout,label) in enumerate([('head','Đầu tệp'),('middle','Giữa tệp'),('scattered','Rải rác')]):
    y=2-i
    ax.add_patch(Rectangle((0,y-.22),1024,.44,facecolor='white',edgecolor='black'))
    for start,length in regions_for(size,.25,layout,314159,4):
        ax.add_patch(Rectangle((start/1024,y-.22),length/1024,.44,facecolor=COLORS[1],edgecolor='black',lw=.6))
    ax.text(-24,y,label,ha='right',va='center',fontsize=17)
ax.set_xlim(-150,1040);ax.set_ylim(-.65,2.65);ax.set_yticks([])
ax.set_xticks([0,256,512,768,1024]);ax.set_xlabel('Vị trí byte trong tệp (KiB)')
ax.spines[['top','left','right']].set_visible(False)
ax.text(510,2.52,'Ví dụ thuật toán: tệp 1 MiB, mã hóa 25% số byte',ha='center',fontsize=17)
finish(fig,'partial_layouts')

fig,ax=plt.subplots(figsize=(10.7,4.4))
for i,(sampler,label) in enumerate([('head','Đầu tệp'),('uniform','Trải đều'),('random','Ngẫu nhiên')]):
    y=2-i
    ax.add_patch(Rectangle((0,y-.20),1024,.4,facecolor='white',edgecolor='black'))
    for step,start in enumerate(candidate_offsets(size,65536,262144,sampler,271828,0),1):
        ax.add_patch(Rectangle((start/1024,y-.20),64,.4,facecolor=COLORS[0],edgecolor='black',lw=.6))
        ax.text(start/1024+32,y,str(step),ha='center',va='center',color='white',fontsize=14)
    ax.text(-24,y,label,ha='right',va='center',fontsize=17)
ax.set_xlim(-150,1040);ax.set_ylim(-.7,2.6);ax.set_yticks([])
ax.set_xticks([0,256,512,768,1024]);ax.set_xlabel('Tệp ví dụ 1 MiB, mỗi ô đọc 64 KiB')
ax.spines[['top','left','right']].set_visible(False)
finish(fig,'sampling')

fig,ax=plt.subplots(figsize=(10.5,4.8))
for i,m in enumerate(['B0','B1','M1','M2']):
    d=ratio[ratio.model_id==m].sort_values('ratio')
    ax.plot(range(5),d['mean']*100,color=COLORS[i],marker=['o','s','^','D'][i],label=m,linewidth=2.3,markersize=7)
ax.set_xticks(range(5),['5%','10%','25%','50%','100%'])
ax.set_xlabel('Tỷ lệ byte được mã hóa mô phỏng');ax.set_ylabel('Recall cấp tệp (%)')
ax.set_ylim(0,105);clean(ax);ax.legend(ncol=4,loc='lower right')
finish(fig,'recall_ratio')

fig,ax=plt.subplots(figsize=(10.5,4.5))
x=np.arange(4)
for j,(cohort,label) in enumerate([('negative_original','Tệp gốc'),('negative_gzip','Tệp GZIP')]):
    vals=fpr[fpr.cohort==cohort].set_index('model_id').loc[['B0','B1','M1','M2'],'mean'].to_numpy()*100
    bars=ax.bar(x+(j-.5)*.34,vals,width=.34,color=COLORS[j],label=label)
    ax.bar_label(bars,labels=[num(v) for v in vals],padding=4,fontsize=15)
ax.set_xticks(x,['B0','B1','M1','M2']);ax.set_ylabel('Tỷ lệ báo nhầm (%)')
ax.set_ylim(0,43);ax.legend(ncol=2,loc='upper right');clean(ax)
finish(fig,'control_fpr')

fig,axes=plt.subplots(1,2,figsize=(11,4.7))
for j,(policy,label) in enumerate([('uniform','Đọc đủ vị trí'),('adaptive','Dừng sớm')]):
    vals=policies[policies.sampler==policy].set_index('model_id').loc[['B0','B1','M1','M2'],'mean_bytes_read'].to_numpy()/1024
    axes[0].bar(x+(j-.5)*.35,vals,width=.35,color=COLORS[j],label=label)
    vals=latency[latency.sampler==policy].set_index('model_id').loc[['B0','B1','M1','M2'],'end_to_end_median_ms'].to_numpy()
    bars=axes[1].bar(x+(j-.5)*.35,vals,width=.35,color=COLORS[j],label=label)
    axes[1].bar_label(bars,labels=[num(v,1) for v in vals],padding=4,fontsize=12)
for ax in axes: ax.set_xticks(x,['B0','B1','M1','M2']);clean(ax)
axes[0].set_ylabel('Lượng đọc trung bình (KiB/tệp)');axes[0].set_ylim(0,305)
axes[1].set_ylabel('Trung bình median theo seed (ms/tệp)');axes[1].set_ylim(0,27)
axes[0].legend(loc='upper center',ncol=1,fontsize=12)
fig.tight_layout(w_pad=2.5);finish(fig,'adaptive_cost')

ids=['E0_M1_seed42','E1_primary_target0.05','E2_primary_target0.05']
fig,ax=plt.subplots(figsize=(10.5,4.6))
for j,(field,label) in enumerate([('primary_recall','Recall ở mức 5–10%'),('fpr_original','FPR tệp gốc'),('fpr_gzip','FPR GZIP')]):
    vals=quality.loc[ids,field].to_numpy()*100
    bars=ax.bar(np.arange(3)+(j-1)*.23,vals,width=.23,color=COLORS[j],label=label)
    ax.bar_label(bars,labels=[num(v) for v in vals],padding=4,fontsize=14)
ax.set_xticks(range(3),['E0: M1 ban đầu','E1: chỉnh ngưỡng','E2: huấn luyện mới'])
ax.set_ylabel('Tỷ lệ (%)');ax.set_ylim(0,29);clean(ax);ax.legend(ncol=3,fontsize=12,loc='upper right')
finish(fig,'quality_tradeoff')

fig,ax=plt.subplots(figsize=(10.4,4.4))
names={'primary_recall':'Recall chính','fpr_original':'FPR tệp gốc','fpr_gzip':'FPR GZIP','fpr_joint':'FPR gộp'}
for i,row in ci.iterrows():
    mid,lo,hi=[row[k]*100 for k in ['estimate','lower_95','upper_95']]
    ax.errorbar(mid,3-i,xerr=[[mid-lo],[hi-mid]],fmt='o',color=COLORS[1] if i==0 else COLORS[0],capsize=6,linewidth=2.2,markersize=7)
    ax.text(3.25,3-i,f'{num(mid)} [{num(lo)}; {num(hi)}]',va='center',fontsize=14)
ax.set_yticks(range(4),[names[k] for k in ci.metric[::-1]])
ax.axvline(0,color='black',linestyle='--',linewidth=1)
ax.set_xlim(-7,8.7);ax.set_xticks([-6,-4,-2,0,2]);ax.set_ylim(-.6,3.6)
ax.set_xlabel('Chênh lệch E2 − E1 (điểm phần trăm)')
ax.spines[['top','right']].set_visible(False)
finish(fig,'quality_ci')

# Native OOXML authoring. Text uses explicit fonts/colors and measured wrapping.
A='http://schemas.openxmlformats.org/drawingml/2006/main'
P='http://schemas.openxmlformats.org/presentationml/2006/main'
R='http://schemas.openxmlformats.org/officeDocument/2006/relationships'
REL='http://schemas.openxmlformats.org/package/2006/relationships'
CT='http://schemas.openxmlformats.org/package/2006/content-types'
EMU=12700
W,H=960,540
slides=[]; media={};geometry=[]
def e(s): return escape(str(s),{'"':'&quot;'})
def pt(v): return str(round(v*EMU))
def measure(s,size,bold=False):
    f=ImageFont.truetype('C:/Windows/Fonts/'+('timesbd.ttf' if bold else 'times.ttf'),round(size*4))
    return f.getlength(s)/4
def wrap(s,width,size,bold=False):
    lines=[]
    for para in str(s).split('\n'):
        line=''
        for word in para.split():
            trial=(line+' '+word).strip()
            if line and measure(trial,size,bold)>width:
                lines.append(line);line=word
            else: line=trial
        lines.append(line)
    return lines
def para(s,size=20,bold=False,align='l',space=0):
    return f'<a:p><a:pPr algn="{align}"><a:lnSpc><a:spcPct val="110000"/></a:lnSpc><a:spcAft><a:spcPts val="{round(space*100)}"/></a:spcAft></a:pPr><a:r><a:rPr lang="vi-VN" sz="{round(size*100)}" b="{int(bold)}"><a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:latin typeface="{FONT}"/><a:ea typeface="{FONT}"/><a:cs typeface="{FONT}"/></a:rPr><a:t xml:space="preserve">{e(s)}</a:t></a:r><a:endParaRPr lang="vi-VN" sz="{round(size*100)}"/></a:p>'
class Slide:
    def __init__(self,title,src='',notes=''):
        self.n=len(slides)+1;self.title=title;self.objects=[];self.rels=[];self.id=1
        self.notes=notes+'\n\nNguồn kiểm chứng: '+src
        slides.append(self)
        if title:
            self.text(title,46.5,32,867,80,32,True)
            self.text(src,46.5,502,825,22,10.5)
            self.text(f'{self.n:02}',883,502,30,20,11,align='r')
    def text(self,s,x,y,w,h,size=20,bold=False,align='l',box=False):
        self.id+=1
        lines=wrap(s,w-2,size,bold)
        needed=len(lines)*size*1.1
        if needed>h+1: raise ValueError(f'Slide {self.n}: text overflow {needed:.1f}>{h}: {s}')
        geometry.append(dict(slide=self.n,kind='text',x=x,y=y,w=w,h=h,text=s,lines=len(lines),font=size,needed=needed))
        fill='<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill>' if box else '<a:noFill/>'
        line='<a:ln w="12700"><a:solidFill><a:srgbClr val="000000"/></a:solidFill></a:ln>' if box else '<a:ln><a:noFill/></a:ln>'
        anchor='ctr' if box else 't'
        self.objects.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{self.id}" name="Text {self.id}"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr><p:spPr><a:xfrm><a:off x="{pt(x)}" y="{pt(y)}"/><a:ext cx="{pt(w)}" cy="{pt(h)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>{fill}{line}</p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" rIns="0" tIns="0" bIns="0" anchor="{anchor}"><a:noAutofit/></a:bodyPr><a:lstStyle/>'+''.join(para(t,size,bold,align) for t in lines)+'</p:txBody></p:sp>')
    def image(self,name,x,y,w,h):
        path=FIG/(name+'.png');im=Image.open(path);iw,ih=im.size
        scale=min(w/iw,h/ih);ww,hh=iw*scale,ih*scale;x+=(w-ww)/2;y+=(h-hh)/2
        mid='image_'+name+'.png';media[mid]=path.read_bytes();rid='rId'+str(len(self.rels)+2)
        self.rels.append((rid,'image','../media/'+mid));self.id+=1
        geometry.append(dict(slide=self.n,kind='image',x=x,y=y,w=ww,h=hh,name=name))
        self.objects.append(f'<p:pic><p:nvPicPr><p:cNvPr id="{self.id}" name="{name}" descr="Biểu đồ hoặc sơ đồ sinh bằng scripts/create_final_presentation.py"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="{pt(x)}" y="{pt(y)}"/><a:ext cx="{pt(ww)}" cy="{pt(hh)}"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')
    def table(self,headers,rows,widths,x=46.5,y=132,rowh=58,size=18):
        self.id+=1;h=rowh*(len(rows)+1);w=sum(widths)
        geometry.append(dict(slide=self.n,kind='table',x=x,y=y,w=w,h=h))
        tr=[]
        for ri,row in enumerate([headers]+rows):
            cells=[]
            for s,cw in zip(row,widths):
                lines=wrap(str(s),cw-16,size,ri==0)
                if len(lines)*size*1.1>rowh-10: raise ValueError(f'Table overflow slide{self.n}: {s}')
                borders=''.join(f'<a:ln{side} w="6350"><a:solidFill><a:srgbClr val="000000"/></a:solidFill><a:prstDash val="solid"/></a:ln{side}>' for side in ['L','R','T','B'])
                cells.append('<a:tc><a:txBody><a:bodyPr/><a:lstStyle/>'+''.join(para(t,size,ri==0) for t in lines)+f'</a:txBody><a:tcPr marL="101600" marR="101600" marT="63500" marB="63500" anchor="ctr">{borders}<a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill></a:tcPr></a:tc>')
            tr.append(f'<a:tr h="{pt(rowh)}">'+''.join(cells)+'</a:tr>')
        self.objects.append(f'<p:graphicFrame><p:nvGraphicFramePr><p:cNvPr id="{self.id}" name="Table {self.id}"/><p:cNvGraphicFramePr/><p:nvPr/></p:nvGraphicFramePr><p:xfrm><a:off x="{pt(x)}" y="{pt(y)}"/><a:ext cx="{pt(w)}" cy="{pt(h)}"/></p:xfrm><a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/table"><a:tbl><a:tblPr firstRow="0" bandRow="0"/><a:tblGrid>'+''.join(f'<a:gridCol w="{pt(cw)}"/>' for cw in widths)+'</a:tblGrid>'+''.join(tr)+'</a:tbl></a:graphicData></a:graphic></p:graphicFrame>')
    def line(self,x,y,w,h=0,arrow=False):
        self.id+=1
        self.objects.append(f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{self.id}" name="Line {self.id}"/><p:cNvCxnSpPr/><p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="{pt(x)}" y="{pt(y)}"/><a:ext cx="{pt(w)}" cy="{pt(h)}"/></a:xfrm><a:prstGeom prst="line"><a:avLst/></a:prstGeom><a:ln w="12700"><a:solidFill><a:srgbClr val="000000"/></a:solidFill>'+('<a:tailEnd type="triangle"/>' if arrow else '')+'</a:ln></p:spPr></p:cxnSp>')
    def takeaway(self,s): self.text(s,46.5,453,867,44,19,True)

def side(s,items,x=663,y=130,w=250):
    for title,body in items:
        s.text(title,x,y,w,50,21,True)
        hh=len(wrap(body,w-2,19))*20.9+5
        s.text(body,x,y+53,w,hh,19)
        y+=53+hh+22

# Main report, with explanations for oral delivery in speaker notes.
s=Slide('',notes='Báo cáo tổng kết các kết quả đã có trong repository. Kết quả nguồn thực v1 nghiệm thu ngày 30/11/2026, quality-v2 ngày 01/12/2026. Phân biệt rõ nghiên cứu phân loại mã hóa mô phỏng với hệ thống bảo vệ ransomware.')
s.text('BÁO CÁO CUỐI KỲ · DT083',46.5,42,867,30,19,True)
s.text('Phân loại dữ liệu mã hóa\nvà đánh giá mã hóa một phần',46.5,118,860,120,40,True)
s.text('Từ nhánh Random Forest của tác giả\nđến thí nghiệm cấp tệp trên nguồn dữ liệu công khai',46.5,270,860,70,23)
s.text('Đặng Văn Khoa\nAn toàn và bảo mật hệ thống thông tin',46.5,407,520,66,21)
s.text('Casino và cộng sự (2025)\nJournal of Cybersecurity\nDOI: 10.1093/cybsec/tyaf009',635,407,280,70,15)

s=Slide('Mục tiêu và kết quả của đề tài','Nguồn: README.md; docs/partial_final_report.md; docs/quality_v2_handoff.md',
'Mục tiêu thực hiện là kiểm chứng và mở rộng ý tưởng dùng thống kê byte để phân biệt dữ liệu nén với dữ liệu mã hóa. Điểm mới nằm ở thí nghiệm cấp tệp, quản lý dữ liệu, giới hạn đọc và xác nhận độc lập. Kết quả âm của vòng hai vẫn là kết quả nghiên cứu, nhưng không được gọi là cải thiện mô hình.')
s.table(['Mục tiêu','Phần đã thực hiện','Ích lợi'],[
['Kiểm chứng tác giả','Chạy nhánh RF: 900 lượt fit / đánh giá','Có mốc xuất phát và bằng chứng chạy'],
['Khảo sát mã hóa một phần','Corpus thật, 6 tỷ lệ, 3 bố trí vùng','Biết khi nào mô hình dễ bỏ sót'],
['Giảm chi phí đọc','Lấy mẫu có ngân sách và dừng sớm','Giảm 21,93–26,15% byte đọc ở v1'],
['Kiểm tra giảm báo nhầm','Quality-v2 trên 110 nhóm mới','Đo rõ đánh đổi FPR và recall']],
[190,370,307],rowh=65,size=18)

s=Slide('Bài toán kế thừa từ tác giả','Nguồn: references/paper_readable.txt; docs/paper_mapping.md',
'Bài báo Not on my watch: ransomware detection through classification of high-entropy file segments của Casino và cộng sự đề xuất phân loại đoạn entropy cao. Cả nén và mã hóa đều có thể làm phân bố byte gần đều. Vì vậy entropy cao chỉ là tín hiệu thống kê, không tự suy ra hành vi mã độc. Sơ đồ được diễn đạt lại từ mô tả bài báo, không phải ảnh chụp giao diện.')
s.text('Tệp nén hợp pháp và dữ liệu mã hóa đều có thể có entropy gần 8 bit/byte.',46.5,121,867,58,23)
for x,t in [(46.5,'Đoạn tệp\nentropy cao'),(354,'Đặc trưng\nthống kê'),(661.5,'Phân loại\nnén / mã hóa')]: s.text(t,x,229,252,78,24,True,'ctr',True)
s.line(305,268,41,arrow=True);s.line(613,268,40,arrow=True)
s.text('Mục đích: bổ sung thông tin để phân biệt hai nhóm dữ liệu khó nhận diện bằng entropy đơn lẻ.',46.5,350,867,64,22)
s.takeaway('Tín hiệu mã hóa cần thêm ngữ cảnh tiến trình để hỗ trợ phát hiện ransomware.')

s=Slide('Đã chạy lại nhánh Random Forest của tác giả','Nguồn: runs/author-notebook-20261018-02/metrics_summary.csv; execution_status.json',
'Đã thực thi nhánh parser và RF trích từ notebook upstream với các sửa tương thích có ghi changes.diff. Giữ 9 đặc trưng, RF 100 cây và depth 10, RepeatedStratifiedKFold 10 folds lặp 3 lần. Chạy 5 size × 6 loại × 30 folds = 900 fits. Đây là kết quả CSV, không bao gồm trích đặc trưng raw, SVC/XGBoost hoặc nguyên mẫu giám sát ransomware. RF random_state=None và min-max toàn CSV là giới hạn giữ theo nhánh gốc.')
s.image('author_f1',46.5,125,590,315)
side(s,[('900 lượt đánh giá','5 kích thước từ 64 đến 1024 KiB, 6 loại tệp, 30 folds / tổ hợp.'),('Có thể đối chiếu','Notebook đã chạy, log và 30 tệp CSV fold. RF dùng 9 đặc trưng.')])
s.takeaway('F1 tăng theo kích thước trong bộ CSV này. Chưa chứng minh hiệu quả trên tệp mới.')

s=Slide('Khoảng trống cần giải quyết sau giữa kỳ','Nguồn: KIEM_TRA_REPO_TAC_GIA.md; docs/partial_encryption_protocol.md',
'CSV tác giả thiếu source ID và offset để xác nhận độc lập cấp tệp. Nếu tệp chỉ bị mã hóa một phần, bộ lấy mẫu có thể không chạm vùng mã hóa hoặc đoạn chạm quá ít byte. Cần đánh giá cả mẫu âm hợp pháp và chi phí đọc thực. Vì vậy dự án chuyển từ đánh giá đoạn sang một pipeline nghiên cứu cấp tệp có kiểm soát.')
s.table(['Vấn đề','Hướng phát triển trong DT083'],[
['CSV chưa đủ truy nguyên tệp nguồn','Tạo manifest, checksum và chia theo nhóm nguồn'],
['Mã hóa một phần có thể bị bỏ sót','Mô phỏng nhiều tỷ lệ và vị trí vùng mã hóa'],
['F1 cao chưa phản ánh báo nhầm','Đo FPR riêng trên tệp gốc và GZIP'],
['Đọc nhiều đoạn làm tăng chi phí','Giới hạn byte, ghi trace và thử dừng sớm']],
[365,502],rowh=64,size=20)

s=Slide('Pipeline nghiên cứu do em phát triển','Nguồn: src/dt083/partial_cli.py; partial_corpus.py; file_inference.py; partial_evaluation.py',
'Pipeline chia dữ liệu theo nguồn trước khi học. Model và ngưỡng chỉ được chọn trên train/validation rồi khóa trước test. Trong suy luận, chương trình đọc các đoạn theo ngân sách, tính đặc trưng tại thời điểm đọc, đưa ra quyết định cấp tệp và lưu trace. Metadata vùng mã hóa chỉ dùng đánh giá, không đưa cho classifier hoặc sampler.')
boxes=[(46.5,137,'Nguồn + manifest'),(354,137,'Chia nhóm dữ liệu'),(661.5,137,'Mô phỏng mã hóa'),
       (46.5,282,'Lấy mẫu + đặc trưng'),(354,282,'Mô hình + luật tệp'),(661.5,282,'Metric + trace')]
for x,y,t in boxes:s.text(t,x,y,252,65,21,True,'ctr',True)
for y in [169,314]:s.line(305,y,41,arrow=True);s.line(613,y,40,arrow=True)
s.line(787.5,202,0,39);s.line(172.5,241,615);s.line(172.5,241,0,41,arrow=True)
s.text('Train / validation chọn mô hình và ngưỡng. Test chỉ dùng đánh giá sau khóa.',46.5,384,867,55,22)
s.takeaway('Mỗi kết quả có dữ liệu nguồn, cấu hình, model và đường đọc byte để kiểm tra lại.')

s=Slide('Bốn phương án giúp kiểm tra giá trị đặc trưng','Nguồn: src/dt083/features.py; learning.py; docs/features.md',
'B0 là ngưỡng entropy, B1 là Random Forest chỉ entropy. M1 dùng 5 thống kê tự triển khai. M2 thêm tỷ lệ nén lại bằng zlib. Bộ feature riêng không phải bản sao đầy đủ 9 feature của tác giả. So M2 với M1 là cách xem chi phí nén lại có đem lại lợi ích hay không. RF của DT083 sử dụng max_features=sqrt và class_weight=balanced theo config.')
s.table(['Phương án','Thông tin sử dụng','Mục đích so sánh'],[
['B0','Ngưỡng Shannon entropy','Mốc đơn giản, chi phí thấp'],
['B1','RF chỉ dùng entropy','Tác động của mô hình học'],
['M1','Entropy, χ², tương quan byte, tỷ lệ bit 1, runs z','Giá trị của nhiều thống kê'],
['M2','M1 + tỷ lệ nén lại bằng zlib','Lợi ích và chi phí nén lại']],
[130,425,312],rowh=65,size=18)

s=Slide('Kết quả nền trên corpus tổng hợp','Nguồn: docs/bao-cao/du-lieu/tong-hop/metrics_summary.csv; docs/dataset_card.md',
'Điều kiện: đoạn 64 KiB, policy interior, trung bình ba seed. 360 tệp nguồn nhưng chỉ 12 nhóm mẫu thủ tục, vì vậy không coi là 360 nguồn độc lập. Đối chiếu CSV gốc xác nhận số liệu đã nêu trong slide giữa kỳ. M1 F1 97,92% và FPR 0,87%, M2 F1 97,83% và FPR 1,01%. Điều này chưa ủng hộ thêm recompression ở điều kiện đang xét.')
s.image('synthetic',46.5,120,867,302)
s.text('64 KiB, lấy đoạn bên trong tệp, trung bình 3 seed. 360 tệp chỉ thuộc 12 nhóm mẫu.',46.5,423,867,26,17)
s.takeaway('M2 chưa tốt hơn M1 ở điều kiện này. Cần kiểm tra tiếp trên nguồn tệp thật.')

s=Slide('Dữ liệu thật và cách tách nguồn','Nguồn: docs/partial_final_report.md; quality-v2-confirm-02/results/source_partition_audit.json',
'V1 tải 150 tệp từ Wikimedia Commons, mỗi loại JPEG/PNG/PDF/OGG/WebM có 30 tệp, tổng 98.758.674 byte. 25 nguồn cho pilot, 125 nguồn full. V2 tải 220 nguồn mới nhưng loại một MPO không khớp metadata, còn 219 nguồn. Tổng 369 nguồn được audit ở v2 gồm 150 cũ và 219 mới. Đây là mẫu tiện lợi từ một collection, chưa đại diện cho mọi dữ liệu ngoài thực tế.')
s.table(['Giai đoạn','Nguồn sử dụng','Cách đánh giá'],[
['V1: mã hóa một phần','150 tệp, 5 định dạng\nJPEG / PNG / PDF / OGG / WebM','25 pilot riêng\n125 full'],
['V1: mỗi seed full','125 nhóm nguồn','75 train / 25 validation / 25 test'],
['V2: xác nhận mới','219 nhóm mới, loại 1 MPO trước chia','109 validation / 110 confirmation'],
['V2: huấn luyện','75 nguồn v1, 75 nguồn cũ còn lại không dùng','Nguồn test mới không giao train']],
[200,350,317],rowh=65,size=17)

s=Slide('Mô phỏng mã hóa một phần có kiểm soát','Nguồn: configs/partial_real_full.json; src/dt083/partial_corpus.py: regions_for, seal_regions',
'Hình do lệnh Python gọi chính regions_for sinh ra với ví dụ 1 MiB, ratio 25%, seed 314159, bốn vùng scattered. Đây là minh họa thuật toán, không phải số đo của một file test. Thí nghiệm thật dùng ratios 0/5/10/25/50/100%, hai base original và gzip. AES-256-GCM thay floor(ratio*size) byte, tag/nonce/key lưu ngoài classifier. Full tạo 3.500 variants và kiểm round-trip toàn tệp, giữ nguyên byte ngoài vùng.')
s.image('partial_layouts',46.5,125,590,308)
side(s,[('6 mức mã hóa','0%, 5%, 10%, 25%, 50%, 100% trên tệp gốc và GZIP.'),('Nhãn có kiểm soát','AES-256-GCM trên bản sao. Khóa và metadata phục hồi nằm ngoài mô hình.')])
s.takeaway('Biết chính xác vùng mã hóa để phân tích bỏ sót mà không cần chạy mã độc.')

s=Slide('Lấy mẫu có giới hạn và dừng sớm','Nguồn: src/dt083/sampling.py; file_inference.py; configs/partial_real_full.json',
'Hình gọi candidate_offsets với tệp ví dụ 1 MiB, đoạn 64 KiB, budget 256 KiB, seed 271828. Số trong ô là thứ tự đọc. Uniform và adaptive dùng cùng vị trí, thứ tự. V1 adaptive đọc ít nhất hai đoạn rồi dừng nếu đủ k đoạn dương tính, k chọn validation và tất cả bundle v1 chọn k=1. Không dừng sớm âm tính, không quét file miễn phí. Các policy legacy có miền đọc khác, không dùng để suy luận riêng tác động stopping.')
s.image('sampling',46.5,125,590,308)
side(s,[('Ngân sách 256 KiB','Mỗi đoạn 64 KiB. Đọc tối đa 4 đoạn nếu tệp đủ lớn.'),('Adaptive của v1','Cùng vị trí uniform. Sau ít nhất 2 đoạn, dừng khi đủ bằng chứng dương tính.')])
s.takeaway('Thích ứng số đoạn đọc, chưa phải thuật toán tự tìm vị trí mã hóa.')

s=Slide('Đánh giá theo tệp và kiểm soát rò rỉ','Nguồn: docs/partial_final_report.md; src/dt083/quality_v2/selection.py',
'Recall=TP/(TP+FN), FPR=FP/(FP+TN). Với nghiên cứu v1, cùng cohort 700 file mỗi model/sampler/seed gồm 650 positive và 50 negative. 3 seed chia lại cùng 125 nguồn nên không phải 3 dataset độc lập. Test không được chọn ngưỡng. Audit source/group/work/hash và hash đoạn hạn chế leakage quan sát được, nhưng grouping heuristic không chứng minh độc lập ngữ nghĩa tuyệt đối.')
s.table(['Biện pháp','Mục đích'],[
['Chia theo nguồn / nhóm trước học','Tránh biến thể cùng nguồn rơi vào train và test'],
['Chọn ngưỡng trên validation, khóa trước test','Hạn chế chọn kết quả thuận lợi sau khi xem test'],
['Đo recall và FPR trên cùng cohort','Phân biệt bỏ sót với cảnh báo nhầm'],
['Bootstrap theo nhóm, giữ các biến thể cùng nhau','Không coi các đoạn hoặc biến thể là nguồn độc lập']],
[470,397],rowh=63,size=19)

s=Slide('Mã hóa ít làm recall giảm mạnh','Nguồn: partial-real-full-01/results/final_review/recall_by_ratio.csv',
'Đây là recall cấp tệp của uniform, trung bình ba seed trên nguồn thực, 64 KiB/đoạn và ngân sách 256 KiB. Tại 5%, các model chỉ đạt khoảng 16,67–26,67%. Tại full encryption đạt 100% trong cohort đã chọn. Việc giảm recall có thể do không chạm vùng mã hóa hoặc có chạm nhưng classifier không nhận ra. Không suy rằng kết quả full encryption áp dụng được cho mã hóa một phần.')
s.image('recall_ratio',46.5,125,590,315)
side(s,[('Mã hóa 5%','Recall chỉ 16,67–26,67% tùy mô hình.'),('Mã hóa 100%','Recall đạt 100% trong cohort thử nghiệm đã chọn.')])
s.takeaway('Kết quả trên đoạn mã hóa toàn phần không đủ dự báo hiệu quả ở cấp tệp.')

s=Slide('Tệp GZIP gây nhiều báo nhầm hơn tệp gốc','Nguồn: partial-real-full-01/results/final_review/control_fpr.csv',
'Các cột là FPR cấp tệp trên đối chứng không bị biến đổi mã hóa mô phỏng, uniform, trung bình ba seed. M1 có FPR original 8% và GZIP 17,33%; B1 GZIP 34,67%. Tệp nén hợp pháp thực sự là mẫu âm khó. Động cơ vòng quality-v2 là ràng buộc riêng FPR ở hai loại đối chứng thay vì chỉ tối ưu F1 trên tập có positive rất cao.')
s.image('control_fpr',46.5,125,590,315)
side(s,[('Mẫu âm khó','GZIP có FPR 17,33–34,67% trong v1.'),('Vấn đề sử dụng','Báo nhầm nhiều làm tăng công việc kiểm tra tệp hợp pháp.')])
s.takeaway('Cần đo riêng cảnh báo nhầm, không chỉ nhìn vào F1 hoặc precision.')

s=Slide('Dừng sớm giảm lượng đọc, giữ nguyên dự đoán','Nguồn: partial-real-full-01/results/final_review/main_comparison.csv; latency_summary.csv',
'Cả 12 tổ hợp model/seed v1 có zero prediction disagreements giữa uniform và adaptive. Lượng đọc giảm 21,93–26,15%. Ví dụ M1 từ 254,72 xuống 198,86 KiB/tệp. Đồ thị thời gian dùng trung bình median theo ba seed, không phải median của toàn bộ jobs gộp. M1 từ 15,965 xuống 14,567 ms/tệp. Benchmark đọc byte thật với hai repeats, 100.800 jobs tổng mọi policy/model/seed, cùng phần cứng, nhưng không kiểm soát cache hệ điều hành và tải nền.')
s.image('adaptive_cost',46.5,125,867,300)
s.text('0 dự đoán khác nhau trong 12 tổ hợp model / seed. Byte đọc giảm 21,93–26,15%.',46.5,424,867,26,19,True)
s.takeaway('Ích lợi đã đo: giảm chi phí I/O và xử lý. Recall không tăng nhờ stopping.')

s=Slide('Quality-v2: thử giảm báo nhầm','Nguồn: docs/quality_v2_protocol.md; docs/quality_v2_handoff.md',
'E0 dùng bundle và rule v1. E1 giữ model v1, chọn lại threshold và k trên validation mới. E2 huấn luyện RF với các bank A/B/C để thử mẫu âm original và mixed positive. Tất cả dùng cùng feature families, kích thước và budget. Mục tiêu chính FPR validation 5% trên từng control, primary recall lấy mean đều tỷ lệ 5/10%; target 10% là phụ. Primary E2–E1 so toàn bộ intervention, không chỉ riêng thêm mixed positives.')
s.table(['Nhánh','Thay đổi','Mục đích'],[
['E0','Giữ bundle và luật quyết định v1','Mốc chuyển sang nguồn mới'],
['E1','Giữ model, chọn lại ngưỡng và số đoạn dương tính k','Đo tác động của luật cảnh báo'],
['E2','Huấn luyện lại, thêm dữ liệu đoạn trộn mã hóa','Kiểm tra khả năng học tình huống mới']],
[110,435,322],rowh=75,size=20)
s.takeaway('Ràng buộc FPR trên validation có thể làm giảm recall. Cần xác nhận trên nguồn mới.')

s=Slide('Xác nhận độc lập trước khi kết luận cải tiến','Nguồn: quality-v2-confirm-02/results/locked_protocol.json; final_audit/verification.json',
'219 nguồn mới sau loại MPO được tách cố định 109 validation và 110 confirmation. Train dùng 75 nguồn cũ. Khóa 16 rule, config, models, partition, weights và code trước mở confirmation. 36 E2 bundles được phát triển trước lock. 49.280 predictions = 16 × 3.080 variants, nhưng số nhóm nguồn test là 110. Không chọn lại threshold sau confirmation.')
for x,n,t in [(46.5,'75','nhóm train từ v1'),(354,'109','nhóm validation mới'),(661.5,'110','nhóm confirmation mới')]:
    s.text(n,x,140,252,69,48,True,'ctr')
    s.text(t,x,219,252,55,21,False,'ctr')
s.line(46.5,294,867)
s.text('Chọn model và ngưỡng trên validation. Khóa cấu hình trước khi mở confirmation.',46.5,319,867,60,23)
s.text('16 luật đã khóa, 49.280 dự đoán, 110 nhóm nguồn test. Không chỉnh lại từ test.',46.5,404,867,30,20)
s.takeaway('Số biến thể lớn không thay thế số nguồn độc lập.')

s=Slide('Quality-v2: giảm báo nhầm nhưng mất recall','Nguồn: quality-v2-confirm-02/results/confirmation_metrics.csv; paired_group_ci.csv; seed 42',
'So cùng 110 confirmation groups: E0 M1 có primary recall 22,35%, FPR original 6,36%, GZIP 18,18%. E1 chỉnh ngưỡng M1 từ 0,60 lên 0,95, k=1, recall còn 8,33%, FPR 2,73% và 6,36%. E2 primary chọn C/M2/cutoff25%/0,95/k1, recall 5,15%, FPR 1,82% và 4,55%. Recall chính chỉ trung bình hai ratio5/10, không so trực tiếp với recall chung v1. E1 còn vượt observed target GZIP 5% trên test.')
s.image('quality_tradeoff',46.5,125,867,300)
s.text('Recall ở mức mã hóa 5–10%, trên 110 nhóm mới. E2 − E1: −3,18 điểm phần trăm.',46.5,425,867,26,18)
s.takeaway('CI 95%: [−5,53; −1,06]. Chưa xác nhận cải thiện chất lượng của E2.')

s=Slide('Khoảng tin cậy củng cố kết quả âm','Nguồn: quality-v2-confirm-02/results/paired_group_ci.csv; 2.000 bootstrap theo nhóm',
'Paired bootstrap giữ tất cả variants của mỗi group, 2.000 replicates, 110 groups. E2–E1 primary recall -3,18 điểm phần trăm, CI95% [-5,53; -1,06], nằm hoàn toàn dưới 0. Delta FPR ở cả controls có CI chứa 0, nên mức giảm báo nhầm chưa chắc chắn. E2 FPR point estimates thấp hơn5% không chứng minh population FPR bảo đảm5%. Không chọn seed hoặc ablation thuận lợi để thay primary.')
s.image('quality_ci',46.5,125,867,294)
s.text('CI 95% của chênh lệch recall: [−5,53; −1,06] điểm phần trăm, đều dưới 0.',46.5,422,867,28,20,True)
s.takeaway('Các khoảng chênh lệch FPR chứa 0. Chưa bảo đảm FPR quần thể ở mức 5%.')

s=Slide('Các phần đã làm có ích như thế nào?','Nguồn: docs/partial_final_report.md; docs/quality_v2_final_report.md; mã nguồn DT083',
'Giá trị của đồ án không chỉ ở việc tăng một chỉ số. Corpus truy nguyên giúp kiểm toán. Mô phỏng partial làm lộ nhược điểm mà thử full encryption che khuất. Trace và stopping cho phép đo ngân sách thực. Confirmation cho phép bác bỏ phương án chưa cải thiện. Các kết quả hỗ trợ thiết kế bước nghiên cứu tiếp, chưa đủ thành một sản phẩm phát hiện ransomware.')
s.table(['Phần phát triển','Giá trị sử dụng / nghiên cứu'],[
['Manifest, checksum, group split','Truy nguyên kết quả và hạn chế rò rỉ dữ liệu'],
['Mô phỏng mã hóa một phần','Tìm tình huống dễ bỏ sót trước khi triển khai'],
['Ngân sách đọc, trace, dừng sớm','Định lượng chi phí để chọn cách xử lý tệp'],
['FPR riêng và confirmation mới','Loại bỏ kết luận cải tiến thiếu bằng chứng']],
[365,502],rowh=64,size=20)

s=Slide('Đối chiếu kế hoạch giữa kỳ với cuối kỳ','Nguồn: DT083_Giua_Ky_Du_5_Kich_Thuoc.pptx, slide 11; docs/quality_v2_handoff.md',
'Kế hoạch giữa kỳ nêu 300–600 nguồn và demo giám sát. Cuối kỳ tổng nguồn audit v1/v2 là 369, nhưng tất cả Commons nên không khẳng định đủ độ đa dạng hoặc độc lập tuyệt đối. Group split, partial encryption và bootstrap đã thực hiện. Giảm FPR đã thử nhưng không xác nhận cải thiện tổng thể. Demo cảnh báo theo tiến trình chưa có, không đưa ảnh giao diện khác trong workspace vào báo cáo.')
s.table(['Kế hoạch giữa kỳ','Kết quả cuối kỳ'],[
['Thu thập 300–600 tệp nguồn','369 nguồn sau kiểm tra, cùng từ Commons'],
['Chia nhóm và kiểm tra dữ liệu khó','Đã có group split, mã hóa một phần và đối chứng GZIP'],
['Bootstrap và giảm báo nhầm','Đã chạy. Quality-v2 chưa xác nhận cải thiện'],
['Demo giám sát tần suất ghi / tiến trình','Chưa triển khai watcher và cảnh báo theo tiến trình']],
[360,507],rowh=64,size=19)

s=Slide('Kiểm thử và khả năng tái lập','Nguồn: docs/quality_v2_handoff.md; results/tests-quality-v2-import-fix*.xml; final_audit/verification.json',
'Bằng chứng kiểm thử sẵn có ở lần nghiệm thu v2 là 102 tests trong hai môi trường. Audit xác nhận khóa, source isolation, 6.132 whole-file round-trips,16.800 training-segment round-trips, nonce theo key, labels/caps/weights, recompute metrics/CI, cohort/budget và benchmark consistency. Replay chất lượng là validation-only, không gọi là chạy lại toàn bộ confirmation. Báo cáo này tạo biểu đồ từ artifact đã lưu, không train hoặc tune lại để thay kết quả.')
s.table(['Minh chứng','Ý nghĩa'],[
['102 tests đạt ở hai môi trường','Kiểm tra logic và các trường hợp biên đã định nghĩa'],
['Audit khóa, hash, giải mã và nhãn','Đối chiếu dữ liệu thực với thiết kế thí nghiệm'],
['Tính lại metric, CI, ngân sách và trace','Phát hiện sai lệch khi tổng hợp kết quả'],
['Gói v1 / v2 riêng, kèm source snapshot','Giữ được phiên bản và nguồn số liệu khi bàn giao']],
[405,462],rowh=64,size=19)

s=Slide('Giới hạn và hướng nghiên cứu tiếp','Nguồn: docs/partial_final_report.md; docs/quality_v2_handoff.md',
'Các hướng tiếp theo không phải kết quả đã làm. Nếu tiếp tục tune phải thu thập holdout mới vì confirmation hiện tại đã được xem. 128/256 KiB và budget curves mới chỉ là hướng chưa chạy ở pipeline cấp tệp, khác với 5 size trong tái lập tác giả. Sampling thông minh và process context cũng chưa có. Mã hóa tự nhiên có thể unknown, nhãn nghiên cứu chỉ là có/không biến đổi mô phỏng.')
s.table(['Giới hạn còn lại','Hướng tiếp theo'],[
['Một collection, mẫu tiện lợi','Thêm nguồn độc lập ngoài Commons và holdout mới'],
['Chỉ 64 KiB / budget 256 KiB ở cấp tệp','Khảo sát kích thước và ngân sách khác'],
['Mã hóa ít vẫn khó phát hiện','Thử chọn vị trí tốt hơn và hiệu chỉnh score'],
['Chưa có ngữ cảnh tiến trình','Kết hợp sự kiện ghi tệp, đánh giá cảnh báo thực']],
[425,442],rowh=64,size=19)

s=Slide('Kết luận cuối kỳ','Nguồn: kết quả RF tác giả, partial-real-full-01 và quality-v2-confirm-02',
'Kết luận theo đúng phạm vi đã đo: chạy được nhánh RF tác giả, có pipeline mở rộng đầy đủ bằng chứng, phát hiện yếu điểm mã hóa ít, giảm byte đọc qua stopping trong v1, và không xác nhận cải thiện của quality-v2. Mục đích là cơ sở nghiên cứu và lựa chọn phương án kỹ thuật, không phải khẳng định một hệ thống bảo vệ ransomware đã hoàn thành.')
s.text('Đã kế thừa và kiểm chứng',46.5,130,867,34,25,True)
s.text('Chạy nhánh RF của tác giả với 900 lượt đánh giá và đủ 5 kích thước.',46.5,174,867,53,22)
s.text('Đã phát triển thí nghiệm cấp tệp',46.5,245,867,34,25,True)
s.text('Dữ liệu truy nguyên, mã hóa một phần, giới hạn đọc và xác nhận trên nguồn mới.',46.5,289,867,53,22)
s.text('Kết quả và giới hạn',46.5,360,867,34,25,True)
s.text('Dừng sớm tiết kiệm byte. Quality-v2 chưa tốt hơn.\nChưa có giám sát tiến trình hay đánh giá ransomware thực.',46.5,404,867,53,21)
s.text('Em xin cảm ơn. Mời thầy đặt câu hỏi.',46.5,465,867,27,20,True)

# Appendix with exact results, protocol details and reproducible commands.
s=Slide('Phụ lục: kết quả RF ở đủ 5 kích thước','Nguồn: runs/author-notebook-20261018-02/metrics_summary.csv; mỗi ô mean ± sample SD, 30 folds',
'Đây là các giá trị F1 từ nhánh notebook gốc đã chạy, theo từng định dạng. Không lấy trung bình sáu loại làm kết quả All của bài báo. SD mô tả 30 folds, không phải CI và không coi folds lặp là mẫu độc lập.')
rows=[]
for i,c in enumerate(cats):
    dd=author[author.original_category==i].set_index('segment_kib')
    rows.append([c]+[num(dd.loc[k,'f1_mean'],4)+'\n± '+num(dd.loc[k,'f1_sample_sd'],4) for k in [64,128,256,512,1024]])
s.table(['Loại nguồn','64 KiB','128 KiB','256 KiB','512 KiB','1024 KiB'],rows,[132,147,147,147,147,147],y=122,rowh=50,size=16)
s.text('Các chỉ số thuộc bộ CSV công khai của tác giả. Chưa tái lập toàn bộ bài báo.',46.5,479,867,19,16)

s=Slide('Phụ lục: bảng kết quả cấp tệp v1','Nguồn: partial-real-full-01/results/final_review/main_comparison.csv; uniform, trung bình 3 seed',
'Đoạn 64 KiB, ngân sách 256 KiB. Recall/FPR/F1 là mean±sample SD giữa ba seed, không phải CI. Positive prevalence thiết kế 92,86%, do đó F1/precision cao không suy ra hiệu quả deployment. Adaptive và uniform có cùng dự đoán, chỉ thay chi phí đọc.')
rows=[]
for _,r in main.iterrows():
    rows.append([r['model'],r['recall'].replace('.',','),r['FPR'].replace('.',','),num(r.uniform_KiB),num(r.adaptive_KiB),num(r.byte_saved_pct)+'%'])
s.table(['Mô hình','Recall ± SD','FPR ± SD','Uniform\nKiB/tệp','Adaptive\nKiB/tệp','Byte giảm'],rows,[90,182,182,140,140,133],y=133,rowh=61,size=17)
s.text('Prevalence thiết kế 92,86%. Ba seed dùng cùng bộ nguồn, không phải ba dataset độc lập.',46.5,455,867,44,18)

s=Slide('Phụ lục: cách chạy và truy nguyên kết quả','Nguồn: HUONG_DAN_CHAY_CHUONG_TRINH.md; docs/partial_handoff.md; docs/quality_v2_handoff.md',
'Chạy từ thư mục gốc project bằng Python trong venv. Lệnh pipeline dùng tên run mới để không ghi đè artifact. Smoke chỉ kiểm thử pipeline nhỏ, không thay số liệu full. Script tạo PPTX đọc CSV và dùng matplotlib cho hình, không train lại model. Các biểu đồ trong PPT có thể tạo lại từ lệnh cuối. Thư viện artifact-tool không có trong runtime máy này nên file dùng OOXML chuẩn với text/table có thể sửa.')
s.text('1. Smoke kiểm tra pipeline mã hóa một phần',46.5,129,867,29,21,True)
s.text('.\\.venv\\Scripts\\python.exe -X utf8 scripts/run_partial.py pipeline\n--config configs/partial_smoke.json --run partial-final-demo-new',46.5,168,867,53,16)
s.text('2. Kiểm tra logic bằng bộ tests',46.5,246,867,29,21,True)
s.text('.\\.venv\\Scripts\\python.exe -X utf8 -m pytest -q',46.5,286,867,27,17)
s.text('3. Tạo lại biểu đồ và PowerPoint từ kết quả đã lưu',46.5,340,867,29,21,True)
s.text('.\\.venv\\Scripts\\python.exe -X utf8 scripts/create_final_presentation.py',46.5,380,867,28,17)
s.text('Các dòng lệnh xuống hàng ở đây để dễ đọc. Lệnh pipeline nhập trên một dòng.',46.5,449,867,43,17)

s=Slide('Phụ lục: tài liệu và nguồn số liệu','Nguồn: bài báo và artifacts cục bộ của DT083',
'Tất cả hình dùng trong deck được sinh bằng matplotlib từ các CSV đã lưu hoặc gọi hàm thuật toán của project. Không dùng hình cắt bài báo, ảnh giao diện hoặc ảnh AI. Danh sách đầy đủ file và SHA256 nằm ở tmp/final_report_build/evidence_sources.json. Notes từng slide ghi rõ điều kiện và giới hạn.')
s.text('Bài báo nền tảng',46.5,122,867,28,22,True)
s.text('Casino, Hurley-Smith, Hernandez-Castro và Patsakis (2025).\nNot on my watch: ransomware detection through classification of high-entropy file segments.\nJournal of Cybersecurity, 11(1), tyaf009. DOI: 10.1093/cybsec/tyaf009',46.5,159,867,78,17)
s.text('Mã nguồn tác giả',46.5,254,867,28,22,True)
s.text('github.com/francasino/Ransomware_analysis\nCommit đã kiểm tra: 7645cacfb304aa8666f109cba758a3933c579819',46.5,290,867,48,17)
s.text('Ba gói kết quả dùng trong báo cáo',46.5,355,867,28,22,True)
s.text('runs/author-notebook-20261018-02\nruns/partial-real-full-01\nruns/quality-v2-confirm-02',46.5,392,867,70,19)

# Keep fifteen slides total, including the cover and conclusion. All other
# slides are drafting material only and are excluded from the delivered file.
retained = [1, 2, 3, 4, 6, 7, 9, 10, 11, 13, 14, 15, 18, 20, 24]
renumber = {old: new for new, old in enumerate(retained, 1)}
slides = [slides[old - 1] for old in retained]
for s in slides:
    old = s.n
    s.n = renumber[old]
    if s.title:
        # The third text object is the page number, created by Slide.__init__.
        old_folio = f'>{old:02}</a:t>'
        new_folio = f'>{s.n:02}</a:t>'
        assert old_folio in s.objects[2]
        s.objects[2] = s.objects[2].replace(old_folio, new_folio)
geometry = [dict(g, slide=renumber[g['slide']]) for g in geometry if g['slide'] in renumber]
used_images = {target.rsplit('/', 1)[-1] for s in slides for _, kind, target in s.rels if kind == 'image'}
media = {name: data for name, data in media.items() if name in used_images}
assert len(slides) == 15
for g in geometry:
    assert g['x']>=0 and g['y']>=0 and g['x']+g['w']<=W+1 and g['y']+g['h']<=H+1,g

def rels(items):
    return f'<Relationships xmlns="{REL}">'+''.join(f'<Relationship Id="{rid}" Type="{R}/{kind}" Target="{e(target)}"/>' for rid,kind,target in items)+'</Relationships>'
def group():return '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr><p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/><a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
ns=f'xmlns:a="{A}" xmlns:r="{R}" xmlns:p="{P}"'
white='<p:bg><p:bgPr><a:solidFill><a:srgbClr val="FFFFFF"/></a:solidFill><a:effectLst/></p:bgPr></p:bg>'
parts={}
parts['_rels/.rels']=rels([('rId1','officeDocument','ppt/presentation.xml'),('rId2','extended-properties','docProps/app.xml')])
parts['docProps/app.xml']=f'<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"><Application>DT083 Report Builder</Application><PresentationFormat>On-screen Show (16:9)</PresentationFormat><Slides>{len(slides)}</Slides><Notes>{len(slides)}</Notes></Properties>'
parts['ppt/presentation.xml']=f'<p:presentation {ns}><p:sldMasterIdLst><p:sldMasterId id="2147483648" r:id="rId1"/></p:sldMasterIdLst><p:notesMasterIdLst><p:notesMasterId r:id="rId2"/></p:notesMasterIdLst><p:sldIdLst>'+''.join(f'<p:sldId id="{256+i}" r:id="rId{3+i}"/>' for i in range(len(slides)))+f'</p:sldIdLst><p:sldSz cx="12192000" cy="6858000" type="screen16x9"/><p:notesSz cx="6858000" cy="9144000"/><p:defaultTextStyle><a:defPPr><a:defRPr lang="vi-VN"><a:latin typeface="{FONT}"/></a:defRPr></a:defPPr></p:defaultTextStyle></p:presentation>'
parts['ppt/_rels/presentation.xml.rels']=rels([('rId1','slideMaster','slideMasters/slideMaster1.xml'),('rId2','notesMaster','notesMasters/notesMaster1.xml')]+[(f'rId{3+i}','slide',f'slides/slide{i+1}.xml') for i in range(len(slides))])
cmap='<p:clrMap accent1="accent1" accent2="accent2" accent3="accent3" accent4="accent4" accent5="accent5" accent6="accent6" bg1="lt1" bg2="lt2" folHlink="folHlink" hlink="hlink" tx1="dk1" tx2="dk2"/>'
parts['ppt/slideMasters/slideMaster1.xml']=f'<p:sldMaster {ns}><p:cSld>{white}<p:spTree>{group()}</p:spTree></p:cSld>{cmap}<p:sldLayoutIdLst><p:sldLayoutId id="2147483649" r:id="rId1"/></p:sldLayoutIdLst><p:txStyles><p:titleStyle/><p:bodyStyle/><p:otherStyle/></p:txStyles></p:sldMaster>'
parts['ppt/slideMasters/_rels/slideMaster1.xml.rels']=rels([('rId1','slideLayout','../slideLayouts/slideLayout1.xml'),('rId2','theme','../theme/theme1.xml')])
parts['ppt/slideLayouts/slideLayout1.xml']=f'<p:sldLayout {ns} type="blank" preserve="1"><p:cSld name="Blank"><p:spTree>{group()}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sldLayout>'
parts['ppt/slideLayouts/_rels/slideLayout1.xml.rels']=rels([('rId1','slideMaster','../slideMasters/slideMaster1.xml')])
parts['ppt/notesMasters/notesMaster1.xml']=f'<p:notesMaster {ns}><p:cSld><p:spTree>{group()}</p:spTree></p:cSld>{cmap}<p:notesStyle/></p:notesMaster>'
parts['ppt/notesMasters/_rels/notesMaster1.xml.rels']=rels([('rId1','theme','../theme/theme1.xml')])
# Reuse reference theme structure, replacing its palette and all theme fonts.
theme=ET.parse(ROOT/'docs/bao-cao/theme.xml').getroot()
for node in theme.iter():
    if 'typeface' in node.attrib: node.set('typeface',FONT)
    if node.tag==f'{{{A}}}srgbClr': node.set('val','000000')
    if node.tag==f'{{{A}}}sysClr': node.set('lastClr','000000')
for name in ['lt1','lt2']:
    parent=theme.find(f'.//{{{A}}}{name}')
    if parent is not None:
        for child in list(parent):parent.remove(child)
        ET.SubElement(parent,f'{{{A}}}srgbClr',val='FFFFFF')
parts['ppt/theme/theme1.xml']=ET.tostring(theme,encoding='unicode')
for s in slides:
    parts[f'ppt/slides/slide{s.n}.xml']=f'<p:sld {ns}><p:cSld name="{e(s.title or "Báo cáo cuối kỳ")}">{white}<p:spTree>{group()}'+''.join(s.objects)+'</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>'
    parts[f'ppt/slides/_rels/slide{s.n}.xml.rels']=rels([('rId1','slideLayout','../slideLayouts/slideLayout1.xml')]+s.rels+[('rIdNotes','notesSlide',f'../notesSlides/notesSlide{s.n}.xml')])
    notes_sp='<p:sp><p:nvSpPr><p:cNvPr id="2" name="Notes"/><p:cNvSpPr/><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr><p:spPr/><p:txBody><a:bodyPr/><a:lstStyle/>'+''.join(para(t,12) for t in s.notes.split('\n'))+'</p:txBody></p:sp>'
    parts[f'ppt/notesSlides/notesSlide{s.n}.xml']=f'<p:notes {ns}><p:cSld><p:spTree>{group()}{notes_sp}</p:spTree></p:cSld><p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:notes>'
    parts[f'ppt/notesSlides/_rels/notesSlide{s.n}.xml.rels']=rels([('rId1','notesMaster','../notesMasters/notesMaster1.xml'),('rId2','slide',f'../slides/slide{s.n}.xml')])
overrides=[]
for path in parts:
    if path.endswith('.rels'):continue
    if path=='docProps/app.xml':typ='application/vnd.openxmlformats-officedocument.extended-properties+xml'
    elif path=='ppt/presentation.xml':typ='application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml'
    elif '/theme/' in path:typ='application/vnd.openxmlformats-officedocument.theme+xml'
    else:
        kind=path.split('/')[1][:-1]
        typ=f'application/vnd.openxmlformats-officedocument.presentationml.{kind}+xml'
    overrides.append(f'<Override PartName="/{path}" ContentType="{typ}"/>')
parts['[Content_Types].xml']=f'<Types xmlns="{CT}"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>'+''.join(overrides)+'</Types>'
for path,xml in parts.items(): ET.fromstring(xml)
# Regression guard for the table URI that made the first deck incompatible.
reference_uris = {'http://schemas.openxmlformats.org/drawingml/2006/table'}
slide_checks = []
for s in slides:
    root = ET.fromstring(parts[f'ppt/slides/slide{s.n}.xml'])
    text_nodes = [t.text for t in root.iter(f'{{{A}}}t') if t.text]
    assert len(text_nodes) >= 4 and sum(map(len, text_nodes)) >= 120, f'Slide {s.n} is unexpectedly empty'
    tables = list(root.iter(f'{{{A}}}tbl'))
    for node in root.iter(f'{{{A}}}graphicData'):
        if node.find(f'{{{A}}}tbl') is not None:
            assert node.get('uri') in reference_uris
    slide_checks.append({'slide':s.n, 'title':s.title, 'text_nodes':len(text_nodes),
                         'tables':len(tables), 'pictures':len(list(root.iter(f'{{{P}}}pic')))})
with zipfile.ZipFile(FINAL,'w',zipfile.ZIP_DEFLATED) as z:
    for path,xml in parts.items():z.writestr(path,'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'+xml)
    for name,data in media.items():z.writestr('ppt/media/'+name,data)
(BUILD/'geometry.json').write_text(json.dumps(geometry,ensure_ascii=False,indent=2),encoding='utf-8')
(BUILD/'evidence_sources.json').write_text(json.dumps(sources,ensure_ascii=False,indent=2),encoding='utf-8')
(BUILD/'slide_text.json').write_text(json.dumps([{'slide':s.n,'title':s.title,'notes':s.notes} for s in slides],ensure_ascii=False,indent=2),encoding='utf-8')
(BUILD/'revision_15_checks.json').write_text(json.dumps(slide_checks,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pptx':str(FINAL),'slides':len(slides),'charts_and_diagrams':len(media),'sha256':hashlib.sha256(FINAL.read_bytes()).hexdigest()},ensure_ascii=False,indent=2))
