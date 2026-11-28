from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError
from rest_framework.filters import SearchFilter
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from io import BytesIO
import base64
import qrcode
from datetime import timedelta
from rest_framework.views import APIView
from django.utils import timezone
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken
from rest_framework_simplejwt.tokens import RefreshToken

from .menu_services import (
    MenuStateError,
    VotingRuleError,
    build_vote_results,
    build_vote_results_for_menus,
    cast_vote,
    delete_daily_menu,
    manageable_daily_menus,
    publish_daily_menu,
    visible_daily_menus,
)
from .feedback_services import FeedbackRuleError, save_menu_feedback
from .analytics_services import build_canteen_analytics
from .throttles import LoginRateThrottle, RegistrationRateThrottle
from .models import Canteen, CanteenMembership, DailyMenu, MealFeedback, MenuOption, User
from .permissions import (
    CanManageCanteenFeedback,
    CanAccessCanteenAnalytics,
    CanViewCanteen,
    CanViewDailyMenu,
    CanViewVoteResults,
    IsAssignedChef,
    IsCanteenOwner,
    IsCustomer,
    filter_canteen_queryset,
)
from .serializers import (
    CanteenAnalyticsResponseSerializer,
    CanteenQRCodeSerializer,
    CanteenMemberSerializer,
    CanteenSerializer,
    CanteenStatusSerializer,
    CustomerRegistrationResponseSerializer,
    CanteenAnalyticsFilterSerializer,
    PublicCanteenSerializer,
    CastVoteSerializer,
    ChefResultsPageSerializer,
    ChefAssignmentSerializer,
    ChangePasswordSerializer,
    CustomerRegistrationSerializer,
    DailyMenuReadSerializer,
    DailyMenuWriteSerializer,
    EmailTokenObtainPairSerializer,
    LogoutSerializer,
    LoginResponseSerializer,
    MealFeedbackFilterSerializer,
    MealFeedbackReadSerializer,
    MenuFeedbackUpdateSerializer,
    MenuFeedbackWriteSerializer,
    UserProfileSerializer,
    VoteReadSerializer,
    VoteResultsSerializer,
)


class MenuStateConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This menu operation is not allowed in the menu's current state."
    default_code = "menu_state_conflict"


def _raise_menu_integrity_error(exc):
    cause = getattr(exc, "__cause__", None)
    constraint_name = getattr(getattr(cause, "diag", None), "constraint_name", None)
    if constraint_name == "uniq_canteen_menu_date":
        raise ValidationError({"menu_date": "A menu already exists for this canteen and date."}) from exc
    if constraint_name == "mealvote_daily_menu_exactly_four":
        raise ValidationError({"options": "A menu must contain exactly four distinct dishes."}) from exc
    raise exc


class CustomerRegistrationView(generics.CreateAPIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = CustomerRegistrationSerializer
    throttle_classes = [RegistrationRateThrottle] if settings.AUTH_ENDPOINT_THROTTLING_ENABLED else []

    @extend_schema(
        request=CustomerRegistrationSerializer,
        responses={
            201: CustomerRegistrationResponseSerializer,
            400: OpenApiResponse(description="Email, password, or registration data is invalid."),
            429: OpenApiResponse(description="Registration rate limit exceeded."),
        },
    )
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)


