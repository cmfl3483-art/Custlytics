## ADDED Requirements

### Requirement: 标签维度接口
系统 SHALL 提供 RESTful API `GET /api/tag-dimensions`，返回所有可筛选的标签维度及其标签值列表。

#### Scenario: 获取标签维度
- **WHEN** 前端请求 `GET /api/tag-dimensions`
- **THEN** 系统返回 JSON 数组，每个元素包含：维度ID、维度名称、标签值列表（每个标签值包含：ID、名称）

#### Scenario: 按 profile 获取标签维度
- **WHEN** 前端请求 `GET /api/tag-dimensions?profile=copy`
- **THEN** 系统返回测试版（copy）AI表格中的标签维度数据

### Requirement: 客户列表接口
系统 SHALL 提供 RESTful API `GET /api/customers`，返回客户基础信息列表。支持按标签值ID筛选。

#### Scenario: 获取全部客户
- **WHEN** 前端请求 `GET /api/customers`
- **THEN** 系统返回所有客户的基础信息列表

#### Scenario: 按标签筛选客户
- **WHEN** 前端请求 `GET /api/customers?tag_ids=tagId1,tagId2`
- **THEN** 系统返回同时拥有所有指定标签值的客户列表（AND逻辑）

#### Scenario: 不匹配的筛选
- **WHEN** 前端请求 `GET /api/customers?tag_ids=不存在的ID`
- **THEN** 系统返回空列表

### Requirement: 标签字段解析
系统 SHALL 在读取客户数据时，将标签字段的 linkedRecordIds 解析为对应的标签名称，以便前端直接展示。

#### Scenario: 解析标签字段
- **WHEN** 系统读取客户基础画像中的标签字段（如 资产规模）
- **THEN** 系统将 linkedRecordIds 解析为对应的标签名称和ID，返回给前端

### Requirement: 配置切换
系统 SHALL 支持通过 API 参数或配置文件切换正式版（prod）和测试版（copy）数据源。

#### Scenario: 切换数据源
- **WHEN** 前端请求 `GET /api/config?profile=copy`
- **THEN** 系统切换为测试版数据源，后续请求使用测试版数据
