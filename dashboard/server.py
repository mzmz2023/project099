"""
Week 14 — 系统联调与工程规范
FastAPI Backend Server (防御性增强版)
========================================
功能:
  - 多维交互数据 API (情感概览、评价搜索、下钻分析、特征散点)
  - LLM 状态检测与显式降级通知
  - 文件缺失自动 fallback (样本数据兜底)
  - 静态前端托管
"""
import os
import sys
import logging
from pathlib import Path

import pandas as pd
import numpy as np
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

# ── 日志配置 ────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("dashboard")

# ── 路径常量 ────────────────────────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).parent.parent.resolve()
DATA_DIR = PROJECT_ROOT / "data"
FRONTEND_DIR = Path(__file__).parent / "frontend"

# ── 防御性编程: 检测环境变量 (LLM API Key) ────────────────────────────────
LLM_KEY_ENV_VARS = [
    "SILICONFLOW_API_KEY",
    "DASHSCOPE_API_KEY",
    "OPENAI_API_KEY",
    "DEEPSEEK_API_KEY",
]
_llm_key_found = any(os.environ.get(k) for k in LLM_KEY_ENV_VARS)
if not _llm_key_found:
    log.warning("=" * 60)
    log.warning("  [降级] 未检测到 LLM API Key 环境变量!")
    log.warning("  系统将以「规则库模式」运行，LLM 功能关闭。")
    log.warning("  请设置以下任一环境变量以启用完整功能:")
    for k in LLM_KEY_ENV_VARS:
        log.warning(f"    - {k}")
    log.warning("=" * 60)
else:
    log.info(f"[OK] 检测到 LLM API Key，大模型功能可用")

# ── 防御性编程: 检测数据文件 + 自动兜底 ──────────────────────────────────
REVIEWS_PATH = DATA_DIR / "online_shopping_10_cats.csv"
FEATURES_PATH = DATA_DIR / "batch_1000_features.csv"

df_reviews = pd.DataFrame(columns=["cat", "sentiment", "review", "rating"])
df_features = pd.DataFrame()

if not REVIEWS_PATH.exists():
    log.warning(f"[降级] 数据文件不存在: {REVIEWS_PATH}")
    log.warning("  尝试生成样本数据...")
    try:
        from dashboard.generate_data import ensure_data_files
        ensure_data_files(DATA_DIR)
        log.info("[OK] 样本数据已生成")
    except Exception as e:
        log.error(f"[!] 样本数据生成失败: {e}")
else:
    try:
        df_reviews = pd.read_csv(REVIEWS_PATH, encoding="utf-8-sig")
        log.info(f"[data] Reviews loaded: {len(df_reviews)} records, "
                 f"{df_reviews['cat'].nunique()} categories")
    except Exception as e:
        log.error(f"[!] Reviews 加载失败: {e}")

if FEATURES_PATH.exists():
    try:
        df_features = pd.read_csv(FEATURES_PATH, encoding="utf-8-sig")
        log.info(f"[data] Features loaded: {len(df_features)} records, "
                 f"{len(df_features.columns)} columns")
    except Exception as e:
        log.error(f"[!] Features 加载失败: {e}")

# ── FastAPI App ─────────────────────────────────────────────────────────────
app = FastAPI(title="大数据分析 · 数据看板 (Week 14 联调交付)")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Helper ──────────────────────────────────────────────────────────────────
def _filter_reviews(cat: str = None, sentiment: str = None, query: str = None):
    """Apply filters to reviews DataFrame."""
    filtered = df_reviews.copy()
    if cat:
        filtered = filtered[filtered["cat"] == cat]
    if sentiment:
        filtered = filtered[filtered["sentiment"] == sentiment]
    if query:
        try:
            filtered = filtered[
                filtered["review"].str.contains(query, case=False, na=False, regex=True)
            ]
        except Exception:
            import re
            filtered = filtered[
                filtered["review"].str.contains(
                    re.escape(query), case=False, na=False, regex=True
                )
            ]
    return filtered


# ── API: 系统状态 (防御性: LLM 降级透传) ──────────────────────────────────
@app.get("/api/system-status")
def get_system_status():
    """返回当前系统运行状态及降级标记。"""
    return {
        "status": "running",
        "llm_active": _llm_key_found,
        "reviews_loaded": len(df_reviews) > 0,
        "features_loaded": len(df_features) > 0,
        "llm_status": (
            "active" if _llm_key_found
            else "degraded — LLM API Key not configured, using rule-based fallback"
        ),
        "degraded_reason": (
            None if _llm_key_found
            else "API_KEY_MISSING: 请设置 SILICONFLOW_API_KEY / DASHSCOPE_API_KEY / OPENAI_API_KEY / DEEPSEEK_API_KEY"
        ),
    }


# ── API: 所有类别 ──────────────────────────────────────────────────────────
@app.get("/api/categories")
def get_categories():
    return {"categories": sorted(df_reviews["cat"].unique().tolist())}


