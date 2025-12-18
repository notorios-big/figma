"""
Tests for compliance checking functionality.
"""

import pytest
import yaml
from pathlib import Path

import sys
sys.path.insert(0, str(__file__).rsplit('/tests', 1)[0])


class TestComplianceRules:
    """Tests for compliance rules loading and checking."""

    @pytest.fixture
    def notorios_rules(self):
        """Load Notorios compliance rules."""
        rules_path = Path(__file__).parent.parent / "mcp_servers" / "compliance_server" / "rules" / "notorios.yaml"
        if rules_path.exists():
            with open(rules_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return None

    @pytest.fixture
    def lejuste_rules(self):
        """Load Le Juste compliance rules."""
        rules_path = Path(__file__).parent.parent / "mcp_servers" / "compliance_server" / "rules" / "lejuste.yaml"
        if rules_path.exists():
            with open(rules_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        return None

    def test_notorios_rules_structure(self, notorios_rules):
        """Test that Notorios rules have required structure."""
        if notorios_rules is None:
            pytest.skip("Rules file not found")

        assert "prohibited_phrases" in notorios_rules
        assert "phrase_alternatives" in notorios_rules
        assert "prohibited_patterns" in notorios_rules
        assert "prohibited_claim_types" in notorios_rules

    def test_lejuste_rules_structure(self, lejuste_rules):
        """Test that Le Juste rules have required structure."""
        if lejuste_rules is None:
            pytest.skip("Rules file not found")

        assert "prohibited_phrases" in lejuste_rules
        assert "phrase_alternatives" in lejuste_rules
        assert "prohibited_patterns" in lejuste_rules
        assert "prohibited_claim_types" in lejuste_rules

    def test_notorios_has_ai_specific_rules(self, notorios_rules):
        """Test that Notorios has AI-specific prohibited phrases."""
        if notorios_rules is None:
            pytest.skip("Rules file not found")

        prohibited = [p.lower() for p in notorios_rules.get("prohibited_phrases", [])]
        # Should have AI/automation related prohibitions
        assert any("automático" in p or "garantizado" in p for p in prohibited)

    def test_lejuste_has_perfume_specific_rules(self, lejuste_rules):
        """Test that Le Juste has perfume-specific prohibited phrases."""
        if lejuste_rules is None:
            pytest.skip("Rules file not found")

        prohibited = [p.lower() for p in lejuste_rules.get("prohibited_phrases", [])]
        # Should have attraction/health related prohibitions
        assert any("irresistible" in p or "atracción" in p for p in prohibited)

    def test_phrase_alternatives_exist(self, notorios_rules):
        """Test that prohibited phrases have alternatives."""
        if notorios_rules is None:
            pytest.skip("Rules file not found")

        alternatives = notorios_rules.get("phrase_alternatives", {})
        # Should have at least some alternatives
        assert len(alternatives) > 0

        # Alternatives should be non-empty strings
        for prohibited, alternative in alternatives.items():
            assert isinstance(alternative, str)
            assert len(alternative) > 0


class TestComplianceCheck:
    """Stub tests for compliance check function."""

    def check_text_stub(self, text: str, prohibited_phrases: list) -> dict:
        """Stub compliance check function for testing."""
        issues = []
        text_lower = text.lower()

        for phrase in prohibited_phrases:
            if phrase.lower() in text_lower:
                issues.append(f"Found prohibited phrase: {phrase}")

        return {
            "passed": len(issues) == 0,
            "issues": issues
        }

    def test_clean_text_passes(self):
        """Test that clean text passes compliance."""
        prohibited = ["resultados garantizados", "100% automático"]
        text = "Mejora tu productividad con herramientas de IA"

        result = self.check_text_stub(text, prohibited)
        assert result["passed"] is True
        assert len(result["issues"]) == 0

    def test_prohibited_phrase_detected(self):
        """Test that prohibited phrases are detected."""
        prohibited = ["resultados garantizados", "100% automático"]
        text = "Obtén resultados garantizados con nuestra solución"

        result = self.check_text_stub(text, prohibited)
        assert result["passed"] is False
        assert len(result["issues"]) == 1
        assert "resultados garantizados" in result["issues"][0]

    def test_multiple_violations(self):
        """Test detection of multiple violations."""
        prohibited = ["resultados garantizados", "100% automático", "sin esfuerzo"]
        text = "Proceso 100% automático con resultados garantizados y sin esfuerzo"

        result = self.check_text_stub(text, prohibited)
        assert result["passed"] is False
        assert len(result["issues"]) == 3

    def test_case_insensitive(self):
        """Test that check is case insensitive."""
        prohibited = ["Resultados Garantizados"]
        text = "obtén RESULTADOS GARANTIZADOS ahora"

        result = self.check_text_stub(text, prohibited)
        assert result["passed"] is False


class TestRewriteSafe:
    """Stub tests for safe rewrite function."""

    def rewrite_stub(self, text: str, alternatives: dict) -> str:
        """Stub rewrite function for testing."""
        result = text
        for prohibited, replacement in alternatives.items():
            # Simple case-insensitive replacement
            import re
            pattern = re.compile(re.escape(prohibited), re.IGNORECASE)
            result = pattern.sub(replacement, result)
        return result

    def test_rewrite_single_phrase(self):
        """Test rewriting a single prohibited phrase."""
        alternatives = {"resultados garantizados": "resultados esperados"}
        text = "Obtén resultados garantizados"

        result = self.rewrite_stub(text, alternatives)
        assert "resultados esperados" in result
        assert "resultados garantizados" not in result.lower()

    def test_rewrite_preserves_context(self):
        """Test that rewrite preserves surrounding context."""
        alternatives = {"100%": "hasta un 95%"}
        text = "Sistema 100% automático y confiable"

        result = self.rewrite_stub(text, alternatives)
        assert "hasta un 95%" in result
        assert "automático y confiable" in result

    def test_rewrite_no_changes_if_clean(self):
        """Test that clean text is unchanged."""
        alternatives = {"prohibido": "permitido"}
        text = "Este texto está limpio"

        result = self.rewrite_stub(text, alternatives)
        assert result == text
