"""Tests for clause extraction, risk assessment, and surgical redlining."""

from src.config import CONTRACT_TYPE_MSA, RISK_CRITICAL, RISK_HIGH, RISK_LOW
from src.analysis.clause_extractor import ClauseExtractor
from src.analysis.risk_analyzer import RiskAnalyzer
from src.analysis.redline_generator import RedlineGenerator
from src.models.clause import ClauseType


def test_clause_extractor_and_types(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    agr = tm.render_contract(CONTRACT_TYPE_MSA, {}, sample_signers)

    extractor = ClauseExtractor()
    clauses = extractor.extract_clauses(agr.body_markdown)

    assert len(clauses) >= 5
    types = [c.clause_type for c in clauses]
    assert ClauseType.LIMITATION_OF_LIABILITY in types
    assert ClauseType.INDEMNIFICATION in types
    assert ClauseType.GOVERNING_LAW in types


def test_risk_analyzer_flags_uncapped_liability(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    agr = tm.render_contract(CONTRACT_TYPE_MSA, {}, sample_signers)

    # Inject uncapped liability text
    agr.body_markdown = agr.body_markdown.replace(
        "EXCEPT FOR INDEMNIFICATION OBLIGATIONS",
        "LIABILITY UNDER THIS AGREEMENT SHALL BE UNCAPPED AND UNLIMITED WITHOUT LIMITATION"
    )

    extractor = ClauseExtractor()
    agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)

    analyzer = RiskAnalyzer()
    report = analyzer.analyze_agreement(agr)

    assert report.overall_risk == RISK_CRITICAL
    assert len(report.critical_issues) > 0
    assert any("uncapped" in iss.lower() for iss in report.critical_issues)


def test_surgical_redline_generator(temp_workspace, sample_signers):
    tm = temp_workspace["templates"]
    agr = tm.render_contract(CONTRACT_TYPE_MSA, {}, sample_signers)

    agr.body_markdown = agr.body_markdown.replace(
        "EXCEPT FOR INDEMNIFICATION OBLIGATIONS",
        "LIABILITY UNDER THIS AGREEMENT IS UNCAPPED"
    )

    extractor = ClauseExtractor()
    agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)

    analyzer = RiskAnalyzer()
    analyzer.analyze_agreement(agr)

    flagged = [c for c in agr.extracted_clauses if c.suggested_redline]
    assert len(flagged) > 0

    rg = RedlineGenerator()
    diff, revised = rg.generate_redlines(agr, flagged)

    assert diff.strip() != ""
    assert "--- a/" in diff
    assert "+++ b/" in diff
    assert "UNCAPPED" in diff

    # Apply redline
    rg.apply_redlines_to_agreement(agr, flagged)
    assert "UNCAPPED" not in agr.body_markdown
