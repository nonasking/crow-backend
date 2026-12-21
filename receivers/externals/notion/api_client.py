from typing import Optional

import requests
from django.conf import settings

from expenses.constants import DEFAULT_EXPENSE_CATEGORY, DEFAULT_EXPENSE_SUBCATEGORY

NOTION_API_URL = settings.NOTION_API_URL
NOTION_EXPENSE_DATABASE_ID = settings.NOTION_EXPENSE_DATABASE_ID


class NotionError(Exception):
    """Notion API 요청 실패(연결 오류, 오류 응답).

    웹훅은 이것만 503으로 응답한다. 일반 RuntimeError로 두면
    코드 버그로 난 예외까지 Notion 장애로 보고되어 원인이 묻힌다.
    """


class NotionClient:
    """카드 결제를 Notion 지출 데이터베이스에 기록하는 클라이언트."""

    def __init__(
        self,
        token: Optional[str] = None,
        version: Optional[str] = None,
    ):
        self.token = token or settings.NOTION_TOKEN
        self.version = version or settings.NOTION_VERSION

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.token}",
            "Notion-Version": self.version,
            "Content-Type": "application/json",
        }

    def create_card_record(
        self,
        parse_result: dict,
    ) -> None:
        """
        카드 결제 정보를 Notion 데이터베이스에 새 페이지로 생성합니다.

        Args:
            parse_result: amount, item, payment_method(label), spent_at(date), memo(선택)

        Raises:
            NotionError: Notion API 요청 실패 시
        """
        amount, item, payment_method, spent_at = (
            parse_result.get("amount"),
            parse_result.get("item"),
            parse_result.get("payment_method"),
            parse_result.get("spent_at"),
        )
        payload = {
            "parent": {"database_id": NOTION_EXPENSE_DATABASE_ID},
            "properties": {
                "항목": {"title": [{"text": {"content": item}}]},
                "소분류": {"select": {"name": DEFAULT_EXPENSE_SUBCATEGORY.label}},
                "결제방식": {"select": {"name": payment_method}},
                "날짜": {"date": {"start": spent_at.isoformat()}},
                "수입": {"number": 0},
                "지출": {"number": amount},
                "대분류": {"select": {"name": DEFAULT_EXPENSE_CATEGORY.label}},
                "비고": {"rich_text": [{"text": {"content": parse_result.get("memo", "")}}]},
            },
        }
        try:
            response = requests.post(
                NOTION_API_URL,
                headers=self._headers(),
                json=payload,
                timeout=10,
            )
        except requests.RequestException as e:
            raise NotionError(f"Notion API 요청 실패: {e}") from e

        if response.status_code >= 400:
            raise NotionError(f"Notion 응답 코드: {response.status_code}")
