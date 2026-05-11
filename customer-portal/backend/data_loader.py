"""Load data from DingTalk AI tables for the portal"""
import sys
from pathlib import Path
from collections import defaultdict

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))

import yaml
from dingtalk_api import DingTalkClient

# Cache
_cache = {"tag_dimensions": None, "customers": None, "profile": None}

# Tag definition sheet ID
TAG_DEF_SHEET = "LJDdoF5"
TAG_VALUE_SHEET = "OnAMzYA"
CLIENT_PROFILE_SHEET = "hERWDMS"
CLIENT_INFO_SHEET = "twZzETT"

# Fields in client profile that are tag fields (unidirectionalLink to tag library)
# These are the filterable dimensions
TAG_FIELDS = [
    "最近是否出现高管异动", "最近出现异动的高管职位",
    "金融信创三期及之前试点单位", "信创替代进度",
    "采购GPU或NPU时间", "华为GPU用户", "华为鲲鹏用户",
    "mPaaS用户", "Oceanbase用户", "SOFA用户",
    "科蓝客户", "中智企服客户", "中智eHR客户",
    "互联网渠道系统主要供应商", "渠道中台主导供应商",
    "对公渠道主导供应商", "对公网银承建方",
    "零售渠道系统主导供应商", "最新版个人手机银行承建方",
    "最新版本个人手机银行建立时间",
]


def _get_client(profile: str):
    with open(root / "config.yaml") as f:
        config = yaml.safe_load(f)
    dt = config.get("dingtalk", {})
    profiles = dt.get("profiles", {})
    if profile in profiles:
        base_id = profiles[profile].get("base_id", dt.get("base_id", ""))
    else:
        base_id = dt.get("base_id", "")
    return DingTalkClient(
        dt.get("app_key", ""),
        dt.get("app_secret", ""),
        dt.get("operator_phone", ""),
    ), base_id


def load_tag_dimensions(profile: str = "prod"):
    """Load tag dimensions and their values from DingTalk"""
    cache_key = f"tag_dimensions_{profile}"
    if _cache.get(cache_key):
        return _cache[cache_key]

    client, base_id = _get_client(profile)

    # Get tag definitions to find which ones are filterable
    tag_defs_raw = client.list_records(base_id, TAG_DEF_SHEET)
    tag_defs = {}
    for r in tag_defs_raw:
        fields = r.get("fields", {})
        nf = fields.get("标签名称", {})
        name = nf.get("name", "") if isinstance(nf, dict) else ""
        if name:
            tag_defs[r["id"]] = name

    # Get all tag values
    tag_values_raw = client.list_records(base_id, TAG_VALUE_SHEET)
    # Build tag_id -> list of values
    tag_to_values = defaultdict(list)
    for r in tag_values_raw:
        fields = r.get("fields", {})
        linked = fields.get("标签", {})
        lids = linked.get("linkedRecordIds", []) if isinstance(linked, dict) else []
        val = fields.get("标签值", {})
        val_name = val.get("name", "") if isinstance(val, dict) else ""
        if not val_name or not fields.get("是否启用"):
            continue
        for tid in lids:
            tag_name = tag_defs.get(tid, "")
            if tag_name in TAG_FIELDS:
                tag_to_values[tag_name].append({
                    "id": r["id"],
                    "name": val_name,
                })

    # Build dimension list preserving TAG_FIELDS order
    dimensions = []
    tag_id_to_dim = {}
    for field_name in TAG_FIELDS:
        values = tag_to_values.get(field_name, [])
        for v in values:
            tag_id_to_dim[v["id"]] = field_name
        dimensions.append({
            "id": field_name,
            "name": field_name,
            "values": sorted(values, key=lambda x: x["name"]),
        })

    result = {"dimensions": dimensions, "profile": profile}
    _cache[cache_key] = result
    _cache[f"tag_id_to_dim_{profile}"] = tag_id_to_dim
    return result


