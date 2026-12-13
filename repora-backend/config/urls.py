"""
Repora Backend URL Configuration (v0.2 Change Intelligence)
"""
from django.contrib import admin
from django.urls import path, include
from apps.repositories.views import HealthCheckView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/health/', HealthCheckView.as_view(), name='health-check'),
    path('api/repositories/', include('apps.repositories.urls')),
    path('api/repositories/', include('apps.analysis.urls')),
    path('api/repositories/', include('apps.search.urls')),
    path('api/repositories/', include('apps.ai.urls')),
    # Direct aliases for Section 14 requirements
    path('api/analysis/', include('apps.analysis.urls')),
    path('api/ai/', include('apps.ai.urls')),
]
