import requests
from bs4 import BeautifulSoup
import pandas as pd
import time

# 设置请求头，伪装成浏览器，防止被 B 站拦截
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36'
}

def get_video_info(bvid):
    """
    通过 BV 号获取视频的 cid（弹幕 ID）和标题
    """
    url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
    print(f"正在获取视频 {bvid} 的基本信息...")
    
    response = requests.get(url, headers=HEADERS)
    data = response.json()
    
    if data['code'] == 0:
        cid = data['data']['cid']
        title = data['data']['title']
        print(f"✅ 成功找到视频：{title} (CID: {cid})")
        return cid, title
    else:
        print("❌ 获取失败，请检查 BV 号是否正确！")
        return None, None

def fetch_danmaku(cid):
    """
    通过 cid 请求 XML 弹幕数据，并解析为 Pandas DataFrame
    """
    url = f"https://comment.bilibili.com/{cid}.xml"
    print("正在努力爬取弹幕中...")
    
    response = requests.get(url, headers=HEADERS)
    response.encoding = 'utf-8' # 确保中文不乱码
    
    # 使用 BeautifulSoup 解析 XML
    soup = BeautifulSoup(response.text, 'xml')
    danmaku_data = []
    
    # 查找所有的 <d> 标签
    # B站的弹幕格式：<d p="出现时间,模式,字号,颜色,发送时间,弹幕池,用户Hash,数据库ID">弹幕内容</d>
    for d in soup.find_all('d'):
        p_attrs = d.get('p').split(',')
        text = d.text
        
        # 我们提取最有用的三个数据：出现时间、发送的文本、用户Hash
        danmaku_data.append({
            'time_sec': float(p_attrs[0]), # 视频里的时间（秒）
            'text': text,                  # 弹幕文字
            'user_hash': p_attrs[6]        # 发送者 ID 的加密哈希
        })
        
    df = pd.DataFrame(danmaku_data)
    # 按视频时间顺序给弹幕排个序
    df = df.sort_values(by='time_sec').reset_index(drop=True) 
    
    print(f"✅ 爬取完成！共获取到 {len(df)} 条弹幕。")
    return df

# --- 测试运行代码 ---
if __name__ == "__main__":
    # 我们拿一个经典的视频测试：比如《让子弹飞》里的某个解说或者热门鬼畜
    # 你可以换成任意你喜欢的 BV 号
    test_bvid = "BV1GJ411x7h7" 
    
    # 1. 获取 CID
    cid, title = get_video_info(test_bvid)
    
    if cid:
        time.sleep(1) # 礼貌性延迟，防止请求过快
        # 2. 获取并解析弹幕
        df_danmaku = fetch_danmaku(cid)
        
        # 3. 打印前 5 条看看效果
        print("\n--- 弹幕数据预览 ---")
        print(df_danmaku.head())
        
        # 4. 把数据保存成 CSV 文件，方便后续分析
        df_danmaku.to_csv(f"{test_bvid}_danmaku.csv", index=False, encoding='utf-8-sig')
        print(f"\n📁 数据已保存为 {test_bvid}_danmaku.csv")