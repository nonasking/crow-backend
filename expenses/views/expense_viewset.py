from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from expenses.constants import (
    CATEGORY_SUBCATEGORY_MAP,
    ExpenseCategoryEnum,
    ExpensePaymentMethodEnum,
    ExpenseSubCategoryEnum,
)
from expenses.filters import ExpenseFilter
from expenses.models.expense import Expense
from expenses.pagination import DefaultPagination
from expenses.serializers.api_serializers import (
    ExpenseBreakdownSerializer,
    ExpenseSummarySerializer,
    NotionExpenseMigrateSerializer,
)
from expenses.serializers.model_serializers import ExpenseSerializer
from expenses.services.expense_breakdown_service import breakdown_expenses
from expenses.views.notion_migration import run_notion_migration


@extend_schema_view(
    create=extend_schema(summary="Expense 생성"),
    list=extend_schema(summary="Expense 목록 조회"),
    retrieve=extend_schema(summary="Expense 단건 조회"),
    update=extend_schema(summary="Expense 수정"),
    partial_update=extend_schema(summary="Expense 단건 수정"),
    destroy=extend_schema(summary="Expense 삭제"),
)
class ExpenseViewSet(ModelViewSet):
    queryset = Expense.objects.all()
    serializer_class = ExpenseSerializer

    pagination_class = DefaultPagination

    filterset_class = ExpenseFilter

    ordering_fields = [
        "spent_at",
        "amount",
        "category",
        "sub_category",
        "payment_method",
        "item",
        "memo",
    ]
    ordering = ["-spent_at"]

    @extend_schema(
        summary="Notion data > Expense 모델로 마이그레이션",
        request=NotionExpenseMigrateSerializer,
    )
    @action(detail=False, methods=["post"], url_path="migrate-expenses-from-notion")
    def migrate_expenses_from_notion(self, request, *args, **kwargs):
        return run_notion_migration(NotionExpenseMigrateSerializer, request.data)

    @extend_schema(
        summary="카테고리 / 서브카테고리 / 결제수단 값 조회",
    )
    # 메서드 이름을 options로 두면 HTTP OPTIONS 처리기(APIView.options)를 덮어써서
    # OPTIONS 요청이 메타데이터 대신 이 목록을 받고, 상세 경로에서는 pk 인자 때문에 500이 난다.
    @action(detail=False, methods=["get"], url_path="options", url_name="options")
    def choices(self, request):
        def to_options(enum):
            return [{"value": value, "label": label} for value, label in enum.choices]

        return Response(
            {
                "categories": to_options(ExpenseCategoryEnum),
                "sub_categories": to_options(ExpenseSubCategoryEnum),
                "payment_methods": to_options(ExpensePaymentMethodEnum),
                "category_subcategory_map": {
                    category: list(sub_categories)
                    for category, sub_categories in CATEGORY_SUBCATEGORY_MAP.items()
                },
            }
        )

    @extend_schema(
        summary="지출 차트 집계 (대분류별·월별)",
        description=(
            "목록 API와 같은 필터를 적용한 전체 지출을 대분류별·월별로 합산한다. "
            "페이지네이션·정렬 파라미터는 무시한다."
        ),
        # 목록과 같은 필터 파라미터를 문서에 노출하고, 응답은 집계 형태로 선언한다.
        filters=True,
        responses=ExpenseBreakdownSerializer,
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def breakdown(self, request):
        queryset = self.filter_queryset(self.get_queryset())
        return Response(breakdown_expenses(queryset))

    @extend_schema(
        summary="지출 요약 조회",
        description=(
            "지출 합계·건수는 목록 API와 같은 필터를 적용해 센다. "
            "예산은 대분류·소분류 필터만 반영한다."
        ),
        filters=True,
    )
    @action(
        detail=False,
        methods=["get"],
        serializer_class=ExpenseSummarySerializer,
        pagination_class=None,
    )
    def summary(self, request):
        serializer = self.get_serializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        # 차트 집계(breakdown)와 같이 목록 필터를 그대로 써서 표·차트·합계 숫자가 어긋나지 않게 한다.
        expenses = self.filter_queryset(self.get_queryset())
        return Response(serializer.summary(expenses))
