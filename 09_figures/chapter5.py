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


def weights():
    df = pd.read_csv(ROOT/"06_scores/indicator_weights.csv")
    fig,ax = plt.subplots(figsize=(7.4,5.2))
    for color,(name,g) in zip(PALETTE,df.groupby("一级指标",sort=False)):
        val = g["全局权重"]
        bars = ax.barh(g.index,val,height=.58,color=color,label=f"{name} {val.sum():.2%}")
        ax.bar_label(bars,labels=[f"{x:.2%}" for x in val],padding=4)
    ax.set_yticks(df.index,df["二级指标"])
    ax.invert_yaxis()
    ax.set_xlim(0,.32)
    ax.xaxis.set_major_formatter(PercentFormatter(1,decimals=0))
    ax.set_xlabel("二级指标全局权重")
    ax.legend(ncol=2,loc="lower center",bbox_to_anchor=(.5,1),frameon=False)
    save(fig,"指标权重")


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


if __name__=="__main__":
    weights()
    contributions()
    robustness()

