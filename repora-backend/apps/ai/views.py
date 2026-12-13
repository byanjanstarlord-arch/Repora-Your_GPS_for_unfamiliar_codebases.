"""
Repora AI Views (v0.2 Change Intelligence)
"""
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import serializers, status
from django.shortcuts import get_object_or_404
from apps.analysis.models import RepositoryAnalysis, Issue, PullRequest
from core.exceptions import ReporaException
from .services import AIChatService
from apps.analysis.issue_engine import IssueAnalysisEngine
from apps.analysis.impact_engine import ImpactEngine
from apps.analysis.test_engine import TestEngine

def analysis_for(pk):
    pk = serializers.IntegerField(min_value=1, max_value=2**63 - 1).run_validation(pk)
    return get_object_or_404(RepositoryAnalysis, pk=pk, status="completed", repository__is_private=False)


class TurnSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=("user", "assistant"))
    content = serializers.CharField(max_length=12000)


class AskSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=2000)
    conversation = TurnSerializer(many=True, max_length=8, required=False)
    issue_number = serializers.IntegerField(min_value=1, max_value=2**31 - 1, required=False)
    pr_number = serializers.IntegerField(min_value=1, max_value=2**31 - 1, required=False)


def selected_resource(model, analysis, request_data, number_field, id_field):
    query = {"repository": analysis.repository}
    if request_data.get(number_field) is not None:
        query[f"github_{number_field}"] = serializers.IntegerField(min_value=1, max_value=2**31 - 1).run_validation(
            request_data[number_field]
        )
    else:
        query["pk"] = serializers.IntegerField(min_value=1, max_value=2**63 - 1).run_validation(
            request_data.get(id_field)
        )
    resource = get_object_or_404(model, **query)
    expected = resource.analysis_snapshot.get("analysis_id")
    if expected and expected != analysis.id:
        raise ReporaException("This investigation belongs to a different repository snapshot.", status_code=409)
    return resource


class AskReporaAIView(APIView):
    def post(self, request, pk):
        analysis = analysis_for(pk)
        serializer = AskSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        context = None
        for field, model, id_field in (("issue_number", Issue, "issue_id"), ("pr_number", PullRequest, "pr_id")):
            if field in data:
                resource = selected_resource(model, analysis, data, field, id_field)
                context = {**resource.analysis_snapshot, "title": resource.title, "number": data[field]}
                break
        conversation = [{**turn, "content": turn["content"][:1600]} for turn in data.get("conversation", [])[-6:]]
        return Response(AIChatService().answer_question(analysis, data["question"], conversation, context))


class IssuePlanAIView(APIView):
    def post(self, request):
        analysis_id = request.data.get('analysis_id')
        analysis = analysis_for(analysis_id)
        issue = selected_resource(Issue, analysis, request.data, "issue_number", "issue_id")
        ranked = issue.analysis_snapshot.get("related_files")
        if ranked is None:
            ranked = IssueAnalysisEngine.rank_related_files(analysis, issue.title, issue.body)
        suggested_tests = issue.analysis_snapshot.get("suggested_tests")
        if suggested_tests is None:
            suggested_tests = TestEngine.find_suggested_tests(analysis, [rf["file"] for rf in ranked])

        service = AIChatService()
        plan_data = service.plan_issue(
            analysis,
            {"github_issue_number": issue.github_issue_number, "title": issue.title, "body": issue.body},
            ranked,
            suggested_tests
        )
        return Response(plan_data)


class PRImpactSummaryAIView(APIView):
    def post(self, request):
        analysis_id = request.data.get('analysis_id')
        analysis = analysis_for(analysis_id)
        pr = selected_resource(PullRequest, analysis, request.data, "pr_number", "pr_id")

        changed_files = list(pr.changed_files.values('file_path', 'change_type', 'is_test'))
        impact_data = pr.analysis_snapshot.get("impact")
        if impact_data is None:
            impact_data = ImpactEngine.calculate_impact(analysis, [cf["file_path"] for cf in changed_files])
        risk = getattr(pr, "risk_assessment", None)
        risk_data = {"risk_level": risk.risk_level, "reasons": risk.signals.get("reasons", [risk.explanation])} if risk else {}

        service = AIChatService()
        summary_data = service.summarize_pr_impact(
            analysis,
            {"github_pr_number": pr.github_pr_number, "title": pr.title, "body": pr.body, "additions": pr.additions, "deletions": pr.deletions},
            changed_files,
            impact_data,
            risk_data
        )
        return Response(summary_data)


class ChangePlanAIView(APIView):
    def post(self, request):
        analysis_id = request.data.get('analysis_id')
        file_path = serializers.CharField(max_length=1024, allow_blank=True).run_validation(request.data.get('file_path', ''))
        symbol_name = serializers.CharField(max_length=255, allow_blank=True).run_validation(request.data.get('symbol_name', ''))
        analysis = analysis_for(analysis_id)

        question = f"What could break if I modify {symbol_name + ' in ' if symbol_name else ''}{file_path}? What is the safest implementation approach and what tests should I add?"
        service = AIChatService()
        res = service.answer_question(analysis, question)
        return Response(res)


class ExplainRiskAIView(APIView):
    def post(self, request):
        pr_number = request.data.get('pr_number')
        analysis_id = request.data.get('analysis_id')
        analysis = analysis_for(analysis_id)
        pr = get_object_or_404(PullRequest, repository=analysis.repository, github_pr_number=pr_number)

        risk = getattr(pr, 'risk_assessment', None)
        reasons = risk.signals.get("reasons", [risk.explanation]) if risk and risk.signals else ["Analysis in progress."]

        question = f"Explain in detail the risk assessment for Pull Request #{pr.github_pr_number} ('{pr.title}'). The risk level is {risk.risk_level if risk else 'unknown'}. Reasons: {', '.join(reasons)}"
        service = AIChatService()
        res = service.answer_question(analysis, question)
        return Response(res)


class SuggestTestsAIView(APIView):
    def post(self, request):
        analysis_id = request.data.get('analysis_id')
        target_files = serializers.ListField(child=serializers.CharField(max_length=1024), max_length=50).run_validation(request.data.get('files', []))
        analysis = analysis_for(analysis_id)

        suggested = TestEngine.find_suggested_tests(analysis, target_files)
        return Response({"files": target_files, "suggested_tests": suggested})
