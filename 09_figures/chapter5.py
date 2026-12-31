"""根据定稿表生成第五章核心统计图，输出至 build。"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"build"
PALETTE = ["#6fbdb9","#b4cda5","#ea8a49","#c72d47"]
plt.rcParams.update({"font.family":["Times New Roman","SimSun","DejaVu Sans"],
                     "axes.unicode_minus":False,"font.size":10,
                     "axes.spines.top":False,"axes.spines.right":False})


def save(fig, name):
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT/(name+".png"),bbox_inches="tight",dpi=450,facecolor="white")
    plt.close(fig)


def weight_tables():
    """表B-4与图5-2的底表，按未作展示性舍入的数值计算。"""
    folder = ROOT/"06_scores"
    df = pd.read_csv(folder/"indicator_weights.csv")
    group = pd.read_csv(folder/"group_weights.csv").set_index("一级指标")["一级指标权重"]
    shares = pd.read_csv(folder/"entropy_shares.csv", index_col="城市")
    assert shares.shape == (19, 12) and shares.index.is_unique
    assert list(shares) == df["二级指标"].tolist()
    np.testing.assert_allclose(shares.sum(), 1, atol=1e-14, rtol=0)
    entropy = -(shares*np.log(shares.where(shares>0,1))).sum()/np.log(len(shares))
    np.testing.assert_allclose(entropy, df["标准化信息熵"], rtol=0, atol=1e-14)
    df.insert(1, "一级指标权重", df["一级指标"].map(group))
    df["差异系数"] = 1-df["标准化信息熵"]
    np.testing.assert_allclose(df["差异系数"]/df["差异系数"].sum(),df["全局权重"])
    np.testing.assert_allclose(df["组内权重"]*df["一级指标权重"],df["全局权重"])
    ordered = df.sort_values("全局权重",ascending=False)["二级指标"]
    selected = ordered.iloc[[0,1,2,-1]].tolist()
    # 每列排序独立，横坐标不对应固定城市。份额用比例存储。
    curves = pd.DataFrame({k:np.sort(shares[k])[::-1] for k in selected})
    curves.insert(0,"序号",np.arange(1,len(shares)+1))
    return df, curves


@matplotlib.rc_context({"font.size":10, "text.color":"#182A39","axes.edgecolor":"#546375",
                        "axes.labelcolor":"#182A39","xtick.color":"#182A39","ytick.color":"#182A39"})
def weights():
    """图5-1列出全部全局权重，图5-2比较权重前三项与末项的份额分布。"""
    df, curves = weight_tables()
    OUT.mkdir(exist_ok=True)
    for name,table in [("table_b4",df),("r52_shares",curves)]:
        ref = pd.read_csv(ROOT/"06_scores/chapter5"/(name+".csv"))
        pd.testing.assert_frame_equal(table,ref,atol=1e-14,rtol=0)
        table.to_csv(OUT/(name+".csv"),encoding="utf-8-sig",index=False)
    grid,ink="#d7e0e4","#182A39"
    fig=plt.figure(figsize=(6.7,4.52),dpi=150)
    ax=fig.add_axes([.425,.117,.563,.871])
    ax.set(xlim=(0,30),ylim=(11.65,-.65),xticks=range(0,31,5),xlabel="二级指标全局权重")
    ax.xaxis.set_major_formatter(PercentFormatter(100,decimals=0))
    ax.set_yticks(df.index,df["二级指标"])
    ax.tick_params(axis="y",length=0,pad=7,labelsize=9.8)
    ax.tick_params(axis="x",length=2.4,pad=3,labelsize=9.3)
    ax.set_axisbelow(True)
    ax.grid(axis="x",color=grid,lw=.48)
    for color,(name,g) in zip(PALETTE,df.groupby("一级指标",sort=False)):
        y=g.index.to_numpy()
        ax.barh(y,100*g["全局权重"],height=.56,color=color)
        for j,val in zip(y,g["全局权重"]):
            ax.text(100*val+.39,j,f"{val:.2%}",va="center",fontsize=9.65,
                    bbox=dict(facecolor="white",edgecolor="none",pad=.45))
        if y.min():
            ax.plot([-.735,1],[y.min()-.5]*2,transform=ax.get_yaxis_transform(),
                    clip_on=False,color="#b9c6ce",lw=.62)
        for off,label in [(-.33,name),(.34,f"{g['一级指标权重'].iloc[0]:.2%}")]:
            ax.text(-.567,y.mean()+off,label,va="center",ha="center",
                    transform=ax.get_yaxis_transform(),fontsize=10 if off<0 else 11.2,
                    fontfamily=None if off<0 else "Times New Roman",weight="normal" if off<0 else "bold",
                    bbox=None if off<0 else dict(boxstyle="round,pad=.1",fc=color,alpha=.21,ec="none"))
    fig.savefig(OUT/"图5-1.png",dpi=600,facecolor="white")
    plt.close(fig)

    fig=plt.figure(figsize=(6.7,3.68),dpi=150)
    ax=fig.add_axes([.114,.156,.855,.814])
    ax.set(xlim=(.7,19.3),ylim=(0,26),xticks=range(1,20),yticks=range(0,26,5),
           xlabel="各指标内按相对份额降序排列的城市序号",ylabel="标准化相对份额（%）")
    ax.set_axisbelow(True)
    ax.grid(axis="y",color=grid,lw=.55)
    ax.tick_params(length=2.5,pad=3,labelsize=9.4)
    ax.xaxis.labelpad=5
    styles=[(PALETTE[2],"s","-","white"),("#a35318","^",(0,(5,2)),PALETTE[2]),
            ("#399893","o",(0,(5,1.5,1,1.5)),"white"),(PALETTE[3],"D",(0,(1,1.7)),PALETTE[3])]
    entropy=df.set_index("二级指标")["标准化信息熵"]
    for name,(color,marker,ls,fill) in zip(curves.columns[1:],styles):
        ax.plot(curves["序号"],100*curves[name],color=color,ls=ls,lw=1.32,marker=marker,
                ms=4.25 if marker!="D" else 3.65,mfc=fill,mec=color,mew=.94,clip_on=False,
                label=f"{name}（{entropy[name]:.4f}）")
    ax.legend(loc="upper right",frameon=True,framealpha=1,edgecolor="none",facecolor="white",handlelength=3.15,fontsize=9.8,
              labelspacing=.58,borderaxespad=.65)
    fig.savefig(OUT/"图5-2.png",dpi=600,facecolor="white")
    plt.close(fig)


@matplotlib.rc_context({"font.size":10, "text.color":"#182A39","axes.edgecolor":"#546375",
                        "axes.labelcolor":"#182A39","xtick.color":"#182A39","ytick.color":"#182A39"})
def visibility():
    """图5-5与图5-6。原始入选率和广度分不作二次标准化。"""
    folder = ROOT/"06_scores/chapter5"
    df = pd.read_csv(folder/"fig55r.csv").set_index("城市")
    OUT.mkdir(exist_ok=True)
    ink,grid,teal,orange,red = "#182A39","#dce4e8",PALETTE[0],PALETTE[2],PALETTE[3]
    fig=plt.figure(figsize=(6.7,4.65),dpi=150)
    ax=fig.add_axes([.109,.123,.868,.861])
    ax.set(xlim=(0,101),ylim=(60,105),xticks=range(0,101,10),yticks=range(60,101,5),
           xlabel="生成式提及率（%）",ylabel="跨维度可见广度（分）")
    ax.tick_params(length=2.4,pad=3,labelsize=9.3)
    ax.set_axisbelow(True)
    ax.grid(color=grid,lw=.44)
    labels={"上海":(96.1,95.5),"北京":(91.5,103.1),"深圳":(87.7,94.3),"广州":(82.8,102.1),
            "杭州":(69.4,97.6),"成都":(60.0,93.9),"青岛":(49,92.4),"南京":(39.8,86.3),
            "大连":(27.5,98.3),"哈尔滨":(20.0,103.0),"天津":(13.1,95.9),"厦门":(36,74.5),
            "沈阳":(9.5,102.5),"宁波":(12.9,87.0),"长春":(4.8,96.9),"济南":(4.1,88.3),
            "重庆":(11.6,75.15),"武汉":(25.2,70.6),"西安":(27.4,64.6)}
    pair = df.loc[["哈尔滨","重庆"]]
    ax.plot(pair["生成式提及率"],pair["跨维度可见广度"],ls=(0,(3,2.6)),color="#586e79",lw=.85,zorder=2)
    for city,(x,y) in df[["生成式提及率","跨维度可见广度"]].iterrows():
        color,mk,ms = {"大连":(teal,"s",6.0),"西安":(red,"^",6.4),
                       "哈尔滨":(orange,"D",4.75),"重庆":(orange,"D",4.75)}.get(city,(teal,"o",3.5 if city=="天津" else 4.5))
        ax.plot(x,y,marker=mk,ms=ms,mfc=color,mec=ink,mew=.55,zorder=4 if mk!="o" else 3)
        ax.annotate(city,(x,y),xytext=labels[city],ha="center",va="center",fontsize=9.65,
                    bbox=dict(fc="white",ec="none",pad=.12),
                    arrowprops=dict(arrowstyle="-",color="#576d78",lw=.56,shrinkA=1.2,shrinkB=ms*.68))
    fig.savefig(OUT/"图5-5.png",dpi=600,facecolor="white")
    plt.close(fig)

    visibility_by_topic()


@matplotlib.rc_context({"font.family":["Times New Roman","SimSun"], "font.size":9.5,
                        "text.color":"#182A39","axes.labelcolor":"#182A39","axes.labelsize":9.5,
                        "axes.edgecolor":"#546375","axes.linewidth":.65,"xtick.color":"#182A39",
                        "ytick.color":"#182A39","xtick.labelsize":9,"ytick.labelsize":9,
                        "lines.linewidth":1.2,"lines.markersize":5})
def visibility_by_topic():
    """图5-6。每个维度有96份回答，标注两城在相应维度下的入选率。"""
    from decimal import Decimal, ROUND_HALF_UP
    tasks = pd.read_csv(ROOT/"06_scores/chapter5/fig56r.csv")
    assert tasks["回答数"].eq(96).all() and len(tasks)==9
    ink,teal,red = "#182A39",PALETTE[0],PALETTE[3]
    OUT.mkdir(exist_ok=True)
    fig=plt.figure(figsize=(6.7,4.52),dpi=150)
    ax=fig.add_axes([.196,.12,.776,.797])
    ax.set(xlim=(0,100),ylim=(8.56,-.56),xticks=np.arange(0,101,10),yticks=np.arange(9),yticklabels=tasks["城市维度"])
    ax.set_axisbelow(True)
    ax.grid(axis='x',lw=.46,color='#dbe3e7')
    ax.tick_params(length=2.6)
    ax.tick_params(axis='y',length=0,pad=6,labelsize=9.45)
    for j in [1,3,5,7]:ax.axhspan(j-.50,j+.50,color='#f5f7f8',zorder=-1)
    for city,color,dy,marker in [('西安',red,-.193,'^'),('大连',teal,.193,'s')]:
        yy=np.arange(9)+dy;val=tasks[city+'入选数'].to_numpy()*100/96
        ax.hlines(yy,0,val,color=color,lw=1.55,zorder=2)
        ax.plot(val,yy,marker=marker,ls='none',mfc=color,mec=ink,mew=.4,ms=5.4,label=city,zorder=3)
        for y1,t0 in zip(yy,tasks[city+'入选数'].to_numpy()):
            value=Decimal(int(t0))*100/96
            ax.text(float(value)+1.8,y1,str(value.quantize(Decimal('0.01'),rounding=ROUND_HALF_UP)),ha='left',va='center',fontsize=9.2,bbox=dict(fc='white' if round(y1)%2==0 else '#f5f7f8',ec='none',pad=.18))
    ax.legend(loc='lower center',bbox_to_anchor=(.43,1.008),ncol=2,frameon=False,fontsize=10,handlelength=1,handletextpad=.45,columnspacing=2.6,borderaxespad=0)
    ax.set_xlabel('不同维度下的城市入选率（%）',labelpad=5)
    fig.savefig(OUT/"图5-6.png",dpi=600,facecolor="white")
    plt.close(fig)


@matplotlib.rc_context({"font.family":["Times New Roman","SimSun"], "font.size":9.5,
                        "text.color":"#182A39","axes.labelcolor":"#182A39","axes.labelsize":9.5,
                        "axes.edgecolor":"#546375","axes.linewidth":.65,"xtick.color":"#182A39",
                        "ytick.color":"#182A39","xtick.labelsize":9,"ytick.labelsize":9})
def representation():
    """图5-8。上图使用全样本指标，下图限于明确来源国的回答。"""
    data = ROOT/"06_scores/chapter5"
    scores = pd.read_csv(data/"r57.csv").sort_values("分项排名")
    pairs = pd.read_csv(data/"r58.csv").set_index("城市", verify_integrity=True)
    c = scores["城市"].tolist()
    assert len(c) == len(pairs) == 19 and set(c) == set(pairs.index)
    pairs = pairs.loc[c]
    sel = pairs[["表征主题丰富度","表征独特性"]].to_numpy()
    np.testing.assert_allclose(sel, scores[["表征主题丰富度","表征独特性"]])
    fields = [task + label for task in ("整体评价","分维度评价")
              for label in ("信息具体度","跨文化适配度","深层适配单元平均占比")]
    ph = pairs[fields].to_numpy()
    ordb = np.arange(len(c))
    ink, teal, red = "#182A39", PALETTE[0], PALETTE[3]
    def tidy(ax,axis):
        ax.set_axisbelow(True)
        ax.grid(axis=axis,lw=.46,color='#dbe3e7')
        ax.tick_params(length=2.6)
    fig=plt.figure(figsize=(6.7,8.98),dpi=150)
    ax=fig.add_axes([.102,.624,.87,.33])
    ax.set(xlim=(17.35,23.58),ylim=(26,74),xticks=range(18,24),yticks=range(30,71,10))
    ax.set_xlabel('表征主题丰富度（%）',labelpad=5);ax.set_ylabel('表征独特性（分）',labelpad=6)
    tidy(ax,'both')
    fig.text(.51,.984,'(a)  主题覆盖与城市特征的独特性',va='top',ha='center',fontsize=10.5)
    offset={'西安':(6,0),'深圳':(7,0),'重庆':(6,0),'济南':(0,8),'沈阳':(0,11),'天津':(-6,-2),'成都':(6,-1),'广州':(7,-1),'厦门':(0,-9),'长春':(-6,0),'南京':(-6,0),'武汉':(6,0),'上海':(-6,3),'杭州':(6,0),'宁波':(-6,1),'青岛':(6,0),'大连':(-6,0),'北京':(6,0),'哈尔滨':(6,0)}
    notes=[]
    for i,ci in enumerate(c):
        xx,yy=sel[i,:2];mk={'深圳':'^','西安':'s','杭州':'D'}.get(ci,'o')
        col=red if ci in ('深圳','西安') else ('#ea8a49' if ci=='杭州' else teal)
        ax.scatter(xx,yy,marker=mk,s=35 if mk!='o' else 21,facecolor=col,edgecolor=ink,lw=.48,zorder=3)
        dx,dy=offset[ci]
        notes.append(ax.annotate(ci,(xx,yy),xytext=(dx,dy),textcoords='offset points',va='center',ha='center' if dx==0 else 'left' if dx>0 else 'right',fontsize=9.3,bbox=dict(fc='white',ec='none',pad=.22)))
    fig.canvas.draw()
    boxes=[t.get_bbox_patch().get_window_extent() for t in notes]
    assert not any(one.overlaps(other) for i,one in enumerate(boxes) for other in boxes[:i])
    for i in range(2):
        xpos=.107+.457*i
        a=fig.add_axes([xpos,.065,.399,.423])
        a.set(ylim=(18.59,-.59),yticks=np.arange(19),yticklabels=np.array(c)[ordb]if i==0 else [])
        if not i:a.set(xlim=(44.6,52.4),xticks=[45,46,47,48,49,50,51,52],xlabel='信息具体度（分）')
        else:a.set(xlim=(.109,.281),xticks=np.arange(.12,.281,.04),xlabel='跨文化适配度（分）')
        a.xaxis.labelpad=4
        a.set_title(['(b)  不同提问下的信息具体度','(c)  不同提问下的跨文化适配度'][i],fontsize=10.2,pad=8)
        tidy(a,'x');a.tick_params(axis='y',length=0,pad=6,labelsize=9.1)
        for j,ii in enumerate(ordb):
            if j%2==1:a.axhspan(j-.5,j+.5,color='#f3f6f7',zorder=-2)
            a.plot([ph[ii,i],ph[ii,i+3]],[j,j],lw=1.02,color='#84949a',zorder=2)
        for col,mk,ci,na in [(teal,'o',i,'整体评价'),(red,'^',i+3,'分维度评价')]:
            a.plot(ph[ordb,ci],np.arange(19),marker=mk,markersize=4.75,mfc=col,mec=ink,mew=.44,ls='none',label=na,zorder=4)
    a.legend(loc='center',bbox_to_anchor=(.522,.535),bbox_transform=fig.transFigure,frameon=False,ncol=2,fontsize=9.55,handletextpad=.3,handlelength=1.2,columnspacing=2.6)

    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT/"图5-8.png",dpi=600,facecolor="white")
    plt.close(fig)


def contributions():
    parts = pd.read_csv(ROOT/"06_scores/contributions.csv",index_col=0).filter(regex="贡献$")
    score = parts.sum(axis=1).sort_values(ascending=False)
    fig,ax = plt.subplots(figsize=(7.4,6.0))
    left = np.zeros(len(score))
    for col,color in zip(parts,PALETTE):
        v = parts.loc[score.index,col].to_numpy()
        ax.barh(score.index,v,left=left,height=.68,color=color,label=col[:-2])
        left += v
    for row,x in enumerate(score):
        ax.text(x+1,row,f"{x:.2f}",va="center",fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0,max(score)+10)
    ax.set_xlabel("综合得分及各分项贡献值（分）")
    ax.legend(ncol=2,loc="lower center",bbox_to_anchor=(.5,1),frameon=False)
    save(fig,"分项贡献")


def robustness():
    x = pd.read_csv(ROOT/"07_robustness/ranks.csv",index_col=0).sort_values("基准名次")
    fig,ax = plt.subplots(figsize=(7.4,6.0))
    for y,(city,row) in enumerate(x.iterrows()):
        freq = row.iloc[1:].value_counts()
        ax.plot([row.min(),row.max()],[y,y],color="#666666",lw=.8)
        ax.scatter(freq.index,[y]*len(freq),s=freq.values*8,color=PALETTE[0],edgecolor="#333333",lw=.6)
        ax.plot(row.iloc[0],y,marker="x",ms=6,c="#222222",linestyle="none")
    ax.set_yticks(range(len(x)),x.index)
    ax.invert_yaxis()
    ax.set_xticks(range(1,len(x)+1))
    ax.set_xlabel("综合名次（叉号为基准，圆面积表示19种替代方案中出现的次数）")
    save(fig,"综合名次稳定性")


@matplotlib.rc_context({"font.size":9.5, "text.color":"#182A39", "axes.edgecolor":"#546375"})
def positions():
    """图5-9至图5-11。条件均值只用于分解，不参与赋权。"""
    folder = ROOT/"06_scores/chapter5"
    freq = pd.read_csv(folder/"r511.csv").set_index("城市").sort_values("推荐性排名")
    ink, teal, red, grid = "#182A39", "#6fbdb9", "#c72d47", "#dbe3e7"
    def tidy(ax,axis):
        ax.set_axisbelow(True)
        ax.grid(axis=axis,lw=.46,color=grid)
        ax.tick_params(length=2.6)

    cities=freq.index.to_numpy();order=np.arange(len(freq));pos=freq.iloc[:,:5].to_numpy();rr=freq.iloc[:,8:10].to_numpy();C,V,H,AV=freq.iloc[:,[7,10,12,13]].to_numpy().T
    data=pd.read_csv(folder/"r510.csv").iloc[[0,5,8,1,9,7,4,2,6,3]]
    labels=['整体推荐']+[i.split()[-1] for i in data.iloc[1:,0]];paired=data.iloc[:,2:4].to_numpy()

    from matplotlib.lines import Line2D

    from decimal import Decimal,ROUND_HALF_UP
    def fmt(v,n):
        return str(Decimal(f'{v:.12f}').quantize(Decimal('0.'+'0'*n),rounding=ROUND_HALF_UP))
    orange='#ea8a49';pale='#f9d286';rule='#7f9199'
    yy=np.arange(19)
    def setup(a,j,limits,ticks,top=5):
        a.set(ylim=(18.58,-.58),yticks=yy,yticklabels=cities[order] if j==0 else [],xlim=limits,xticks=ticks)
        tidy(a,'x');a.tick_params(axis='y',length=0,pad=5,labelsize=9.4)
        a.spines['left'].set_visible(False)
        if top:a.axhline(top-.5,color=rule,ls=(0,(3,2)),lw=.66)
    fig=plt.figure(figsize=(6.7,5.86),dpi=150)
    matplotlib.rcParams['hatch.linewidth']=.38
    for j in range(2):
        a=fig.add_axes([.097+j*.452,.074,.36,.794])
        setup(a,j,(0,100),[0,25,50,75,100])
        a.text(.59,1.122,['(a)  优先推荐率（%）','(b)  推荐位次得分构成（%）'][j],ha='center',va='center',transform=a.transAxes,fontsize=10.25)
        vals=[pos[order,:5],100*rr[order,:]/V[order,None]][j]
        parts=[['第1位','第2位','第3位','第4位','第5位'],['前五位','第6位及以后']][j]
        base=np.zeros(19)
        for y,col,hatch,nm in zip(vals.T,[[teal,pale,orange,'#b4cda5',red],[teal,pale]][j],['','////','....','--','xx'],parts):
            a.barh(yy,y,height=.61,left=base,color=col,lw=0,edgecolor='#5d6160',hatch=hatch,label=nm)
            base+=y
        assert np.allclose(base,C[order] if j==0 else 100)
        if j==1:a.axvline(50,c=ink,lw=.76,ls=(0,(3,2)))
        a.legend(loc='lower center',bbox_to_anchor=(.425 if not j else .49,1.006),frameon=False,ncol=len(parts),fontsize=8.1,handlelength=.79,handletextpad=.21,columnspacing=.48,borderaxespad=.05)
        xcol=1.102 if not j else 1.117
        a.text(xcol,1.039,['合计','得分'][j],transform=a.transAxes,va='center',ha='center',fontsize=9.15)
        for y,i in enumerate(order):
            a.text(xcol,y,fmt([C[i],V[i]][j],[2,4][j]),transform=a.get_yaxis_transform(),va='center',ha='center',fontsize=9.35)
    save(fig,"图5-9")
    fig=plt.figure(figsize=(6.7,4.14),dpi=150)
    a=fig.add_axes([.204,.141,.622,.75])
    a.set(xlim=(-1,97),xticks=np.arange(0,97,16),yticks=range(10),yticklabels=labels,ylim=(9.53,-.56),xlabel='进入前五个分析位次的回答数（份）')
    a.xaxis.labelpad=5
    tidy(a,'x');a.tick_params(axis='y',length=0,pad=5,labelsize=9.43)
    a.axhline(.5,c=rule,lw=.78,ls=(0,(3,2)))
    for ii,(u,v) in enumerate(paired[:,:2]):
        if ii%2==0:a.axhspan(ii-.5,ii+.5,color='#f3f6f7',zorder=-2)
        ys2=[ii-.105,ii+.105] if abs(u-v)<2 else [ii,ii]
        a.plot([u,v],ys2,color=rule,lw=1.13,zorder=2)
        for j,(val,color,mk,label)in enumerate([(u,teal,'o','北京'),(v,red,'^','深圳')]):
            a.plot(val,ys2[j],ls='none',mfc=color,mec=ink,mew=.45,ms=5.8,marker=mk,label=label if ii==0 else None,zorder=3)
            a.text(1.071+j*.128,ii,str(val),va='center',ha='center',fontsize=9.7,transform=a.get_yaxis_transform())
            if not ii:a.text(1.071+j*.128,1.065,label,ha='center',va='center',fontsize=9.6,transform=a.transAxes)
    a.legend(loc='center',bbox_to_anchor=(.475,1.065),frameon=False,ncol=2,handlelength=1,handletextpad=.4,fontsize=9.9,columnspacing=2.5)
    save(fig,"图5-10")
    fig=plt.figure(figsize=(6.7,6.02),dpi=150)
    for j in range(2):
        a=fig.add_axes([.092+j*.445,.07,.270,.784])
        setup(a,j,(-2,100)if j==0 else (-.018,.90),[0,25,50,75,100]if j==0 else [0,.2,.4,.6,.8],0)
        a.text(.77,1.144,['(a)  进入前五位的比例（%）','(b)  平均对数折扣得分'][j],fontsize=10.25,ha='center',va='center',transform=a.transAxes)
        for y,i in enumerate(order):
            if y%2==0:a.axhspan(y-.5,y+.5,color='#f5f7f8',zorder=-1)
            u,v=(C[i],H[i])if not j else (V[i],AV[i])
            a.plot([u,v],[y,y],color=rule,lw=1.1,zorder=2)
            for ll,(val,col,marker,name1) in enumerate([(u,teal,'o','全部'),(v,red,'D','入选')]):
                a.plot(val,y,marker=marker,ls='none',mec=ink if ll==0 else red,mfc=teal if ll==0 else 'none',mew=.54 if ll==0 else .82,ms=4.0 if ll==0 else 5.45,zorder=3+ll,clip_on=False)
                xi=1.155+ll*.286
                a.text(xi,y,fmt(val,2 if not j else 4),transform=a.get_yaxis_transform(),fontsize=9.05,ha='center',va='center')
                if not y:a.text(xi,1.038,name1,transform=a.transAxes,fontsize=9.2,ha='center',va='center')
        if not j:
            for y,i in enumerate(order):
                if cities[i] in ('西安','哈尔滨'):a.axhspan(y-.49,y+.49,color='#f9d286',alpha=.31,zorder=0)
    fig.legend([Line2D([],[],ls='none',marker='o',mec=ink,mew=.55,mfc=teal,ms=5),Line2D([],[],ls='none',marker='D',mec=red,mew=.85,mfc='none',ms=5.5)],['全部回答','该城入选的回答'],ncol=2,loc='center',bbox_to_anchor=(.505,.919),frameon=False,handlelength=1,handletextpad=.38,fontsize=9.5)
    save(fig,"图5-11")

if __name__=="__main__":
    weights()
    visibility()
    representation()
    contributions()
    robustness()
    positions()

