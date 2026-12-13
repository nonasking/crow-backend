from django.utils import timezone
from rest_framework import serializers

from expenses.constants import LOCAL_TIMEZONE
from expenses.services.expense_summary_service import summarize_expenses


class ExpenseSummarySerializer(serializers.Serializer):
    # 범위 밖 연도는 spent_at__year 조회에서 date(year, 1, 1)이 터져 500이 된다.
    year = serializers.IntegerField(required=False, min_value=2000, max_value=2100)
    month = serializers.IntegerField(required=False, min_value=1, max_value=12)
    category = serializers.CharField(required=False)
    sub_category = serializers.CharField(required=False)
    spent_at_after = serializers.DateField(required=False)
    spent_at_before = serializers.DateField(required=False)

    def validate(self, attrs):
        today = timezone.localdate(timezone=LOCAL_TIMEZONE)
        attrs["year"] = attrs.get("year", today.year)
        attrs["month"] = attrs.get("month", today.month)
        return attrs

    def summary(self, expenses):
        """expenses: 목록 API와 같은 필터를 적용한 지출 queryset"""
        data = self.validated_data
        categories = data.get("category")
        sub_categories = data.get("sub_category")
        return summarize_expenses(
            year=data["year"],
            month=data["month"],
            expenses=expenses,
            budget_categories=categories.split(",") if categories else None,
            budget_sub_categories=sub_categories.split(",") if sub_categories else None,
            spent_at_after=data.get("spent_at_after"),
            spent_at_before=data.get("spent_at_before"),
        )


class _BreakdownCategorySerializer(serializers.Serializer):
    category = serializers.CharField()
    label = serializers.CharField()
    total = serializers.IntegerField()
    count = serializers.IntegerField()


class _BreakdownMonthSerializer(serializers.Serializer):
    month = serializers.CharField(help_text="YYYY-MM")
    total = serializers.IntegerField()
    count = serializers.IntegerField()


class ExpenseBreakdownSerializer(serializers.Serializer):
    """GET /expenses/expenses/breakdown/ 응답 (OpenAPI 문서용)."""

    total = serializers.IntegerField()
    count = serializers.IntegerField()
    by_category = _BreakdownCategorySerializer(many=True)
    by_month = _BreakdownMonthSerializer(many=True)
