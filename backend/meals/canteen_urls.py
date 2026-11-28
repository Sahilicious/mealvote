from django.urls import path

from .views import (
    CanteenChefAssignmentView,
    CanteenDailyMenuListCreateView,
    CanteenDetailView,
    CanteenFeedbackListView,
    CanteenListCreateView,
    CanteenMemberListView,
    CanteenStatusView,
)


urlpatterns = [
    path("", CanteenListCreateView.as_view(), name="canteen-list-create"),
    path("<int:canteen_id>/menus/", CanteenDailyMenuListCreateView.as_view(), name="canteen-menu-list-create"),
    path("<int:canteen_id>/feedback/", CanteenFeedbackListView.as_view(), name="canteen-feedback"),
    path("<int:pk>/", CanteenDetailView.as_view(), name="canteen-detail"),
    path("<int:canteen_id>/status/", CanteenStatusView.as_view(), name="canteen-status"),
    path("<int:canteen_id>/chefs/", CanteenChefAssignmentView.as_view(), name="canteen-chef-assign"),
    path(
        "<int:canteen_id>/chefs/<int:chef_id>/",
        CanteenChefAssignmentView.as_view(),
        name="canteen-chef-remove",
    ),
    path("<int:canteen_id>/members/", CanteenMemberListView.as_view(), name="canteen-members"),
]
