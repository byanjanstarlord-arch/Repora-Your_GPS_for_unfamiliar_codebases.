"""
Repora Search URLs
"""
from django.urls import path
from .views import CodeSearchView

urlpatterns = [
    path('<int:pk>/search/', CodeSearchView.as_view(), name='analysis-search'),
]
