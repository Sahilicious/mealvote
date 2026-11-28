from django.urls import path

from .views import PublicCanteenDetailView, PublicCanteenMenuListView


urlpatterns = [
    path("<int:canteen_id>/", PublicCanteenDetailView.as_view(), name="public-canteen-detail"),
    path("<int:canteen_id>/menus/", PublicCanteenMenuListView.as_view(), name="public-canteen-menus"),
]
