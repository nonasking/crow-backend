"""NotionClient: 요청 실패와 오류 응답을 NotionError로 바꾼다."""

from datetime import date
from unittest.mock import Mock, patch

import pytest
import requests

from receivers.externals.notion.api_client import NotionClient, NotionError

POST = "receivers.externals.notion.api_client.requests.post"
RECORD = {
    "amount": 2400,
    "item": "세븐일레븐",
    "payment_method": "신한Big카드",
    "spent_at": date(2026, 2, 23),
}


class TestCreateCardRecord:
    def test_success(self):
        with patch(POST, return_value=Mock(status_code=200)) as mock_post:
            NotionClient(token="t", version="v").create_card_record(dict(RECORD))

        payload = mock_post.call_args.kwargs["json"]
        assert payload["properties"]["지출"] == {"number": 2400}
        assert payload["properties"]["날짜"] == {"date": {"start": "2026-02-23"}}

    def test_error_response_raises_notion_error(self):
        with patch(POST, return_value=Mock(status_code=400)):
            with pytest.raises(NotionError, match="400"):
                NotionClient(token="t", version="v").create_card_record(dict(RECORD))

    def test_request_exception_raises_notion_error(self):
        with patch(POST, side_effect=requests.ConnectionError("refused")):
            with pytest.raises(NotionError, match="refused"):
                NotionClient(token="t", version="v").create_card_record(dict(RECORD))


class TestFetchAllPages:
    def test_error_response_raises_notion_error(self):
        with patch(POST, return_value=Mock(status_code=503)):
            with pytest.raises(NotionError, match="503"):
                NotionClient(token="t", version="v")._fetch_all_pages("https://notion.test/query")
