"""
Repora Repository URLs
"""
from django.urls import path
from .views import ResolveRepositoryView, RepositoryDetailView

urlpatterns = [
    path('resolve/', ResolveRepositoryView.as_view(), name='repo-resolve'),
    path('<int:pk>/', RepositoryDetailView.as_view(), name='repo-detail'),
]
