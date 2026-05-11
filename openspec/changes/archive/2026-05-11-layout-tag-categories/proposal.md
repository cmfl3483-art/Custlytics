## Why

当前页面布局不合理：左侧标签筛选侧边栏占用空间大但使用频率低，右侧客户标签面板需要点击客户后才显示。需要将标签展示移到中间区域并分类展示，同时移除左侧边栏，让页面更紧凑、信息更直观。

## What Changes

- 移除左侧标签筛选侧边栏
- 将右侧客户标签面板移到中间区域（客户列表下方、商机表上方），并固定展示
- 标签按分类组展示（高管动向、信创情况、GPU/华为、云/中间件、客户关系、供应商/渠道、手机银行）
- 在线索商机明细下方新增"客户作战地图"表
- 选中客户后，客户作战地图按客户名称过滤显示

## Capabilities

### New Capabilities

- `tag-categories-display`: 标签按分类展示组件，固定在客户表和商机表之间
- `battle-map-table`: 客户作战地图表组件，显示在商机表下方

### Modified Capabilities

- `tag-filter-ui`: 移除左侧筛选侧边栏
- `customer-tag-panel`: 右侧面板移到中间，改为分类展示模式

## Impact

- 后端新增 `GET /api/battle-map` 接口
- 后端新增 `load_battle_map(customer, profile)` 函数
- 前端新增 `TagCategories` 组件（分类展示标签）
- 前端新增 `BattleMapTable` 组件
- 前端 `App.tsx` 调整布局：移除左侧 Sider，中间改为 CustomerTable → TagCategories → OpportunityTable → BattleMapTable
