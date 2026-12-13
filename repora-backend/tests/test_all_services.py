"""
Comprehensive Test Suite for Repora Backend
Tests URL validation, analyzers, security/secret redaction, graph building, search, AI validation, and caching.
"""
from django.test import TestCase
from apps.repositories.services import parse_and_validate_github_url
from apps.repositories.models import Repository
from apps.analysis.models import RepositoryAnalysis, RepositoryFile, Symbol, Relationship
from apps.analysis.analyzers.python_analyzer import PythonAnalyzer
from apps.analysis.analyzers.javascript_analyzer import JavaScriptAnalyzer
from apps.analysis.analyzers.typescript_analyzer import TypeScriptAnalyzer
from apps.analysis.analyzers.generic_analyzer import GenericAnalyzer
from apps.analysis.graph import build_architecture_graph
from apps.analysis.services import RepositoryAnalysisService
from apps.search.services import CodeSearchService
from apps.ai.validators import validate_ai_response, extract_citations
from apps.ai.services import AIChatService
from core.security import is_secret_file, redact_secrets
from core.exceptions import ReporaException, GitHubRateLimitException


class URLValidationTests(TestCase):
    def test_valid_repo_urls(self):
        # Base repo
        res = parse_and_validate_github_url("https://github.com/facebook/react")
        self.assertEqual(res["owner"], "facebook")
        self.assertEqual(res["repository"], "react")
        self.assertEqual(res["full_name"], "facebook/react")

        # Trailing slash
        res = parse_and_validate_github_url("https://github.com/facebook/react/")
        self.assertEqual(res["owner"], "facebook")
        self.assertEqual(res["repository"], "react")

        # Branch URL
        res = parse_and_validate_github_url("https://github.com/django/django/tree/main")
        self.assertEqual(res["branch"], "main")

        # File URL
        res = parse_and_validate_github_url("https://github.com/django/django/blob/main/setup.py")
        self.assertEqual(res["subpath"], "setup.py")

        # Issue URL
        res = parse_and_validate_github_url("https://github.com/django/django/issues/123")
        self.assertEqual(res["full_name"], "django/django")

    def test_invalid_urls(self):
        # Non-github URL
        with self.assertRaises(ReporaException):
            parse_and_validate_github_url("https://gitlab.com/owner/repo")

        # Root GitHub URL
        with self.assertRaises(ReporaException):
            parse_and_validate_github_url("https://github.com")

        # Reserved word / Profile only
        with self.assertRaises(ReporaException):
            parse_and_validate_github_url("https://github.com/settings")

        with self.assertRaises(ReporaException):
            parse_and_validate_github_url("https://github.com/facebook")


class SecuritySecretRedactionTests(TestCase):
    def test_secret_file_detection(self):
        self.assertTrue(is_secret_file(".env"))
        self.assertTrue(is_secret_file(".env.production"))
        self.assertTrue(is_secret_file("id_rsa"))
        self.assertTrue(is_secret_file("secrets/cert.pem"))
        self.assertTrue(is_secret_file("service-account.json"))
        self.assertFalse(is_secret_file("src/main.py"))
        self.assertFalse(is_secret_file("package.json"))

    def test_secret_redaction(self):
        sample_code = """
        AWS_KEY = "AKIA1234567890ABCDEF"
        api_key: "sk_live_abcdef1234567890"
        db_url = "postgres://admin:supersecretpassword@localhost:5432/mydb"
        """
        redacted = redact_secrets(sample_code)
        self.assertNotIn("AKIA1234567890ABCDEF", redacted)
        self.assertIn("[REDACTED_AWS_KEY]", redacted)
        self.assertNotIn("supersecretpassword", redacted)
        self.assertIn("[REDACTED_PASSWORD]", redacted)


class CodeAnalyzerTests(TestCase):
    def test_python_analyzer(self):
        analyzer = PythonAnalyzer()
        self.assertTrue(analyzer.can_handle("app/views.py"))
        self.assertFalse(analyzer.can_handle("app/index.js"))

        code = '''
import os
from django.db import models

class UserProfile(models.Model):
    name = models.CharField(max_length=100)

    def get_display_name(self):
        return self.name

def register_user(request):
    """Handles registration."""
    pass

if __name__ == '__main__':
    print("Running")
'''
        res = analyzer.analyze(code, "app/views.py")
        symbols = {s["name"]: s for s in res["symbols"]}
        self.assertIn("UserProfile", symbols)
        self.assertEqual(symbols["UserProfile"]["symbol_type"], "model")
        self.assertIn("register_user", symbols)
        self.assertEqual(symbols["register_user"]["symbol_type"], "function")
        self.assertTrue(res["metadata"]["has_main"])
        self.assertIn("Django", res["metadata"]["framework_hints"])

    def test_javascript_analyzer(self):
        analyzer = JavaScriptAnalyzer()
        self.assertTrue(analyzer.can_handle("src/routes.js"))

        code = '''
import express from 'express';
import { db } from './db.js';

const router = express.Router();

router.get('/api/users', (req, res) => {
    res.json([]);
});

export function calculateTotal(items) {
    return items.length;
}
'''
        res = analyzer.analyze(code, "src/routes.js")
        route_syms = [s for s in res["symbols"] if s["symbol_type"] == "route"]
        self.assertEqual(len(route_syms), 1)
        self.assertEqual(route_syms[0]["name"], "GET /api/users")
        self.assertIn("Express/Node", res["metadata"]["framework_hints"])

    def test_typescript_analyzer(self):
        analyzer = TypeScriptAnalyzer()
        self.assertTrue(analyzer.can_handle("src/types.ts"))

        code = '''
export interface UserConfig extends BaseConfig {
    apiKey: string;
}

export enum UserRole {
    ADMIN,
    GUEST
}
'''
        res = analyzer.analyze(code, "src/types.ts")
        symbols = {s["name"]: s for s in res["symbols"]}
        self.assertIn("UserConfig", symbols)
        self.assertEqual(symbols["UserConfig"]["symbol_type"], "interface")
        self.assertIn("UserRole", symbols)
        self.assertEqual(symbols["UserRole"]["symbol_type"], "enum")


