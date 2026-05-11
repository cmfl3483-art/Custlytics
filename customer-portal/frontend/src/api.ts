import axios from 'axios';

// Use relative path so it works with both local dev and tunnel
const api = axios.create({
  baseURL: '',
});

export interface TagValue {
  id: string;
  name: string;
}

export interface TagDimension {
  id: string;
  name: string;
  values: TagValue[];
}

export interface Customer {
  id: string;
  客户简称: string;
  机构类型?: string | string[];
  资产规模?: string;
  区域属性?: string;
  [key: string]: unknown;
  tag_ids: string[];
}

export interface TagDimensionsResponse {
  dimensions: TagDimension[];
  profile: string;
}

export interface CustomersResponse {
  customers: Customer[];
  total: number;
  profile: string;
}

export interface ConfigResponse {
  active_profile: string;
  available_profiles: string[];
}

export async function fetchTagDimensions(profile: string): Promise<TagDimensionsResponse> {
  const { data } = await api.get('/api/tag-dimensions', { params: { profile } });
  return data;
}

export async function fetchCustomers(profile: string, tagIds?: string[], position?: string): Promise<CustomersResponse> {
  const params: Record<string, string> = { profile };
  if (tagIds && tagIds.length > 0) {
    params.tag_ids = tagIds.join(',');
  }
  if (position) {
    params.position = position;
  }
  const { data } = await api.get('/api/customers', { params });
  return data;
}

export interface PositionsResponse {
  positions: string[];
  profile: string;
}

export async function fetchPositions(profile: string): Promise<PositionsResponse> {
  const { data } = await api.get('/api/positions', { params: { profile } });
  return data;
}

export interface OpportunitiesResponse {
  opportunities: any[];
  total: number;
  profile: string;
}

export async function fetchOpportunities(profile: string, position?: string, customer?: string): Promise<OpportunitiesResponse> {
  const params: Record<string, string> = { profile };
  if (position) params.position = position;
  if (customer) params.customer = customer;
  const { data } = await api.get('/api/opportunities', { params });
  return data;
}

export async function fetchConfig(): Promise<ConfigResponse> {
  const { data } = await api.get('/api/config');
  return data;
}

export interface CustomerTagInfo {
  tag_id: string;
  tag_name: string;
}

export interface CustomerTagsDimension {
  dimension_name: string;
  tags: CustomerTagInfo[];
}

export interface CustomerTagsResponse {
  customer_name: string;
  dimensions: CustomerTagsDimension[];
  profile: string;
}

export async function fetchCustomerTags(customerName: string, profile: string): Promise<CustomerTagsResponse> {
  const { data } = await api.get(`/api/customers/${encodeURIComponent(customerName)}/tags`, { params: { profile } });
  return data;
}

export interface TagCategoriesResponse {
  customer: string;
  categories: { category: string; tags: { field: string; tag: string }[] }[];
}

export async function fetchTagCategories(customer: string, profile: string): Promise<TagCategoriesResponse> {
  const { data } = await api.get('/api/tag-categories', { params: { customer, profile } });
  return data;
}

export interface BattleMapResponse {
  records: any[];
  total: number;
  profile: string;
}

export async function fetchBattleMap(customer: string, profile: string): Promise<BattleMapResponse> {
  const { data } = await api.get('/api/battle-map', { params: { customer, profile } });
  return data;
}

export function displayValue(val: unknown): string {
  if (Array.isArray(val)) return val.join(', ');
  if (typeof val === 'string') return val;
  return '';
}
