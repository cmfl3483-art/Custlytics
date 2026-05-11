#!/usr/bin/env python3
"""钉钉AI表格年报数据自动填充工具 - 主入口

根据客户名称，从网上查询最近一份年报，自动填充钉钉AI表格中的财务数据。

使用方法:
    python main.py                    # 正常执行（读取钉钉→处理→写入钉钉）
    python main.py --dry-run          # 仅读取和分析，不写入钉钉
    python main.py --single 601398    # 仅处理单个股票代码（测试用）
    python main.py --help             # 查看帮助
"""

import os
import sys
import csv
import json
import re
import argparse
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional

import yaml

from dingtalk_api import DingTalkClient
from financial_data import get_financial_data, auto_match_stock_codes
from annual_report import find_latest_annual_report
from llm_extractor import extract_special_fields

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")


def load_config(config_path: str = "config.yaml") -> dict:
    """加载配置文件"""
    with open(config_path, "r", encoding="utf-8") as f:
        config = yaml.safe_load(f)
    logger.info(f"配置文件加载成功: {config_path}")
    return config


def resolve_dingtalk_config(config: dict, profile_name: str | None = None) -> dict:
    """从config加载钉钉配置，按profile解析所有参数

    Args:
        config: 完整config dict
        profile_name: profile名称，None则使用 active_profile

    Returns:
        dict with keys: app_key, app_secret, operator_phone,
                        base_id, scale_sheet_id, client_info_sheet_id,
                        sheet_ids (dict for tag_clients), tag_asset_scale_id
    """
    dt = config.get("dingtalk", {})
    profile_name = profile_name or dt.get("active_profile", "")

    profiles = dt.get("profiles", {})
    if profile_name and profile_name in profiles:
        base_id = profiles[profile_name].get("base_id", dt.get("base_id", ""))
    else:
        base_id = dt.get("base_id", "")

    scale_sheet_id = dt.get("scale_sheet_id", dt.get("sheet_id_or_name", "EItajai"))
    client_info_sheet_id = dt.get("client_info_sheet_id", dt.get("client_sheet_id", "twZzETT"))

    sheet_ids = {
        "scale_sheet_id": scale_sheet_id,
        "client_info_sheet_id": client_info_sheet_id,
        "client_profile_sheet_id": dt.get("client_profile_sheet_id", "hERWDMS"),
        "tag_library_sheet_id": dt.get("tag_library_sheet_id", "OnAMzYA"),
        "tag_asset_scale_id": dt.get("tag_asset_scale_id", "Tvr44K9mtQ"),
    }

    return {
        "app_key": dt.get("app_key", ""),
        "app_secret": dt.get("app_secret", ""),
        "operator_phone": dt.get("operator_phone", ""),
        "base_id": base_id,
        "scale_sheet_id": scale_sheet_id,
        "client_info_sheet_id": client_info_sheet_id,
        "sheet_ids": sheet_ids,
    }


