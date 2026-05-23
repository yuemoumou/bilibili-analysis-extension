import pandas as pd
import jieba
from collections import Counter
from pyecharts.charts import Line, WordCloud, Page
from pyecharts import options as opts
import math

def analyze_and_visualize(csv_filename):
    print(f"正在读取数据：{csv_filename} ...")
    try:
        df = pd.read_csv(csv_filename)
    except FileNotFoundError:
        print("❌ 找不到 CSV 文件，请确认上一条爬虫代码是否执行成功并生成了文件！")
        return

    # ==========================================
    # 模块 1：弹幕时间线分析（寻找高能时刻）
    # ==========================================
    print("正在分析弹幕时间分布...")
    # 我们把视频每 10 秒作为一个区间，统计每个区间有多少条弹幕
    interval = 10 
    df['time_interval'] = (df['time_sec'] // interval) * interval
    
    # 按时间区间分组，统计弹幕数量
    timeline_data = df.groupby('time_interval').size().reset_index(name='count')
    
    # 提取 x 轴（时间点，转换为 分:秒 格式）和 y 轴（弹幕数）
    x_time = [f"{int(t//60):02d}:{int(t%60):02d}" for t in timeline_data['time_interval']]
    y_count = timeline_data['count'].tolist()

    # 绘制折线图
    line_chart = (
        Line(init_opts=opts.InitOpts(width="1000px", height="400px"))
        .add_xaxis(x_time)
        .add_yaxis("弹幕数量", y_count, is_smooth=True, color="#FB7299") # B站粉色
        .set_global_opts(
            title_opts=opts.TitleOpts(title="弹幕高能时间线", subtitle="每10秒弹幕密度"),
            xaxis_opts=opts.AxisOpts(name="视频时间"),
            yaxis_opts=opts.AxisOpts(name="弹幕量"),
            datazoom_opts=[opts.DataZoomOpts(), opts.DataZoomOpts(type_="inside")], # 添加底部缩放滑块
            tooltip_opts=opts.TooltipOpts(trigger="axis")
        )
    )

    # ==========================================
    # 模块 2：弹幕词频分析与词云图
    # ==========================================
    print("正在进行中文分词与词频统计...")
    # 把所有弹幕拼接成一个长文本
    all_text = " ".join(df['text'].astype(str).tolist())
    
    # 使用 jieba 进行分词
    words = jieba.lcut(all_text)
    
    # 过滤掉无意义的词（停用词）
    stop_words = {'的', '了', '是', '我', '你', '他', '在', '这', '啊', '哈', '哈哈', '呢', '吧', '视频'}
    valid_words = [word for word in words if len(word) > 1 and word not in stop_words]
    
    # 统计词频，取出前 100 个最高频的词
    word_counts = Counter(valid_words)
    top_100_words = word_counts.most_common(100)

    # 绘制词云图
    wordcloud_chart = (
        WordCloud(init_opts=opts.InitOpts(width="1000px", height="500px"))
        .add("", top_100_words, word_size_range=[20, 100], shape="diamond")
        .set_global_opts(title_opts=opts.TitleOpts(title="核心弹幕词云图"))
    )

    # ==========================================
    # 模块 3：将图表组装成网页并导出
    # ==========================================
    print("正在生成可视化报告...")
    page = Page(layout=Page.SimplePageLayout)
    page.add(line_chart, wordcloud_chart)
    
    html_filename = csv_filename.replace('.csv', '_report.html')
    page.render(html_filename)
    print(f"✅ 大功告成！分析报告已保存为：{html_filename}")
    print(f"👉 请直接用浏览器（如 Chrome 或 Edge）打开 {html_filename} 查看效果！")

# --- 测试运行代码 ---
if __name__ == "__main__":
    # ⚠️ 注意：把这里的文件名换成你刚才第一步生成的那个 CSV 文件的真实名字！
    # 例如："BV1GJ411x7h7_danmaku.csv"
    test_csv_file = "BV1GJ411x7h7_danmaku.csv" 
    
    analyze_and_visualize(test_csv_file)