# ── API: 情感概览 ──────────────────────────────────────────────────────────
@app.get("/api/sentiment-overview")
def get_sentiment_overview(cat: str = None):
    filtered = _filter_reviews(cat=cat)
    if filtered.empty:
        return {"data": []}

    pivot = (
        filtered.groupby(["cat", "sentiment"])
        .size()
        .unstack(fill_value=0)
    )
    for col in ["正面", "中性", "负面"]:
        if col not in pivot.columns:
            pivot[col] = 0

    result = []
    for cat_name, row in pivot.iterrows():
        result.append({
            "category": cat_name,
            "positive": int(row["正面"]),
            "neutral": int(row["中性"]),
            "negative": int(row["负面"]),
        })
    return {"data": result}


# ── API: 评价列表 ──────────────────────────────────────────────────────────
@app.get("/api/reviews")
def get_reviews(
    cat: str = None,
    sentiment: str = None,
    query: str = None,
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    filtered = _filter_reviews(cat, sentiment, query)
    total = len(filtered)
    page = filtered.iloc[offset:offset + limit]
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "data": page.to_dict(orient="records"),
    }


# ── API: 统计 ──────────────────────────────────────────────────────────────
@app.get("/api/stats")
def get_stats(cat: str = None):
    filtered = _filter_reviews(cat=cat)
    if filtered.empty:
        return {"total_reviews": 0, "avg_rating": 0, "sentiment_ratio": {}}

    total = len(filtered)
    avg_rating = round(float(filtered["rating"].mean()), 2)
    sentiment_counts = filtered["sentiment"].value_counts()
    sentiment_ratio = {
        str(k): round(int(v) / total * 100, 1)
        for k, v in sentiment_counts.items()
    }
    return {"total_reviews": total, "avg_rating": avg_rating, "sentiment_ratio": sentiment_ratio}


# ── API: 子类别统计 (下钻) ─────────────────────────────────────────────────
@app.get("/api/sub-category-stats")
def get_sub_category_stats(cat: str = None):
    filtered = _filter_reviews(cat=cat)
    if filtered.empty:
        return {"data": []}
    breakdown = (
        filtered.groupby(["cat", "sentiment"])
        .agg(count=("rating", "size"), avg_rating=("rating", "mean"))
        .reset_index()
    )
    breakdown["avg_rating"] = breakdown["avg_rating"].round(2)
    return {"data": breakdown.to_dict(orient="records")}


# ── API: 特征数据 ──────────────────────────────────────────────────────────
@app.get("/api/features")
def get_features(
    feature_x: str = "价格评分",
    feature_y: str = "质量评分",
    category: str = None,
    limit: int = Query(200, ge=1, le=1000),
):
    if df_features.empty:
        return {"data": []}
    available = [c for c in df_features.columns if c not in ("样本ID", "类别", "标签")]
    if feature_x not in available:
        feature_x = available[0]
    if feature_y not in available:
        feature_y = available[1] if len(available) > 1 else available[0]

    filtered = df_features.copy()
    if category:
        filtered = filtered[filtered["类别"] == category]
    sampled = filtered.head(limit)
    result = sampled[["样本ID", "类别", "标签", feature_x, feature_y]].to_dict(orient="records")
    return {"data": result, "feature_x": feature_x, "feature_y": feature_y, "available_features": available}


# ── API: 特征名称列表 ──────────────────────────────────────────────────────
@app.get("/api/feature-names")
def get_feature_names():
    if df_features.empty:
        return {"features": []}
    available = [c for c in df_features.columns if c not in ("样本ID", "类别", "标签")]
    return {"features": available}


# ── API: 搜索建议 ──────────────────────────────────────────────────────────
@app.get("/api/search-suggestions")
def get_search_suggestions(query: str = Query("", min_length=1)):
    if not query:
        return {"suggestions": []}
    try:
        matches = df_reviews[
            df_reviews["review"].str.contains(query, case=False, na=False, regex=True)
        ]
    except Exception:
        import re
        matches = df_reviews[
            df_reviews["review"].str.contains(re.escape(query), case=False, na=False, regex=True)
        ]
    suggestions = matches["review"].drop_duplicates().head(5).tolist()
    return {"suggestions": suggestions}


# ── API: 健康检查 ──────────────────────────────────────────────────────────
@app.get("/api/health")
def health_check():
    return {
        "status": "ok",
        "reviews_loaded": len(df_reviews),
        "features_loaded": len(df_features),
    }


# ── 静态前端托管 ────────────────────────────────────────────────────────────
if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="frontend")

    @app.get("/")
    def serve_index():
        index_path = FRONTEND_DIR / "index.html"
        if index_path.exists():
            return FileResponse(str(index_path))
        return {"error": "index.html not found", "hint": "前端文件缺失，请检查 dashboard/frontend/index.html"}
else:
    log.warning(f"[!] Frontend directory not found: {FRONTEND_DIR}")


# ── 直接运行 ────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("DASHBOARD_PORT", "8000"))
    log.info(f"启动 FastAPI 服务器: http://127.0.0.1:{port}")
    uvicorn.run(app, host="127.0.0.1", port=port)
