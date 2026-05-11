"""根据规模信息表，给客户基础画像表打资产规模档位标签

使用方法:
    python tag_asset_scale.py                    # 使用默认profile
    python tag_asset_scale.py --profile copy     # 切换到copy表
    python tag_asset_scale.py --dry-run          # 仅预览，不写入
"""

import argparse
import logging
import sys

import yaml

from dingtalk_api import DingTalkClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("tag_asset_scale")


def load_config(config_path: str = "config.yaml") -> dict:
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_dingtalk_config(config: dict, profile_name: str | None = None) -> dict:
    """从config加载钉钉配置，按profile解析所有参数

    Args:
        config: 完整config dict
        profile_name: profile名称，None则使用 active_profile

    Returns:
        dict with keys: app_key, app_secret, operator_phone,
                        base_id, sheet_ids (dict), tag_asset_scale_id
    """
    dt = config.get("dingtalk", {})
    profile_name = profile_name or dt.get("active_profile", "")

    profiles = dt.get("profiles", {})
    if profile_name and profile_name in profiles:
        profile = profiles[profile_name]
        base_id = profile.get("base_id", dt.get("base_id", ""))
    else:
        base_id = dt.get("base_id", "")

    sheet_ids = {
        "scale_sheet_id": dt.get("scale_sheet_id", dt.get("sheet_id_or_name", "EItajai")),
        "client_info_sheet_id": dt.get("client_info_sheet_id", dt.get("client_sheet_id", "twZzETT")),
        "client_profile_sheet_id": dt.get("client_profile_sheet_id", "hERWDMS"),
        "tag_library_sheet_id": dt.get("tag_library_sheet_id", "OnAMzYA"),
        "tag_asset_scale_id": dt.get("tag_asset_scale_id", "Tvr44K9mtQ"),
    }

    return {
        "app_key": dt.get("app_key", ""),
        "app_secret": dt.get("app_secret", ""),
        "operator_phone": dt.get("operator_phone", ""),
        "base_id": base_id,
        "sheet_ids": sheet_ids,
    }


def parse_brackets(client: DingTalkClient, base_id: str, tag_library_sheet_id: str,
                   tag_asset_scale_id: str) -> list[tuple[str, str, float | None, float | None]]:
    """从标签值库读取"资产规模档位"的枚举值及区间

    Returns:
        [(record_id, label, min_value, max_value), ...]
    """
    records = client.list_records(base_id, tag_library_sheet_id)
    brackets = []

    for r in records:
        fields = r.get("fields", {})
        tag_link = fields.get("标签", {})
        linked_ids = tag_link.get("linkedRecordIds", []) if isinstance(tag_link, dict) else []
        if tag_asset_scale_id not in linked_ids:
            continue
        tag_val = fields.get("标签值", {})
        val_name = tag_val.get("name", "") if isinstance(tag_val, dict) else ""
        enabled = fields.get("是否启用", False)
        if not enabled or not val_name:
            continue

        # 解析区间
        min_v, max_v = None, None
        clean = val_name.replace(" ", "").replace("元", "")

        if "以下" in clean:
            n = clean.replace("亿以下", "").replace("以下", "")
            max_v = float(n)
        elif "以上" in clean:
            n = clean.replace("万亿以上", "").replace("亿以上", "").replace("以上", "")
            v = float(n)
            min_v = v * 10000 if "万亿" in clean else v
        elif "-" in clean or "—" in clean:
            sep = "-" if "-" in clean else "—"
            parts = clean.split(sep)
            nums = []
            for p in parts:
                p = p.strip()
                if "万亿" in p:
                    nums.append(float(p.replace("万亿", "").replace("亿", "")) * 10000)
                elif "亿" in p:
                    nums.append(float(p.replace("亿", "")))
                else:
                    nums.append(float(p))
            if len(nums) >= 2:
                min_v, max_v = nums[0], nums[1]

        logger.info(f"  档位: {val_name} → [{min_v}, {max_v})")
        brackets.append((r["id"], val_name, min_v, max_v))

    return brackets