class LoginView(TokenObtainPairView):
    authentication_classes = []
    permission_classes = [AllowAny]
    serializer_class = EmailTokenObtainPairSerializer
    throttle_classes = [LoginRateThrottle] if settings.AUTH_ENDPOINT_THROTTLING_ENABLED else []

    @extend_schema(
        request=EmailTokenObtainPairSerializer,
        responses={
            200: LoginResponseSerializer,
            401: OpenApiResponse(description="Email or password is incorrect."),
            429: OpenApiResponse(description="Login rate limit exceeded."),
        },
    )
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class ProfileView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = UserProfileSerializer
    http_method_names = ["get", "patch", "head", "options"]

    def get_object(self):
        return self.request.user


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = LogoutSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            refresh = RefreshToken(serializer.validated_data["refresh"])
            if str(refresh.get("user_id")) != str(request.user.pk):
                raise PermissionDenied("The refresh token does not belong to this account.")
            refresh.blacklist()
        except TokenError as exc:
            return Response({"detail": "Invalid or expired refresh token."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_205_RESET_CONTENT)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer

    def post(self, request):
        serializer = self.serializer_class(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        user = request.user
        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        for token in OutstandingToken.objects.filter(user=user).iterator():
            BlacklistedToken.objects.get_or_create(token=token)

        return Response({"detail": "Password changed successfully."}, status=status.HTTP_200_OK)


class CanteenListCreateView(generics.ListCreateAPIView):
    serializer_class = CanteenSerializer
    filter_backends = (SearchFilter,)
    search_fields = ("name",)
    pagination_class = PageNumberPagination

    def get_permissions(self):
        permission_class = IsCanteenOwner if self.request.method == "POST" else IsAuthenticated
        return [permission_class()]

    def get_queryset(self):
        queryset = Canteen.objects.select_related("owner").all()
        if self.request.user.role == User.Role.CUSTOMER:
            queryset = queryset.filter(is_active=True)
        else:
            queryset = filter_canteen_queryset(queryset, self.request.user)
        return queryset.order_by("id")

    def perform_create(self, serializer):
        with transaction.atomic():
            canteen = serializer.save(owner=self.request.user)
            CanteenMembership.objects.update_or_create(
                canteen=canteen,
                user=self.request.user,
                defaults={"role": CanteenMembership.Role.OWNER},
            )


class CanteenDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = CanteenSerializer
    http_method_names = ("get", "put", "patch", "head", "options")

    def get_permissions(self):
        permission_class = (
            CanViewCanteen
            if self.request.method in ("GET", "HEAD")
            else IsCanteenOwner
        )
        return [permission_class()]

    def get_queryset(self):
        queryset = Canteen.objects.select_related("owner").all()
        if self.request.user.role == User.Role.CUSTOMER:
            return queryset.filter(is_active=True)
        return filter_canteen_queryset(queryset, self.request.user)


class CanteenQRCodeView(APIView):
    """Build a QR image on demand, so QR pixels are not duplicated in storage."""
    permission_classes = [IsCanteenOwner]

    @extend_schema(responses={200: CanteenQRCodeSerializer, 403: OpenApiResponse(description="Canteen access denied."), 404: OpenApiResponse(description="Canteen not found.")})
    def get(self, request, canteen_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)
        frontend_base = getattr(settings, "FRONTEND_BASE_URL", "").rstrip("/")
        if not frontend_base.startswith(("http://", "https://")):
            raise ImproperlyConfigured("FRONTEND_BASE_URL must be an absolute HTTP(S) URL.")
        public_url = f"{frontend_base}/canteens/{canteen.pk}"
        response = {"canteen_id": canteen.pk, "url": public_url, "is_active": canteen.is_active, "image_data_url": None}
        if canteen.is_active:
            image = qrcode.make(public_url)
            buffer = BytesIO()
            image.save(buffer, format="PNG")
            response["image_data_url"] = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")
        return Response(response)


class CanteenAnalyticsView(APIView):
    permission_classes = [CanAccessCanteenAnalytics]

    @extend_schema(
        operation_id="canteen_analytics_retrieve",
        parameters=[CanteenAnalyticsFilterSerializer],
        responses={
            200: CanteenAnalyticsResponseSerializer,
            400: OpenApiResponse(description="Date or filter validation failed."),
            401: OpenApiResponse(description="Authentication required."),
            403: OpenApiResponse(description="Analytics access denied."),
            404: OpenApiResponse(description="Canteen not found."),
        },
        description="Aggregate voting, winner, feedback, and historical-only demand estimate data for an authorized canteen.",
    )
    def get(self, request, canteen_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)

        filters = CanteenAnalyticsFilterSerializer(data=request.query_params)
        filters.is_valid(raise_exception=True)
        values = filters.validated_data
        today = timezone.localdate()
        start_date = values.get("start_date", today - timedelta(days=89))
        end_date = values.get("end_date", today + timedelta(days=30))
        if start_date > end_date:
            raise ValidationError({"end_date": "End date must be on or after start date."})
        if (end_date - start_date).days > 366:
            raise ValidationError({"end_date": "Date ranges cannot exceed 367 calendar days."})

        dish_id = values.get("dish_id")
        menu_id = values.get("menu_id")
        if dish_id is not None and not MenuOption.objects.filter(
            daily_menu__canteen=canteen, dish_id=dish_id
        ).exists():
            raise ValidationError({"dish_id": "This dish has not appeared on a menu for this canteen."})
        if menu_id is not None and not DailyMenu.objects.filter(pk=menu_id, canteen=canteen).exists():
            raise ValidationError({"menu_id": "This menu does not belong to the selected canteen."})

        return Response(build_canteen_analytics(
            canteen,
            start_date=start_date,
            end_date=end_date,
            dish_id=dish_id,
            menu_id=menu_id,
        ))


class PublicCanteenDetailView(generics.RetrieveAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = PublicCanteenSerializer
    queryset = Canteen.objects.filter(is_active=True)
    lookup_url_kwarg = "canteen_id"


class PublicCanteenMenuListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    serializer_class = DailyMenuReadSerializer
    pagination_class = PageNumberPagination

    def get_queryset(self):
        canteen = get_object_or_404(Canteen, pk=self.kwargs["canteen_id"], is_active=True)
        queryset = DailyMenu.objects.filter(
            canteen=canteen,
            status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED),
        ).select_related("canteen").prefetch_related("options__dish")
        if "date" in self.request.query_params:
            menu_date = parse_date(self.request.query_params["date"])
            if menu_date is None:
                raise ValidationError({"date": "Use the YYYY-MM-DD date format."})
            queryset = queryset.filter(menu_date=menu_date)
        return queryset.order_by("-menu_date", "-id")


class CanteenStatusView(APIView):
    permission_classes = [IsCanteenOwner]

    @extend_schema(
        operation_id="canteen_status_update",
        request=CanteenStatusSerializer,
        responses={
            200: CanteenSerializer,
            400: OpenApiResponse(description="Status validation failed."),
            401: OpenApiResponse(description="Authentication required."),
            403: OpenApiResponse(description="Canteen owner access denied."),
            404: OpenApiResponse(description="Canteen not found."),
        },
        description="Activate or deactivate a canteen owned by the authenticated owner; platform admins can manage all canteens.",
    )
    def patch(self, request, canteen_id):
        canteen = get_object_or_404(Canteen.objects.select_related("owner"), pk=canteen_id)
        self.check_object_permissions(request, canteen)
        serializer = CanteenStatusSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        canteen.is_active = serializer.validated_data["is_active"]
        canteen.save(update_fields=("is_active",))
        return Response(CanteenSerializer(canteen).data, status=status.HTTP_200_OK)


class CanteenChefAssignmentView(APIView):
    permission_classes = [IsCanteenOwner]
    http_method_names = ("post", "options")

    @extend_schema(
        operation_id="canteen_chef_assign",
        request=ChefAssignmentSerializer,
        responses={
            200: CanteenMemberSerializer,
            201: CanteenMemberSerializer,
            400: OpenApiResponse(description="Chef validation or assignment failed."),
            401: OpenApiResponse(description="Authentication required."),
            403: OpenApiResponse(description="Canteen owner access denied."),
            404: OpenApiResponse(description="Canteen or chef not found."),
        },
        description="Assign an active chef to a canteen owned by the authenticated owner; platform admins can manage all canteens.",
    )
    def post(self, request, canteen_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)
        serializer = ChefAssignmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        chef = serializer.validated_data["chef"]
        membership, created = CanteenMembership.objects.get_or_create(
            canteen=canteen,
            user=chef,
            defaults={"role": CanteenMembership.Role.CHEF},
        )
        if not created and membership.role == CanteenMembership.Role.OWNER:
            return Response(
                {"detail": "The canteen owner cannot be assigned as a chef."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not created and membership.role != CanteenMembership.Role.CHEF:
            membership.role = CanteenMembership.Role.CHEF
            membership.save(update_fields=("role",))
        response_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(CanteenMemberSerializer(membership).data, status=response_status)

class CanteenChefRemovalView(APIView):
    permission_classes = [IsCanteenOwner]
    http_method_names = ("delete", "options")

    @extend_schema(
        operation_id="canteen_chef_remove",
        request=None,
        responses={
            204: None,
            401: OpenApiResponse(description="Authentication required."),
            403: OpenApiResponse(description="Canteen owner access denied."),
            404: OpenApiResponse(description="Canteen or chef assignment not found."),
        },
        description="Remove a chef assignment from an owned canteen; platform admins can manage all canteens.",
    )
    def delete(self, request, canteen_id, chef_id):
        canteen = get_object_or_404(Canteen, pk=canteen_id)
        self.check_object_permissions(request, canteen)
        membership = get_object_or_404(
            CanteenMembership.objects.select_related("user"),
            canteen=canteen,
            user_id=chef_id,
            user__role=User.Role.CHEF,
            role=CanteenMembership.Role.CHEF,
        )
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CanteenMemberListView(generics.ListAPIView):
    serializer_class = CanteenMemberSerializer
    permission_classes = [IsCanteenOwner]
    pagination_class = PageNumberPagination

    def get_canteen(self):
        canteen = get_object_or_404(Canteen, pk=self.kwargs["canteen_id"])
        self.check_object_permissions(self.request, canteen)
        return canteen

    def get_queryset(self):
        return (
            CanteenMembership.objects.select_related("user")
            .filter(canteen=self.get_canteen())
            .order_by("id")
        )


class CanteenDailyMenuListCreateView(generics.ListCreateAPIView):
    serializer_class = DailyMenuReadSerializer
    pagination_class = PageNumberPagination

    def get_permissions(self):
        permission_class = IsCanteenOwner if self.request.method == "POST" else CanViewCanteen
        return [permission_class()]

    def get_canteen(self):
        canteen = get_object_or_404(Canteen, pk=self.kwargs["canteen_id"])
        self.check_object_permissions(self.request, canteen)
        return canteen

    def get_queryset(self):
        canteen = self.get_canteen()
        queryset = visible_daily_menus(self.request.user).filter(canteen=canteen)
        if "date" in self.request.query_params:
            menu_date = parse_date(self.request.query_params["date"])
            if menu_date is None:
                raise ValidationError({"date": "Use the YYYY-MM-DD date format."})
            queryset = queryset.filter(menu_date=menu_date)
        return queryset.order_by("-menu_date", "-id")

    @extend_schema(request=DailyMenuWriteSerializer, responses={201: DailyMenuReadSerializer})
    def create(self, request, *args, **kwargs):
        canteen = self.get_canteen()
        serializer = DailyMenuWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            menu = serializer.save(canteen=canteen)
        except IntegrityError as exc:
            _raise_menu_integrity_error(exc)
        return Response(DailyMenuReadSerializer(menu).data, status=status.HTTP_201_CREATED)

    @extend_schema(responses={200: DailyMenuReadSerializer(many=True)})
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class DailyMenuDetailView(APIView):
    serializer_class = DailyMenuReadSerializer

    def get_permissions(self):
        permission_class = (
            CanViewDailyMenu
            if self.request.method in ("GET", "HEAD", "OPTIONS")
            else IsCanteenOwner
        )
        return [permission_class()]

    def get_menu(self):
        queryset = (
            visible_daily_menus(self.request.user)
            if self.request.method == "GET"
            else manageable_daily_menus(self.request.user)
        )
        menu = get_object_or_404(queryset, pk=self.kwargs["menu_id"])
        self.check_object_permissions(self.request, menu)
        return menu

    @extend_schema(responses={200: DailyMenuReadSerializer})
    def get(self, request, menu_id):
        menu = self.get_menu()
        return Response(DailyMenuReadSerializer(menu).data)

    @extend_schema(request=DailyMenuWriteSerializer, responses={200: DailyMenuReadSerializer})
    def patch(self, request, menu_id):
        menu = self.get_menu()
        if menu.status != DailyMenu.Status.DRAFT or menu.votes.exists():
            raise MenuStateConflict("Only draft menus without votes can be updated.")
        serializer = DailyMenuWriteSerializer(menu, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            menu = serializer.save()
        except MenuStateError as exc:
            raise MenuStateConflict(str(exc)) from exc
        except IntegrityError as exc:
            _raise_menu_integrity_error(exc)
        return Response(DailyMenuReadSerializer(menu).data, status=status.HTTP_200_OK)

    @extend_schema(request=None, responses={204: None})
    def delete(self, request, menu_id):
        menu = self.get_menu()
        try:
            delete_daily_menu(menu)
        except MenuStateError as exc:
            raise MenuStateConflict(str(exc)) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class DailyMenuPublishView(APIView):
    permission_classes = [IsCanteenOwner]
    serializer_class = DailyMenuReadSerializer

    @extend_schema(request=None, responses={200: DailyMenuReadSerializer})
    def post(self, request, menu_id):
        menu = get_object_or_404(manageable_daily_menus(request.user), pk=menu_id)
        self.check_object_permissions(request, menu)
        try:
            menu = publish_daily_menu(menu)
        except MenuStateError as exc:
            raise MenuStateConflict(str(exc)) from exc
        return Response(DailyMenuReadSerializer(menu).data, status=status.HTTP_200_OK)


class MenuVoteView(APIView):
    permission_classes = [IsCustomer]

    @extend_schema(request=CastVoteSerializer, responses={200: VoteReadSerializer, 201: VoteReadSerializer})
    def post(self, request, menu_id):
        menu = get_object_or_404(DailyMenu, pk=menu_id)
        serializer = CastVoteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            vote, created, _changed = cast_vote(
                menu_id=menu.pk,
                customer=request.user,
                menu_option=serializer.validated_data["menu_option"],
            )
        except VotingRuleError as exc:
            raise ValidationError({exc.field: str(exc)}) from exc
        response_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(VoteReadSerializer(vote).data, status=response_status)


class MenuMyVoteView(APIView):
    permission_classes = [IsCustomer]

    @extend_schema(responses={200: VoteReadSerializer})
    def get(self, request, menu_id):
        menu = get_object_or_404(
            DailyMenu.objects.filter(status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED)),
            pk=menu_id,
        )
        vote = get_object_or_404(
            menu.votes.select_related("menu_option__dish"),
            customer=request.user,
        )
        return Response(VoteReadSerializer(vote).data)


class MenuVoteResultsView(APIView):
    permission_classes = [CanViewVoteResults]

    @extend_schema(responses={200: VoteResultsSerializer})
    def get(self, request, menu_id):
        menu = get_object_or_404(
            DailyMenu.objects.select_related("canteen").prefetch_related("options__dish").filter(
                status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED)
            ),
            pk=menu_id,
        )
        self.check_object_permissions(request, menu)
        results = build_vote_results(menu)
        return Response(VoteResultsSerializer(results).data)


class ChefMenuResultsView(APIView):
    permission_classes = [IsAssignedChef]
    pagination_class = PageNumberPagination

    @extend_schema(
        parameters=[
            OpenApiParameter("date", str, description="Filter by menu date (YYYY-MM-DD)."),
            OpenApiParameter("canteen_id", int, description="Filter to an assigned canteen."),
        ],
        responses={200: ChefResultsPageSerializer},
    )
    def get(self, request):
        queryset = DailyMenu.objects.select_related("canteen").prefetch_related(
            "options__dish"
        ).filter(status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED))
        queryset = filter_canteen_queryset(queryset, request.user, canteen_lookup="canteen")

        if "date" in request.query_params:
            menu_date = parse_date(request.query_params["date"])
            if menu_date is None:
                raise ValidationError({"date": "Use the YYYY-MM-DD date format."})
            queryset = queryset.filter(menu_date=menu_date)
        if "canteen_id" in request.query_params:
            try:
                canteen_id = int(request.query_params["canteen_id"])
            except (TypeError, ValueError) as exc:
                raise ValidationError({"canteen_id": "Enter a valid canteen ID."}) from exc
            if canteen_id < 1:
                raise ValidationError({"canteen_id": "Enter a valid canteen ID."})
            queryset = queryset.filter(canteen_id=canteen_id)

        queryset = queryset.order_by("-menu_date", "-id")
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request, view=self)
        results = build_vote_results_for_menus(page)
        serializer = VoteResultsSerializer(results, many=True)
        return paginator.get_paginated_response(serializer.data)


class MenuFeedbackView(APIView):
    permission_classes = [IsCustomer]

    @extend_schema(request=MenuFeedbackWriteSerializer, responses={200: MealFeedbackReadSerializer, 201: MealFeedbackReadSerializer})
    def post(self, request, menu_id):
        serializer = MenuFeedbackWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            feedback, created = save_menu_feedback(
                menu_id=menu_id,
                customer=request.user,
                **serializer.validated_data,
            )
        except FeedbackRuleError as exc:
            if exc.status_code == status.HTTP_404_NOT_FOUND:
                raise NotFound(str(exc)) from exc
            raise ValidationError({exc.field: str(exc)}) from exc
        response_status = status.HTTP_201_CREATED if created else status.HTTP_200_OK
        return Response(MealFeedbackReadSerializer(feedback).data, status=response_status)

    @extend_schema(request=MenuFeedbackUpdateSerializer, responses={200: MealFeedbackReadSerializer})
    def patch(self, request, menu_id):
        serializer = MenuFeedbackUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            feedback, _created = save_menu_feedback(
                menu_id=menu_id,
                customer=request.user,
                update_only=True,
                **serializer.validated_data,
            )
        except FeedbackRuleError as exc:
            if exc.status_code == status.HTTP_404_NOT_FOUND:
                raise NotFound(str(exc)) from exc
            raise ValidationError({exc.field: str(exc)}) from exc
        return Response(MealFeedbackReadSerializer(feedback).data, status=status.HTTP_200_OK)


class MenuMyFeedbackView(APIView):
    permission_classes = [IsCustomer]

    @extend_schema(responses={200: MealFeedbackReadSerializer})
    def get(self, request, menu_id):
        menu = get_object_or_404(
            DailyMenu.objects.select_related("canteen").filter(
                status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED)
            ),
            pk=menu_id,
        )
        vote = menu.votes.filter(customer=request.user).select_related("menu_option__dish").first()
        if vote is None:
            raise NotFound("You have not voted for this menu.")
        feedback = get_object_or_404(
            MealFeedback.objects.select_related("canteen", "dish"),
            canteen=menu.canteen,
            dish_id=vote.menu_option.dish_id,
            customer=request.user,
            meal_date=menu.menu_date,
        )
        return Response(MealFeedbackReadSerializer(feedback).data)


class CanteenFeedbackListView(generics.ListAPIView):
    permission_classes = [CanManageCanteenFeedback]
    serializer_class = MealFeedbackReadSerializer
    pagination_class = PageNumberPagination

    @extend_schema(
        parameters=[
            OpenApiParameter("date", str, description="Filter by meal date (YYYY-MM-DD)."),
            OpenApiParameter("rating", int, description="Filter by rating from 1 to 5."),
        ],
        responses={200: MealFeedbackReadSerializer(many=True)},
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        canteen = get_object_or_404(
            filter_canteen_queryset(Canteen.objects.all(), self.request.user),
            pk=self.kwargs["canteen_id"],
        )
        filters = MealFeedbackFilterSerializer(data=self.request.query_params)
        filters.is_valid(raise_exception=True)
        queryset = MealFeedback.objects.select_related("canteen", "dish").filter(canteen=canteen)
        if "date" in filters.validated_data:
            queryset = queryset.filter(meal_date=filters.validated_data["date"])
        if "rating" in filters.validated_data:
            queryset = queryset.filter(rating=filters.validated_data["rating"])
        return queryset.order_by("-meal_date", "-id")
