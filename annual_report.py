"""年报PDF下载与文本提取

从巨潮资讯网(cninfo.com.cn)搜索并下载上市公司年报PDF。
"""

import logging
import re
from pathlib import Path

import requests

logger = logging.getLogger(__name__)

# 巨潮资讯网接口
CNINFO_SEARCH_URL = "http://www.cninfo.com.cn/new/fulltextSearch/full"
CNINFO_PDF_BASE = "http://static.cninfo.com.cn"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/120.0.0.0 Safari/537.36",
    "Referer": "http://www.cninfo.com.cn/",
}


def search_annual_reports(stock_symbol: str, year: int) -> list[dict]:
    """从巨潮资讯网搜索指定股票的年报

    YYYY年的年报通常在 YYYY+1 年1~4月发布，搜索范围覆盖到 YYYY+1 年。
    使用股票代码+"年度报告"作为搜索关键词以精确定位。

    Args:
        stock_symbol: 纯股票代码，如 "600000"
        year: 财报年份，如 2024（搜索2025年初发布的2024年报）

    Returns:
        年报信息列表，按发布日期降序
    """
    start_date = f"{year}-01-01"
    end_date = f"{year + 1}-06-30"

    try:
        resp = requests.get(
            CNINFO_SEARCH_URL,
            params={
                "searchkey": f"{stock_symbol} 年度报告",
                "sdate": start_date,
                "edate": end_date,
                "isfulltext": "false",
                "sortName": "pubdate",
                "sortType": "desc",
                "pageNum": 1,
                "pageSize": 10,
            },
            headers=HEADERS,
            timeout=15,
        )
        resp.encoding = "utf-8"
        data = resp.json()
    except Exception as e:
        logger.warning(f"搜索年报失败: {e}")
        return []

    reports = []
    try:
        announcements = data.get("announcements", [])
        for item in announcements:
            title = item.get("announcementTitle", "")
            # 移除HTML标签
            clean_title = re.sub(r"<[^>]+>", "", title)
            # 过滤：必须包含"年度报告"，排除"摘要""半年度""季度""英文""H股"
            if (re.search(r"年度报告", clean_title)
                    and "摘要" not in clean_title
                    and "半年度" not in clean_title
                    and "季度" not in clean_title
                    and "英文" not in clean_title
                    and "H股" not in clean_title):
                adj_url = item.get("adjunctUrl", "")
                if adj_url:
                    pdf_url = f"{CNINFO_PDF_BASE}/{adj_url}"
                else:
                    pdf_url = None
                pub_date = item.get("announcementTime", 0)
                reports.append({
                    "title": clean_title,
                    "pdf_url": pdf_url,
                    "publish_date": pub_date,
                })
    except Exception as e:
        logger.warning(f"解析搜索结果失败: {e}")

    reports.sort(key=lambda x: x.get("publish_date", 0), reverse=True)
    logger.info(f"查询到 {len(reports)} 份年报")
    for r in reports[:3]:
        logger.info(f"  {r['title']}")
    return reports


def download_pdf(pdf_url: str, save_path: str | Path, timeout: int = 60) -> bool:
    """下载PDF文件"""
    save_path = Path(save_path)
    save_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        resp = requests.get(pdf_url, headers=HEADERS, timeout=timeout, stream=True)
        resp.raise_for_status()

        with open(save_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)

        size_mb = save_path.stat().st_size / 1024 / 1024
        logger.info(f"PDF下载成功: {save_path.name} ({size_mb:.1f}MB)")
        return True
    except requests.exceptions.RequestException as e:
        logger.error(f"PDF下载失败: {e}")
        return False