class ArchitectureGraphTests(TestCase):
    def test_graph_building(self):
        files_data = [
            {"path": "manage.py", "name": "manage.py", "language": "Python", "is_entry_point": True, "is_test_file": False, "is_config_file": False},
            {"path": "app/models.py", "name": "models.py", "language": "Python", "is_entry_point": False, "is_test_file": False, "is_config_file": False},
            {"path": "tests/test_models.py", "name": "test_models.py", "language": "Python", "is_entry_point": False, "is_test_file": True, "is_config_file": False},
        ]
        relationships_data = [
            {"source_file": "manage.py", "target_file": "app/models.py", "relationship_type": "imports", "confidence": 0.95, "evidence": "from app import models"}
        ]

        graph = build_architecture_graph(files_data, relationships_data)
        layers = {l["layer_id"]: l["nodes"] for l in graph["high_level"]["layers"]}

        self.assertEqual(len(layers["entry_points"]), 1)
        self.assertEqual(layers["entry_points"][0]["path"], "manage.py")
        self.assertEqual(len(layers["data_models"]), 1)
        self.assertEqual(layers["data_models"][0]["path"], "app/models.py")
        self.assertEqual(len(layers["tests"]), 1)
        self.assertEqual(layers["tests"][0]["path"], "tests/test_models.py")


class SearchAndAIEvidenceTests(TestCase):
    def setUp(self):
        self.repo = Repository.objects.create(
            owner="testorg",
            name="testrepo",
            full_name="testorg/testrepo",
            github_url="https://github.com/testorg/testrepo",
            default_branch="main"
        )
        self.analysis = RepositoryAnalysis.objects.create(
            repository=self.repo,
            branch="main",
            status="completed",
            file_count=2,
            detected_project_type="Python Django Application",
            detected_frameworks=["Django"]
        )
        self.file1 = RepositoryFile.objects.create(
            analysis=self.analysis,
            path="accounts/views.py",
            name="views.py",
            language="Python",
            github_url="https://github.com/testorg/testrepo/blob/main/accounts/views.py"
        )
        self.sym1 = Symbol.objects.create(
            file=self.file1,
            name="login_user",
            symbol_type="function",
            line_start=20,
            line_end=40,
            signature="def login_user(request):"
        )

    def test_search_service(self):
        service = CodeSearchService()
        results = service.search(self.analysis, "Where is user login handled?")
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0]["symbol"], "login_user")
        self.assertEqual(results[0]["file"], "accounts/views.py")

    def test_search_service_path_match_and_database_query(self):
        # Create a database file with symbol
        db_file = RepositoryFile.objects.create(
            analysis=self.analysis,
            path="config/database.py",
            name="database.py",
            language="Python",
            github_url="https://github.com/testorg/testrepo/blob/main/config/database.py"
        )
        Symbol.objects.create(
            file=db_file,
            name="get_db_connection",
            symbol_type="function",
            line_start=10,
            line_end=25,
            signature="def get_db_connection():"
        )
        service = CodeSearchService()
        # Test query from user's exact error case
        results = service.search(self.analysis, "Where is database connection created?")
        self.assertTrue(len(results) > 0)
        # Verify path match and symbol match
        self.assertTrue(any("database" in r["file"] for r in results))

    def test_ai_evidence_validation_valid(self):
        sample_answer = """
        User login is handled in the login_user function.
        Evidence:
        - accounts/views.py:20-40
        """
        sanitized, verified, is_verified = validate_ai_response(self.analysis, sample_answer)
        self.assertTrue(is_verified)
        self.assertEqual(len(verified), 1)
        self.assertEqual(verified[0]["file"], "accounts/views.py")

    def test_ai_evidence_validation_hallucinated(self):
        hallucinated_answer = """
        User login is in auth/secrets.py:1-50.
        Evidence:
        - auth/secrets.py:1-50
        """
        sanitized, verified, is_verified = validate_ai_response(self.analysis, hallucinated_answer)
        self.assertFalse(is_verified)
        self.assertEqual(len(verified), 0)
        self.assertIn("[!WARNING]", sanitized)

    def test_deterministic_ai_fallback(self):
        service = AIChatService()
        res = service.answer_question(self.analysis, "Where is login handled?")
        self.assertIn("accounts/views.py", res["answer"])
        self.assertTrue(len(res["evidence"]) > 0)
