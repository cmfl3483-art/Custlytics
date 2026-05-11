import { Table, Typography, Spin, Empty } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { useState, useEffect } from 'react';
import { fetchBattleMap } from '../api';

const { Text } = Typography;

interface BattleMapRecord {
  id: string;
  客户名称: string;
  所属部门: string;
  客户姓名: string;
  客户级别: string;
  态度: string;
}

interface BattleMapTableProps {
  customerName: string | null;
  profile: string;
}

const DISPLAY_FIELDS = [
  { key: '客户名称', title: '客户名称' },
  { key: '所属部门', title: '所属部门' },
  { key: '客户姓名', title: '客户姓名' },
  { key: '客户级别', title: '客户级别' },
  { key: '态度', title: '态度' },
];

export default function BattleMapTable({ customerName, profile }: BattleMapTableProps) {
  const [records, setRecords] = useState<BattleMapRecord[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!customerName) { setRecords([]); setTotal(0); return; }
    setLoading(true);
    fetchBattleMap(customerName, profile)
      .then(data => { setRecords(data.records); setTotal(data.total); })
      .catch(() => { setRecords([]); setTotal(0); })
      .finally(() => setLoading(false));
  }, [customerName, profile]);

  const showContent = !!customerName;
  const columns: ColumnsType<BattleMapRecord> = DISPLAY_FIELDS.map(f => ({
    title: f.title,
    dataIndex: f.key,
    key: f.key,
    render: (val: unknown) => {
      const s = typeof val === 'string' ? val : '';
      return s || '-';
    },
  }));

  return (
    <div style={{ borderTop: '2px solid #e8e8e8', padding: '0 16px' }}>
      <div style={{ padding: '12px 0' }}>
        <Text strong style={{ fontSize: 14 }}>客户作战地图</Text>
        <span style={{ marginLeft: 12, color: '#999', fontSize: 13 }}>共 {total} 条</span>
      </div>
      {!showContent ? (
        <Empty description="请选择一个客户" style={{ padding: 20 }} />
      ) : loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>
      ) : records.length === 0 ? (
        <Empty description="暂无数据" style={{ padding: 20 }} />
      ) : (
        <Table
          dataSource={records}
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
