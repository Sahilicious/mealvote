from django.urls import path

from .views import (
    DailyMenuDetailView,
    DailyMenuPublishView,
    MenuMyVoteView,
    MenuVoteResultsView,
    MenuVoteView,
)


urlpatterns = [
    path("<int:menu_id>/votes/", MenuVoteView.as_view(), name="menu-vote"),
    path("<int:menu_id>/votes/me/", MenuMyVoteView.as_view(), name="menu-my-vote"),
    path("<int:menu_id>/votes/results/", MenuVoteResultsView.as_view(), name="menu-vote-results"),
    path("<int:menu_id>/", DailyMenuDetailView.as_view(), name="menu-detail"),
    path("<int:menu_id>/publish/", DailyMenuPublishView.as_view(), name="menu-publish"),
]
