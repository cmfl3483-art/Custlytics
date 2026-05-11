"""钉钉多维表(Notables) API 封装"""

import requests
import time
import logging

logger = logging.getLogger(__name__)

DINGTALK_BASE = "https://api.dingtalk.com"
OAPI_BASE = "https://oapi.dingtalk.com"


class DingTalkClient:
    """钉钉多维表 API 客户端"""

    def __init__(self, app_key: str, app_secret: str, operator_phone: str = ""):
        self.app_key = app_key
        self.app_secret = app_secret
        self.operator_phone = operator_phone
        self._token = None
        self._token_expire = 0
        self._operator_id = None
        self._operator_id_expire = 0

    def _get_access_token(self) -> str:
        """获取钉钉access_token（自动缓存和刷新）"""
        if self._token and time.time() < self._token_expire - 60:
            return self._token

        resp = requests.get(
            f"{OAPI_BASE}/gettoken",
            params={"appkey": self.app_key, "appsecret": self.app_secret},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errcode") != 0:
            raise RuntimeError(f"获取钉钉token失败: {data.get('errmsg')}")

        self._token = data.get("access_token")
        self._token_expire = time.time() + 7200
        logger.info("钉钉access_token获取成功")
        return self._token

    def _get_operator_id(self) -> str:
        """获取操作者unionId

        通过用户手机号查询unionId，缓存2小时。
        需要两步：getbymobile 获取 userid → user/get 获取 unionid
        """
        if self._operator_id and time.time() < self._operator_id_expire - 60:
            return self._operator_id

        if not self.operator_phone:
            raise RuntimeError(
                "未配置钉钉操作者手机号。请在 config.yaml 中设置 dingtalk.operator_phone\n"
                "这是您的钉钉账号绑定的手机号，用于获取操作凭证。"
            )

        token = self._get_access_token()

        # Step 1: 通过手机号获取 userid
        resp = requests.get(
            f"{OAPI_BASE}/topapi/v2/user/getbymobile",
            params={"access_token": token, "mobile": self.operator_phone},
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("errcode") != 0:
            raise RuntimeError(
                f"获取钉钉用户信息失败: {data.get('errmsg')}\n"
                f"请检查 operator_phone 是否为正确的钉钉绑定手机号"
            )

        result = data.get("result", {})
        userid = result.get("userid")
        if not userid:
            raise RuntimeError(f"未能获取到userid: {data}")

        # Step 2: 通过 userid 获取 unionid
        resp2 = requests.get(
            f"{OAPI_BASE}/topapi/v2/user/get",
            params={"access_token": token, "userid": userid},
            timeout=10,
        )
        resp2.raise_for_status()
        data2 = resp2.json()
        if data2.get("errcode") != 0:
            raise RuntimeError(f"获取用户详情失败: {data2.get('errmsg')}")

        result2 = data2.get("result", {})
        self._operator_id = result2.get("unionid")
        if not self._operator_id:
            raise RuntimeError(f"未能获取到unionId: {data2}")

        self._operator_id_expire = time.time() + 7200
        logger.info(f"钉钉操作者unionId获取成功")
        return self._operator_id

    def _headers(self) -> dict:
        token = self._get_access_token()
        return {
            "x-acs-dingtalk-access-token": token,
            "Content-Type": "application/json",
        }

    def list_records(self, base_id: str, sheet_id_or_name: str, max_results: int = 100) -> list:
        """读取AI表格中的所有记录"""
        records = []
        next_token = None

        while True:
            operator_id = self._get_operator_id()
            url = f"{DINGTALK_BASE}/v1.0/notable/bases/{base_id}/sheets/{sheet_id_or_name}/records"
            params = {"maxResults": max_results, "operatorId": operator_id}
            if next_token:
                params["nextToken"] = next_token

            resp = requests.get(url, headers=self._headers(), params=params, timeout=15)
            if resp.status_code == 400:
                logger.error(f"钉钉API返回400: {resp.text[:300]}")
            resp.raise_for_status()
            data = resp.json()

            batch = data.get("data", []) if isinstance(data.get("data"), list) else data.get("records", data.get("items", []))
            records.extend(batch)

            next_token = data.get("nextToken")
            if not next_token:
                break

        logger.info(f"从钉钉AI表格读取到 {len(records)} 条记录")
        return records

    def update_records(self, base_id: str, sheet_id_or_name: str, updates: list) -> dict:
        """批量更新记录"""
        batch_size = 100
        total = len(updates)
        success_count = 0
        fail_count = 0

        operator_id = self._get_operator_id()

        for i in range(0, total, batch_size):
            batch = updates[i : i + batch_size]
            url = f"{DINGTALK_BASE}/v1.0/notable/bases/{base_id}/sheets/{sheet_id_or_name}/records?operatorId={operator_id}"
            resp = requests.put(url, headers=self._headers(), json={"records": batch}, timeout=30)
            if resp.status_code not in (200, 204):
                logger.error(f"钉钉更新返回{resp.status_code}: {resp.text[:500]}")
            resp.raise_for_status()
            success_count += len(batch)

        logger.info(f"钉钉表格更新完成: 成功{success_count}条, 失败{fail_count}条")
        return {"success": success_count, "fail": fail_count}

    def get_fields(self, base_id: str, sheet_id_or_name: str) -> list:
        """获取AI表格的所有字段定义"""
        operator_id = self._get_operator_id()
        url = f"{DINGTALK_BASE}/v1.0/notable/bases/{base_id}/sheets/{sheet_id_or_name}/fields?operatorId={operator_id}"
        resp = requests.get(url, headers=self._headers(), timeout=15)
        resp.raise_for_status()
        data = resp.json()
        fields = data.get("data", []) if isinstance(data.get("data"), list) else data.get("value", data.get("items", []))
        logger.info(f"获取到 {len(fields)} 个字段定义")
        return fields

    def resolve_linked_names(self, base_id: str, sheet_id_or_name: str, linked_ids: set) -> dict[str, str]:
        """从链接表中获取记录的名称映射

        Args:
            base_id: 知识库ID
            sheet_id_or_name: 链接表的ID或名称
            linked_ids: 需要查找的记录ID集合

        Returns:
            {记录ID: 名称} 映射
        """
        name_map = {}
        records = self.list_records(base_id, sheet_id_or_name)
        for r in records:
            rid = r.get("id")
            if rid in linked_ids:
                fields = r.get("fields", {})
                # 优先查找"客户名称"字段
                name = fields.get("客户名称")
                if not name or not isinstance(name, str):
                    # 否则找第一个短文本字段
                    for k, v in fields.items():
                        if isinstance(v, str) and len(v) < 100:
                            name = v
                            break
                if name:
                    name_map[rid] = name
        logger.info(f"解析到 {len(name_map)}/{len(linked_ids)} 个链接记录名称")
        return name_map
