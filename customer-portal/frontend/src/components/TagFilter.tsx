import { useState } from 'react';
import { Tag, Typography, Space, Button, Collapse, Empty, Spin } from 'antd';
import type { TagDimension, TagValue } from '../api';

const { Text } = Typography;

interface TagFilterProps {
  dimensions: TagDimension[];
  loading: boolean;
  selectedTagIds: Set<string>;
  onToggleTag: (tagId: string) => void;
  onClearAll: () => void;
}

export default function TagFilter({ dimensions, loading, selectedTagIds, onToggleTag, onClearAll }: TagFilterProps) {
  const [activeKeys, setActiveKeys] = useState<string[]>([]);

  if (loading) {
    return (
      <div style={{ padding: 24, textAlign: 'center' }}>
        <Spin tip="加载标签维度..." />
      </div>
    );
  }

  if (dimensions.length === 0) {
    return <Empty description="暂无标签维度" style={{ padding: 24 }} />;
  }

  const items = dimensions.map((dim) => ({
    key: dim.id,
    label: <Text strong>{dim.name}</Text>,
    children: (
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
        {dim.values.map((v: TagValue) => (
          <Tag.CheckableTag
            key={v.id}
            checked={selectedTagIds.has(v.id)}
            onChange={() => onToggleTag(v.id)}
            style={{ margin: 2 }}
          >
            {v.name}
          </Tag.CheckableTag>
        ))}
      </div>
    ),
  }));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', height: '100%' }}>
      <div style={{ padding: '12px 16px', borderBottom: '1px solid #f0f0f0' }}>
        <Space style={{ justifyContent: 'space-between', width: '100%' }}>
          <Text strong style={{ fontSize: 15 }}>标签筛选</Text>
          {selectedTagIds.size > 0 && (
            <Button size="small" onClick={onClearAll}>清除全部</Button>
          )}
        </Space>
        {selectedTagIds.size > 0 && (
          <div style={{ marginTop: 8, display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {Array.from(selectedTagIds).map((id) => {
              const tag = dimensions.flatMap(d => d.values).find(v => v.id === id);
              return (
                <Tag key={id} closable onClose={() => onToggleTag(id)}>
                  {tag?.name || id}
                </Tag>
              );
            })}
          </div>
        )}
      </div>
      <Collapse
        items={items}
        activeKey={activeKeys}
        onChange={(keys) => setActiveKeys(keys as string[])}
        ghost
        style={{ flex: 1, overflow: 'auto' }}
      />
    </div>
  );
}
