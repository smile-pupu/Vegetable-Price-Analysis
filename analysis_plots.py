import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
from scipy import stats

# 全局设置（修复中文显示）
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans']
plt.rcParams['axes.unicode_minus'] = False
plt.rcParams['font.family'] = 'sans-serif'

# 读取清洗后的数据
df = pd.read_csv('vegetable_clean.csv')
df['发布日期'] = pd.to_datetime(df['发布日期'])
df['年份'] = df['发布日期'].dt.year
df['月份'] = df['发布日期'].dt.month


# ==================== 图表1：多品类价格走势 ====================
def plot1_timeseries():
    """六大品类周度均价走势，纵轴统一，确保所有数据点可见"""
    from matplotlib.dates import MonthLocator, DateFormatter
    fig, axes = plt.subplots(2, 3, figsize=(18, 9))
    categories = ['叶菜类', '根茎类', '茄果类', '瓜类', '豆类', '甘蓝类']

    # 第一步：先计算所有品类的周度均价，找出全局纵轴范围
    all_weekly_series = []
    for cat in categories:
        weekly = df[df['品类'] == cat].set_index('发布日期')['平均价'].resample('W').mean()
        all_weekly_series.append(weekly)

    # 合并所有周度数据，计算全局最小值和最大值
    combined = pd.concat(all_weekly_series)
    y_min = 0  # 价格从0开始更符合常识
    y_max = combined.max() * 1.05  # 留5%的上方空白

    # 第二步：绘图并统一纵轴
    for ax, cat in zip(axes.flat, categories):
        data = df[df['品类'] == cat].set_index('发布日期')['平均价'].resample('W').mean()
        ax.plot(data.index, data.values, color='steelblue', linewidth=1)
        ax.set_title(cat, fontsize=12)
        ax.set_ylabel('元/斤', fontsize=10)
        ax.xaxis.set_major_locator(MonthLocator(bymonth=[1, 4, 7, 10]))
        ax.xaxis.set_major_formatter(DateFormatter('%y-%m'))
        ax.tick_params(axis='x', rotation=0, labelsize=8)
        ax.tick_params(axis='y', labelsize=8)
        ax.set_ylim(y_min, y_max)  # 统一应用全局纵轴范围

    plt.suptitle('六大蔬菜品类周度均价走势（2023-2025）', fontsize=14)
    plt.tight_layout()
    plt.savefig('fig1_timeseries.png', dpi=200, bbox_inches='tight')
    plt.show()
    print("✓ 图表1已保存")

# ==================== 图表2：季节性指数图 ====================
def plot2_seasonal_index():
    """代表性蔬菜的季节性价格指数"""
    monthly_avg = df.groupby(['蔬菜名称', '月份'])['平均价'].mean()
    yearly_avg = df.groupby('蔬菜名称')['平均价'].mean()
    seasonal = (monthly_avg / yearly_avg).reset_index()
    seasonal.columns = ['蔬菜名称', '月份', '季节指数']

    vegs = ['大白菜', '土豆', '番茄', '黄瓜', '菠菜', '冬瓜']
    plt.figure(figsize=(10, 6))
    for v in vegs:
        sub = seasonal[seasonal['蔬菜名称'] == v]
        if len(sub) > 0:
            plt.plot(sub['月份'], sub['季节指数'], marker='o', label=v)
    plt.axhline(y=1, color='gray', linestyle='--', alpha=0.5)
    plt.xlabel('月份')
    plt.ylabel('季节指数')
    plt.title('主要蔬菜季节性价格指数')
    plt.legend()
    plt.xticks(range(1, 13))
    plt.tight_layout()
    plt.savefig('fig2_seasonal_index.png', dpi=200, bbox_inches='tight')
    plt.show()
    print("✓ 图表2已保存")

# ==================== 图表3：品类波动系数箱线图 ====================
def plot3_category_cv():
    """各品类变异系数(CV)分布"""
    cv_stats = df.groupby(['蔬菜名称', '品类'])['平均价'].agg(['std', 'mean']).dropna()
    cv_stats['CV'] = cv_stats['std'] / cv_stats['mean']
    cv_stats = cv_stats.reset_index()

    order = ['叶菜类', '甘蓝类', '茄果类', '瓜类', '豆类', '根茎类', '食用菌类', '玉米类']
    plt.figure(figsize=(10, 6))
    sns.boxplot(data=cv_stats, x='品类', y='CV', order=order, hue='品类',legend=False)
    plt.title('各品类蔬菜价格变异系数（CV）分布')
    plt.ylabel('变异系数')
    plt.xticks(rotation=30)
    plt.tight_layout()
    plt.savefig('fig3_category_cv.png', dpi=200, bbox_inches='tight')
    plt.show()

    # Kruskal-Wallis检验（在函数内部、print("✓ 图表3已保存")之前加入）
    from scipy.stats import kruskal
    groups = []
    labels = []
    for cat in cv_stats['品类'].unique():
        group_data = cv_stats[cv_stats['品类'] == cat]['CV'].dropna()
        if len(group_data) >= 5:  # 样本量太少的品类跳过
            groups.append(group_data.values)
            labels.append(cat)
    if len(groups) >= 3:
        h_stat, p_val = kruskal(*groups)
        print(f"\nKruskal-Wallis检验结果：H统计量 = {h_stat:.2f}, p值 = {p_val:.4f}")
        if p_val < 0.01:
            print("结论：各品类间CV差异在1%水平上显著（p < 0.01）")
        elif p_val < 0.05:
            print("结论：各品类间CV差异在5%水平上显著（p < 0.05）")
        else:
            print("结论：各品类间CV差异不显著")
    else:
        print("\n⚠ 有效品类分组不足，无法进行Kruskal-Wallis检验")

    print("各品类平均变异系数：")
    print(cv_stats.groupby('品类')['CV'].mean().sort_values())
    print("✓ 图表3已保存")

