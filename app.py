import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import os
from streamlit_echarts import st_pyecharts
import streamlit.components.v1 as components

# ==========================================
# 1. 页面基础配置 (必须放在第一行)
# ==========================================
st.set_page_config(page_title="B站弹幕分析", page_icon="📺", layout="wide")

# 伪装请求头
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

# ==========================================
# 2. 核心逻辑：数据获取与处理模块
# ==========================================
@st.cache_data(show_spinner=False)
def get_video_info(bvid):
    """获取视频的基本信息（CID、标题、封面）"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        data = response.json()
        if data['code'] == 0:
            return data['data']['cid'], data['data']['title'], data['data']['pic']
    except Exception as e:
        st.error(f"网络请求失败: {e}")
    return None, None, None

@st.cache_data(show_spinner=False)
def fetch_danmaku(cid):
    """爬取并解析XML弹幕数据"""
    url = f"https://comment.bilibili.com/{cid}.xml"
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
    df = pd.DataFrame(danmaku_data).sort_values(by='time_sec').reset_index(drop=True)
    return df

# ==========================================
# 3. 前端 UI 界面绘制
# ==========================================
st.title("📺 B站弹幕联动分析系统")
st.markdown("输入视频 **BV号**")
st.divider()

# 侧边栏设计
with st.sidebar:
    st.header("⚙️ 控制面板")
    bvid_input = st.text_input("请输入 BV 号：", value="BV1GJ411x7h7")
    analyze_btn = st.button("🚀 开始自动化分析", type="primary")
    

# 当点击“开始分析”按钮时触发以下逻辑
if analyze_btn or bvid_input:
    if not bvid_input.startswith("BV"):
        st.error("❌ 请输入正确的 BV 号")
    else:
        with st.spinner("正在获取视频及弹幕数据..."):
            cid, title, cover_url = get_video_info(bvid_input)
        
        if cid:
            df = fetch_danmaku(cid)
            
            # --- 课程要求对标：文件读写持久化 ---
            if not os.path.exists('data'):
                os.makedirs('data')
            csv_path = f"data/{bvid_input}_danmaku.csv"
            df.to_csv(csv_path, index=False, encoding='utf-8-sig') # 满足CSV写入要求
            
            # 顶部信息展示
            st.success(f"🎬 成功解析视频：《{title}》 | 累计抓取有效弹幕：`{len(df)}` 条")
            
            
            
            # 数据处理：计算弹幕密度最高的 Top 3 时间点（按每 10 秒区间采样）
            interval = 10
            df['time_interval'] = (df['time_sec'] // interval) * interval
            # 计算每个区间的弹幕总数，并找出最火爆的 3 个区间
            peak_intervals = df.groupby('time_interval').size().sort_values(ascending=False).head(3).index.tolist()
            
            # 布局分栏：左侧放播放器，右侧放高能控制钮
            col_player, col_control = st.columns([2, 1])
            
            with col_control:
                st.markdown("#### 🚨 检测到以下高能爆发点：")
                # 使用单选钮（Radio）让用户选择想看哪个爆点
                selected_peak = st.radio(
                    "请选择一个高能时刻：",
                    peak_intervals,
                    format_func=lambda x: f"⏱️ 视频 {int(x//60):02d}分{int(x%60):02d}秒 (区间弹幕量: {len(df[df['time_interval']==x])}条)"
                )
                
                # 展示该高能时刻里，大家都在发什么弹幕
                st.markdown("**🎬 该时段热门弹幕预览：**")
                sample_danmaku = df[df['time_interval'] == selected_peak]['text'].head(5).tolist()
                for t in sample_danmaku:
                    st.caption(f"• {t}")

            with col_player:
                # 关键黑科技：通过在 B站组件URL 后面拼接 &t=参数 实现动态进度控制
                bilibili_player_url = f"https://player.bilibili.com/player.html?bvid={bvid_input}&t={int(selected_peak)}&autoplay=0"
                # 渲染外部 Iframe 组件
                components.iframe(bilibili_player_url, height=480, scrolling=False)
            
            st.divider()
            
            # ==========================================
            # 基础功能：弹幕密度走势图与原始数据
            # ==========================================
            st.subheader("📈 弹幕宏观密度时间线")
            timeline_data = df.groupby('time_interval').size().reset_index(name='count')
            x_time = [f"{int(t//60):02d}:{int(t%60):02d}" for t in timeline_data['time_interval']]
            y_count = timeline_data['count'].tolist()

            from pyecharts.charts import Line
            import pyecharts.options as opts
            line_chart = (
                Line()
                .add_xaxis(x_time)
                .add_yaxis("弹幕量", y_count, is_smooth=True, color="#FB7299")
                .set_global_opts(
                    xaxis_opts=opts.AxisOpts(name="视频时间"),
                    yaxis_opts=opts.AxisOpts(name="弹幕量"),
                    datazoom_opts=[opts.DataZoomOpts(), opts.DataZoomOpts(type_="inside")]
                )
            )
            st_pyecharts(line_chart, height="350px")
            
            # 原始数据预览展示
            st.subheader("🗂️ 原始弹幕数据透视 (已同步导出为CSV)")
            st.dataframe(df[['time_sec', 'text']].head(20), use_container_width=True)
            
            st.balloons()
        else:
            st.error("❌ 无法获取该视频信息，请检查BV号是否正确或网络是否畅通。")
