from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/', include('cafeteria.api.urls')),
    path('', include('cafeteria.urls')),
]
