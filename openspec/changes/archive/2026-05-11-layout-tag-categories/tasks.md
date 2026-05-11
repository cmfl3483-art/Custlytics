## 1. 后端 - 数据接口

- [x] 1.1 在 `data_loader.py` 中添加 `TAG_CATEGORIES` 和 `load_battle_map(customer, profile)` 函数
- [x] 1.2 在 `main.py` 中添加 `GET /api/battle-map` 接口和 `GET /api/tag-categories` 接口

## 2. 前端 - 标签分类展示组件

- [x] 2.1 创建 `components/TagCategories.tsx` 组件
- [x] 2.2 在 `api.ts` 中添加 `fetchTagCategories` 和 `fetchBattleMap` 函数

## 3. 前端 - 客户作战地图组件

- [x] 3.1 创建 `components/BattleMapTable.tsx` 组件

## 4. 布局调整

- [x] 4.1 更新 `App.tsx`：移除左侧 Sider，中间区域改为 CustomerTable → TagCategories → OpportunityTable → BattleMapTable
- [x] 4.2 移除 CustomerTagPanel（不再需要右侧面板）
- [x] 4.3 构建并验证
