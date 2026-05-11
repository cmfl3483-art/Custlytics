# 客户经营会议系统

基于钉钉多维表（AI表格）数据的客户标签筛选与经营信息展示平台。

## 功能概述

- **客户列表**：展示客户基础信息（客户名称、全称、成立时间、总部地点、注册资本等）
- **经营岗位筛选**：按经营岗位（姓名）筛选客户
- **标签分类展示**：按分类组（高管动向、信创情况、GPU/华为、云/中间件、客户关系、供应商/渠道、手机银行）展示选中客户的所有标签
- **线索商机明细**：按经营岗位或选中客户展示相关商机记录（实时从钉钉读取，仅显示"正常"状态）
- **客户作战地图**：按选中客户展示作战地图信息
- **正式版/测试版切换**：支持切换 prod/copy 两套钉钉数据源
- **导出 CSV**：支持将筛选结果导出

## 目录结构

```
myproject/
├── config.yaml                  # 钉钉配置（AppKey、AppSecret、多profile）
├── dingtalk_api.py              # 钉钉多维表 API 封装客户端
├── financial_data.py            # akshare 标准财务数据获取
├── annual_report.py             # 年报PDF下载与文本提取（OCR降级）
├── llm_extractor.py             # LLM 年报字段提取（DeepSeek）
├── main.py                      # 年报数据提取主入口
├── tag_asset_scale.py           # 资产规模档位打标工具
├── clients.csv                  # 客户名称→股票代码映射表
├── pdf_cache/                   # 年报PDF缓存目录
│
└── customer-portal/             # Web 前端门户
    ├── start.sh                 # 开发模式启动脚本
    ├── tunnel.sh                # Cloudflare Tunnel 外网访问
    ├── backend/
    │   ├── main.py              # FastAPI 后端入口（API路由）
    │   └── data_loader.py       # 钉钉数据加载与业务逻辑
    └── frontend/
        ├── src/
        │   ├── App.tsx          # 主页面组件
        │   ├── api.ts           # API 客户端
        │   └── components/
        │       ├── CustomerTable.tsx    # 客户列表表格
        │       ├── TagCategories.tsx    # 标签分类展示
        │       ├── OpportunityTable.tsx # 线索商机明细表
        │       ├── BattleMapTable.tsx   # 客户作战地图表
        │       └── TagFilter.tsx        # 标签筛选侧边栏（旧版）
        └── dist/                # 构建输出
```

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- 钉钉企业内部应用（需 AppKey 和 AppSecret）

### 安装依赖

```bash
# Python 依赖
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 或直接安装
pip install fastapi uvicorn python-dotenv requests pyyaml akshare pdfplumber anthropic
```

### 配置文件

编辑 `config.yaml`：

```yaml
dingtalk:
  app_key: "your_app_key"
  app_secret: "your_app_secret"
  operator_phone: "your_phone"
  active_profile: "prod"

  profiles:
    prod:
      base_id: "正式版baseId"
    copy:
      base_id: "测试版baseId"

  # sheetId 配置
  scale_sheet_id: "EItajai"           # 规模信息表
  client_info_sheet_id: "twZzETT"     # 客户信息表
  client_profile_sheet_id: "hERWDMS"  # 客户基础画像表
  tag_library_sheet_id: "OnAMzYA"     # 标签值库
```

### 启动门户

```bash
cd customer-portal

# 开发模式（前后端分离）
./start.sh dev
# 后端 http://localhost:8000
# 前端 http://localhost:5173

# 生产模式（单服务）
./start.sh prod
# 访问 http://localhost:8000
```

### 外网访问（Cloudflare Tunnel）

```bash
cd customer-portal
./tunnel.sh
# 启动后输出类似:
# === TUNNEL URL: https://xxx.trycloudflare.com ===
```

## 数据源说明

系统从钉钉多维表读取数据，主要涉及以下表格：

| 钉钉表 | Sheet ID | 用途 |
|--------|----------|------|
| 客户基础画像 | hERWDMS | 客户简称、标签字段 |
| 客户信息表 | twZzETT | 客户全称、成立时间、注册资本等 |
| 规模信息表 | EItajai | 资产规模、IT投入金额等财务数据 |
| 标签值库 | OnAMzYA | 标签枚举值 |
| 标签定义表 | LJDdoF5 | 标签名称、类型、描述 |
| 线索商机明细 | 7M9dwv3 | 商机记录 |
| 客户作战地图 | xSX1Usa | 客户作战地图信息 |

支持两套环境切换（正式版 prod / 测试版 copy），通过 `active_profile` 配置。

## 标签分类

标签在右侧面板按以下分类展示：

| 分类 | 包含的标签维度 |
|------|---------------|
| 高管动向 | 最近是否出现高管异动、最近出现异动的高管职位 |
| 信创情况 | 金融信创三期及之前试点单位、信创替代进度 |
| GPU/华为 | 采购GPU或NPU时间、华为GPU用户、华为鲲鹏用户 |
| 云/中间件 | mPaaS用户、Oceanbase用户、SOFA用户 |
| 客户关系 | 科蓝客户、中智企服客户、中智eHR客户 |
| 供应商/渠道 | 互联网渠道系统主要供应商、渠道中台主导供应商、对公渠道主导供应商、对公网银承建方、零售渠道系统主导供应商 |
| 手机银行 | 最新版个人手机银行承建方、最新版本个人手机银行建立时间 |

## 可选：年报数据提取

如需要从年报PDF中提取财务数据到钉钉规模信息表：

```bash
# 单客户处理
python main.py --single "平安银行"

# 处理后自动打资产规模档位标签
python tag_asset_scale.py --profile prod
```

## API 接口

| 接口 | 说明 | 参数 |
|------|------|------|
| `GET /api/config` | 获取配置 | - |
| `GET /api/positions` | 获取经营岗位列表 | `profile` |
| `GET /api/customers` | 获取客户列表 | `profile`, `position`, `tag_ids` |
| `GET /api/tag-dimensions` | 获取标签维度 | `profile` |
| `GET /api/tag-categories` | 获取客户标签（分类） | `customer`, `profile` |
| `GET /api/opportunities` | 获取线索商机 | `profile`, `position`, `customer` |
| `GET /api/battle-map` | 获取客户作战地图 | `customer`, `profile` |
| `GET /api/customers/{name}/tags` | 获取客户标签（旧） | `profile` |
