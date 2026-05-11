import { Table, Empty, Spin, Typography } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import { DownloadOutlined } from '@ant-design/icons';
import { useState } from 'react';
import type { Customer } from '../api';

const { Text } = Typography;

interface CustomerTableProps {
  customers: Customer[];
  total: number;
  loading: boolean;
  selectedName: string | null;
  onSelectCustomer: (name: string | null) => void;
}

const DISPLAY_FIELDS = [
  { key: '客户名称', title: '客户名称' },
  { key: '客户全称', title: '客户全称' },
  { key: '成立时间', title: '成立时间' },
  { key: '总部地点', title: '总部地点' },
  { key: '注册资本', title: '注册资本' },
  { key: '资产规模（亿元）', title: '资产规模（亿元）' },
  { key: '总体IT投入金额（亿元）', title: '总IT投入金额（亿元）' },
  { key: 'IT投入营收占比', title: 'IT投入营收占比' },
  { key: '是否为全球系统重要性银行', title: '是否为全球系统重要性银行' },
  { key: '是否为全国系统重要性银行', title: '是否为全国系统重要性银行' },
];

export default function CustomerTable({ customers, total, loading, selectedName, onSelectCustomer }: CustomerTableProps) {
  const [exporting, setExporting] = useState(false);

  const columns: ColumnsType<Customer> = DISPLAY_FIELDS.map(f => ({
    title: f.title,
    dataIndex: f.key,
    key: f.key,
    sorter: (a, b) => ((a[f.key] || '') as string).localeCompare((b[f.key] || '') as string),
    render: (val: unknown) => {
      const s = typeof val === 'string' ? val : '';
      return s || '-';
    },
  }));

  const handleExport = () => {
    setExporting(true);
    const headers = DISPLAY_FIELDS.map(f => f.key);
    const rows = customers.map(cust => headers.map(h => `"${cust[h] || ''}"`));
    const csv = [headers.join(','), ...rows].join('\n');
    const blob = new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8;' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `客户筛选结果_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    setExporting(false);
  };

  return (
    <div style={{ padding: 16, height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ marginBottom: 12, display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexShrink: 0 }}>
        <Text strong style={{ fontSize: 14 }}>客户列表</Text>
        <span>共 {total} 条记录</span>
        {customers.length > 0 && (
          <span onClick={handleExport} style={{ cursor: exporting ? 'wait' : 'pointer', color: '#1890ff' }}>
            <DownloadOutlined /> 导出 CSV
          </span>
        )}
      </div>
      {loading ? (
        <div style={{ textAlign: 'center', padding: 60 }}><Spin size="large" tip="加载中..." /></div>
      ) : customers.length === 0 ? (
        <Empty description={
          <span>{total > 0 ? '当前筛选条件下没有匹配的客户' : '暂无客户数据'}</span>
        } style={{ padding: 60 }} />
      ) : (
        <div style={{ flex: 1, overflow: 'auto' }}>
          <Table
            dataSource={customers}
            columns={columns}
            rowKey="id"
            scroll={{ x: 'max-content' }}
            pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
            size="small"
            rowSelection={{
              type: 'radio',
              selectedRowKeys: selectedName ? customers.filter(c => c['客户名称'] === selectedName).map(c => c.id) : [],
              onSelect: (record) => {
                const name = record['客户名称'] as string;
                onSelectCustomer(name === selectedName ? null : name);
              },
            }}
          />
        </div>
      )}
    </div>
  );
}
