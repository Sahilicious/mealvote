from django.urls import path

from .views import (
    CanteenChefAssignmentView,
    CanteenChefRemovalView,
    CanteenDailyMenuListCreateView,
    CanteenDetailView,
    CanteenFeedbackListView,
    CanteenListCreateView,
    CanteenMemberListView,
    CanteenStatusView,
    CanteenQRCodeView,
    CanteenAnalyticsView,
)


urlpatterns = [
    path("", CanteenListCreateView.as_view(), name="canteen-list-create"),
    path("<int:canteen_id>/menus/", CanteenDailyMenuListCreateView.as_view(), name="canteen-menu-list-create"),
    path("<int:canteen_id>/feedback/", CanteenFeedbackListView.as_view(), name="canteen-feedback"),
    path("<int:canteen_id>/qr/", CanteenQRCodeView.as_view(), name="canteen-qr"),
    path("<int:canteen_id>/analytics/", CanteenAnalyticsView.as_view(), name="canteen-analytics"),
    path("<int:pk>/", CanteenDetailView.as_view(), name="canteen-detail"),
    path("<int:canteen_id>/status/", CanteenStatusView.as_view(), name="canteen-status"),
    path("<int:canteen_id>/chefs/", CanteenChefAssignmentView.as_view(), name="canteen-chef-assign"),
    path(
        "<int:canteen_id>/chefs/<int:chef_id>/",
        CanteenChefRemovalView.as_view(),
        name="canteen-chef-remove",
    ),
    path("<int:canteen_id>/members/", CanteenMemberListView.as_view(), name="canteen-members"),
]
