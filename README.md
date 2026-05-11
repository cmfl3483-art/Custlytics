# 客户经营会议系统

钉钉多维表驱动的客户标签筛选与经营信息展示平台。

## 功能

### Web 门户（customer-portal）

- **客户列表**：展示客户基础信息、财务数据（资产规模、IT投入等）
- **经营岗位筛选**：按经营岗位（姓名）筛选客户
- **标签分类展示**：选中客户后，右侧按分类组展示所有标签
- **线索商机明细**：展示与经营岗位/客户相关的商机记录
- **客户作战地图**：展示客户作战地图信息
- **正式版/测试版切换**：两套钉钉数据源一键切换
- **导出 CSV**：筛选结果导出

### 年报数据提取

- 从巨潮资讯网搜索并下载上市公司年报PDF
- 通过 LLM（DeepSeek）从PDF中提取财务字段
- OCR 降级支持扫描版PDF
- 自动写入钉钉规模信息表
- 自动打资产规模档位标签

## 目录结构

```
myproject/
├── config.yaml                 # 钉钉/API 配置
├── dingtalk_api.py             # 钉钉多维表 API 封装
├── financial_data.py           # akshare 财务数据获取
├── annual_report.py            # 年报PDF下载与文本提取
├── llm_extractor.py            # LLM 年报字段提取
├── main.py                     # 年报数据提取主入口
├── tag_asset_scale.py          # 资产规模档位打标
├── clients.csv                 # 客户→股票代码映射
├── pdf_cache/                  # 年报PDF缓存
│
├── customer-portal/            # Web 门户
│   ├── README.md               # 门户详细文档
│   ├── start.sh                # 启动脚本
│   ├── tunnel.sh               # 外网隧道
│   ├── backend/
│   │   ├── main.py             # FastAPI 后端
│   │   └── data_loader.py      # 数据加载逻辑
│   └── frontend/
│       └── src/                # React 前端源码
│
├── openspec/                   # 改动记录（已完成）
└── .claude/                    # Claude Code 配置
```

## 快速启动

```bash
cd customer-portal

# 开发模式
./start.sh dev

# 生产模式
./start.sh prod
```

启动后访问 http://localhost:8000。

### 外网访问

```bash
cd customer-portal
./tunnel.sh
```

生成临时隧道 URL 用于外网访问。

### 年报数据提取

```bash
# 处理单个客户
python main.py --single "恒丰银行"

# 打资产规模标签
python tag_asset_scale.py
```

## 配置说明

编辑 `config.yaml`：

```yaml
dingtalk:
  app_key: "钉钉AppKey"
  app_secret: "钉钉AppSecret"
  operator_phone: "操作者手机号"
  active_profile: "prod"         # 默认使用正式版

  profiles:
    prod:
      base_id: "正式版baseId"
    copy:
      base_id: "测试版baseId"
```

## 环境要求

- Python 3.10+
- Node.js 18+
- 钉钉企业内部应用（AppKey + AppSecret）

## 技术栈

| 层 | 技术 |
|---|------|
| 后端框架 | FastAPI (Python) |
| 前端框架 | React + TypeScript + Vite |
| UI 组件 | Ant Design |
| 钉钉集成 | 钉钉 Notables API v1.0 |
| 数据提取 | DeepSeek API (LLM) |
| 外网访问 | Cloudflare Tunnel |
