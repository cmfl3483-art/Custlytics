import { Table, Typography, Spin, Empty } from 'antd';
import type { ColumnsType } from 'antd/es/table';

const { Text } = Typography;

interface Opportunity {
  id: string;
  编号: string;
  名称: string;
  阶段: string;
  状态: string;
  签约客户: string;
  关联产品套餐名称: string;
  商务类型: string;
  是否新机会: string;
  经营岗: string;
  预计签约金额(税前): string;
}

interface OpportunityTableProps {
  opportunities: Opportunity[];
  total: number;
  loading: boolean;
}

const DISPLAY_FIELDS = [
  { key: '编号', title: '编号' },
  { key: '名称', title: '名称' },
  { key: '阶段', title: '阶段' },
  { key: '状态', title: '状态' },
  { key: '签约客户', title: '签约客户' },
  { key: '关联产品套餐名称', title: '关联套餐名称' },
  { key: '商务类型', title: '商务类型' },
  { key: '是否新机会', title: '是否新机会' },
  { key: '经营岗', title: '经营岗' },
  { key: '预计签约金额(税前)', title: '预计签约金额（税前）' },
];

export default function OpportunityTable({ opportunities, total, loading }: OpportunityTableProps) {

  const columns: ColumnsType<Opportunity> = DISPLAY_FIELDS.map(f => ({
    title: f.title,
    dataIndex: f.key,
    key: f.key,
    width: f.key === '名称' ? 200 : undefined,
    render: (val: unknown) => {
      const s = typeof val === 'string' ? val : '';
      return s || '-';
    },
  }));

  return (
    <div style={{ borderTop: '1px solid #e8e8e8', padding: '0 16px' }}>
      <div style={{ padding: '12px 0' }}>
        <Text strong style={{ fontSize: 14 }}>线索商机明细</Text>
        <span style={{ marginLeft: 12, color: '#999', fontSize: 13 }}>共 {total} 条</span>
      </div>
      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>
      ) : opportunities.length === 0 ? (
        <Empty description="暂无商机数据" style={{ padding: 20 }} />
      ) : (
        <Table
          dataSource={opportunities}
          columns={columns}
          rowKey="id"
          scroll={{ x: 'max-content' }}
          pagination={{ pageSize: 10, showTotal: (t) => `共 ${t} 条` }}
          size="small"
        />
      )}
    </div>
  );
}
