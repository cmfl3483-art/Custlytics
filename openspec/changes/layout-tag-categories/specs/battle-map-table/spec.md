## ADDED Requirements

### Requirement: 客户作战地图
系统 SHALL 在线索商机明细表下方展示客户作战地图表。

#### Scenario: 默认隐藏
- **WHEN** 未选择任何客户
- **THEN** 客户作战地图表不展示

#### Scenario: 选中客户后展示
- **WHEN** 用户选中某个客户
- **THEN** 显示客户作战地图表，按选中客户名称过滤

### Requirement: 字段展示
客户作战地图表 SHALL 展示以下字段：客户名称、所属部门、客户姓名、客户级别、态度。

#### Scenario: 字段显示
- **WHEN** 表加载完成
- **THEN** 以上字段从左到右排列展示

### Requirement: 数据来源
数据 SHALL 从钉钉 AI 表格 sheetId=xSX1Usa 读取。

#### Scenario: 按客户过滤
- **WHEN** 选中客户"中信银行"
- **THEN** 只显示客户名称="中信银行"的记录
