import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import jieba
from collections import Counter
from pyecharts.charts import Line, Bar
from pyecharts import options as opts
from streamlit_echarts import st_pyecharts

# ==========================================
# 页面基础配置
# ==========================================
st.set_page_config(page_title="B站弹幕对比分析", page_icon="📊", layout="wide")

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

# ==========================================
# 数据获取与处理函数
# ==========================================
def get_video_info(bvid):
    """根据BV号获取视频基本信息"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        data = response.json()
        if data['code'] == 0:
            return data['data']['cid'], data['data']['title']
    except Exception as e:
        st.error(f"获取视频 {bvid} 信息失败: {e}")
    return None, None

def fetch_danmaku(cid):
    """根据CID爬取弹幕数据"""
    url = f"https://comment.bilibili.com/{cid}.xml"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text, 'xml')
        danmaku_data = []
        for d in soup.find_all('d'):
            p_attrs = d.get('p').split(',')
            danmaku_data.append({
                'time_sec': float(p_attrs[0]),
                'text': d.text,
            })
        return pd.DataFrame(danmaku_data)
    except Exception as e:
        st.error(f"解析弹幕流失败: {e}")
        return pd.DataFrame()

# ==========================================
# 前端 UI 界面
# ==========================================
st.title("📊 B站多视频弹幕横向对比分析系统")
st.markdown("输入多个B站视频的 **BV号**（使用英文逗号 `,` 分隔），一键对比它们的**弹幕走势、热度峰值与核心词频**")
st.divider()

# 侧边栏设置
with st.sidebar:
    st.header("⚙️ 数据控制中心")
    # 默认提供两个经典的BV号方便演示
    bvid_input = st.text_area("请输入多个 BV 号（逗号分隔）：", value="BV1GJ411x7h7, BV1m4411v7TH", help="例如: BV1GJ411x7h7,BV1m4411v7TH")
    interval = st.slider("弹幕统计步长 (秒)", min_value=5, max_value=60, value=10, step=5, help="每隔多少秒统计一次弹幕数量")
    analyze_btn = st.button("🚀 开始横向对比分析", type="primary")

if analyze_btn:
    # 解析输入的多个BV号
    bv_list = [bv.strip() for bv in bvid_input.replace("，", ",").split(",") if bv.strip()]
    
    if len(bv_list) < 2:
        st.warning("⚠️ 既然是对比分析，建议至少输入 2 个或以上的 BV 号哦！")
    
    # 存储所有视频的处理结果
    all_video_data = {}
    summary_table = []

    # 循环爬取并处理每个视频
    progress_bar = st.progress(0)
    for index, bvid in enumerate(bv_list):
        st.write(f"正在处理第 {index+1}/{len(bv_list)} 个视频: `{bvid}` ...")
        
        cid, title = get_video_info(bvid)
        if cid:
            time.sleep(1) # 减缓请求频率防止被封
            df = fetch_danmaku(cid)
            
            if not df.empty:
                # 1. 基础统计
                total_danmaku = len(df)
                
                # 2. 计算时间区间弹幕密度
                df['time_interval'] = (df['time_sec'] // interval) * interval
                timeline_data = df.groupby('time_interval').size().reset_index(name='count')
                
                # 记录最大峰值
                max_density = timeline_data['count'].max() if not timeline_data.empty else 0
                
                # 保存清洗后的完整数据用于后续分析
                all_video_data[bvid] = {
                    'title': title,
                    'df': df,
                    'timeline': timeline_data
                }
                
                # 存入汇总表
                summary_table.append({
                    "视频BV号": bvid,
                    "视频标题": title,
                    "弹幕总数量(条)": total_danmaku,
                    "单区间最高峰值(条)": max_density
                })
        progress_bar.progress((index + 1) / len(bv_list))
    
    # --- 开始渲染对比图表 ---
    if all_video_data:
        st.balloons()
        st.success("✅ 所有视频数据获取成功！生成横向对比报告：")
        
        # 1. 核心指标对比看板
        st.subheader("📋 核心指标横向对比")
        st.dataframe(pd.DataFrame(summary_table), use_container_width=True, hide_index=True)
        
        # 2. 弹幕密度趋势对比图 (多线折线图)
        st.subheader("📈 弹幕高能时间线多维对比")
        st.caption(f"（各视频统一按每 {interval} 秒为一个区间统计弹幕密度）")
        
        # 找出所有视频中最大的时间点，用于统一 X 轴
        max_time_sec = max([v['timeline']['time_interval'].max() for v in all_video_data.values() if not v['timeline'].empty])
        # 生成统一的 X 轴时间序列
        x_time_intervals = list(range(0, int(max_time_sec) + interval, interval))
        x_time_labels = [f"{int(t//60):02d}:{int(t%60):02d}" for t in x_time_intervals]
        
        # 创建 Pyecharts 折线图
        line_chart = (
            Line(init_opts=opts.InitOpts(width="1000px", height="500px"))
            .add_xaxis(x_time_labels)
        )
        
        # 循环将每个视频的曲线加到图表里
        for bvid, info in all_video_data.items():
            t_data = info['timeline']
            # 将离散的时间点映射到统一的 X 轴上，没有弹幕的时间点补 0
            y_count_mapped = []
            for t in x_time_intervals:
                match = t_data[t_data['time_interval'] == t]
                y_count_mapped.append(int(match['count'].iloc[0]) if not match.empty else 0)
                
            line_chart.add_yaxis(
                series_name=f"{info['title'][:15]}...", # 截取前15个字防止图例太长
                y_axis=y_count_mapped,
                is_smooth=True,
                symbol_size=6
            )
            
        line_chart.set_global_opts(
            xaxis_opts=opts.AxisOpts(name="视频时间 (分:秒)"),
            yaxis_opts=opts.AxisOpts(name="弹幕量"),
            legend_opts=opts.LegendOpts(pos_top="5%", orient="horizontal"),
            datazoom_opts=[opts.DataZoomOpts(), opts.DataZoomOpts(type_="inside")],
            tooltip_opts=opts.TooltipOpts(trigger="axis")
        )
        st_pyecharts(line_chart, height="500px")
        
        # 3. 词频对比分析 (分列展示各视频的关键词)
        st.subheader("🔤 核心关键词对比 (前 10 名)")
        cols = st.columns(len(all_video_data))
        
        for idx, (bvid, info) in enumerate(all_video_data.items()):
            with cols[idx]:
                st.markdown(f"**🎬 视频：{info['title'][:12]}...**")
                
                # 关键词分词计算
                df_text = info['df']
                all_text = " ".join(df_text['text'].astype(str).tolist())
                words = jieba.lcut(all_text)
                stop_words = {'的', '了', '是', '我', '你', '他', '在', '这', '啊', '哈', '哈哈', '呢', '吧', '视频', '怎么', '什么'}
                valid_words = [word for word in words if len(word) > 1 and word not in stop_words]
                
                top_10 = Counter(valid_words).most_common(10)
                
                # 用 Pandas 表格在列里美观展示
                df_top10 = pd.DataFrame(top_10, columns=["关键词", "频次"])
                st.dataframe(df_top10, use_container_width=True, hide_index=True)
