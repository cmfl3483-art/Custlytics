## ADDED Requirements

### Requirement: 商机数据查询接口
系统 SHALL 提供 `GET /api/opportunities` 接口，支持按经营岗姓名筛选。

#### Scenario: 按姓名查询商机
- **WHEN** 前端请求 `GET /api/opportunities?profile=prod&name=安欣`
- **THEN** 系统返回经营岗字段包含"安欣"的所有商机记录

#### Scenario: 未传姓名
- **WHEN** 前端请求 `GET /api/opportunities?profile=prod`
- **THEN** 系统返回空列表

### Requirement: 返回字段
接口 SHALL 返回指定字段：编号、名称、阶段、状态、签约客户、关联产品套餐名称、商务类型、是否新机会、经营岗、预计签约金额(税前)。

#### Scenario: 字段格式
- **WHEN** 系统返回商机数据
- **THEN** 每条记录包含上述 10 个字段
