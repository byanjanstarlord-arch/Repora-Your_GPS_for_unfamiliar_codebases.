"""
Repora Change Risk Engine (v0.2)
Computes transparent, heuristic risk assessments based on code area, change size, dependency reach, and test coverage.
"""
from typing import List, Dict, Any

AUTH_KEYWORDS = ['auth', 'login', 'token', 'jwt', 'session', 'oauth', 'permission', 'role', 'security', 'crypto', 'password']
PAYMENT_KEYWORDS = ['pay', 'payment', 'stripe', 'billing', 'invoice', 'checkout', 'card', 'subscription']
DB_KEYWORDS = ['migration', 'migrate', 'schema', 'model', 'database', 'sql']

class RiskEngine:
    @staticmethod
    def assess_risk(
        changed_files: List[Dict[str, Any]],
        impact_data: Dict[str, Any],
        suggested_tests: List[Dict[str, Any]],
        total_additions: int = 0,
        total_deletions: int = 0
    ) -> Dict[str, Any]:
        """
        Calculates explainable change risk and returns structured signals and reasons.
        """
        reasons = []
        critical_flags = []
        risk_level = "low"
        confidence = "medium"

        file_paths = [f["file_path"] if isinstance(f, dict) else str(f) for f in changed_files]
        all_text = " ".join(file_paths).lower()

        # Signal 1: Critical Code Area
        # Authentication / Security
        if any(k in all_text for k in AUTH_KEYWORDS):
            reasons.append("Changed paths match authentication or security conventions.")
            risk_level = "high"

        # Payments / Billing
        if any(k in all_text for k in PAYMENT_KEYWORDS):
            reasons.append("Modifies financial or payment transaction code.")
            risk_level = "high"

        # Database Migrations
        if any(k in all_text for k in DB_KEYWORDS):
            reasons.append("Contains database schema migrations or core model changes.")
            if risk_level != "critical":
                risk_level = "medium"

        # Signal 2: Change Magnitude / Size
        files_count = len(changed_files)
        total_lines = total_additions + total_deletions

        if files_count > 15 or total_lines > 500:
            reasons.append(f"Large change surface: {files_count} files changed with {total_lines} added or removed lines.")
            if risk_level == "low":
                risk_level = "medium"
            elif risk_level == "high":
                risk_level = "critical"
        elif files_count <= 3 and total_lines < 80:
            reasons.append(f"Small and focused scope: {files_count} files with {total_lines} lines.")

        # Signal 3: Dependency Blast Radius
        dep_count = impact_data.get("counts", {}).get("dependency", 0)
        if dep_count >= 8:
            reasons.append(f"High blast radius: {dep_count} downstream files depend on modified modules.")
            if risk_level in ("medium", "low"):
                risk_level = "high"
            elif risk_level == "high":
                risk_level = "critical"
        elif dep_count > 0:
            reasons.append(f"{dep_count} downstream dependent files detected.")

        # Signal 4: Test Coverage Presence
        tests_count = len(suggested_tests)
        has_test_in_pr = any(f.get("is_test", False) if isinstance(f, dict) else 'test' in str(f).lower() for f in changed_files)

        if not has_test_in_pr and risk_level in ("medium", "high", "critical"):
            reasons.append("No changed file matches the supported test naming conventions.")
            if risk_level == "high" and dep_count >= 5:
                risk_level = "critical"
        elif has_test_in_pr:
            reasons.append("Change includes dedicated test updates.")

        # Signal 5: Deployment & Configuration
        dep_config_count = impact_data.get("counts", {}).get("deployment", 0)
        if dep_config_count > 0:
            reasons.append("Changed paths match deployment or workflow conventions.")
            if risk_level == "low":
                risk_level = "medium"

        if not reasons:
            reasons.append("Standard changes within isolated files without high-risk indicators.")

        # Confidence assessment based on evidence availability
        if dep_count > 0 and tests_count > 0:
            confidence = "high"
        elif files_count > 0:
            confidence = "medium"
        else:
            confidence = "low"

        return {
            "risk_level": risk_level,
            "confidence": confidence,
            "reasons": reasons,
            "signals": {
                "files_count": files_count,
                "lines_added": total_additions,
                "lines_deleted": total_deletions,
                "dependent_files_count": dep_count,
                "suggested_tests_count": tests_count,
                "has_test_in_change": has_test_in_pr,
                "deployment_impact": dep_config_count > 0
            },
            "disclaimer": "Risk is an evidence-based heuristic, not a guarantee of failure."
        }
