"""LLM 提取年报中的特殊字段

调用Claude API从年报文本中提取非标准财务字段，
如IT投入金额、金融科技人员数量、净息差等。
"""

import json
import logging
import time

logger = logging.getLogger(__name__)


def extract_special_fields(
    pdf_text: str, api_key: str, model: str = "claude-sonnet-4-20250514",
    extract_standard: bool = False,
) -> dict:
    """从年报文本中提取特殊字段

    使用Claude API从年报全文中提取难以通过规则获取的数据。

    Args:
        pdf_text: 年报提取的文本内容（过长时会被截断）
        api_key: Anthropic API Key
        model: 模型名称
        extract_standard: 是否同时提取标准财务字段（用于非A股公司）

    Returns:
        dict: 包含特殊字段，extract_standard=True时还包含标准财务字段
    """
    try:
        from anthropic import Anthropic
    except ImportError:
        logger.error("anthropic SDK 未安装，无法使用LLM提取")
        return {}

    if not api_key or api_key == "your_claude_api_key":
        logger.warning("Claude API Key 未配置，跳过LLM提取")
        return {}

    # 年报全文可能很长，截取关键部分
    max_chars = 160000
    if len(pdf_text) > max_chars:
        first_part = 120000
        last_part = max_chars - first_part
        text_head = pdf_text[:first_part]
        text_tail = pdf_text[-last_part:]
        pdf_text = text_head + "\n\n...(中间省略)...\n\n" + text_tail
        logger.info(f"年报文本过长，已截取至 {len(pdf_text)} 字符（前{first_part}+后{last_part}）")

    # 基础字段（特殊字段）
    base_fields = """
1. "净息差": 也称为净利息收益率(NIM)，在年报中通常以百分比形式出现，如"净息差1.85%"
2. "贷款总额": 发放贷款及垫款总额（资产负债表科目）
3. "存款总额": 吸收存款总额（资产负债表科目）
4. "总体IT投入金额": 信息技术投入、科技投入或金融科技投入的总金额
5. "互联网相关系统IT投入金额": 专门用于互联网/移动端系统的IT投入
6. "IT外采金额占IT投入金额占比": IT外包/外部采购金额占IT总投入的比例（百分比）
7. "金融科技正式员工": 金融科技条线的正式员工数量
8. "金融科技外包人数": 金融科技相关的外包/第三方员工数量
9. "全行员工总数": 报告期末全行在册员工总数
10. "人均净利润": 人均净利润（万元）"""

    # 标准财务字段（当akshare不可用时由LLM提取）
    standard_fields = """
11. "资产规模": 资产总计（资产负债表科目）
12. "负债规模": 负债合计（资产负债表科目）
13. "股东权益合计": 归属于母公司股东的权益或股东权益合计
14. "营业收入": 营业收入（利润表科目）
15. "归母净利润": 归属于母公司股东的净利润（利润表科目）"""

    extract_desc = base_fields
    json_fields = """    "净息差": null,
    "贷款总额": null,
    "存款总额": null,
    "总体IT投入金额": null,
    "互联网相关系统IT投入金额": null,
    "IT外采金额占IT投入金额占比": null,
    "金融科技正式员工": null,
    "金融科技外包人数": null,
    "全行员工总数": null,
    "人均净利润": null"""

    if extract_standard:
        extract_desc += standard_fields
        json_fields += """,
    "资产规模": null,
    "负债规模": null,
    "股东权益合计": null,
    "营业收入": null,
    "归母净利润": null"""

    prompt = f"""你是一位金融数据分析专家。以下是某家中国银行（或金融机构）最新年报的文本内容。
请从年报文本中提取以下信息，以JSON格式返回。如果某个字段在文本中找不到，请返回 null，不要猜测。

提取字段说明：
{extract_desc}

请特别注意：
- 净息差通常在"财务摘要""主要会计数据""管理层讨论与分析"等章节
- IT投入可能在"信息技术""金融科技""数字化转型""科技建设"等章节
- 员工数据通常在"公司治理""员工情况""人力资源"等章节
- 如果搜索到多个年份的数据，请取最新完整年度的数据
- 金额单位请统一转换为"亿元"（如果是万元，请除以10000）
- 如果文本中提到的IT投入是"科技投入"，也一并计入
- 资产规模、营业收入等标准财务字段通常在"财务摘要""主要会计数据"章节

年报文本：
{pdf_text}

请严格按以下JSON格式返回（只返回JSON，不要其他说明）：
{{{{
{json_fields}
}}}}
"""

    try:
        client = Anthropic(api_key=api_key)
        logger.info(f"调用 {model} 提取年报特殊字段...")

        start_time = time.time()
        response = client.messages.create(
            model=model,
            max_tokens=4096,
            system="你是一位专业的金融数据提取助手。请严格按照要求从年报文本中提取数据，只返回JSON格式，不要添加任何额外内容。",
            messages=[{"role": "user", "content": prompt}],
        )
        elapsed = time.time() - start_time
        logger.info(f"LLM提取完成，耗时 {elapsed:.1f}秒")

        # 处理可能包含ThinkingBlock的响应（extended thinking模式）
        text_content = None
        for block in response.content:
            if hasattr(block, 'text'):
                text_content = block.text
                break

        if text_content is None:
            # 尝试从ThinkingBlock中提取文本内容
            for block in response.content:
                if hasattr(block, 'thinking'):
                    text_content = block.thinking
                    logger.info("从ThinkingBlock中提取文本")
                    break

        if text_content is None:
            logger.error(f"LLM响应中没有文本块: {[type(b).__name__ for b in response.content]}")
            return {}

        content = text_content

        # 解析JSON（模型可能会在```json ```中包裹）
        content = content.strip()
        if content.startswith("```json"):
            content = content[7:]
        if content.startswith("```"):
            content = content[3:]
        if content.endswith("```"):
            content = content[:-3]
        content = content.strip()

        result = json.loads(content)
        logger.info(f"LLM提取结果: {json.dumps(result, ensure_ascii=False)}")
        return result

    except json.JSONDecodeError as e:
        logger.error(f"LLM返回结果解析JSON失败: {e}\n原始内容: {content[:200]}")
        return {}
    except Exception as e:
        logger.error(f"LLM提取失败: {e}")
        return {}
