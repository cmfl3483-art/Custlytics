## ADDED Requirements

### Requirement: 数据缓存
系统 SHALL 在本地 SQLite 数据库中缓存从钉钉 AI 表格拉取的数据，避免每次请求都调用钉钉 API。

#### Scenario: 初始化缓存
- **WHEN** 系统首次启动
- **THEN** 系统从钉钉 API 拉取所有需要的数据（客户基础画像、标签维度、标签值库等），写入 SQLite

#### Scenario: 读取缓存数据
- **WHEN** 前端请求 API 数据
- **THEN** 系统优先从 SQLite 缓存读取，不直接调用钉钉 API

### Requirement: 缓存刷新
系统 SHALL 支持手动触发缓存刷新，从钉钉 API 重新拉取最新数据。

#### Scenario: 手动刷新缓存
- **WHEN** 用户点击"刷新数据"按钮
- **THEN** 系统重新从钉钉 API 拉取所有数据并更新 SQLite 缓存

### Requirement: 缓存刷新间隔
系统 SHALL 记录每次缓存刷新的时间，两次刷新间隔至少 5 分钟。

#### Scenario: 防频繁刷新
- **WHEN** 用户在 5 分钟内第二次点击"刷新数据"
- **THEN** 系统提示"刷新过于频繁，请稍后再试"

### Requirement: Profile 切换刷新
当切换数据源 profile 时，系统 SHALL 自动重新拉取对应 profile 的数据并重建缓存。

#### Scenario: 切换profile
- **WHEN** 用户切换到不同 profile（prod/copy）
- **THEN** 系统清空当前缓存，重新拉取新 profile 的数据
