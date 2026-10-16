"""Template manager for drafting standardized legal contracts."""

import re
import yaml
from pathlib import Path
from typing import Dict, List, Optional
from src.config import TEMPLATES_DIR, CONTRACT_TYPE_NDA, CONTRACT_TYPE_MSA, CONTRACT_TYPE_SOW, CONTRACT_TYPE_EMPLOYMENT, CONTRACT_TYPE_VENDOR
from src.models.contract import ContractMetadata, ContractAgreement
from src.models.signer import Signer, SigningWorkflow
from src.guardrails.hash_guard import HashGuard


class TemplateManager:
    """Manages legal contract templates and parameter interpolation."""

    DEFAULT_TEMPLATES = {
        CONTRACT_TYPE_NDA: """# MUTUAL NON-DISCLOSURE AGREEMENT

This Mutual Non-Disclosure Agreement ("Agreement") is entered into as of {{EFFECTIVE_DATE}} ("Effective Date"), by and between {{COMPANY_NAME}} ("Disclosing Party" or "Receiving Party") and {{COUNTERPARTY}} ("Disclosing Party" or "Receiving Party").

## 1. Definition of Confidential Information
"Confidential Information" means any proprietary information, technical data, trade secrets, know-how, software, business plans, or financial information disclosed by either party to the other, whether orally or in writing, designated as confidential or which reasonably should be understood to be confidential.

## 2. Exclusions from Confidentiality
Confidential Information does not include information that: (a) is or becomes publicly known through no breach of this Agreement; (b) was already in the rightful possession of the Receiving Party prior to disclosure; (c) is independently developed without reference to the Disclosing Party's Confidential Information; or (d) is rightfully received from a third party without duty of confidentiality.

## 3. Obligations and Standard of Care
The Receiving Party agrees to protect the Confidential Information using the same degree of care, but no less than a reasonable degree of care, as it uses to protect its own confidential information of like nature. The Receiving Party shall not disclose Confidential Information to any third party except to its employees, contractors, and legal advisors with a need to know.

## 4. Term and Termination
This Agreement and the confidentiality obligations herein shall remain in effect for a period of {{TERM_YEARS}} years from the Effective Date. Either party may terminate discussions at any time upon thirty (30) days written notice.

## 5. Limitation of Liability
NEITHER PARTY SHALL BE LIABLE FOR ANY INDIRECT, INCIDENTAL, SPECIAL, OR CONSEQUENTIAL DAMAGES ARISING OUT OF THIS AGREEMENT. TOTAL CUMULATIVE LIABILITY OF EITHER PARTY SHALL BE LIMITED TO ${{LIABILITY_CAP}}.

## 6. Governing Law and Jurisdiction
This Agreement shall be governed by and construed in accordance with the laws of the State of {{GOVERNING_LAW}}, without regard to conflict of laws principles.
""",
        CONTRACT_TYPE_MSA: """# MASTER SERVICES AGREEMENT

This Master Services Agreement ("Agreement") is effective as of {{EFFECTIVE_DATE}} ("Effective Date"), between {{COMPANY_NAME}} ("Customer") and {{COUNTERPARTY}} ("Provider").

## 1. Scope of Services
Provider agrees to perform professional technology, consulting, and development services as specified in one or more mutually executed Statements of Work ("SOW") incorporated herein.

## 2. Payment Terms and Invoicing
Customer shall pay all undisputed invoice amounts within {{PAYMENT_DAYS}} days of receipt of invoice. Late payments shall accrue interest at the rate of 1.0% per month or the maximum rate permitted by law. Total estimated agreement value is ${{FINANCIAL_VALUE}}.

## 3. Intellectual Property Rights
Customer shall own all right, title, and interest in and to all deliverables, custom code, and work product developed under any SOW upon full payment. Provider retains ownership of its pre-existing background tools and general know-how.

## 4. Warranties and Performance Standards
Provider warrants that all services will be performed in a professional, workmanlike manner conforming to prevailing industry standards.

## 5. Indemnification
Provider shall defend, indemnify, and hold harmless Customer from and against any third-party claims alleging that deliverables infringe any patent, copyright, or trade secret. Customer shall indemnify Provider against claims arising from Customer materials.

## 6. Limitation of Liability
EXCEPT FOR INDEMNIFICATION OBLIGATIONS AND BREACH OF CONFIDENTIALITY, NEITHER PARTY'S TOTAL AGGREGATE LIABILITY ARISING OUT OF THIS AGREEMENT SHALL EXCEED THE TOTAL FEES PAID OR PAYABLE UNDER THE APPLICABLE SOW IN THE PRECEDING TWELVE (12) MONTHS (${{LIABILITY_CAP}}).

## 7. Term and Termination
This Agreement shall commence on the Effective Date and continue for a term of one (1) year, automatically renewing unless either party provides written notice of non-renewal at least thirty (30) days prior to expiration. Either party may terminate for convenience upon sixty (60) days written notice.

## 8. Governing Law
This Agreement shall be governed by the laws of {{GOVERNING_LAW}}.
""",
        CONTRACT_TYPE_SOW: """# STATEMENT OF WORK (SOW-{{SOW_NUMBER}})

This Statement of Work is issued pursuant to the Master Services Agreement between {{COMPANY_NAME}} and {{COUNTERPARTY}} dated {{EFFECTIVE_DATE}}.

## 1. Project Deliverables
Provider will deliver the software milestone deliverables outlined in Appendix A within the specified milestone schedule.

## 2. Milestone Schedule and Acceptance
Deliverables shall be subject to a ten (10) business day acceptance testing period. Customer may accept or reject deliverables based on objective conformance to specifications.

## 3. Compensation and Invoicing Schedule
Total fixed fee for services under this SOW is ${{FINANCIAL_VALUE}}, payable upon milestone completion:
- Milestone 1 (Design & Architecture): 30%
- Milestone 2 (Core Implementation): 40%
- Milestone 3 (Final Delivery & Acceptance): 30%

## 4. Key Personnel and Change Orders
Any changes to scope, schedule, or budget must be agreed to in writing via an authorized Change Order signed by both parties.
""",
        CONTRACT_TYPE_EMPLOYMENT: """# EMPLOYMENT OFFER LETTER & PROPRIETARY RIGHTS AGREEMENT

Date: {{EFFECTIVE_DATE}}
To: {{COUNTERPARTY}} ("Employee")
From: {{COMPANY_NAME}} ("Company")

## 1. Position and Duties
Company is pleased to offer you employment as {{JOB_TITLE}}, reporting to {{MANAGER_TITLE}}.

## 2. Compensation and Benefits
Your starting annual base salary will be ${{FINANCIAL_VALUE}}, payable in accordance with Company's standard payroll practices. You will be eligible for standard corporate health benefits and equity grants.

## 3. At-Will Employment
Your employment with Company is "at-will", meaning that either you or Company may terminate the employment relationship at any time, with or without cause and with or without advance notice.

## 4. Proprietary Information and Inventions Assignment
As a condition of employment, you agree to sign and abide by Company's Employee Inventions and Confidentiality Agreement. All intellectual property conceived or developed by you during your employment relating to Company's business shall belong solely to Company.

## 5. Non-Solicitation
During employment and for a period of twelve (12) months following termination, you shall not directly or indirectly solicit Company's employees, customers, or prospective customers.

## 6. Governing Law
This offer is governed by the laws of {{GOVERNING_LAW}}.
""",
        CONTRACT_TYPE_VENDOR: """# VENDOR SOFTWARE-AS-A-SERVICE (SaaS) AGREEMENT

This SaaS Agreement is made between {{COMPANY_NAME}} ("Customer") and {{COUNTERPARTY}} ("Vendor") as of {{EFFECTIVE_DATE}}.

## 1. Subscription Service Access
Vendor grants Customer a non-exclusive, worldwide subscription license to access and use the hosted service for {{AUTHORIZED_USERS}} authorized users.

## 2. Service Level Commitment (SLA)
Vendor guarantees 99.9% monthly service uptime. In the event Vendor fails to achieve the uptime commitment, Customer shall be entitled to prorated service credits.

## 3. Data Protection and Security
Vendor shall maintain administrative, physical, and technical safeguards designed to protect the security and confidentiality of Customer Data. Vendor shall immediately notify Customer within 24 hours of any confirmed security incident.

## 4. Fees and Renewal
Annual subscription fee is ${{FINANCIAL_VALUE}}, invoiced annually in advance. Subscriptions renew automatically unless canceled sixty (60) days prior to renewal date.

## 5. Limitation of Liability
VENDOR'S TOTAL LIABILITY FOR ALL CLAIMS RELATING TO THE SERVICE SHALL BE LIMITED TO THE TOTAL FEES PAID BY CUSTOMER IN THE TWELVE (12) MONTHS PRIOR TO THE INCIDENT (${{LIABILITY_CAP}}).

## 6. Governing Law
This Agreement shall be governed by {{GOVERNING_LAW}}.
""",
    }

    def __init__(self, templates_dir: Path = TEMPLATES_DIR):
        self.templates_dir = Path(templates_dir)
        self.ensure_default_templates()

    def ensure_default_templates(self) -> None:
        """Ensure standard templates are persisted to disk."""
        self.templates_dir.mkdir(parents=True, exist_ok=True)
        for ctype, content in self.DEFAULT_TEMPLATES.items():
            fname = f"{ctype.lower()}_standard.md"
            tpath = self.templates_dir / fname
            if not tpath.exists():
                tpath.write_text(content.strip() + "\n", encoding="utf-8")

    def render_contract(
        self,
        contract_type: str,
        params: Dict[str, str],
        signers: List[Signer],
    ) -> ContractAgreement:
        """Render a standardized contract template with parameters and signers."""
        ctype = contract_type.upper()
        if ctype not in self.DEFAULT_TEMPLATES:
            raise ValueError(f"Unsupported contract type: {contract_type}. Supported: {list(self.DEFAULT_TEMPLATES.keys())}")

        template_text = self.DEFAULT_TEMPLATES[ctype]

        # Defaults
        merged = {
            "COMPANY_NAME": "Acme Technologies Inc.",
            "COUNTERPARTY": "Global Solutions Corp",
            "EFFECTIVE_DATE": "2026-10-15",
            "TERM_YEARS": "2",
            "LIABILITY_CAP": "100,000",
            "GOVERNING_LAW": "Delaware, USA",
            "FINANCIAL_VALUE": "50000.0",
            "PAYMENT_DAYS": "30",
            "SOW_NUMBER": "001",
            "JOB_TITLE": "Senior AI Systems Engineer",
            "MANAGER_TITLE": "VP of Engineering",
            "AUTHORIZED_USERS": "100",
        }
        merged.update(params)

        rendered_body = template_text
        for k, v in merged.items():
            rendered_body = rendered_body.replace(f"{{{{{k}}}}}", str(v))

        agreement_id = merged.get("AGREEMENT_ID") or f"AGR-2026-{abs(hash(rendered_body)) % 10000:04d}"
        title = f"{ctype} Agreement - {merged['COUNTERPARTY']}"

        try:
            fin_val = float(str(merged.get("FINANCIAL_VALUE", "0")).replace(",", ""))
        except ValueError:
            fin_val = 0.0

        metadata = ContractMetadata(
            agreement_id=agreement_id,
            title=title,
            contract_type=ctype,
            counterparty=merged["COUNTERPARTY"],
            effective_date=merged["EFFECTIVE_DATE"],
            financial_value=fin_val,
            governing_law=merged["GOVERNING_LAW"],
        )

        workflow = SigningWorkflow(
            routing_type="SEQUENTIAL",
            signers=signers,
        )

        frontmatter_dict = {
            "agreement_id": metadata.agreement_id,
            "title": metadata.title,
            "contract_type": metadata.contract_type,
            "counterparty": metadata.counterparty,
            "effective_date": metadata.effective_date,
            "financial_value": metadata.financial_value,
            "governing_law": metadata.governing_law,
            "status": metadata.status,
            "risk_score": metadata.risk_score,
            "routing_type": workflow.routing_type,
            "signers": [s.model_dump() for s in workflow.signers],
        }

        yaml_header = yaml.dump(frontmatter_dict, sort_keys=False)
        raw_document = f"---\n{yaml_header}---\n\n{rendered_body.strip()}\n"

        initial_sha = HashGuard.compute_sha256(raw_document)

        return ContractAgreement(
            metadata=metadata,
            body_markdown=rendered_body.strip(),
            raw_content=raw_document,
            signing_workflow=workflow,
            original_sha256=initial_sha,
            current_sha256=initial_sha,
        )
