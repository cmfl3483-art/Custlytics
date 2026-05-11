## Why

当前客户数据分散在钉钉AI表格的多张表中（客户基础画像、规模信息、标签值库等），缺乏一个直观的前端界面来按标签筛选和查看客户信息。需要一个系统将标签筛选能力可视化，方便业务人员通过选择标签维度（如资产规模、科技投入强度等）来快速定位目标客户群。

## What Changes

- 搭建一个前后端分离的 Web 系统
- 后端提供 RESTful API，从钉钉 AI 表格读取数据并缓存
- 前端提供标签筛选界面，支持多标签组合筛选
- 筛选结果为符合条件的客户列表，展示客户基础信息

## Capabilities

### New Capabilities

- `tag-filter-ui`: 标签筛选前端界面，支持按标签维度（如资产规模、科技投入强度等）选择标签值，组合筛选客户
- `customer-list-display`: 客户列表展示，显示筛选结果中的客户基础信息
- `dingtalk-data-api`: 后端 API，对接钉钉 AI 表格数据，提供标签维度和客户数据的接口
- `data-cache`: 数据缓存层，定时从钉钉拉取数据，避免实时依赖钉钉接口

### Modified Capabilities

- （无现有 spec 修改）

## Impact

- 新增项目目录 `customer-portal/`，包含前后端代码
- 依赖：Python Web 框架（FastAPI）、前端框架（React/Vue）、钉钉 API 数据读取
- 需配置钉钉 API 凭证读取测试版/正式版 AI 表格数据
