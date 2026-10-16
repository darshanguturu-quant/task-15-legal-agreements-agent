"""Shared pytest fixtures for Legal Agreements Agent."""

from pathlib import Path
import pytest
from src.models.signer import Signer
from src.engine.templates import TemplateManager
from src.engine.lifecycle import AgreementLifecycleManager
from src.signing.audit_trail import AuditTrailManager


@pytest.fixture
def temp_workspace(tmp_path: Path):
    """Provides isolated agreements, templates, and audit vault directories."""
    agreements_dir = tmp_path / "agreements"
    templates_dir = tmp_path / "templates"
    vault_dir = tmp_path / "audit_vault"

    tm = TemplateManager(templates_dir=templates_dir)
    lm = AgreementLifecycleManager(base_dir=agreements_dir)
    audit = AuditTrailManager(vault_dir=vault_dir)

    return {
        "root": tmp_path,
        "templates": tm,
        "lifecycle": lm,
        "audit": audit,
    }


@pytest.fixture
def sample_signers():
    """Provides a standard two-party sequential signing workflow."""
    return [
        Signer(name="Alice Walker", email="awalker@acme.com", role="VP", order_index=1),
        Signer(name="Bob Smith", email="bsmith@partner.com", role="CEO", order_index=2),
    ]
