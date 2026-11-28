from django.urls import path

from .views import DailyMenuDetailView, DailyMenuPublishView


urlpatterns = [
    path("<int:menu_id>/", DailyMenuDetailView.as_view(), name="menu-detail"),
    path("<int:menu_id>/publish/", DailyMenuPublishView.as_view(), name="menu-publish"),
]