def load_customers(profile: str = "prod", selected_tag_ids: set = None, position: str = None):
    """Load customers from client profile, resolve tag fields"""
    client, base_id = _get_client(profile)

    # Load tag values for resolution
    tag_values_raw = client.list_records(base_id, TAG_VALUE_SHEET)
    tag_id_to_name = {}
    for r in tag_values_raw:
        fields = r.get("fields", {})
        val = fields.get("标签值", {})
        val_name = val.get("name", "") if isinstance(val, dict) else ""
        if val_name:
            tag_id_to_name[r["id"]] = val_name

    # Load client profiles for tag filtering
    profiles_raw = client.list_records(base_id, CLIENT_PROFILE_SHEET)
    profile_customers = []
    for r in profiles_raw:
        fields = r.get("fields", {})
        cname = fields.get("客户简称", "")
        if not cname:
            continue
        customer = {"客户简称": cname, "tag_ids": set(), "经营岗位": fields.get("经营岗位", "")}
        for field_name in TAG_FIELDS:
            val = fields.get(field_name, {})
            if isinstance(val, dict):
                lids = val.get("linkedRecordIds", [])
                if lids:
                    tag_names = [tag_id_to_name.get(lid, lid) for lid in lids]
                    customer[field_name] = tag_names[0] if len(tag_names) == 1 else tag_names
                    customer["tag_ids"].update(lids)
        profile_customers.append(customer)

    # Filter by tag IDs if provided
    # Logic: same dimension → OR, different dimensions → AND
    if selected_tag_ids:
        # Get tag_id → dimension map (load from cache or build)
        tag_id_to_dim = _cache.get(f"tag_id_to_dim_{profile}")
        if tag_id_to_dim is None:
            # Ensure tag_dimensions are loaded first
            load_tag_dimensions(profile)
            tag_id_to_dim = _cache.get(f"tag_id_to_dim_{profile}", {})
        dim_groups = {}
        for tid in selected_tag_ids:
            dim = tag_id_to_dim.get(tid)
            if dim:
                if dim not in dim_groups:
                    dim_groups[dim] = set()
                dim_groups[dim].add(tid)

        matched = []
        for c in profile_customers:
            cust_tag_ids = c.get("tag_ids", set())
            # For each dimension group: customer must have at least one tag in the group (OR)
            # AND across all dimension groups
            all_dims_match = True
            for dim, dim_tag_ids in dim_groups.items():
                if not cust_tag_ids.intersection(dim_tag_ids):
                    all_dims_match = False
                    break
            if all_dims_match:
                matched.append(c)
    else:
        matched = profile_customers

    # Filter by position if provided
    if position:
        matched = [c for c in matched if c.get("经营岗位") == position or (position in c.get("经营岗位", ""))]
        # Also keep the client name matching consistent

    matched_names = set(c["客户简称"] for c in matched)

    # Load client info table (twZzETT)
    client_info_records = client.list_records(base_id, CLIENT_INFO_SHEET)

    # Build client_info_id → client_name map
    ci_id_to_name = {}
    ci_name_to_id = {}
    for r in client_info_records:
        fields = r.get("fields", {})
        name = fields.get("客户名称", "")
        if name and isinstance(name, str):
            ci_id_to_name[r["id"]] = name
            ci_name_to_id[name] = r["id"]

    # Load scale info (EItajai) and build client_name → scale data map
    scale_records = client.list_records(base_id, "EItajai")
    scale_data = {}
    for r in scale_records:
        fields = r.get("fields", {})
        linked = fields.get("关联客户", {})
        lids = linked.get("linkedRecordIds", []) if isinstance(linked, dict) else []
        for lid in lids:
            cname = ci_id_to_name.get(lid)
            if cname:
                asset = fields.get("资产规模（亿元）", "")
                it_amount = fields.get("总体IT投入金额（亿元）", "")
                it_ratio = fields.get("IT投入营收占比", "")
                scale_data[cname] = {
                    "资产规模（亿元）": asset if isinstance(asset, str) else "",
                    "总体IT投入金额（亿元）": it_amount if isinstance(it_amount, str) else "",
                    "IT投入营收占比": it_ratio if isinstance(it_ratio, str) else "",
                }

    # Fields to display from client info table
    INFO_FIELDS = [
        "客户名称", "客户全称", "成立时间", "总部地点",
        "注册资本", "是否为全球系统重要性银行", "是否为全国系统重要性银行",
    ]

    result = []
    for r in client_info_records:
        fields = r.get("fields", {})
        client_name = fields.get("客户名称", "")
        if client_name in matched_names:
            entry = {"id": r["id"]}
            for fname in INFO_FIELDS:
                val = fields.get(fname, "")
                entry[fname] = val if isinstance(val, str) else str(val) if val else ""
            # Merge scale info
            scale = scale_data.get(client_name, {})
            for sk in ["资产规模（亿元）", "总体IT投入金额（亿元）", "IT投入营收占比"]:
                entry[sk] = scale.get(sk, "")
            result.append(entry)

    return {"customers": result, "total": len(result), "profile": profile}


