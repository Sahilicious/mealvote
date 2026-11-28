from django.db import transaction
from django.utils import timezone

from .models import DailyMenu, MenuOption, User
from .permissions import filter_canteen_queryset


class MenuStateError(Exception):
    """Raised when a menu operation is not allowed in its current state."""


def visible_daily_menus(user):
    queryset = DailyMenu.objects.select_related("canteen").prefetch_related("options__dish")
    if not user or not user.is_authenticated:
        return queryset.none()
    if user.role == User.Role.PLATFORM_ADMIN:
        return queryset
    if user.role in (User.Role.CANTEEN_OWNER, User.Role.CHEF):
        return filter_canteen_queryset(queryset, user, canteen_lookup="canteen")
    if user.role == User.Role.CUSTOMER:
        return queryset.filter(
            canteen__is_active=True,
            status__in=(DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED),
        )
    return queryset.none()


def manageable_daily_menus(user):
    queryset = DailyMenu.objects.select_related("canteen").prefetch_related("options__dish")
    if not user or not user.is_authenticated:
        return queryset.none()
    if user.role == User.Role.PLATFORM_ADMIN:
        return queryset
    if user.role == User.Role.CANTEEN_OWNER:
        return queryset.filter(canteen__owner=user)
    return queryset.none()


@transaction.atomic
def update_daily_menu(menu, changes):
    menu = DailyMenu.objects.select_for_update().get(pk=menu.pk)
    if menu.status != DailyMenu.Status.DRAFT:
        raise MenuStateError("Only draft menus can be updated.")
    if menu.votes.exists():
        raise MenuStateError("A menu with votes cannot be updated.")

    dishes = changes.pop("options", None)
    for field, value in changes.items():
        setattr(menu, field, value)
    menu.save()

    if dishes is not None:
        menu.options.all().delete()
        MenuOption.objects.bulk_create(
            [
                MenuOption(daily_menu=menu, dish=dish, display_order=index)
                for index, dish in enumerate(dishes, start=1)
            ]
        )
    return menu


@transaction.atomic
def publish_daily_menu(menu):
    menu = DailyMenu.objects.select_for_update().get(pk=menu.pk)
    if menu.status != DailyMenu.Status.DRAFT:
        raise MenuStateError("Only draft menus can be published.")
    if menu.menu_date < timezone.localdate():
        raise MenuStateError("A menu for a past date cannot be published.")
    if menu.voting_deadline <= timezone.now():
        raise MenuStateError("The voting deadline must be in the future before publishing.")
    if menu.options.count() != 4:
        raise MenuStateError("A menu must contain exactly four distinct dishes before publishing.")

    menu.status = DailyMenu.Status.OPEN
    menu.save(update_fields=("status",))
    return menu


@transaction.atomic
def delete_daily_menu(menu):
    menu = DailyMenu.objects.select_for_update().get(pk=menu.pk)
    if menu.status != DailyMenu.Status.DRAFT:
        raise MenuStateError("Only draft menus can be deleted.")
    if menu.votes.exists():
        raise MenuStateError("A menu with votes cannot be deleted.")
    menu.delete()
