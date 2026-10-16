"""Tests for contract templates and lifecycle state management."""

import pytest
from src.config import (
    CONTRACT_TYPE_NDA, CONTRACT_TYPE_MSA, CONTRACT_TYPE_SOW,
    CONTRACT_TYPE_EMPLOYMENT, CONTRACT_TYPE_VENDOR, STATUS_DRAFT, STATUS_IN_REVIEW
)
from src.engine.templates import TemplateManager
from src.engine.lifecycle import AgreementLifecycleManager, InvalidStateTransitionError


def test_template_rendering_all_types(temp_workspace, sample_signers):
    tm: TemplateManager = temp_workspace["templates"]
    lm: AgreementLifecycleManager = temp_workspace["lifecycle"]

    for ctype in [CONTRACT_TYPE_NDA, CONTRACT_TYPE_MSA, CONTRACT_TYPE_SOW, CONTRACT_TYPE_EMPLOYMENT, CONTRACT_TYPE_VENDOR]:
        agr = tm.render_contract(
            contract_type=ctype,
            params={"COUNTERPARTY": f"Partner_{ctype}", "FINANCIAL_VALUE": "25000.0"},
            signers=sample_signers,
        )
        assert agr.metadata.contract_type == ctype
        assert agr.metadata.status == STATUS_DRAFT
        assert len(agr.original_sha256) == 64

        saved_path = lm.save_agreement(agr)
        assert saved_path.exists()

        # Reload and verify
        reloaded = lm.load_agreement(agr.metadata.agreement_id)
        assert reloaded.metadata.agreement_id == agr.metadata.agreement_id
        assert reloaded.metadata.counterparty == f"Partner_{ctype}"


def test_lifecycle_state_transitions(temp_workspace, sample_signers):
    tm: TemplateManager = temp_workspace["templates"]
    lm: AgreementLifecycleManager = temp_workspace["lifecycle"]

    agr = tm.render_contract(CONTRACT_TYPE_NDA, {}, sample_signers)
    lm.save_agreement(agr)

    # Valid transition DRAFT -> IN_REVIEW
    lm.transition_state(agr, STATUS_IN_REVIEW)
    assert agr.metadata.status == STATUS_IN_REVIEW

    # Invalid transition directly from DRAFT (or IN_REVIEW) to EXECUTED without signatures
    with pytest.raises(InvalidStateTransitionError):
        lm.transition_state(agr, "EXECUTED")
