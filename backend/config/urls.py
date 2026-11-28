from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/health/", include("health.urls")),
    path("api/v1/auth/", include("meals.urls")),
    path("api/v1/canteens/", include("meals.canteen_urls")),
    path("api/v1/public/canteens/", include("meals.public_canteen_urls")),
    path("api/v1/menus/", include("meals.menu_urls")),
    path("api/v1/chef/", include("meals.chef_urls")),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),
]
