## ADDED Requirements

### Requirement: 标签分类展示
系统 SHALL 在客户列表下方、商机表上方固定展示客户标签，按分类组排列。

#### Scenario: 加载标签
- **WHEN** 页面加载完成
- **THEN** 按分类组展示当前选中客户的所有标签值

#### Scenario: 切换客户
- **WHEN** 用户点击不同的客户行
- **THEN** 标签区域更新为对应客户的标签

### Requirement: 分类组展示
标签 SHALL 按以下分类组展示：高管动向、信创情况、GPU/华为、云/中间件、客户关系、供应商/渠道、手机银行。

#### Scenario: 分类折叠
- **WHEN** 用户展开/折叠分类组
- **THEN** 对应的标签值显示或隐藏