def load_positions(profile: str = "prod"):
    """获取经营岗位的唯一值列表"""
    client, base_id = _get_client(profile)
    records = client.list_records(base_id, CLIENT_PROFILE_SHEET)
    vals = set()
    for r in records:
        v = r.get("fields", {}).get("经营岗位", "")
        if v and isinstance(v, str):
            vals.add(v)
    return {"positions": sorted(vals), "profile": profile}


def load_customer_tags(customer_name: str, profile: str = "prod"):
    """获取指定客户的所有标签，按维度分组"""
    client, base_id = _get_client(profile)

    # Load tag definitions
    tag_defs_raw = client.list_records(base_id, TAG_DEF_SHEET)
    tag_defs = {}
    for r in tag_defs_raw:
        nf = r.get("fields", {}).get("标签名称", {})
        name = nf.get("name", "") if isinstance(nf, dict) else ""
        if name:
            tag_defs[r["id"]] = name

    # Load tag values
    tag_values_raw = client.list_records(base_id, TAG_VALUE_SHEET)
    tag_id_to_name = {}
    tag_id_to_dim = {}
    for r in tag_values_raw:
        fields = r.get("fields", {})
        linked = fields.get("标签", {})
        lids = linked.get("linkedRecordIds", []) if isinstance(linked, dict) else []
        val = fields.get("标签值", {})
        val_name = val.get("name", "") if isinstance(val, dict) else ""
        if val_name:
            tag_id_to_name[r["id"]] = val_name
            for lid in lids:
                dim_name = tag_defs.get(lid, "")
                if dim_name:
                    tag_id_to_dim[r["id"]] = dim_name

    # Find customer in profile
    profiles_raw = client.list_records(base_id, CLIENT_PROFILE_SHEET)
    customer_tags = {}  # dimension_name -> [{tag_id, tag_name}]
    for r in profiles_raw:
        fields = r.get("fields", {})
        cname = fields.get("客户简称", "")
        if cname != customer_name:
            continue
        # Found the customer, extract tag fields (only TAG_FIELDS)
        for field_name in TAG_FIELDS:
            val = fields.get(field_name)
            if isinstance(val, dict):
                lids = val.get("linkedRecordIds", [])
                if lids:
                    for lid in lids:
                        tag_val_name = tag_id_to_name.get(lid, "")
                        if tag_val_name:
                            if field_name not in customer_tags:
                                customer_tags[field_name] = []
                            customer_tags[field_name].append({
                                "tag_id": lid,
                                "tag_name": tag_val_name,
                            })
                else:
                    # singleSelect type
                    single_val = val.get("name", "")
                    if single_val:
                        pass  # Skip non-linked values
        break

    # Convert to list sorted by TAG_FIELDS order
    result = []
    for dim_name in TAG_FIELDS:
        if dim_name in customer_tags:
            result.append({
                "dimension_name": dim_name,
                "tags": sorted(customer_tags[dim_name], key=lambda x: x["tag_name"]),
            })
    return {"customer_name": customer_name, "dimensions": result, "profile": profile}


OPPORTUNITY_SHEET = "7M9dwv3"
OPPORTUNITY_FIELDS = [
    "编号", "名称", "阶段", "状态", "签约客户",
    "关联产品套餐名称", "商务类型", "是否新机会", "经营岗",
    "预计签约金额(税前)",
]


