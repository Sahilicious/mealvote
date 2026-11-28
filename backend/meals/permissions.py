from django.utils import timezone
from rest_framework.permissions import BasePermission

from .models import Canteen, CanteenMembership, DailyMenu, User


def _authenticated_user(request):
    user = getattr(request, "user", None)
    return bool(user and user.is_authenticated)


def _canteen_id_for_object(obj):
    if isinstance(obj, Canteen):
        return obj.pk
    if hasattr(obj, "canteen_id"):
        return obj.canteen_id
    if hasattr(obj, "daily_menu_id"):
        return obj.daily_menu.canteen_id
    if hasattr(obj, "menu_option_id"):
        return obj.daily_menu.canteen_id
    return None


class IsPlatformAdmin(BasePermission):
    message = "Platform administrator access is required."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role == User.Role.PLATFORM_ADMIN


class IsCustomer(BasePermission):
    message = "Customer access is required."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role == User.Role.CUSTOMER


class IsCanteenOwner(BasePermission):
    message = "Canteen owner access is required."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role in (
            User.Role.PLATFORM_ADMIN,
            User.Role.CANTEEN_OWNER,
        )

    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.PLATFORM_ADMIN:
            return True
        canteen_id = _canteen_id_for_object(obj)
        return bool(
            request.user.role == User.Role.CANTEEN_OWNER
            and canteen_id
            and Canteen.objects.filter(pk=canteen_id, owner=request.user).exists()
        )


class IsAssignedChef(BasePermission):
    message = "Chef access to this canteen is required."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role in (
            User.Role.PLATFORM_ADMIN,
            User.Role.CHEF,
        )

    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.PLATFORM_ADMIN:
            return True
        canteen_id = _canteen_id_for_object(obj)
        return bool(
            request.user.role == User.Role.CHEF
            and canteen_id
            and CanteenMembership.objects.filter(
                canteen_id=canteen_id,
                user=request.user,
                role=CanteenMembership.Role.CHEF,
            ).exists()
        )


class CanAccessCanteenAnalytics(BasePermission):
    message = "Owner, assigned chef, or platform administrator access is required for analytics."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role in (
            User.Role.PLATFORM_ADMIN,
            User.Role.CANTEEN_OWNER,
            User.Role.CHEF,
        )

    def has_object_permission(self, request, view, obj):
        if request.user.role == User.Role.PLATFORM_ADMIN:
            return True
        if request.user.role == User.Role.CANTEEN_OWNER:
            return Canteen.objects.filter(pk=obj.pk, owner=request.user).exists()
        if request.user.role == User.Role.CHEF:
            return CanteenMembership.objects.filter(
                canteen=obj,
                user=request.user,
                role=CanteenMembership.Role.CHEF,
            ).exists()
        return False

class CanViewCanteen(BasePermission):
    message = "This canteen is not available to this account."

    def has_permission(self, request, view):
        return _authenticated_user(request)

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.role == User.Role.PLATFORM_ADMIN:
            return True
        canteen_id = _canteen_id_for_object(obj)
        if not canteen_id:
            return False
        if user.role == User.Role.CANTEEN_OWNER:
            return Canteen.objects.filter(pk=canteen_id, owner=user).exists()
        if user.role == User.Role.CHEF:
            return CanteenMembership.objects.filter(
                canteen_id=canteen_id,
                user=user,
                role=CanteenMembership.Role.CHEF,
            ).exists()
        return bool(
            user.role == User.Role.CUSTOMER
            and Canteen.objects.filter(pk=canteen_id, is_active=True).exists()
        )


class CanViewDailyMenu(BasePermission):
    message = "This menu is not available to this account."

    def has_permission(self, request, view):
        return _authenticated_user(request)

    def has_object_permission(self, request, view, obj):
        if not isinstance(obj, DailyMenu):
            return False
        user = request.user
        if user.role == User.Role.PLATFORM_ADMIN:
            return True
        if user.role == User.Role.CANTEEN_OWNER:
            return obj.canteen.owner_id == user.id
        if user.role == User.Role.CHEF:
            return CanteenMembership.objects.filter(
                canteen_id=obj.canteen_id,
                user=user,
                role=CanteenMembership.Role.CHEF,
            ).exists()
        return bool(
            user.role == User.Role.CUSTOMER
            and obj.canteen.is_active
            and obj.status in (DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED)
        )


class CanViewVoteResults(BasePermission):
    message = "Vote results are not available to this account yet."

    def has_permission(self, request, view):
        return _authenticated_user(request)

    def has_object_permission(self, request, view, obj):
        if not isinstance(obj, DailyMenu) or obj.status == DailyMenu.Status.DRAFT:
            return False
        user = request.user
        if user.role == User.Role.PLATFORM_ADMIN:
            return True
        if user.role == User.Role.CANTEEN_OWNER:
            return obj.canteen.owner_id == user.id
        if user.role == User.Role.CHEF:
            return CanteenMembership.objects.filter(
                canteen_id=obj.canteen_id,
                user=user,
                role=CanteenMembership.Role.CHEF,
            ).exists()
        return bool(
            user.role == User.Role.CUSTOMER
            and obj.canteen.is_active
            and obj.voting_deadline <= timezone.now()
        )


class CanManageCanteenFeedback(BasePermission):
    message = "Canteen owner, assigned chef, or platform administrator access is required."

    def has_permission(self, request, view):
        return _authenticated_user(request) and request.user.role in (
            User.Role.PLATFORM_ADMIN,
            User.Role.CANTEEN_OWNER,
            User.Role.CHEF,
        )


def filter_canteen_queryset(queryset, user, canteen_lookup="canteen"):
    """Scope list querysets as object permissions do not filter list endpoints."""
    if not user or not user.is_authenticated:
        return queryset.none()
    if user.role == User.Role.PLATFORM_ADMIN:
        return queryset
    if queryset.model is Canteen:
        if user.role == User.Role.CANTEEN_OWNER:
            return queryset.filter(owner=user)
        if user.role == User.Role.CHEF:
            return queryset.filter(
                memberships__user=user,
                memberships__role=CanteenMembership.Role.CHEF,
            ).distinct()
        return queryset.none()
    if user.role == User.Role.CANTEEN_OWNER:
        return queryset.filter(**{f"{canteen_lookup}__owner": user})
    if user.role == User.Role.CHEF:
        return queryset.filter(
            **{
                f"{canteen_lookup}__memberships__user": user,
                f"{canteen_lookup}__memberships__role": CanteenMembership.Role.CHEF,
            }
        ).distinct()
    return queryset.none()
