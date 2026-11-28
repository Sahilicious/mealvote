from collections import Counter, defaultdict
from datetime import timedelta

from django.db.models import Avg, Count
from django.utils import timezone

from .menu_services import build_vote_results_for_menus
from .models import DailyMenu, MealFeedback, MenuOption, Vote


HISTORY_DAYS = 180
PRIOR_STRENGTH = 3
RECENCY_HALF_LIFE_DAYS = 60
UPCOMING_DAYS = 30
BACKTEST_MENU_LIMIT = 30
PUBLISHED_STATUSES = (DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED)


def _menu_options(menu):
    return list(menu.options.all())


def _estimate_option(option, target_date, observations):
    cutoff = target_date - timedelta(days=HISTORY_DAYS)
    prior_observations = [row for row in observations if cutoff <= row["date"] < target_date]
    same_dish = [row for row in prior_observations if row["dish_id"] == option.dish_id]
    weekday = target_date.weekday()
    category_history = [
        row for row in prior_observations
        if row["category"] == option.dish.category and row["date"].weekday() == weekday
    ]
    canteen_weekday_history = [
        row for row in prior_observations if row["date"].weekday() == weekday
    ]

    if category_history:
        prior = category_history
        prior_source = "category_same_weekday"
    elif canteen_weekday_history:
        prior = canteen_weekday_history
        prior_source = "canteen_same_weekday"
    else:
        prior = prior_observations
        prior_source = "canteen_all_days" if prior else "no_history"

    def weighted_mean(rows):
        weights = [0.5 ** ((target_date - row["date"]).days / RECENCY_HALF_LIFE_DAYS) for row in rows]
        total_weight = sum(weights)
        return (
            sum(row["votes"] * weight for row, weight in zip(rows, weights)) / total_weight,
            total_weight,
        ) if rows else (0.0, 0.0)

    same_dish_mean, same_dish_weight = weighted_mean(same_dish)
    prior_mean, _prior_weight = weighted_mean(prior)
    if prior:
        dish_weighted_votes = sum(
            row["votes"] * 0.5 ** ((target_date - row["date"]).days / RECENCY_HALF_LIFE_DAYS)
            for row in same_dish
        )
        estimate = (dish_weighted_votes + PRIOR_STRENGTH * prior_mean) / (
            same_dish_weight + PRIOR_STRENGTH
        )
    else:
        estimate = same_dish_mean

    sample_count = len(same_dish)
    confidence = "high" if sample_count >= 10 else "medium" if sample_count >= 3 else "low" if prior else "none"
    return {
        "option_id": option.pk,
        "dish_id": option.dish_id,
        "dish_name": option.dish.name,
        "category": option.dish.category,
        "display_order": option.display_order,
        "estimated_votes": round(estimate, 2),
        "same_dish_history_count": sample_count,
        "prior_history_count": len(prior),
        "prior_source": prior_source,
        "confidence": confidence,
        "explanation": (
            f"Smoothed from {sample_count} earlier published option(s) for this dish and "
            f"{len(prior)} option(s) in the {prior_source.replace('_', ' ')} baseline. "
            "Only completed voting menus dated before the target meal are used."
        ),
    }


def _load_observations(canteen, *, before_date, start_date):
    rows = (
        MenuOption.objects.filter(
            daily_menu__canteen=canteen,
            daily_menu__status__in=PUBLISHED_STATUSES,
            daily_menu__voting_deadline__lte=timezone.now(),
            daily_menu__menu_date__gte=start_date,
            daily_menu__menu_date__lt=before_date,
        )
        .values("dish_id", "dish__category", "daily_menu__menu_date")
        .annotate(votes=Count("votes"))
        .order_by("daily_menu__menu_date", "dish_id")
    )
    return [
        {"dish_id": row["dish_id"], "category": row["dish__category"], "date": row["daily_menu__menu_date"], "votes": row["votes"]}
        for row in rows
    ]


def _estimate_menu(menu, observations):
    options = [_estimate_option(option, menu.menu_date, observations) for option in _menu_options(menu)]
    return {
        "menu_id": menu.pk,
        "menu_date": menu.menu_date.isoformat(),
        "menu_status": menu.status,
        "total_estimated_votes": round(sum(item["estimated_votes"] for item in options), 2),
        "options": options,
        "interpretation": "Expected voting interest only; votes are not confirmed attendance or meal quantities.",
    }


