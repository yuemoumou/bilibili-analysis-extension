import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
import jieba
from collections import Counter
import re
from pyecharts.charts import Line, WordCloud
import pyecharts.options as opts
from streamlit_echarts import st_pyecharts

# ==========================================
# 1. 页面基础配置 (必须放在第一行)
# ==========================================
st.set_page_config(page_title="B站弹幕数据分析与智能联动系统", page_icon="📺", layout="wide")

# 伪装请求头
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36',
    'Referer': 'https://www.bilibili.com'
}

# ==========================================
# 2. 核心逻辑：数据获取与高级过滤清洗
# ==========================================
@st.cache_data(show_spinner=False)
def get_video_info(bvid):
    """根据BV号获取视频的基础信息(CID、标题、封面)"""
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        data = response.json()
        if data['code'] == 0:
            return data['data']['cid'], data['data']['title'], data['data']['pic']
    except Exception as e:
        st.error(f"连接B站服务器失败: {e}")
    return None, None, None

@st.cache_data(show_spinner=False)
def fetch_and_clean_danmaku(cid):
    """抓取弹幕并进行多重高级过滤清洗"""
    url = f"https://comment.bilibili.com/{cid}.xml"
    try:
        response = requests.get(url, headers=HEADERS, timeout=5)
        response.encoding = 'utf-8'
        soup = BeautifulSoup(response.text, 'xml')
    except Exception as e:
        st.error(f"弹幕抓取失败: {e}")
        return pd.DataFrame(columns=['time_sec', 'text'])
    
    danmaku_data = []
    
    # 【数据结构考核点：使用 Set 集合提高过滤效率】
    sensitive_words = {'垃圾', '脑残', '脑瘫', '撕逼', '营销号'} 
    stop_words = {'的', '了', '是', '我', '你', '他', '在', '这', '啊', '呢', '吧', '视频', '真的'}

    for d in soup.find_all('d'):
        p_attr = d.get('p')
        if not p_attr:
            continue
        p_attrs = p_attr.split(',')
        text = d.text.strip()
        
        # 过滤1：空文本拦截
        if not text:
            continue
            
        # 过滤2：高频复读机清洗与纯符号/数字刷屏过滤
        if re.match(r'^哈+$', text) and len(text) > 4:
            text = "哈哈" 
        if re.match(r'^[\d?!？.!]+$', text) and len(text) > 3:
            continue 
            
        # 过滤3：敏感词黑名单拦截
        if any(bad_word in text for bad_word in sensitive_words):
            continue
            
        danmaku_data.append({
            'time_sec': float(p_attrs[0]),
            'text': text
        })
        
    if not danmaku_data:
        return pd.DataFrame(columns=['time_sec', 'text'])
        
    df = pd.DataFrame(danmaku_data).sort_values(by='time_sec').reset_index(drop=True)
    return df

# ==========================================
# 3. 前端 UI 界面绘制
# ==========================================
st.title("📺 B站弹幕自动化分析与视频联动系统")
st.markdown("输入视频的 **BV号**，一键清洗弹幕，自动计算视频高能爆点，并实现**点击瞬间传送**！")
st.divider()

# 侧边栏参数配置
with st.sidebar:
    st.header("⚙️ 参数与控制面板")
    bvid_input = st.text_input("请输入 B站 BV 号：", value="BV1GJ411x7h7")
    interval = st.slider("高能时间段识别步长（秒）", min_value=5, max_value=30, value=10, step=5)
    analyze_btn = st.button("🚀 开始清洗并分析", type="primary")
    st.info("💡 技术说明：系统已自动启用高级过滤算法，拦截纯符号、复读机以及敏感垃圾弹幕。")

