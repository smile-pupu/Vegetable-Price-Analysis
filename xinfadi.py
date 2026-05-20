import requests
import pandas as pd
import time
import random
from fake_useragent import UserAgent
from datetime import datetime, timedelta
import json


class XinfadiCollector:
    """
    北京新发地农产品批发市场价格采集器
    数据来源：http://www.xinfadi.com.cn/priceDetail.html
    """

    def __init__(self):
        self.ua = UserAgent()
        self.base_url = "http://www.xinfadi.com.cn/getPriceData.html"
        self.all_data = []

    def get_headers(self):
        """生成随机请求头，降低被封风险"""
        return {
            'User-Agent': self.ua.random,
            'Content-Type': 'application/x-www-form-urlencoded',
            'Referer': 'http://www.xinfadi.com.cn/priceDetail.html',
            'X-Requested-With': 'XMLHttpRequest',
            'Accept': '*/*',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
        }

    def build_request_params(self, current_page=1, start_date=None, end_date=None):
        """
        构建POST请求参数
        新发地接口参数说明：
        - limit: 每页数据量
        - current: 当前页码
        - pubDateStartTime: 开始日期
        - pubDateEndTime: 结束日期
        - prodPcatid: 产品大类ID
        """
        if start_date is None:
            start_date = "2023/01/01"
        if end_date is None:
            end_date = "2025/12/31"

        return {
            'limit': 100,  # 每页100条
            'current': current_page,  # 当前页码
            'pubDateStartTime': start_date,  # 起始日期
            'pubDateEndTime': end_date,  # 结束日期
            'prodPcatid': 1186,  # 蔬菜大类ID
            'prodCatid': '',  # 小类ID，空表示全部
            'prodName': '',  # 具体品名，空表示全部
        }

    def fetch_page_data(self, params, max_retries=3):
        """请求单页数据，带重试机制"""
        for attempt in range(max_retries):
            try:
                response = requests.post(
                    self.base_url,
                    headers=self.get_headers(),
                    data=params,
                    timeout=15
                )
                response.raise_for_status()

                # 解析返回的JSON数据
                json_data = response.json()

                # 新发地返回格式通常为:
                # {"current":1, "limit":100, "count":xxx, "list":[...]}
                if 'list' in json_data and len(json_data['list']) > 0:
                    return json_data
                else:
                    return None

            except requests.exceptions.RequestException as e:
                print(f"  请求失败，第{attempt + 1}次重试... 错误: {e}")
                time.sleep(2 ** attempt)  # 指数退避

        return None

    def collect_data(self, start_date="2023/01/01", end_date="2025/12/31", max_pages=None):
        """
        采集指定日期范围内的所有蔬菜价格数据

        Args:
            start_date: 起始日期
            end_date: 结束日期
            max_pages: 最大采集页数，None表示全量采集
        """
        print(f"开始采集 {start_date} 至 {end_date} 的蔬菜价格数据...")

        # 先获取第一页，确定总数据量
        first_params = self.build_request_params(current_page=1,
                                                 start_date=start_date,
                                                 end_date=end_date)
        first_result = self.fetch_page_data(first_params)

        if first_result is None:
            print("无法获取数据，请检查网络连接或参数设置")
            return None

        total_count = first_result.get('count', 0)
        total_pages = (total_count // 100) + 1

        if max_pages:
            total_pages = min(total_pages, max_pages)

        print(f"总数据量: {total_count} 条，共 {total_pages} 页")

        # 保存第一页数据
        self.all_data.extend(first_result['list'])
        print(f"第 1/{total_pages} 页完成，已采集 {len(self.all_data)} 条")

        # 逐页采集
        for page in range(2, total_pages + 1):
            # 随机延迟，避免请求过于频繁
            delay = random.uniform(1.5, 3.0)
            time.sleep(delay)

            params = self.build_request_params(current_page=page,
                                               start_date=start_date,
                                               end_date=end_date)
            result = self.fetch_page_data(params)

            if result and 'list' in result:
                self.all_data.extend(result['list'])
                print(f"第 {page}/{total_pages} 页完成，已采集 {len(self.all_data)} 条")
            else:
                print(f"第 {page} 页无数据，可能已到末尾")
                break

            # 每50页休息一下，降低服务器压力
            if page % 50 == 0:
                print("休息10秒，避免请求过于频繁...")
                time.sleep(10)

        print(f"\n采集完成！共获取 {len(self.all_data)} 条数据")
        return self.all_data

    def clean_and_save(self, output_file="xinfadi_vegetable_prices.csv"):
        """清洗数据并保存为CSV"""
        if not self.all_data:
            print("没有数据可保存")
            return None

        df = pd.DataFrame(self.all_data)

        # 重命名列，使其更易读
        column_mapping = {
            'id': '记录ID',
            'prodName': '蔬菜名称',
            'lowPrice': '最低价',
            'highPrice': '最高价',
            'avgPrice': '平均价',
            'place': '产地',
            'unitInfo': '单位',
            'pubDate': '发布日期'
        }
        df = df.rename(columns=column_mapping)

        # 只保留需要的列
        needed_cols = ['蔬菜名称', '最低价', '最高价', '平均价', '产地', '单位', '发布日期']
        df = df[[col for col in needed_cols if col in df.columns]]

        # 数据类型转换
        for price_col in ['最低价', '最高价', '平均价']:
            if price_col in df.columns:
                df[price_col] = pd.to_numeric(df[price_col], errors='coerce')

        # 删除价格为空的行（节假日无报价）
        df = df.dropna(subset=['平均价'])

        # 保存
        df.to_csv(output_file, index=False, encoding='utf-8-sig')
        print(f"数据已保存至 {output_file}，共 {len(df)} 条有效记录")

        return df


# ==================== 运行示例 ====================
if __name__ == "__main__":
    collector = XinfadiCollector()

    # 全量采集：max_pages=None 表示不限制，抓完所有页
    collector.collect_data(start_date="2023/01/01",
                           end_date="2023/12/31",
                           max_pages=None)  # 改这里
    collector.clean_and_save("xinfadi_2023 _raw.csv")