def extract_text_from_pdf(pdf_path: str | Path, force_ocr: bool = False) -> str:
    """提取PDF中的文本。优先用pdfplumber，失败时降级到OCR。"""
    import importlib

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        logger.error(f"PDF文件不存在: {pdf_path}")
        return ""

    # Phase 1: pdfplumber提取（文本型PDF）
    if not force_ocr:
        pdfplumber_available = importlib.util.find_spec("pdfplumber") is not None
        if pdfplumber_available:
            import pdfplumber
            all_text = []
            try:
                with pdfplumber.open(pdf_path) as pdf:
                    total = len(pdf.pages)
                    logger.info(f"PDF共 {total} 页，开始pdfplumber提取...")
                    for i, page in enumerate(pdf.pages):
                        if i % 20 == 0:
                            logger.info(f"  进度: {i+1}/{total}")
                        text = page.extract_text()
                        if text:
                            all_text.append(f"--- 第{i+1}页 ---\n{text}\n")
                        for table in page.extract_tables() or []:
                            if table:
                                rows = [" | ".join(str(c) if c else "" for c in row) for row in table]
                                all_text.append("\n[表格]:\n" + "\n".join(rows) + "\n\n")
            except Exception as e:
                logger.error(f"pdfplumber提取失败: {e}")

            result = "\n".join(all_text)
            if len(result) > 100:
                logger.info(f"pdfplumber提取完成: {len(result)} 字符")
                return result

            logger.warning(f"pdfplumber仅提取到 {len(result)} 字符，可能是扫描版PDF")

    # Phase 2: OCR降级（扫描版PDF）
    logger.info("尝试OCR提取...")
    try:
        from pdf2image import convert_from_path, pdfinfo_from_path
        import pytesseract
    except ImportError:
        logger.error("OCR依赖未安装，请执行: pip install pytesseract pdf2image && brew install poppler tesseract tesseract-lang")
        return ""

    ocr_text = []
    try:
        info = pdfinfo_from_path(pdf_path)
        total_pages = info.get('Pages', 0)
        logger.info(f"OCR提取 {total_pages} 页（可能需要几分钟）...")

        batch_size = 10
        for batch_start in range(1, total_pages + 1, batch_size):
            batch_end = min(batch_start + batch_size - 1, total_pages)
            images = convert_from_path(pdf_path, first_page=batch_start, last_page=batch_end, dpi=200)
            for page_num, img in enumerate(images, batch_start):
                text = pytesseract.image_to_string(img, lang='chi_sim')
                if text.strip():
                    ocr_text.append(f"--- 第{page_num}页 (OCR) ---\n{text}\n")
            logger.info(f"  OCR进度: {batch_end}/{total_pages}页")
    except Exception as e:
        logger.error(f"OCR提取失败: {e}")

    result = "\n".join(ocr_text)
    logger.info(f"OCR提取完成: {len(result)} 字符")
    return result


def find_latest_annual_report(
    stock_code: str, year: int, cache_dir: str | Path,
    client_name: str | None = None,
) -> tuple[str | None, str | None, int | None]:
    """查找并下载最新年报

    按年递减尝试：year → year-1 → year-2。
    当stock_code搜索无结果时，使用client_name进行名称搜索（用于非A股公司）。

    Args:
        stock_code: 股票代码（可为空字符串）
        year: 目标年报年份
        cache_dir: 缓存目录
        client_name: 客户名称（用于非A股备选搜索）

    Returns:
        (pdf_path, pdf_text, actual_year)
    """
    cache_dir = Path(cache_dir)
    cache_dir.mkdir(parents=True, exist_ok=True)
    symbol = stock_code.replace(".SH", "").replace(".SZ", "").replace(".BJ", "") if stock_code else ""

    # Phase 1: 按股票代码搜索（A股上市公司）
    if symbol:
        for try_year in [year, year - 1, year - 2]:
            cached_path = cache_dir / f"{symbol}_{try_year}_annual_report.pdf"

            if cached_path.exists():
                logger.info(f"使用缓存PDF: {cached_path.name}")
                text = extract_text_from_pdf(cached_path)
                return str(cached_path), text, try_year

            reports = search_annual_reports(symbol, try_year)
            if reports:
                report = reports[0]
                pdf_url = report.get("pdf_url")
                if pdf_url:
                    logger.info(f"下载: {report['title']}")
                    if download_pdf(pdf_url, cached_path):
                        text = extract_text_from_pdf(cached_path)
                        return str(cached_path), text, try_year

            logger.info(f"{symbol} {try_year}年未找到年报")

    # Phase 2: 按客户名称搜索（非A股公司，用户手动放置的PDF）
    if client_name:
        logger.info(f"尝试按名称搜索: {client_name}")
        for try_year in [year, year - 1, year - 2]:
            cached_path = cache_dir / f"{client_name}_{try_year}_annual_report.pdf"

            if cached_path.exists():
                logger.info(f"使用缓存PDF（名称匹配）: {cached_path.name}")
                text = extract_text_from_pdf(cached_path)
                return str(cached_path), text, try_year

        logger.info(f"按名称搜索完成，未找到 {client_name} 的缓存PDF")

    if symbol:
        logger.warning(f"{symbol} 在 {[year, year-1, year-2]} 均无年报")
    return None, None, None
