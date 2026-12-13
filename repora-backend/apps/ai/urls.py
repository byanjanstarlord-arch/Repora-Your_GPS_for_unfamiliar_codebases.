"""
Repora AI URLs (v0.2 Change Intelligence)
"""
from django.urls import path
from .views import (
    AskReporaAIView,
    IssuePlanAIView,
    PRImpactSummaryAIView,
    ChangePlanAIView,
    ExplainRiskAIView,
    SuggestTestsAIView
)

urlpatterns = [
    # v0.1 Ask AI
    path('<int:pk>/ask/', AskReporaAIView.as_view(), name='analysis-ask-ai'),

    # v0.2 Change Planning AI
    path('issue-plan/', IssuePlanAIView.as_view(), name='ai-issue-plan'),
    path('pr-impact-summary/', PRImpactSummaryAIView.as_view(), name='ai-pr-impact-summary'),
    path('change-plan/', ChangePlanAIView.as_view(), name='ai-change-plan'),
    path('explain-risk/', ExplainRiskAIView.as_view(), name='ai-explain-risk'),
    path('suggest-tests/', SuggestTestsAIView.as_view(), name='ai-suggest-tests'),
]