# ==================== 图表4：月度价格热力图 ====================
def plot4_heatmap():
    """Top20蔬菜月度均价热力图（按平均产地数量排序，代表流通广度）"""
    # 计算每种蔬菜的平均产地数量，取最高的20种
    avg_origin = df.groupby('蔬菜名称')['产地数量'].mean().sort_values(ascending=False)
    top_veg = avg_origin.head(20).index

    # 构建热力图数据
    pivot = df[df['蔬菜名称'].isin(top_veg)].pivot_table(
        values='平均价', index='蔬菜名称', columns='月份', aggfunc='mean'
    )
    # 按平均产地数量降序排列（热力图从下往上显示时，产地数多的在最上方）
    pivot = pivot.reindex(top_veg[::-1])  # 反转让产地数多的在上面

    plt.figure(figsize=(14, 8))
    sns.heatmap(pivot, cmap='YlOrRd', annot=True, fmt='.1f', linewidths=0.5)
    plt.title('Top20蔬菜月度平均价格热力图（元/斤，按产地广度排序）')
    plt.tight_layout()
    plt.savefig('fig4_heatmap.png', dpi=200, bbox_inches='tight')
    plt.show()
    print("✓ 图表4已保存")


# ==================== 图表5：产地数量 vs 价格稳定性 ====================
def plot5_origin_stability():
    """散点图：平均产地数量与价格变异系数的关系"""
    stability = df.groupby('蔬菜名称').agg(
        平均产地数=('产地数量', 'mean'),
        价格均值=('平均价', 'mean'),
        价格标准差=('平均价', 'std')
    ).dropna()
    stability['变异系数'] = stability['价格标准差'] / stability['价格均值']
    stability = stability[stability['价格均值'] > 0]

    plt.figure(figsize=(10, 6))
    x, y = stability['平均产地数'], stability['变异系数']
    plt.scatter(x, y, alpha=0.6, c='steelblue')

    # 拟合线
    mask = ~(np.isnan(x) | np.isnan(y))
    slope, intercept, r_value, p_value, _ = stats.linregress(x[mask], y[mask])
    x_line = np.linspace(x.min(), x.max(), 100)
    plt.plot(x_line, slope * x_line + intercept, 'r--',
             label=f'拟合线 (r={r_value:.3f}, p={p_value:.4f})')

    plt.xlabel('平均产地数量')
    plt.ylabel('价格变异系数')
    plt.title('蔬菜产地多元化与价格稳定性关系')
    plt.legend()
    plt.tight_layout()
    plt.savefig('fig5_origin_stability.png', dpi=200, bbox_inches='tight')
    plt.show()
    print(f"✓ 图表5已保存 (相关系数 r={r_value:.3f})")


# ==================== 图表6：高低产地组价格走势对比 ====================
def plot6_high_low_origin():
    """产地多元化程度高/低两组蔬菜的月度均价对比"""
    avg_origin = df.groupby('蔬菜名称')['产地数量'].mean()
    low_veg = avg_origin[avg_origin <= avg_origin.quantile(0.33)].index
    high_veg = avg_origin[avg_origin >= avg_origin.quantile(0.67)].index

    low_monthly = df[df['蔬菜名称'].isin(low_veg)].groupby(
        '发布日期')['平均价'].mean().resample('ME').mean()
    high_monthly = df[df['蔬菜名称'].isin(high_veg)].groupby(
        '发布日期')['平均价'].mean().resample('ME').mean()

    plt.figure(figsize=(12, 5))
    plt.plot(low_monthly.index, low_monthly.values, label='产地多元化程度低组', alpha=0.8)
    plt.plot(high_monthly.index, high_monthly.values, label='产地多元化程度高组', alpha=0.8)
    plt.legend()
    plt.ylabel('均价（元/斤）')
    plt.title('产地多元化程度与价格走势对比（月度均价）')
    plt.tight_layout()
    plt.savefig('fig6_high_low_origin.png', dpi=200, bbox_inches='tight')
    plt.show()

    print(f"产地多元化低组 CV: {low_monthly.std() / low_monthly.mean():.3f}")
    print(f"产地多元化高组 CV: {high_monthly.std() / high_monthly.mean():.3f}")
    print("✓ 图表6已保存")

# ==================== 执行所有图表 ====================
if __name__ == "__main__":
    print("开始生成分析图表...\n")
    plot1_timeseries()
    plot2_seasonal_index()
    plot3_category_cv()
    plot4_heatmap()
    plot5_origin_stability()
    plot6_high_low_origin()

    print("\n所有图表已生成完毕！")