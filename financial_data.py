"""使用akshare获取上市公司标准财务数据"""

import logging
import difflib

logger = logging.getLogger(__name__)

_akshare_available = None
_stock_name_cache = None


def _check_akshare():
    global _akshare_available
    if _akshare_available is None:
        try:
            import akshare as ak
            _akshare_available = True
        except ImportError:
            logger.warning("akshare 未安装，标准财务数据获取功能不可用")
            _akshare_available = False
    return _akshare_available


def to_yi(value) -> float | None:
    """将数值转换为亿元单位"""
    if value is None:
        return None
    try:
        v = float(value)
        return round(v / 100000000, 4)
    except (ValueError, TypeError):
        return None


def get_financial_data(stock_code: str, year: int) -> dict:
    """获取上市公司标准财务数据，自动尝试 year → year-1 → year-2"""
    if not stock_code or not stock_code.strip():
        return {}

    for try_year in [year, year - 1, year - 2]:
        result = _get_financial_data_for_year(stock_code, try_year)
        if result:
            logger.info(f"{stock_code} {try_year}年财务数据获取成功: {len(result)}个字段")
            return result
        logger.info(f"{stock_code} {try_year}年财务数据为空")
    logger.warning(f"{stock_code} 在 [{year}, {year-1}, {year-2}] 均无财务数据")
    return {}


def _get_financial_data_for_year(stock_code: str, year: int) -> dict:
    """获取指定年份的财务数据

    akshare返回的DataFrame结构：行=报告期，列=科目。
    需要找到报告日=YYYY1231的行，然后读取对应科目。
    """
    if not _check_akshare():
        return {}

    import akshare as ak

    result = {}
    symbol = stock_code.replace(".SH", "").replace(".SZ", "").replace(".BJ", "")
    target_date = f"{year}1231"

    # 资产负债表
    try:
        bs = ak.stock_financial_report_sina(stock=symbol, symbol="资产负债表")
        if bs is not None and not bs.empty:
            # 找到年报行（报告日=YYYY1231）
            row = bs[bs["报告日"] == target_date]
            if not row.empty:
                row = row.iloc[0]
                if "资产总计" in bs.columns:
                    result["资产规模（亿元）"] = to_yi(row["资产总计"])
                if "负债合计" in bs.columns:
                    result["负债规模（亿元）"] = to_yi(row["负债合计"])
                if "归属于母公司股东的权益" in bs.columns:
                    result["股东权益合计（亿元）"] = to_yi(row["归属于母公司股东的权益"])
                elif "股东权益合计" in bs.columns:
                    result["股东权益合计（亿元）"] = to_yi(row["股东权益合计"])
                if "发放贷款及垫款" in bs.columns:
                    result["贷款总额（亿元）"] = to_yi(row["发放贷款及垫款"])
                if "客户存款(吸收存款)" in bs.columns:
                    result["存款总额（亿元）"] = to_yi(row["客户存款(吸收存款)"])
            else:
                logger.debug(f"未找到{target_date}的资产负债表行")
    except Exception as e:
        logger.warning(f"获取资产负债表失败: {e}")

    # 利润表
    try:
        pl = ak.stock_financial_report_sina(stock=symbol, symbol="利润表")
        if pl is not None and not pl.empty:
            row = pl[pl["报告日"] == target_date]
            if not row.empty:
                row = row.iloc[0]
                if "营业收入" in pl.columns:
                    result["营业收入（亿元）"] = to_yi(row["营业收入"])
                if "归属于母公司股东的净利润" in pl.columns:
                    result["归母净利润（亿元）"] = to_yi(row["归属于母公司股东的净利润"])
                elif "净利润" in pl.columns and "归母净利润（亿元）" not in result:
                    result["归母净利润（亿元）"] = to_yi(row["净利润"])
            else:
                logger.debug(f"未找到{target_date}的利润表行")
    except Exception as e:
        logger.warning(f"获取利润表失败: {e}")

    return result


def auto_match_stock_codes(client_names: list[str]) -> dict[str, str]:
    """自动将客户名称匹配到A股股票代码

    优先精确匹配，否则限制行业范围后做模糊匹配。
    银行/证券/保险类客户要求高匹配度(>=0.95)，防止误配。
    """
    global _stock_name_cache

    if not _check_akshare():
        logger.error("akshare不可用，无法自动匹配")
        return {}

    if _stock_name_cache is None:
        import akshare as ak
        try:
            stock_info = ak.stock_info_a_code_name()
            _stock_name_cache = []
            for _, row in stock_info.iterrows():
                code = str(row["code"])
                name = str(row["name"]).strip()
                symbol = f"{code}.SH" if code.startswith("6") else f"{code}.SZ" if code.startswith(("0", "3")) else f"{code}.BJ"
                _stock_name_cache.append((name, symbol))
            logger.info(f"A股股票名称缓存加载完成: {len(_stock_name_cache)} 只")
        except Exception as e:
            logger.error(f"加载A股股票列表失败: {e}")
            return {}

    stock_names = _stock_name_cache
    if not stock_names:
        return {}

    fin_keywords = ["银行", "证券", "保险", "信托"]
    result = {}
    unmatched = []

    for client_name in client_names:
        if not client_name or client_name.startswith("#"):
            continue

        # 精确匹配
        exact = [(sn, s) for sn, s in stock_names if sn == client_name]
        if exact:
            result[client_name] = exact[0][1]
            logger.info(f"'{client_name}' → 精确匹配 {exact[0][1]}")
            continue

        # 判断客户行业，限制候选范围
        client_kws = [kw for kw in fin_keywords if kw in client_name]
        if client_kws:
            candidates = [(sn, s) for sn, s in stock_names if any(kw in sn for kw in client_kws)]
        else:
            candidates = stock_names

        best_ratio, best_match = 0, None
        for stock_name, symbol in candidates:
            if client_name in stock_name or stock_name in client_name:
                r = len(min(client_name, stock_name, key=len)) / max(len(client_name), len(stock_name))
            else:
                r = difflib.SequenceMatcher(None, client_name, stock_name).ratio()
            if r > best_ratio:
                best_ratio, best_match = r, (stock_name, symbol)

        # 银行类要求95%+相似度，其他85%+
        min_threshold = 0.95 if any(kw in client_name for kw in ["银行", "证券", "保险"]) else 0.85
        if best_match and best_ratio >= min_threshold:
            result[client_name] = best_match[1]
            logger.info(f"'{client_name}' → '{best_match[0]}' ({best_match[1]}) sim={best_ratio:.2f}")
        else:
            unmatched.append(client_name)

    if unmatched:
        logger.warning(f"以下客户未能自动匹配到股票代码，请手动补充:")
        for n in unmatched:
            logger.warning(f"  - {n}")
    return result


def get_employee_count(stock_code: str, year: int) -> int | None:
    """获取员工总数"""
    if not _check_akshare():
        return None
    import akshare as ak
    try:
        symbol = stock_code.replace(".SH", "").replace(".SZ", "").replace(".BJ", "")
        emp = ak.stock_employees_info(symbol=symbol)
        if emp is not None and not emp.empty:
            for _, row in emp.iterrows():
                if str(year) in str(row.iloc[0]):
                    try:
                        return int(float(row.iloc[1]))
                    except (ValueError, TypeError):
                        pass
        return None
    except Exception as e:
        logger.warning(f"获取员工总数失败: {e}")
        return None