def load_asset_scale_data(client: DingTalkClient, base_id: str,
                          client_info_sheet_id: str, scale_sheet_id: str) -> dict[str, float]:
    """从规模信息表读取各客户的资产规模

    Returns:
        {客户名称: 资产规模（亿元）}
    """
    # 加载客户名称映射
    client_records = client.list_records(base_id, client_info_sheet_id)
    name_map = {}
    for r in client_records:
        fields = r.get("fields", {})
        name = fields.get("客户名称", "")
        if name and isinstance(name, str):
            name_map[r["id"]] = name

    # 读取规模信息
    scale_records = client.list_records(base_id, scale_sheet_id)
    result = {}
    for r in scale_records:
        fields = r.get("fields", {})
        linked = fields.get("关联客户", {})
        linked_ids = linked.get("linkedRecordIds", []) if isinstance(linked, dict) else []
        names = [name_map.get(lid) for lid in linked_ids if name_map.get(lid)]
        asset_str = fields.get("资产规模（亿元）", "")
        if names and asset_str:
            try:
                result[names[0]] = float(asset_str)
            except (ValueError, TypeError):
                pass

    logger.info(f"从规模信息表读取到 {len(result)} 个客户的资产规模数据")
    return result


def find_bracket(value: float, brackets: list[tuple[str, str, float | None, float | None]]) -> str | None:
    """根据资产规模值找到对应的标签记录ID"""
    for rid, _, min_v, max_v in brackets:
        if min_v is None and max_v is not None and value < max_v:
            return rid
        elif min_v is not None and max_v is not None and min_v <= value < max_v:
            return rid
        elif min_v is not None and max_v is None and value >= min_v:
            return rid
    return None


def tag_clients(
    client: DingTalkClient,
    base_id: str,
    sheet_ids: dict,
    dry_run: bool = False,
) -> dict:
    """主流程：打标签"""
    logger.info("Step 1/3: 读取资产规模档位定义...")
    brackets = parse_brackets(client, base_id,
                              sheet_ids["tag_library_sheet_id"],
                              sheet_ids["tag_asset_scale_id"])
    if not brackets:
        logger.error("未找到资产规模档位定义，终止")
        return {"success": 0, "fail": 0}

    logger.info("Step 2/3: 读取规模信息表数据...")
    client_asset = load_asset_scale_data(client, base_id,
                                         sheet_ids["client_info_sheet_id"],
                                         sheet_ids["scale_sheet_id"])

    logger.info("Step 3/3: 匹配并更新客户基础画像表...")
    profile_records = client.list_records(base_id, sheet_ids["client_profile_sheet_id"])

    updates = []
    for r in profile_records:
        cname = r.get("fields", {}).get("客户简称", "")
        if not cname:
            continue

        asset_val = client_asset.get(cname)
        if asset_val is None:
            logger.info(f"  {cname}: 无资产规模数据，跳过")
            continue

        tag_id = find_bracket(asset_val, brackets)
        if tag_id:
            bracket_label = next((b[1] for b in brackets if b[0] == tag_id), "?")
            updates.append({
                "id": r["id"],
                "fields": {"资产规模": {"linkedRecordIds": [tag_id]}},
            })
            logger.info(f"  {cname}: {asset_val:.2f}亿 → {bracket_label}")
        else:
            logger.warning(f"  {cname}: {asset_val:.2f}亿 → 无匹配档位")

    logger.info(f"\n待更新: {len(updates)} 条")

    if dry_run:
        logger.info("干运行模式：未写入钉钉")
        return {"success": 0, "fail": 0, "dry_run": True}

    if updates:
        result = client.update_records(base_id, sheet_ids["client_profile_sheet_id"], updates)
        logger.info(f"更新结果: {result}")
        return result

    logger.info("无需更新")
    return {"success": 0, "fail": 0}


def main():
    parser = argparse.ArgumentParser(description="客户资产规模档位打标工具")
    parser.add_argument("--config", default="config.yaml", help="配置文件路径")
    parser.add_argument("--profile", default=None, help="使用的钉钉表格配置（profile名称）")
    parser.add_argument("--dry-run", action="store_true", help="干运行模式，不写入钉钉")
    args = parser.parse_args()

    config = load_config(args.config)
    dt_config = resolve_dingtalk_config(config, args.profile)

    client = DingTalkClient(
        dt_config["app_key"],
        dt_config["app_secret"],
        dt_config["operator_phone"],
    )
    base_id = dt_config["base_id"]
    sheet_ids = dt_config["sheet_ids"]

    if not all([dt_config.get("app_key"), base_id]):
        logger.error("钉钉配置不完整")
        sys.exit(1)

    logger.info(f"开始打标：资产规模档位 (base_id={base_id[:8]}...)")
    result = tag_clients(client, base_id, sheet_ids, dry_run=args.dry_run)
    logger.info(f"完成: {result}")


if __name__ == "__main__":
    main()