def load_client_mapping(mapping_file: str) -> dict[str, str]:
    """加载客户名称到股票代码的映射表

    股票代码列为空时，后续会用自动匹配补充。

    Returns:
        {客户名称: 股票代码或None}
    """
    mapping = {}
    try:
        with open(mapping_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = row.get("客户名称", "").strip()
                code = row.get("股票代码", "").strip()
                if name and not name.startswith("#"):
                    mapping[name] = code if code else None
    except FileNotFoundError:
        logger.warning(f"映射文件 {mapping_file} 不存在，将仅从钉钉获取客户列表")
        return mapping

    # 统计已有/未填代码的数量
    has_code = sum(1 for v in mapping.values() if v)
    no_code = sum(1 for v in mapping.values() if not v)
    logger.info(f"客户映射表加载完成: {len(mapping)} 个客户 (已填写代码: {has_code}, 待自动匹配: {no_code})")
    return mapping


def get_latest_report_year() -> int:
    """获取最新的完整年报年份

    年报覆盖的是上一完整财年（如2025年报在2026年发布）。
    当前2026年5月，最新完整年报是2025年。
    """
    return datetime.now().year - 1


def calculate_rank_and_tier(data_list: list[dict], field: str = "资产规模（亿元）") -> dict:
    """根据资产规模计算排名和梯队

    Args:
        data_list: 所有客户的数据列表
        field: 排序字段名

    Returns:
        {客户名称: {"排名": int, "梯队": str}}
        梯队划分：前3名→第一梯队，4-10名→第二梯队，其余→第三梯队
    """
    # 过滤出有数据的客户
    valid = [(d.get("客户名称", ""), d.get(field)) for d in data_list]
    valid = [(name, val) for name, val in valid if val is not None]

    # 按资产规模降序排列
    valid.sort(key=lambda x: x[1] if x[1] else 0, reverse=True)

    result = {}
    for idx, (name, val) in enumerate(valid):
        rank = idx + 1
        if rank <= 3:
            tier = "第一梯队"
        elif rank <= 10:
            tier = "第二梯队"
        else:
            tier = "第三梯队"
        result[name] = {"排名": rank, "梯队": tier}

    return result


def process_client(
    client_name: str,
    stock_code: str,
    config: dict,
    report_year: int,
    pdf_cache_dir: str,
) -> dict:
    """处理单个客户：获取所有数据

    Args:
        client_name: 客户名称
        stock_code: 股票代码
        config: 全局配置
        report_year: 年报年份
        pdf_cache_dir: PDF缓存目录

    Returns:
        填充好的字段数据 dict
    """
    logger.info(f"{'='*50}")
    logger.info(f"开始处理: {client_name} ({stock_code})")
    logger.info(f"{'='*50}")

    result = {
        "关联客户": client_name,
        "年份": report_year,
    }

    # Step 1: 获取标准财务数据（akshare）
    has_stock_code = bool(stock_code and stock_code.strip())
    logger.info(f"[1/3] 获取标准财务数据...")
    financial = get_financial_data(stock_code, report_year)
    result.update(financial)
    has_financial_data = bool(financial)

    # Step 2: 下载年报PDF并提取文本
    logger.info(f"[2/3] 下载年报PDF并提取文本...")
    pdf_path, pdf_text, actual_year = find_latest_annual_report(
        stock_code, report_year, pdf_cache_dir,
        client_name=client_name if not has_stock_code else None,
    )

    # LLM提取结果，初始化为空dict
    special_fields = {}

    if pdf_text:
        # 更新年份为实际获取到的年报年份
        if actual_year:
            result["年份"] = actual_year
        logger.info(f"年报文本提取完成 (年份={actual_year}, {len(pdf_text)} 字符)")

        # Step 3: 用LLM提取特殊字段
        # 非A股公司（无akshare数据）时让LLM同时提取标准财务字段
        logger.info(f"[3/3] LLM提取特殊字段{' + 标准财务字段' if not has_financial_data else ''}...")
        api_key = config.get("claude", {}).get("api_key", "")
        model = config.get("claude", {}).get("model", "claude-sonnet-4-20250514")
        special_fields = extract_special_fields(
            pdf_text, api_key, model,
            extract_standard=not has_financial_data,
        )

        # 将LLM提取的字段映射到标准字段名（LLM返回的key可能不带单位后缀）
        llm_key_to_std = {
            "净息差": "净息差",
            "贷款总额": "贷款总额（亿元）",
            "存款总额": "存款总额（亿元）",
            "总体IT投入金额": "总体IT投入金额（亿元）",
            "互联网相关系统IT投入金额": "互联网相关系统IT投入金额（亿元）",
            "IT外采金额占IT投入金额占比": "IT外采金额占IT投入金额占比",
            "金融科技正式员工": "金融科技类正式员工",
            "金融科技外包人数": "金融科技类外包人数",
            "全行员工总数": "全行员工总数",
            "人均净利润": "人均净利润",
        }
        # 非A股公司：LLM还提取标准财务字段
        llm_std_mapping = {
            "资产规模": "资产规模（亿元）",
            "负债规模": "负债规模（亿元）",
            "股东权益合计": "股东权益合计（亿元）",
            "营业收入": "营业收入（亿元）",
            "归母净利润": "归母净利润（亿元）",
        }
        if not has_financial_data:
            llm_key_to_std.update(llm_std_mapping)

        for llm_key, std_key in llm_key_to_std.items():
            if llm_key in special_fields and special_fields[llm_key] is not None:
                val = special_fields[llm_key]
                # 清洗：去除百分号等非数字字符（百分比字符串转浮点）
                if isinstance(val, str):
                    val = val.strip().replace("%", "").replace(" ", "")
                    try:
                        val = float(val)
                    except ValueError:
                        logger.warning(f"LLM返回的 {llm_key} 无法转为数值: {special_fields[llm_key]}")
                        val = None
                # 仅在标准字段尚未填充时使用LLM结果
                if val is not None and (std_key not in result or result.get(std_key) is None):
                    result[std_key] = val
    else:
        logger.warning(f"年报PDF获取失败，跳过LLM提取")

    # 补充全行员工总数：优先用LLM结果，否则从文本正则提取
    if "全行员工总数" not in result or result.get("全行员工总数") is None:
        emp = None
        if "全行员工总数" in special_fields and special_fields["全行员工总数"] is not None:
            emp = special_fields["全行员工总数"]
        elif pdf_text:
            # 直接从文本中正则提取
            patterns = [
                r'在职员工的数量合计\s*([\d,]+)',
                r'员工总数[：:]?\s*([\d,]+)',
                r'母公司在职员工的数量\s*([\d,]+)',
                r'在册员工总数[：:]?\s*([\d,]+)',
                r'全行员工[总计]?[：:]?\s*([\d,]+)',
            ]
            for pat in patterns:
                m = re.search(pat, pdf_text)
                if m:
                    try:
                        emp = int(m.group(1).replace(',', ''))
                        break
                    except ValueError:
                        pass
        if emp:
            result["全行员工总数"] = emp

    # 补充金融科技正式员工：LLM结果或从文本提取"技术人员"数量
    if "金融科技类正式员工" not in result or result.get("金融科技类正式员工") is None:
        tech_emp = None
        if "金融科技正式员工" in special_fields and special_fields["金融科技正式员工"] is not None:
            tech_emp = special_fields["金融科技正式员工"]
        elif pdf_text:
            m = re.search(r'技术人员\s+([\d,]+)', pdf_text)
            if m:
                try:
                    tech_emp = int(m.group(1).replace(',', ''))
                except ValueError:
                    pass
        if tech_emp:
            result["金融科技类正式员工"] = tech_emp

    # 补充金融科技外包人数
    if "金融科技类外包人数" not in result or result.get("金融科技类外包人数") is None:
        outsource_emp = None
        if "金融科技外包人数" in special_fields and special_fields["金融科技外包人数"] is not None:
            outsource_emp = special_fields["金融科技外包人数"]
        elif pdf_text:
            m = re.search(r'服务外包人员\s*([\d,]+)', pdf_text)
            if m:
                try:
                    outsource_emp = int(m.group(1).replace(',', ''))
                except ValueError:
                    pass
        if outsource_emp:
            result["金融科技类外包人数"] = outsource_emp

    # Step 4: 计算衍生字段
    # IT投入营收占比
    it_amount = result.get("总体IT投入金额（亿元）")
    revenue = result.get("营业收入（亿元）")
    if it_amount is not None and revenue and revenue > 0:
        result["IT投入营收占比"] = round(it_amount / revenue * 100, 2)

    # 人均净利润
    net_profit = result.get("归母净利润（亿元）")
    total_emp = result.get("全行员工总数")
    if net_profit is not None and total_emp and total_emp > 0:
        # 净利润亿元→万元，除以人数→万元/人
        result["人均净利润（万元）"] = round(net_profit * 10000 / total_emp, 2)

    # 科技外包人数比例
    tech_outsource = result.get("金融科技类外包人数")
    if tech_outsource is not None and total_emp and total_emp > 0:
        result["科技外包人数比例"] = round(tech_outsource / total_emp * 100, 2)

    # 金融科技类人数占比
    tech_staff = result.get("金融科技类正式员工")
    if tech_staff is not None and total_emp and total_emp > 0:
        result["金融科技类人数占比"] = round(tech_staff / total_emp * 100, 2)

    logger.info(f"{client_name} 处理完成: 共获取 {sum(1 for v in result.values() if v is not None)} 个字段")
    return result


def build_dingtalk_update_data(
    dingtalk_records: list,
    client_data_map: dict,
    field_name_map: dict,
    linked_name_map: dict = None,
    name_redirects: dict = None,
) -> list:
    """构建钉钉API需要的更新数据

    Args:
        dingtalk_records: 从钉钉读取的原始记录
        client_data_map: {客户名称: 处理结果dict}
        field_name_map: {标准字段名: 钉钉表格中的字段名}
        linked_name_map: {链接记录ID: 客户名称}（用于解析关联客户）

    Returns:
        [{"id": recordId, "fields": {钉钉字段名: 值}}, ...]
    """
    updates = []
    name_redirects = name_redirects or {}
    for record in dingtalk_records:
        fields = record.get("fields", {})
        record_id = record.get("id")

        if not record_id:
            continue

        # 获取客户名称（从关联客户链接记录解析）
        client_name = None
        link_val = fields.get("关联客户", {})
        if isinstance(link_val, dict) and linked_name_map:
            for lid in link_val.get("linkedRecordIds", []):
                if lid in linked_name_map:
                    client_name = linked_name_map[lid]
                    break

        if not client_name or client_name not in client_data_map:
            # 检查名称重定向（如客户在钉钉中的名称与映射表不同）
            if client_name in name_redirects:
                client_name = name_redirects[client_name]
            if not client_name or client_name not in client_data_map:
                logger.debug(f"跳过记录 {record_id}: 客户 '{client_name}' 未在映射表中")
                continue

        data = client_data_map[client_name]

        # 构建更新字段（跳过关联客户等链接字段）
        update_fields = {}
        for std_name, value in data.items():
            if value is None:
                continue
            # 跳过关联客户字段（它是链接记录，已存在）
            if std_name == "关联客户":
                continue
            # 映射字段名到钉钉实际字段名
            ding_field_name = field_name_map.get(std_name, std_name)
            # 年份统一加"年"后缀（钉钉现有数据格式）
            if std_name == "年份":
                update_fields[ding_field_name] = f"{value}年"
            else:
                update_fields[ding_field_name] = value

        if update_fields:
            updates.append({"id": record_id, "fields": update_fields})

    logger.info(f"构建钉钉更新数据完成: {len(updates)} 条待更新")
    return updates


def main():
    parser = argparse.ArgumentParser(
        description="钉钉AI表格年报数据自动填充工具"
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="配置文件路径 (默认: config.yaml)",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="干运行模式：只读取和分析，不写入钉钉",
    )
    parser.add_argument(
        "--single",
        type=str,
        help="仅处理单个客户（测试用），可指定股票代码或客户名称",
    )
    parser.add_argument(
        "--year",
        type=int,
        default=None,
        help="指定年报年份 (默认自动检测最新年份)",
    )
    parser.add_argument(
        "--mapping",
        type=str,
        default=None,
        help="客户映射表路径 (默认使用config中的配置)",
    )
    parser.add_argument(
        "--profile",
        type=str,
        default=None,
        help="钉钉表格配置名称（如 prod, copy），覆盖 config 中的 active_profile",
    )
    args = parser.parse_args()

    # 加载配置
    config = load_config(args.config)

    # 日志级别
    log_level = config.get("log_level", "INFO")
    logging.getLogger().setLevel(getattr(logging, log_level))

    # 年报年份
    report_year = args.year or get_latest_report_year()
    logger.info(f"目标年报年份: {report_year}年")

    # 客户映射表
    mapping_file = args.mapping or config.get("client_mapping_file", "clients.csv")
    client_mapping = load_client_mapping(mapping_file)

    # 钉钉配置（支持 profile 切换）
    dt_resolved = resolve_dingtalk_config(config, args.profile)
    app_key = dt_resolved["app_key"]
    app_secret = dt_resolved["app_secret"]
    operator_phone = dt_resolved["operator_phone"]
    base_id = dt_resolved["base_id"]
    sheet_id = dt_resolved["scale_sheet_id"]
    client_info_sheet_id = dt_resolved["client_info_sheet_id"]
    sheet_ids_for_tag = dt_resolved["sheet_ids"]

    # 检查钉钉配置
    has_dingtalk = bool(app_key and app_secret and base_id) and \
                   app_key != "your_app_key"

    pdf_cache_dir = config.get("pdf_cache_dir", "pdf_cache")
    Path(pdf_cache_dir).mkdir(parents=True, exist_ok=True)

    # 从钉钉读取客户列表
    dingtalk_records = []
    dingtalk_client_names = []
    linked_name_map = {}
    if has_dingtalk:
        logger.info("正在从钉钉AI表格读取记录...")
        try:
            client = DingTalkClient(app_key, app_secret, operator_phone)
            dingtalk_records = client.list_records(base_id, sheet_id)
            logger.info(f"钉钉读取到 {len(dingtalk_records)} 条记录")

            # 收集关联客户链接ID，从客户信息表解析名称
            linked_ids = set()
            for record in dingtalk_records:
                fields = record.get("fields", {})
                link_val = fields.get("关联客户", {})
                if isinstance(link_val, dict):
                    linked_ids.update(link_val.get("linkedRecordIds", []))

            if linked_ids:
                linked_name_map = client.resolve_linked_names(base_id, client_info_sheet_id, linked_ids)
                logger.info(f"解析到 {len(linked_name_map)} 个客户名称")

            # 从钉钉记录中提取客户名称
            for record in dingtalk_records:
                fields = record.get("fields", {})
                link_val = fields.get("关联客户", {})
                client_name = None
                if isinstance(link_val, dict):
                    for lid in link_val.get("linkedRecordIds", []):
                        if lid in linked_name_map:
                            client_name = linked_name_map[lid]
                            break
                if client_name:
                    dingtalk_client_names.append(client_name)
                    if client_name not in client_mapping:
                        client_mapping[str(client_name)] = None

            # 获取字段定义（用于后续映射）
            fields_def = client.get_fields(base_id, sheet_id)
            dingtalk_field_names = [f.get("name", "") for f in fields_def]
            logger.info(f"钉钉表格字段: {dingtalk_field_names}")
        except Exception as e:
            logger.error(f"读取钉钉AI表格失败: {e}")
            if not args.dry_run:
                logger.warning("将使用映射表中的客户列表继续处理（仅分析模式）")
            dingtalk_records = []
    else:
        logger.warning("钉钉配置不完整，将使用映射表中的客户列表（仅分析模式）")
        logger.warning("请配置 config.yaml 中的 dingtalk 部分以启用钉钉读写")

    # 自动匹配未填写股票代码的客户
    names_to_auto_match = [
        name for name, code in client_mapping.items()
        if not code
    ]

    if names_to_auto_match:
        logger.info(f"正在自动匹配 {len(names_to_auto_match)} 个客户的股票代码...")
        auto_matched = auto_match_stock_codes(names_to_auto_match)
        for name, code in auto_matched.items():
            client_mapping[name] = code

        still_unmatched = [n for n in names_to_auto_match if not client_mapping.get(n)]
        if still_unmatched:
            logger.warning(f"仍有 {len(still_unmatched)} 个客户未能匹配到股票代码:")
            for n in still_unmatched:
                logger.warning(f"  - {n}")
            if still_unmatched:
                logger.info(f"无股票代码的客户将使用名称搜索PDF（手动放置到缓存目录）")

    if not client_mapping:
        logger.error("没有需要处理的客户。请在 clients.csv 中填写客户名称，"
                     "或确保钉钉AI表格中有数据。")
        sys.exit(1)

    # 确定要处理的客户列表（包含有代码和无代码的客户）
    client_names = list(client_mapping.keys())
    # 如果在钉钉中读取到了记录，按钉钉中的顺序处理
    if dingtalk_client_names:
        ordered = [n for n in dingtalk_client_names if n in client_names]
        if ordered:
            client_names = ordered

    logger.info(f"待处理客户: {len(client_names)} 个")

    # 如果指定了单个股票或客户名，过滤
    if args.single:
        logger.info(f"单实体测试模式: {args.single}")
        filtered = {
            name: code for name, code in client_mapping.items()
            if (code and args.single in code) or args.single in name
        }
        client_names = list(filtered.keys())
        if not client_names:
            logger.error(f"未找到匹配 '{args.single}' 的客户")
            sys.exit(1)
        logger.info(f"过滤后待处理客户: {client_names}")

    # 逐个处理客户
    all_results = {}
    for i, name in enumerate(client_names, 1):
        stock_code = client_mapping[name] or ""
        logger.info(f"\n处理进度 [{i}/{len(client_names)}]")
        try:
            data = process_client(name, stock_code, config, report_year, pdf_cache_dir)
            all_results[name] = data
        except Exception as e:
            logger.error(f"处理 {name}({stock_code}) 时出错: {e}", exc_info=True)
            all_results[name] = {"关联客户": name, "年份": report_year}

    # 计算排名和梯队
    all_data_list = list(all_results.values())
    rank_info = calculate_rank_and_tier(all_data_list)
    for name in all_results:
        if name in rank_info:
            all_results[name]["所属梯队排名-资产规模"] = rank_info[name]["梯队"]

    # 输出处理报告
    logger.info("\n" + "=" * 60)
    logger.info("处理完成！结果汇总：")
    success_count = 0
    for name, data in all_results.items():
        filled = sum(1 for k, v in data.items() if v is not None and k not in ["关联客户", "年份"])
        logger.info(f"  {name}: {filled} 个字段已填充")
        if filled > 0:
            success_count += 1
    logger.info(f"成功处理: {success_count}/{len(client_names)}")
    logger.info("=" * 60)

    # 保存结果到本地JSON（备份）
    output_path = f"output_{report_year}.json"
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    logger.info(f"结果已保存到: {output_path}")

    # 写入钉钉AI表格
    if has_dingtalk and not args.dry_run and dingtalk_records:
        logger.info("正在写入钉钉AI表格...")
        try:
            # 字段名映射（标准字段名 → 钉钉表格字段名）
            # 当钉钉字段名与代码内字段名不一致时在此映射
            field_name_map = {
                "关联客户": "关联客户",
                "年份": "年份",
                "资产规模（亿元）": "资产规模（亿元）",
                "负债规模（亿元）": "负债规模（亿元）",
                "股东权益合计（亿元）": "股东权益合计（亿元）",
                "贷款总额（亿元）": "贷款总额（亿元）",
                "存款总额（亿元）": "存款总额（亿元）",
                "营业收入（亿元）": "营业收入（亿元）",
                "归母净利润（亿元）": "归母净利润（亿元）",
                "所属梯队排名-资产规模": "所属梯队排名-资产规模",
                "净息差": "净息差(年化)",
                "总体IT投入金额（亿元）": "总体IT投入金额（亿元）",
                "互联网相关系统IT投入金额（亿元）": "互联网相关系统IT投入金额（亿元）",
                "IT投入营收占比": "IT投入营收占比",
                "IT外采金额占IT投入金额占比": "IT外采金融占IT投入金额占比",
                "金融科技类正式员工": "金融科技类正式员工",
                "金融科技类外包人数": "金融科技类外包人数",
                "科技外包人数比例": "科技外包人数比例",
                "金融科技类人数占比": "金融科技类人数占比",
                "全行员工总数": "全行员工总数",
                "人均净利润（万元）": "人均净利润（万元）",
                "人均净利润": "人均净利润（万元）",  # LLM返回的不带单位后缀
            }

            # 名称重定向：钉钉中的旧名称 → CSV中的新名称
            name_redirects = {
                "广发开发中心": "广发银行",
            }

            updates = build_dingtalk_update_data(
                dingtalk_records, all_results, field_name_map, linked_name_map,
                name_redirects=name_redirects,
            )

            if updates:
                result = client.update_records(base_id, sheet_id, updates)
                logger.info(f"钉钉写入完成: {result}")
            else:
                logger.info("没有需要更新的数据")

        except Exception as e:
            logger.error(f"写入钉钉AI表格失败: {e}")
    elif args.dry_run:
        logger.info("干运行模式：未写入钉钉")
    else:
        logger.info("钉钉未配置或无记录数据，跳过写入")

    # 最后执行资产规模档位打标（基于刚更新的规模信息数据）
    if has_dingtalk and not args.dry_run and dingtalk_records:
        try:
            logger.info("正在更新资产规模档位标签...")
            from tag_asset_scale import tag_clients
            tag_result = tag_clients(client, base_id, sheet_ids_for_tag)
            logger.info(f"资产规模档位打标完成: {tag_result}")
        except Exception as e:
            logger.warning(f"资产规模档位打标失败（不影响主流程）: {e}")

    logger.info("全部完成！")


if __name__ == "__main__":
    main()
