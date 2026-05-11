"""FastAPI backend for customer tag filter system"""
import sys
from pathlib import Path

# Add both backend dir and project root to path
backend_dir = Path(__file__).resolve().parent
root = backend_dir.parents[1]
sys.path.insert(0, str(backend_dir))
sys.path.insert(0, str(root))

import uvicorn
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from data_loader import (load_tag_dimensions, load_customers, load_customer_tags,
                         load_positions, load_opportunities, load_tag_categories, load_battle_map)

app = FastAPI(title="客户标签筛选系统", version="1.0.0")

# Mount frontend static files in production mode
frontend_dist = root / "customer-portal/frontend/dist"
if frontend_dist.exists():
    app.mount("/assets", StaticFiles(directory=str(frontend_dist / "assets")), name="assets")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
else:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.get("/api/tag-dimensions")
def get_tag_dimensions(profile: str = "prod"):
    """获取标签维度及标签值列表"""
    return load_tag_dimensions(profile)


@app.get("/api/positions")
def get_positions(profile: str = "prod"):
    """获取经营岗位唯一值列表"""
    return load_positions(profile)


@app.get("/api/customers")
def get_customers(profile: str = "prod", tag_ids: str = Query(None, description="Comma-separated tag IDs"),
                  position: str = Query(None, description="Filter by 经营岗位")):
    """获取客户列表，支持按标签值ID筛选（AND逻辑）"""
    selected_ids = set()
    if tag_ids:
        selected_ids = set(tid.strip() for tid in tag_ids.split(",") if tid.strip())
    return load_customers(profile, selected_ids, position)


@app.get("/api/config")
def get_config():
    """获取当前配置和可用profile列表"""
    import yaml
    with open(root / "config.yaml") as f:
        config = yaml.safe_load(f)
    dt = config.get("dingtalk", {})
    profiles = dt.get("profiles", {})
    active = dt.get("active_profile", "prod")
    return {
        "active_profile": active,
        "available_profiles": list(profiles.keys()),
    }


@app.get("/api/tag-categories")
def get_tag_categories(customer: str, profile: str = "prod"):
    """获取指定客户的标签，按分类组返回"""
    return load_tag_categories(customer, profile)


@app.get("/api/battle-map")
def get_battle_map(customer: str, profile: str = "prod"):
    """获取客户作战地图数据"""
    return load_battle_map(customer, profile)


@app.get("/api/opportunities")
def get_opportunities(profile: str = "prod", position: str = Query(None, description="Filter by 经营岗姓名"),
                      customer: str = Query(None, description="Filter by 签约客户")):
    """获取线索商机明细，支持按经营岗姓名和签约客户筛选"""
    return load_opportunities(position, customer, profile)


@app.get("/api/customers/{customer_name}/tags")
def get_customer_tags(customer_name: str, profile: str = "prod"):
    """获取单个客户的所有标签，按维度分组"""
    return load_customer_tags(customer_name, profile)


# Serve frontend SPA for non-API routes (production mode)
if frontend_dist.exists():
    @app.get("/")
    def serve_index():
        return FileResponse(str(frontend_dist / "index.html"))

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"error": "Not found"}, status_code=404)
        fp = frontend_dist / full_path
        if fp.exists() and fp.is_file():
            return FileResponse(str(fp))
        return FileResponse(str(frontend_dist / "index.html"))


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
