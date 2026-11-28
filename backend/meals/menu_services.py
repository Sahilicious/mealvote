from django.db import transaction
from django.db.models import Count
from django.utils import timezone

from .models import Canteen, DailyMenu, MenuOption, User, Vote
from .permissions import filter_canteen_queryset


class MenuStateError(Exception):
    """Raised when a menu operation is not allowed in its current state."""


class VotingRuleError(Exception):
    def __init__(self, field, message):
        self.field = field
        super().__init__(message)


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


@transaction.atomic
def cast_vote(*, menu_id, customer, menu_option):
    # Serializing vote writes on the menu row makes first-vote creation and
    # subsequent vote changes safe when requests for the same menu race.
    menu = DailyMenu.objects.select_for_update().get(pk=menu_id)
    canteen = Canteen.objects.select_for_update().get(pk=menu.canteen_id)

    if menu.status != DailyMenu.Status.OPEN:
        raise VotingRuleError("menu", "Voting is available only for a published menu that is open.")
    if not canteen.is_active:
        raise VotingRuleError("menu", "Voting is unavailable because this canteen is inactive.")
    if menu.voting_deadline <= timezone.now():
        raise VotingRuleError("menu", "The voting deadline has passed.")

    option = MenuOption.objects.filter(pk=menu_option.pk, daily_menu_id=menu.pk).first()
    if option is None:
        raise VotingRuleError("menu_option_id", "Choose an option belonging to this menu.")

    vote, created = Vote.objects.get_or_create(
        daily_menu=menu,
        customer=customer,
        defaults={"menu_option": option},
    )
    changed = created or vote.menu_option_id != option.pk
    if not created and changed:
        vote.menu_option = option
        vote.save(update_fields=("menu_option", "updated_at"))
    return vote, created, changed


def _format_vote_results(menu, counts, *, now):
    options = [
        {
            "option_id": option.pk,
            "dish_id": option.dish_id,
            "dish_name": option.dish.name,
            "display_order": option.display_order,
            "vote_count": counts.get(option.pk, 0),
        }
        for option in menu.options.all()
    ]
    total_vote_count = sum(option["vote_count"] for option in options)
    highest_count = max((option["vote_count"] for option in options), default=0)
    winning_options = (
        [option for option in options if option["vote_count"] == highest_count]
        if highest_count
        else []
    )
    winner_status = (
        "no_votes" if not total_vote_count else "tie" if len(winning_options) > 1 else "winner"
    )
    return {
        "menu_id": menu.pk,
        "canteen_id": menu.canteen_id,
        "canteen_name": menu.canteen.name,
        "menu_date": menu.menu_date,
        "voting_deadline": menu.voting_deadline,
        "menu_status": menu.status,
        "voting_status": (
            "open"
            if menu.status == DailyMenu.Status.OPEN and menu.voting_deadline > now
            else "closed"
        ),
        "total_vote_count": total_vote_count,
        "options": options,
        "winner_status": winner_status,
        "winning_options": winning_options,
    }


def build_vote_results(menu):
    counts = dict(
        Vote.objects.filter(daily_menu=menu)
        .values("menu_option_id")
        .annotate(total=Count("id"))
        .values_list("menu_option_id", "total")
    )
    return _format_vote_results(menu, counts, now=timezone.now())


def build_vote_results_for_menus(menus):
    menus = list(menus)
    if not menus:
        return []
    counts_by_menu = {}
    for menu_id, option_id, total in (
        Vote.objects.filter(daily_menu_id__in=[menu.pk for menu in menus])
        .values("daily_menu_id", "menu_option_id")
        .annotate(total=Count("id"))
        .values_list("daily_menu_id", "menu_option_id", "total")
    ):
        counts_by_menu.setdefault(menu_id, {})[option_id] = total
    now = timezone.now()
    return [
        _format_vote_results(menu, counts_by_menu.get(menu.pk, {}), now=now)
        for menu in menus
    ]