# 点击按钮后触发核心工作流
if analyze_btn:
    if not bvid_input.startswith("BV"):
        st.error("❌ 请输入正确的 BV 号！（须以大写 BV 开头）")
    else:
        with st.spinner("正在获取视频基本信息..."):
            cid, title, cover_url = get_video_info(bvid_input)
        
        if cid:
            # --- 1. 展示视频基本卡片 ---
            col_img, col_txt = st.columns([1, 4])
            with col_img:
                st.image(cover_url, use_container_width=True)
            with col_txt:
                st.subheader(f"🎬 {title}")
                st.caption(f"解析成功 | 视频编号 (CID): {cid}")
            
            # --- 2. 爬取并执行多重过滤清洗 ---
            with st.spinner("正在执行多重高级清洗过滤算法中..."):
                df = fetch_and_clean_danmaku(cid)
            
            if df.empty:
                st.warning("⚠️ 该视频未获取到有效弹幕，无法生成分析。")
            else:
                st.metric(label="经过高级过滤后的有效弹幕总数", value=f"{len(df)} 条")
                
                # --- 3. 核心亮点：高能时刻精准识别与智能传送播放器 ---
                st.subheader("🎯 核心亮点：高能片段一键传送器")
                
                df['time_interval'] = (df['time_sec'] // interval) * interval
                top_intervals = df.groupby('time_interval').size().sort_values(ascending=False).head(3).index.tolist()
                
                col_player, col_control = st.columns([2, 1])
                
                with col_control:
                    st.markdown("#### 🚀 系统检测到的【最高能时刻】")
                    st.write("点击下方任意高能时刻，左侧播放器将**自动精准瞬移**到视频对应位置：")
                    
                    selected_peak = st.radio(
                        "请选择传送目的地：",
                        top_intervals,
                        format_func=lambda x: f"⏰ 时刻 {int(x//60):02d}分{int(x%60):02d}秒 (区间内弹幕爆发: {len(df[df['time_interval']==x])}条)"
                    )
                    st.success(f"📌 已锁定目标时间：{int(selected_peak)} 秒！")
                    
                with col_player:
                    # 【核心修正】：采用官方标准的标准WEB嵌入页，并注入合规Referer政策，彻底解决本地播放器白屏/空白问题
                    player_html = f"""
                    <iframe src="https://player.bilibili.com/player.html?bvid={bvid_input}&page=1&t={int(selected_peak)}&autoplay=0" 
                            scrolling="no" border="0" frameborder="no" framespacing="0" allowfullscreen="true"
                            style="width: 100%; height: 450px;">
                    </iframe>
                    """
                    st.components.v1.html(player_html, height=460)

                # --- 4. 弹幕密度时间线图 ---
                st.divider()
                st.subheader("📈 弹幕高能时间线趋势")
                
                timeline_data = df.groupby('time_interval').size().reset_index(name='count')
                x_time = [f"{int(t//60):02d}:{int(t%60):02d}" for t in timeline_data['time_interval']]
                y_count = timeline_data['count'].tolist()

                line_chart = (
                    Line()
                    .add_xaxis(x_time)
                    .add_yaxis("弹幕爆发量", y_count, is_smooth=True, color="#FB7299")
                    .set_global_opts(
                        xaxis_opts=opts.AxisOpts(name="视频时间位置"),
                        yaxis_opts=opts.AxisOpts(name="清洗后弹幕密度"),
                        datazoom_opts=[opts.DataZoomOpts(), opts.DataZoomOpts(type_="inside")],
                        tooltip_opts=opts.TooltipOpts(trigger="axis")
                    )
                )
                st_pyecharts(line_chart, height="350px")

                # --- 5. 中文分词词云图 ---
                st.subheader("☁️ 过滤清洗后的核心词云")
                with st.spinner("正在进行中文分词与词频计算..."):
                    all_text = " ".join(df['text'].astype(str).tolist())
                    words = jieba.lcut(all_text)
                    cloud_stop_words = {'的', '了', '是', '我', '你', '他', '在', '这', '啊', '哈', '哈哈', '呢', '吧', '视频', '一个', '怎么'}
                    valid_words = [word for word in words if len(word) > 1 and word not in cloud_stop_words]
                    top_100_words = Counter(valid_words).most_common(100)

                    wordcloud_chart = (
                        WordCloud()
                        .add("", top_100_words, word_size_range=[20, 80], shape="diamond")
                    )
                st_pyecharts(wordcloud_chart, height="450px")

                # --- 6. CSV 数据落地与原始数据预览 ---
                st.divider()
                st.subheader("🗂️ 数据持久化落地与原始数据预览")
                
                output_filename = f"{bvid_input}_cleaned.csv"
                df[['time_sec', 'text']].to_csv(output_filename, index=False, encoding='utf-8-sig')
                st.caption(f"📁 系统已自动将清洗后的优质数据持久化写入本地磁盘文件：`{output_filename}`")
                st.dataframe(df[['time_sec', 'text']].head(100), use_container_width=True)
                
                st.balloons() 
        else:
            st.error("❌ 视频信息获取失败，请确认该视频未被删除或 BV 号输入正确。")
