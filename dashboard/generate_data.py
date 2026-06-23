"""
Generate sample data for the interactive dashboard.
Can run standalone or be imported for auto-fallback when data files are missing.
"""
import pandas as pd
import numpy as np
from pathlib import Path
import random

random.seed(42)
np.random.seed(42)


def ensure_data_files(data_dir: Path | str):
    """
    防御性编程: 确保数据文件存在。
    被 server.py 在数据缺失时自动调用来生成样本数据。
    """
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)

    reviews_path = data_dir / "online_shopping_10_cats.csv"
    features_path = data_dir / "batch_1000_features.csv"

    if not reviews_path.exists():
        _generate_reviews(reviews_path)
    if not features_path.exists():
        _generate_features(features_path)

    return reviews_path, features_path


def _generate_reviews(output_path: Path):
    """生成 500 条在线购物评价样本数据。"""
    categories = ["手机", "电脑", "服装", "食品", "家居",
                   "美妆", "图书", "母婴", "运动", "家电"]
    sentiments = ["正面", "负面", "中性"]

    review_templates = {
        "手机": ["这款手机性价比很高，{}", "屏幕显示效果不错，{}", "电池续航一般，{}"],
        "电脑": ["这台电脑性能强劲，{}", "散热效果还可以，{}", "开机速度很快，{}"],
        "服装": ["这件衣服面料舒适，{}", "尺码标准，{}", "颜色和图片一致，{}"],
        "食品": ["味道很不错，{}", "包装很严实，{}", "价格实惠，{}"],
        "家居": ["这个家具质量很好，{}", "安装方便，{}", "款式简约大方，{}"],
        "美妆": ["这款护肤品效果明显，{}", "质地清爽，{}", "味道好闻，{}"],
        "图书": ["内容深入浅出，{}", "印刷质量好，{}", "快递很快，{}"],
        "母婴": ["产品安全可靠，{}", "宝宝很喜欢，{}", "材质柔软，{}"],
        "运动": ["穿着舒适，{}", "透气性好，{}", "质量很好，{}"],
        "家电": ["功能齐全，{}", "噪音很小，{}", "耗电量低，{}"],
    }

    suffix_map = {
        "正面": ["非常满意！", "下次还会购买。", "物超所值。"],
        "负面": ["有点失望。", "不值这个价。", "和描述不符。"],
        "中性": ["还凑合吧。", "一般般。", "中规中矩。"],
    }

    records = []
    months = [f"2026年{m:02d}日" for m in range(1, 6)]

    for _ in range(500):
        cat = random.choice(categories)
        sentiment = random.choices(sentiments, weights=[0.5, 0.2, 0.3])[0]
        prefix = random.choice(months)
        template = random.choice(review_templates[cat])
        suffix = random.choice(suffix_map[sentiment])
        review = template.format(prefix, suffix)
        records.append({
            "cat": cat,
            "sentiment": sentiment,
            "review": review,
            "rating": {"正面": 5, "中性": 3, "负面": 1}[sentiment] + random.randint(-1, 1),
        })

    df = pd.DataFrame(records)
    df["rating"] = df["rating"].clip(1, 5)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"[OK] {output_path.name} generated: {len(df)} records")


def _generate_features(output_path: Path):
    """生成 1000 条特征数据。"""
    feature_names = [
        "价格评分", "质量评分", "服务评分", "物流评分", "描述相符度",
        "用户活跃度", "复购率", "点击率", "转化率", "停留时长",
        "页面浏览量", "收藏数", "分享数", "评论数", "点赞数",
        "退货率", "投诉率", "好评率", "差评率", "中评率",
    ]
    n_samples = 1000
    data = np.random.randn(n_samples, len(feature_names)) * 10 + 50
    data = np.clip(data, 0, 100).astype(np.float32)

    group = np.random.choice(["A", "B", "C"], n_samples)
    for i in range(n_samples):
        if group[i] == "A":
            data[i, :5] += 5
        elif group[i] == "C":
            data[i, :5] -= 5

    df = pd.DataFrame(data, columns=feature_names)
    df.insert(0, "样本ID", range(1, n_samples + 1))
    df.insert(1, "类别", group)
    df["标签"] = np.random.choice(["优质", "普通", "待改进"], n_samples, p=[0.3, 0.5, 0.2])
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    print(f"[OK] {output_path.name} generated: {len(df)} records, {len(feature_names)} features")


if __name__ == "__main__":
    ensure_data_files(Path(__file__).parent.parent / "data")
    print("Data generation complete!")
