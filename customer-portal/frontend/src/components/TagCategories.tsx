import { Tag, Typography, Collapse, Spin, Empty } from 'antd';
import { useState, useEffect } from 'react';
import { fetchTagCategories } from '../api';

const { Text } = Typography;

interface TagItem {
  field: string;
  tag: string;
}

interface Category {
  category: string;
  tags: TagItem[];
}

interface TagCategoriesProps {
  customerName: string;
  profile: string;
}

const ICONS: Record<string, string> = {
  '高管动向': '👤',
  '信创情况': '🔄',
  'GPU/华为': '💻',
  '云/中间件': '☁️',
  '客户关系': '🤝',
  '供应商/渠道': '🏢',
  '手机银行': '📱',
};

export default function TagCategories({ customerName, profile }: TagCategoriesProps) {
  const [categories, setCategories] = useState<Category[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!customerName) { setCategories([]); return; }
    setLoading(true);
    fetchTagCategories(customerName, profile)
      .then(data => setCategories(data.categories || []))
      .catch(() => setCategories([]))
      .finally(() => setLoading(false));
  }, [customerName, profile]);

  if (!customerName) return null;

  if (loading) return <div style={{ padding: 20, textAlign: 'center' }}><Spin /></div>;

  if (categories.length === 0) return null;

  const items = categories.map(cat => ({
    key: cat.category,
    label: (
      <span>
        <span style={{ marginRight: 6 }}>{ICONS[cat.category] || '📌'}</span>
        <Text strong>{cat.category}</Text>
        <Text style={{ marginLeft: 8, color: '#999', fontSize: 12 }}>({cat.tags.length})</Text>
      </span>
    ),
    children: (
      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        {Object.entries(
          cat.tags.reduce((acc, item) => {
            (acc[item.field] = acc[item.field] || []).push(item.tag);
            return acc;
          }, {} as Record<string, string[]>)
        ).map(([field, tags]) => (
          <div key={field} style={{ display: 'flex', alignItems: 'baseline', gap: 4 }}>
            <Text type="secondary" style={{ fontSize: 12, minWidth: 130, flexShrink: 0 }}>{field}:</Text>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 3 }}>
              {tags.map((t, i) => <Tag key={i} color="blue" style={{ margin: 0 }}>{t}</Tag>)}
            </div>
          </div>
        ))}
      </div>
    ),
  }));

  return (
    <div style={{ padding: '0 8px' }}>
      <div style={{ padding: '12px 0', borderBottom: '1px solid #f0f0f0', marginBottom: 8 }}>
        <Text strong style={{ fontSize: 14 }}>{customerName}</Text>
      </div>
      <Collapse items={items} defaultActiveKey={categories.map(c => c.category)} ghost size="small" />
    </div>
  );
}
