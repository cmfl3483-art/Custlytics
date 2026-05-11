## 1. 后端 - 商机数据 API

- [x] 1.1 在 `data_loader.py` 中实现 `load_opportunities(position, customer, profile)` 函数
- [x] 1.2 在 `main.py` 中添加 `GET /api/opportunities` 接口，支持 `position` 和 `customer` 参数

## 2. 前端 - 商机表组件

- [x] 2.1 创建 `components/OpportunityTable.tsx` 组件
- [x] 2.2 在 `api.ts` 中添加 `fetchOpportunities` 函数

## 3. 集成

- [x] 3.1 在 `App.tsx` 中整合商机表（客户列表下方），经营岗位或选中客户变化时自动查询
- [x] 3.2 构建前端并验证
