## Why

选择经营岗位筛选后，客户列表下方需要同步展示该经营岗位相关的线索商机数据。同时，当点击某个客户时，商机表也应展示与该客户相关的商机记录，方便业务人员在一个页面同时查看客户信息和对应的商机进展。

## What Changes

- 在客户列表下方新增"线索商机明细表"区域
- 商机表的筛选逻辑：
  - **经营岗位筛选**：用选中的姓名匹配线索商机明细表的"经营岗"字段（包含查询）
  - **客户点击筛选**：用选中的客户简称匹配线索商机明细表的"签约客户"字段（精确匹配）
  - 两者同时生效（AND 逻辑）
- 两个表格各自显示表名（客户列表 / 线索商机明细）
- 经营岗字段存储格式为"姓名 (工号)"，筛选条件仅显示姓名，匹配时用姓名做包含查询

## Capabilities

### New Capabilities

- `opportunity-data-api`: 后端 API 从钉钉线索商机明细表读取数据，支持按经营岗姓名和签约客户筛选
- `opportunity-table-ui`: 前端线索商机明细表展示组件，显示在客户列表下方

### Modified Capabilities

- （无现有 spec 修改）

## Impact

- 后端新增 `load_opportunities(position, customer, profile)` 函数
- 后端新增 `GET /api/opportunities` 接口，支持 `position` 和 `customer` 两个查询参数
- 前端新增 `OpportunityTable` 组件
- 前端 `App.tsx` 在客户列表下方插入商机表，经营岗位或选中客户变化时自动刷新
