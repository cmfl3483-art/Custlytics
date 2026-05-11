import { Tag, Typography, Spin, Empty, Collapse } from 'antd';
import { useState, useEffect } from 'react';
import { fetchCustomerTags } from '../api';

const { Text } = Typography;

interface TagInfo {
  tag_id: string;
  tag_name: string;
}

interface DimensionTags {
  dimension_name: string;
  tags: TagInfo[];
}

interface CustomerTagPanelProps {
  customerName: string;
  profile: string;
  onClose: () => void;
}

export default function CustomerTagPanel({ customerName, profile, onClose }: CustomerTagPanelProps) {
  const [dimensions, setDimensions] = useState<DimensionTags[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    fetchCustomerTags(customerName, profile)
      .then((data) => setDimensions(data.dimensions || []))
      .catch(() => setDimensions([]))
      .finally(() => setLoading(false));
  }, [customerName, profile]);

  return (
    <div style={{ padding: 12, height: '100%', display: 'flex', flexDirection: 'column' }}>
      <div style={{ borderBottom: '1px solid #f0f0f0', paddingBottom: 12, marginBottom: 8 }}>
        <Text strong style={{ fontSize: 15 }}>{customerName}</Text>
        <span
          onClick={onClose}
          style={{ float: 'right', cursor: 'pointer', color: '#999', fontSize: 18 }}
        >✕</span>
      </div>
      {loading ? (
        <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>
      ) : dimensions.length === 0 ? (
        <Empty description="暂无标签数据" style={{ padding: 20 }} />
      ) : (
        <Collapse
          defaultActiveKey={dimensions.map(d => d.dimension_name)}
          items={dimensions.map(d => ({
            key: d.dimension_name,
            label: <Text strong style={{ fontSize: 13 }}>{d.dimension_name}</Text>,
            children: (
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
                {d.tags.map(t => (
                  <Tag key={t.tag_id} color="blue">{t.tag_name}</Tag>
                ))}
              </div>
            ),
          }))}
          ghost
          size="small"
          style={{ flex: 1, overflow: 'auto' }}
        />
      )}
    </div>
  );
}