def load_opportunities(position: str = None, customer: str = None, profile: str = "prod"):
    """从线索商机明细表查询商机记录"""
    client, base_id = _get_client(profile)
    records = client.list_records(base_id, OPPORTUNITY_SHEET)

    result = []
    for r in records:
        fields = r.get("fields", {})
        gang_field = fields.get("经营岗", "") or ""
        kehu_field = fields.get("签约客户", "") or ""

        # Filter by position name (name contained in "姓名 (工号)" field)
        if position and position not in gang_field:
            continue

        # Filter by customer name
        if customer and customer != kehu_field:
            continue

        # Only show 正常 status
        if fields.get("状态", "") != "正常":
            continue

        entry = {"id": r["id"]}
        for fname in OPPORTUNITY_FIELDS:
            val = fields.get(fname, "")
            entry[fname] = val if isinstance(val, str) else ""
        result.append(entry)

    return {"opportunities": result, "total": len(result), "profile": profile}


TAG_CATEGORIES = [
    ("高管动向", ["最近是否出现高管异动", "最近出现异动的高管职位"]),
    ("信创情况", ["金融信创三期及之前试点单位", "信创替代进度"]),
    ("GPU/华为", ["采购GPU或NPU时间", "华为GPU用户", "华为鲲鹏用户"]),
    ("云/中间件", ["mPaaS用户", "Oceanbase用户", "SOFA用户"]),
    ("客户关系", ["科蓝客户", "中智企服客户", "中智eHR客户"]),
    ("供应商/渠道", ["互联网渠道系统主要供应商", "渠道中台主导供应商",
                     "对公渠道主导供应商", "对公网银承建方", "零售渠道系统主导供应商"]),
    ("手机银行", ["最新版个人手机银行承建方", "最新版本个人手机银行建立时间"]),
]


def load_tag_categories(customer: str, profile: str = "prod"):
    """获取指定客户的标签，按分类组返回"""
    client, base_id = _get_client(profile)

    # Load tag values for name resolution
    tag_values_raw = client.list_records(base_id, TAG_VALUE_SHEET)
    tag_id_to_name = {}
    for r in tag_values_raw:
        val = r.get("fields", {}).get("标签值", {})
        vn = val.get("name", "") if isinstance(val, dict) else ""
        if vn:
            tag_id_to_name[r["id"]] = vn

    # Find customer and extract tags for TAG_FIELDS
    profiles_raw = client.list_records(base_id, CLIENT_PROFILE_SHEET)
    customer_tags = {}  # field_name -> [tag_name]
    for r in profiles_raw:
        if r.get("fields", {}).get("客户简称", "") != customer:
            continue
        for field_name in TAG_FIELDS:
            val = r.get("fields", {}).get(field_name)
            if isinstance(val, dict):
                lids = val.get("linkedRecordIds", [])
                if lids:
                    names = [tag_id_to_name.get(lid, "") for lid in lids if tag_id_to_name.get(lid)]
                    if names:
                        customer_tags[field_name] = names
        break

    # Group by category
    categories = []
    for cat_name, fields_list in TAG_CATEGORIES:
        items = []
        for fname in fields_list:
            if fname in customer_tags:
                for tag_val in customer_tags[fname]:
                    items.append({"field": fname, "tag": tag_val})
        if items:
            categories.append({"category": cat_name, "tags": items})

    return {"customer": customer, "categories": categories}


BATTLE_MAP_SHEET = "xSX1Usa"
BATTLE_MAP_FIELDS = ["客户名称", "所属部门", "客户姓名", "客户级别", "态度"]


def load_battle_map(customer: str, profile: str = "prod"):
    """从客户作战地图表查询记录"""
    client, base_id = _get_client(profile)
    records = client.list_records(base_id, BATTLE_MAP_SHEET)

    result = []
    for r in records:
        fields = r.get("fields", {})
        cname = fields.get("客户名称", "")
        if customer and cname != customer:
            continue
        entry = {"id": r["id"]}
        for fname in BATTLE_MAP_FIELDS:
            val = fields.get(fname, "")
            if isinstance(val, dict):
                entry[fname] = val.get("name", "")
            else:
                entry[fname] = str(val) if val else ""
        result.append(entry)

    return {"records": result, "total": len(result), "profile": profile}
