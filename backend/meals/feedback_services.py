from django.db import IntegrityError, transaction
from django.utils import timezone

from .models import DailyMenu, MealFeedback, MenuOption, Vote


class FeedbackRuleError(Exception):
    def __init__(self, field, message, *, status_code=400):
        self.field = field
        self.status_code = status_code
        super().__init__(message)


@transaction.atomic
def save_menu_feedback(*, menu_id, customer, rating=None, comment=None, menu_option=None, update_only=False):
    try:
        menu = DailyMenu.objects.select_for_update().select_related("canteen").get(pk=menu_id)
    except DailyMenu.DoesNotExist as exc:
        raise FeedbackRuleError("menu", "Menu not found.", status_code=404) from exc
    if menu.status not in (DailyMenu.Status.OPEN, DailyMenu.Status.CLOSED):
        raise FeedbackRuleError("menu", "Feedback is available only for a published menu.")
    if menu.menu_date >= timezone.localdate():
        raise FeedbackRuleError("menu", "Feedback can be submitted after the meal date has passed.")

    vote = Vote.objects.filter(daily_menu=menu, customer=customer).first()
    if vote is None:
        if update_only:
            raise FeedbackRuleError("feedback", "Feedback was not found.", status_code=404)
        raise FeedbackRuleError("menu", "You must vote for this menu before submitting feedback.")
    if menu_option is not None:
        option = MenuOption.objects.filter(pk=menu_option.pk, daily_menu=menu).first()
        if option is None:
            raise FeedbackRuleError("menu_option_id", "Choose an option belonging to this menu.")
        if vote.menu_option_id != option.pk:
            raise FeedbackRuleError("menu_option_id", "Feedback must be for the dish you voted for.")
    else:
        option = MenuOption.objects.select_related("dish").get(pk=vote.menu_option_id)

    feedback = MealFeedback.objects.filter(
        customer=customer,
        dish=option.dish,
        meal_date=menu.menu_date,
    ).first()
    if feedback and feedback.canteen_id != menu.canteen_id:
        raise FeedbackRuleError(
            "menu",
            "Feedback for this dish and date already exists under the current feedback uniqueness rule.",
        )
    if update_only and feedback is None:
        raise FeedbackRuleError("feedback", "Submit feedback before trying to edit it.", status_code=404)

    if feedback is None:
        if rating is None:
            raise FeedbackRuleError("rating", "A rating is required.")
        try:
            with transaction.atomic():
                feedback = MealFeedback.objects.create(
                    canteen=menu.canteen,
                    dish=option.dish,
                    customer=customer,
                    rating=rating,
                    comment=comment or "",
                    meal_date=menu.menu_date,
                )
        except IntegrityError as exc:
            constraint_name = getattr(getattr(getattr(exc, "__cause__", None), "diag", None), "constraint_name", None)
            if constraint_name == "uniq_customer_dish_feedback_day":
                raise FeedbackRuleError(
                    "feedback", "Feedback for this dish and date has already been submitted."
                ) from exc
            raise
        return feedback, True

    update_fields = []
    if rating is not None:
        feedback.rating = rating
        update_fields.append("rating")
    if comment is not None:
        feedback.comment = comment
        update_fields.append("comment")
    if update_fields:
        feedback.save(update_fields=update_fields)
    return feedback, False
