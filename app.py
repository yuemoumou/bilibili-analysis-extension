import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import time
import jieba
from collections import Counter
from pyecharts.charts import Line, WordCloud
from pyecharts import options as opts
from streamlit_echarts import st_pyecharts

# ==========================================
# 页面基础配置 (必须放在第一行)
# ==========================================
st.set_page_config(page_title="B站弹幕分析神器", page_icon="📺", layout="wide")

# 伪装请求头
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

# ==========================================
# 核心逻辑：数据获取与处理模块
# ==========================================
@st.cache_data(show_spinner=False) # 使用 Streamlit 的缓存功能，避免每次交互重复爬取
def get_video_info(bvid):
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    response = requests.get(url, headers=HEADERS)
    data = response.json()
    if data['code'] == 0:
        return data['data']['cid'], data['data']['title'], data['data']['pic']
    return None, None, None

@st.cache_data(show_spinner=False)
def fetch_danmaku(cid):
    url = f"https://comment.bilibili.com/{cid}.xml"
    response = requests.get(url, headers=HEADERS)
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
# 前端 UI 界面绘制
# ==========================================
st.title("📺 B站弹幕自动化分析神器")
st.markdown("只需输入视频的 **BV号**，即可一键生成弹幕高能时间线与核心词云！")
st.divider() # 一条分割线

# 侧边栏设计：放置输入框和按钮
with st.sidebar:
    st.header("⚙️ 参数设置")
    bvid_input = st.text_input("请输入 BV 号：", value="BV1GJ411x7h7")
    analyze_btn = st.button("🚀 立即开始分析", type="primary")
    st.info("💡 提示：运行过程中请耐心等待几秒钟。")

# 当点击“立即开始分析”按钮时触发以下逻辑
if analyze_btn:
    if not bvid_input.startswith("BV"):
        st.error("❌ 请输入正确的 BV 号！（以大写 BV 开头）")
    else:
        # 使用 st.spinner 显示加载动画
        with st.spinner("正在连接 B 站服务器获取视频信息..."):
            cid, title, cover_url = get_video_info(bvid_input)
        
        if cid:
            # 1. 显示视频基本信息
            col1, col2 = st.columns([1, 3]) # 将页面分成 1:3 左右两列
            with col1:
                st.image(cover_url, use_container_width=True)
            with col2:
                st.subheader(f"🎬 {title}")
                st.success(f"成功获取视频数据！(CID: {cid})")
            
            # 2. 爬取弹幕数据
            with st.spinner("正在疯狂抓取弹幕数据中..."):
                time.sleep(1)
                df = fetch_danmaku(cid)
            
            st.markdown(f"**共获取到有效弹幕数：** `{len(df)}` 条")
            
            # 3. 绘制折线图 (高能时间线)
            st.subheader("📈 弹幕高能时间线")
            interval = 10
            df['time_interval'] = (df['time_sec'] // interval) * interval
            timeline_data = df.groupby('time_interval').size().reset_index(name='count')
            x_time = [f"{int(t//60):02d}:{int(t%60):02d}" for t in timeline_data['time_interval']]
            y_count = timeline_data['count'].tolist()

            line_chart = (
                Line()
                .add_xaxis(x_time)
                .add_yaxis("弹幕数", y_count, is_smooth=True, color="#FB7299")
                .set_global_opts(
                    xaxis_opts=opts.AxisOpts(name="时间 (分:秒)"),
                    yaxis_opts=opts.AxisOpts(name="弹幕量"),
                    datazoom_opts=[opts.DataZoomOpts(), opts.DataZoomOpts(type_="inside")]
                )
            )
            # 在 Streamlit 中渲染 Pyecharts
            st_pyecharts(line_chart, height="400px")
            
            # 4. 绘制词云图
            st.subheader("☁️ 核心弹幕词云")
            with st.spinner("正在进行中文分词与语义计算..."):
                all_text = " ".join(df['text'].astype(str).tolist())
                words = jieba.lcut(all_text)
                stop_words = {'的', '了', '是', '我', '你', '他', '在', '这', '啊', '哈', '哈哈', '呢', '吧', '视频'}
                valid_words = [word for word in words if len(word) > 1 and word not in stop_words]
                word_counts = Counter(valid_words)
                top_100_words = word_counts.most_common(100)

                wordcloud_chart = (
                    WordCloud()
                    .add("", top_100_words, word_size_range=[20, 100], shape="diamond")
                )
            st_pyecharts(wordcloud_chart, height="500px")
            
            # 5. 提供数据预览和下载
            st.subheader("🗂️ 原始数据预览")
            st.dataframe(df[['time_sec', 'text']].head(50), use_container_width=True)
            
            st.balloons() # 跑完撒个花助兴！
            
        else:
            st.error("❌ 视频信息获取失败，请检查视频是否已被删除或 BV 号拼写错误。")