def build_canteen_analytics(canteen, *, start_date, end_date, dish_id=None, menu_id=None):
    """Return aggregate analytics; never selects or serializes a customer's identity."""
    today = timezone.localdate()
    now = timezone.now()
    published = DailyMenu.objects.filter(canteen=canteen, status__in=PUBLISHED_STATUSES)
    if menu_id is not None:
        published = published.filter(pk=menu_id)
    published_in_range = published.filter(menu_date__range=(start_date, end_date))
    completed = published_in_range.filter(voting_deadline__lte=now, menu_date__lte=today)

    completed_menus = list(
        completed.annotate(total_votes=Count("votes"))
        .prefetch_related("options__dish")
        .order_by("menu_date", "id")
    )
    totals_by_date = {menu.menu_date.isoformat(): 0 for menu in completed_menus}
    daily_vote_rows = Vote.objects.filter(daily_menu__in=completed)
    if dish_id is not None:
        daily_vote_rows = daily_vote_rows.filter(menu_option__dish_id=dish_id)
    for row in (
        daily_vote_rows.values("daily_menu__menu_date")
        .annotate(vote_count=Count("id"))
        .order_by("daily_menu__menu_date")
    ):
        totals_by_date[row["daily_menu__menu_date"].isoformat()] = row["vote_count"]
    historical_votes = [
        {"date": day, "vote_count": count} for day, count in sorted(totals_by_date.items())
    ]
    participation = (
        sum(menu.total_votes for menu in completed_menus) / len(completed_menus)
        if completed_menus else None
    )

    vote_rows = Vote.objects.filter(daily_menu__in=completed)
    if dish_id is not None:
        vote_rows = vote_rows.filter(menu_option__dish_id=dish_id)
    popular_rows = list(
        vote_rows.values("menu_option__dish_id", "menu_option__dish__name", "menu_option__dish__category")
        .annotate(vote_count=Count("id"))
        .order_by("-vote_count", "menu_option__dish__name", "menu_option__dish_id")[:20]
    )
    feedback_rows = MealFeedback.objects.filter(canteen=canteen, meal_date__range=(start_date, end_date))
    if dish_id is not None:
        feedback_rows = feedback_rows.filter(dish_id=dish_id)
    ratings_by_dish = {
        row["dish_id"]: {"average_rating": round(row["average_rating"], 2), "rating_count": row["rating_count"]}
        for row in feedback_rows.values("dish_id").annotate(average_rating=Avg("rating"), rating_count=Count("id"))
    }
    popular_dishes = [
        {
            "dish_id": row["menu_option__dish_id"],
            "dish_name": row["menu_option__dish__name"],
            "category": row["menu_option__dish__category"],
            "vote_count": row["vote_count"],
            **ratings_by_dish.get(row["menu_option__dish_id"], {"average_rating": None, "rating_count": 0}),
        }
        for row in popular_rows
    ]

    options_qs = MenuOption.objects.filter(daily_menu__in=completed)
    if dish_id is not None:
        options_qs = options_qs.filter(dish_id=dish_id)
    if menu_id is None:
        # Keep dashboard payload bounded and useful for recent comparison.
        recent_menu_ids = list(completed.order_by("-menu_date", "-id").values_list("id", flat=True)[:30])
        options_qs = options_qs.filter(daily_menu_id__in=recent_menu_ids)
    distribution = [
        {
            "menu_id": row["daily_menu_id"],
            "menu_date": row["daily_menu__menu_date"],
            "dish_id": row["dish_id"],
            "dish_name": row["dish__name"],
            "display_order": row["display_order"],
            "vote_count": row["vote_count"],
        }
        for row in options_qs.values(
            "daily_menu_id", "daily_menu__menu_date", "dish_id", "dish__name", "display_order"
        ).annotate(vote_count=Count("votes")).order_by("-daily_menu__menu_date", "daily_menu_id", "display_order")
    ]

    results = build_vote_results_for_menus(completed_menus)
    winners = Counter()
    outcomes = Counter()
    for result in results:
        outcomes[result["winner_status"]] += 1
        if result["winner_status"] == "winner":
            winners[result["winning_options"][0]["dish_name"]] += 1
    winner_trends = {
        "outcomes": {key: outcomes.get(key, 0) for key in ("winner", "tie", "no_votes")},
        "winning_dishes": [
            {"dish_name": name, "win_count": count}
            for name, count in sorted(winners.items(), key=lambda item: (-item[1], item[0]))[:10]
        ],
    }
    rating_summary = feedback_rows.aggregate(average_rating=Avg("rating"), rating_count=Count("id"))

    max_target_date = today + timedelta(days=UPCOMING_DAYS)
    backtest_menus = completed_menus[-BACKTEST_MENU_LIMIT:]
    earliest_target = min([today, *(menu.menu_date for menu in backtest_menus)])
    observations = _load_observations(
        canteen,
        before_date=max_target_date + timedelta(days=1),
        start_date=earliest_target - timedelta(days=HISTORY_DAYS),
    )
    upcoming = published.filter(
        menu_date__gte=max(today, start_date),
        menu_date__lte=min(today + timedelta(days=UPCOMING_DAYS), end_date),
    ).prefetch_related("options__dish").order_by("menu_date", "id")
    if dish_id is not None:
        upcoming = upcoming.filter(options__dish_id=dish_id).distinct()
    demand_estimates = []
    for menu in upcoming:
        estimate = _estimate_menu(menu, observations)
        if dish_id is not None:
            estimate["options"] = [item for item in estimate["options"] if item["dish_id"] == dish_id]
            estimate["total_estimated_votes"] = round(sum(item["estimated_votes"] for item in estimate["options"]), 2)
        demand_estimates.append(estimate)

    estimate_vs_actual = []
    actuals_by_menu = defaultdict(dict)
    for row in (
        Vote.objects.filter(daily_menu__in=backtest_menus)
        .values("daily_menu_id", "menu_option_id")
        .annotate(actual_votes=Count("id"))
    ):
        actuals_by_menu[row["daily_menu_id"]][row["menu_option_id"]] = row["actual_votes"]
    for menu in backtest_menus:
        menu_observations = [row for row in observations if row["date"] < menu.menu_date]
        forecast = _estimate_menu(menu, menu_observations)
        actual_by_option = actuals_by_menu[menu.pk]
        comparisons = []
        for predicted in forecast["options"]:
            if dish_id is not None and predicted["dish_id"] != dish_id:
                continue
            comparisons.append({
                "option_id": predicted["option_id"],
                "dish_id": predicted["dish_id"],
                "dish_name": predicted["dish_name"],
                "estimated_votes": predicted["estimated_votes"],
                "actual_votes": actual_by_option.get(predicted["option_id"], 0),
                "confidence": predicted["confidence"],
            })
        estimate_vs_actual.append({"menu_id": menu.pk, "menu_date": menu.menu_date.isoformat(), "options": comparisons})

    return {
        "canteen_id": canteen.pk,
        "canteen_name": canteen.name,
        "filters": {
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "dish_id": dish_id,
            "menu_id": menu_id,
        },
        "historical_votes_by_date": historical_votes,
        "popular_dishes": popular_dishes,
        "recent_option_distribution": distribution,
        "average_voting_participation": round(participation, 2) if participation is not None else None,
        "completed_menu_count": len(completed_menus),
        "winner_trends": winner_trends,
        "customer_satisfaction": {
            "average_rating": round(rating_summary["average_rating"], 2) if rating_summary["average_rating"] is not None else None,
            "rating_count": rating_summary["rating_count"],
        },
        "demand_estimates": demand_estimates,
        "estimate_vs_actual": estimate_vs_actual,
        "estimation_method": {
            "history_days": HISTORY_DAYS,
            "same_dish_minimum_for_medium_confidence": 3,
            "same_dish_high_confidence_threshold": 10,
            "prior_strength_observations": PRIOR_STRENGTH,
            "recency_half_life_days": RECENCY_HALF_LIFE_DAYS,
            "note": "Estimated votes are an interest signal, not attendance, servings, inventory, or a guaranteed meal count.",
        },
    }
