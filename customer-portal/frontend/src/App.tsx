import { useState, useEffect, useCallback } from 'react';
import { Layout, Select, Typography, message, Space } from 'antd';
const { Sider } = Layout;
import CustomerTable from './components/CustomerTable';
import TagCategories from './components/TagCategories';
import OpportunityTable from './components/OpportunityTable';
import BattleMapTable from './components/BattleMapTable';
import { fetchCustomers, fetchConfig, fetchPositions, fetchOpportunities } from './api';
import type { Customer, ConfigResponse } from './api';

const { Content, Header } = Layout;
const { Text } = Typography;

export default function App() {
  const [profile, setProfile] = useState('prod');
  const [profiles, setProfiles] = useState<string[]>(['prod', 'copy']);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [total, setTotal] = useState(0);
  const [loadingCust, setLoadingCust] = useState(true);
  const [selectedCustomer, setSelectedCustomer] = useState<string | null>(null);
  const [positions, setPositions] = useState<string[]>([]);
  const [selectedPosition, setSelectedPosition] = useState<string | undefined>(undefined);

  const [opportunities, setOpportunities] = useState<any[]>([]);
  const [oppTotal, setOppTotal] = useState(0);
  const [loadingOpp, setLoadingOpp] = useState(false);

  const loadCustomers = useCallback(async (p: string, pos: string | undefined) => {
    setLoadingCust(true);
    try {
      const data = await fetchCustomers(p, undefined, pos);
      setCustomers(data.customers);
      setTotal(data.total);
    } catch {
      message.error('加载客户数据失败');
    } finally {
      setLoadingCust(false);
    }
  }, []);

  const loadOpportunities = useCallback(async (p: string, pos: string | undefined, cust: string | null) => {
    if (!pos && !cust) {
      setOpportunities([]);
      setOppTotal(0);
      return;
    }
    setLoadingOpp(true);
    try {
      const data = await fetchOpportunities(p, pos || undefined, cust || undefined);
      setOpportunities(data.opportunities);
      setOppTotal(data.total);
    } catch {
      setOpportunities([]);
      setOppTotal(0);
    } finally {
      setLoadingOpp(false);
    }
  }, []);

  useEffect(() => {
    fetchConfig().then((cfg: ConfigResponse) => {
      setProfile(cfg.active_profile);
      setProfiles(cfg.available_profiles);
    }).catch(() => {
      message.warning('获取配置失败，使用默认配置');
    });
  }, []);

  useEffect(() => {
    fetchPositions(profile).then(d => setPositions(d.positions)).catch(() => {});
  }, [profile]);

  useEffect(() => {
    loadCustomers(profile, selectedPosition);
  }, [profile, selectedPosition, loadCustomers]);

  useEffect(() => {
    loadOpportunities(profile, selectedPosition, selectedCustomer);
  }, [profile, selectedPosition, selectedCustomer, loadOpportunities]);

  return (
    <Layout style={{ height: '100vh' }}>
      <Header style={{ background: '#001529', padding: '0 24px' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', height: '100%' }}>
          <Text strong style={{ color: '#fff', fontSize: 18 }}>客户经营会议系统</Text>
          <Space size="middle">
            {positions.length > 0 && (
              <>
                <Text style={{ color: '#fff' }}>经营岗位:</Text>
                <Select
                  value={selectedPosition}
                  onChange={(v) => { setSelectedPosition(v); setSelectedCustomer(null); }}
                  style={{ width: 200 }}
                  placeholder="全部"
                  allowClear
                  onClear={() => setSelectedPosition(undefined)}
                  options={positions.map(p => ({ value: p, label: p }))}
                />
              </>
            )}
            <Text style={{ color: '#fff' }}>数据源:</Text>
            <Select
              value={profile}
              onChange={(v) => { setProfile(v); setSelectedPosition(undefined); setSelectedCustomer(null); }}
              style={{ width: 120 }}
              options={profiles.map(p => ({ value: p, label: p === 'prod' ? '正式版' : '测试版' }))}
            />
          </Space>
        </div>
      </Header>
      <Layout style={{ height: 'calc(100vh - 64px)' }}>
        <Content style={{ background: '#fff', overflow: 'auto' }}>
          <CustomerTable
            customers={customers}
            total={total}
            loading={loadingCust}
            selectedName={selectedCustomer}
            onSelectCustomer={setSelectedCustomer}
          />
          <OpportunityTable
            opportunities={opportunities}
            total={oppTotal}
            loading={loadingOpp}
          />
          <BattleMapTable customerName={selectedCustomer} profile={profile} />
        </Content>
        {selectedCustomer && (
          <Sider width={400} style={{ background: '#fafafa', borderLeft: '1px solid #f0f0f0', overflow: 'auto' }}>
            <TagCategories customerName={selectedCustomer} profile={profile} />
          </Sider>
        )}
      </Layout>
    </Layout>
  );
}
