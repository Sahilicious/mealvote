from django.urls import path

from .views import ChefMenuResultsView


urlpatterns = [
    path("menus/results/", ChefMenuResultsView.as_view(), name="chef-menu-results"),
]
