"""Command Line Interface for Legal Agreements Agent & Local DocuSign Tool."""

import sys
from pathlib import Path
from typing import List, Optional
import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

# Ensure project root in sys.path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import (
    DATA_DIR, CONTRACT_TYPE_NDA, CONTRACT_TYPE_MSA, CONTRACT_TYPE_SOW,
    CONTRACT_TYPE_EMPLOYMENT, CONTRACT_TYPE_VENDOR, STATUS_IN_REVIEW, STATUS_PENDING_SIGNATURES
)
from src.models.signer import Signer
from src.engine.templates import TemplateManager
from src.engine.lifecycle import AgreementLifecycleManager
from src.analysis.clause_extractor import ClauseExtractor
from src.analysis.risk_analyzer import RiskAnalyzer
from src.analysis.redline_generator import RedlineGenerator
from src.signing.signer import LocalSigner
from src.signing.audit_trail import AuditTrailManager
from src.signing.tamper_detector import TamperDetector
from src.discovery.indexer import ContractIndexer
from src.discovery.query_agent import ObligationQueryAgent

app = typer.Typer(
    help="Legal Agreements Agent: Local DocuSign-like tool, autonomous risk analysis, and contract lifecycle manager.",
    add_completion=False,
)
console = Console()


def _ensure_utf8_terminal() -> None:
    if sys.platform == "win32":
        try:
            if hasattr(sys.stdout, "reconfigure"):
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            if hasattr(sys.stderr, "reconfigure"):
                sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


@app.command()
def init():
    """Initialize templates directory and contracts storage."""
    _ensure_utf8_terminal()
    tm = TemplateManager()
    lm = AgreementLifecycleManager()
    console.print("[bold green][OK][/bold green] Initialized legal contract templates and storage directories.")


@app.command(name="list")
def list_agreements():
    """List all corporate agreements across draft, in-review, and executed stages."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agreements = lm.list_agreements()

    if not agreements:
        console.print("[yellow]No agreements found in repository. Use 'create' to draft a new agreement.[/yellow]")
        return

    table = Table(title="Corporate Legal Agreements Inventory", border_style="cyan")
    table.add_column("Agreement ID", style="bold cyan")
    table.add_column("Contract Type", style="blue")
    table.add_column("Counterparty", style="magenta")
    table.add_column("Status", style="yellow")
    table.add_column("Risk Score", style="bold")
    table.add_column("Value ($)", justify="right", style="green")
    table.add_column("Effective Date", style="dim")

    for a in agreements:
        risk_style = "green" if a.metadata.risk_score == "LOW" else ("yellow" if a.metadata.risk_score == "MEDIUM" else "bold red")
        status_style = "green" if a.metadata.status == "EXECUTED" else ("yellow" if "SIGNED" in a.metadata.status else "white")
        table.add_row(
            a.metadata.agreement_id,
            a.metadata.contract_type,
            a.metadata.counterparty,
            f"[{status_style}]{a.metadata.status}[/{status_style}]",
            f"[{risk_style}]{a.metadata.risk_score}[/{risk_style}]",
            f"${a.metadata.financial_value:,.2f}",
            a.metadata.effective_date,
        )

    console.print(table)


@app.command()
def create(
    contract_type: str = typer.Option("NDA", "--type", "-t", help="Contract type (NDA, MSA, SOW, EMPLOYMENT, VENDOR)"),
    counterparty: str = typer.Option("Global Solutions Corp", "--counterparty", "-c", help="Counterparty legal entity name"),
    value: float = typer.Option(50000.0, "--value", "-v", help="Financial contract value in USD"),
    jurisdiction: str = typer.Option("Delaware, USA", "--jurisdiction", "-j", help="Governing law jurisdiction"),
):
    """Create a new standardized contract agreement draft."""
    _ensure_utf8_terminal()
    tm = TemplateManager()
    lm = AgreementLifecycleManager()

    # Default 2-party signers
    signers = [
        Signer(name="Sarah Jenkins", email="sjenkins@acme.com", role="VP", order_index=1),
        Signer(name="David Miller", email="dmiller@counterparty.com", role="CEO", order_index=2),
    ]

    params = {
        "COUNTERPARTY": counterparty,
        "FINANCIAL_VALUE": str(value),
        "GOVERNING_LAW": jurisdiction,
    }

    agreement = tm.render_contract(contract_type, params, signers)
    target_path = lm.save_agreement(agreement)

    console.print(Panel.fit(
        f"[bold green]Successfully Drafted {contract_type} Agreement[/bold green]\n\n"
        f"• [bold]Agreement ID:[/bold] {agreement.metadata.agreement_id}\n"
        f"• [bold]Counterparty:[/bold] {counterparty}\n"
        f"• [bold]Financial Value:[/bold] ${value:,.2f}\n"
        f"• [bold]Status:[/bold] {agreement.metadata.status}\n"
        f"• [bold]File Saved:[/bold] {target_path}\n"
        f"• [bold]Initial SHA-256:[/bold] `{agreement.original_sha256[:16]}...`",
        border_style="green",
    ))


@app.command()
def analyze(
    agreement_id: str = typer.Option(..., "--id", "-i", help="Agreement ID or path to markdown contract"),
):
    """Analyze contract clauses and assess legal risk against corporate playbook."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agr = lm.load_agreement(agreement_id)

    extractor = ClauseExtractor()
    clauses = extractor.extract_clauses(agr.body_markdown)
    agr.extracted_clauses = clauses

    analyzer = RiskAnalyzer()
    report = analyzer.analyze_agreement(agr)
    lm.save_agreement(agr)

    console.print(f"\n[bold cyan]Legal Risk Evaluation for Agreement {agr.metadata.agreement_id}[/bold cyan]")
    risk_color = "green" if report.overall_risk == "LOW" else ("yellow" if report.overall_risk == "MEDIUM" else "bold red")
    console.print(f"Overall Contract Risk: [{risk_color}]{report.overall_risk}[/{risk_color}] (Score: {report.risk_score_numeric}/10.0)\n")

    table = Table(title="Extracted Contract Clauses & Risk Classification", border_style="cyan")
    table.add_column("Line", style="dim", justify="right")
    table.add_column("Clause Type", style="blue")
    table.add_column("Title", style="bold")
    table.add_column("Risk Level")
    table.add_column("Findings & Playbook Rationale", style="italic")

    for c in clauses:
        rstyle = "green" if c.risk_level == "LOW" else ("yellow" if c.risk_level == "MEDIUM" else "bold red")
        table.add_row(
            f"L{c.start_line}-L{c.end_line}",
            c.clause_type.value,
            c.title,
            f"[{rstyle}]{c.risk_level}[/{rstyle}]",
            c.risk_rationale or "Complies with standard corporate playbook.",
        )

    console.print(table)


@app.command()
def redline(
    agreement_id: str = typer.Option(..., "--id", "-i", help="Agreement ID"),
    apply_redlines: bool = typer.Option(False, "--apply", help="Apply surgical redlines directly to the agreement"),
):
    """Generate surgical redlines modifying risky clauses into balanced corporate terms."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agr = lm.load_agreement(agreement_id)

    extractor = ClauseExtractor()
    agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)

    analyzer = RiskAnalyzer()
    analyzer.analyze_agreement(agr)

    flagged = [c for c in agr.extracted_clauses if c.suggested_redline]
    if not flagged:
        console.print("[bold green]No risky clauses requiring redlining found. Contract complies with playbook.[/bold green]")
        return

    rg = RedlineGenerator()
    diff, revised = rg.generate_redlines(agr, flagged)

    console.print(f"[bold yellow]Proposed Surgical Redlines for {agr.metadata.agreement_id}:[/bold yellow]\n")
    for line in diff.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            console.print(f"[green]{line}[/green]")
        elif line.startswith("-") and not line.startswith("---"):
            console.print(f"[red]{line}[/red]")
        elif line.startswith("@@"):
            console.print(f"[cyan]{line}[/cyan]")
        else:
            console.print(f"[dim]{line}[/dim]")

    if apply_redlines:
        rg.apply_redlines_to_agreement(agr, flagged)
        lm.save_agreement(agr)
        console.print(f"\n[bold green][SUCCESS] Applied surgical redlines to {agr.metadata.agreement_id}.[/bold green]")
    else:
        console.print("\n[yellow]Preview mode only. Run with '--apply' to persist redlines.[/yellow]")


@app.command()
def sign(
    agreement_id: str = typer.Option(..., "--id", "-i", help="Agreement ID"),
    signer_email: str = typer.Option(..., "--signer", "-s", help="Signer email address"),
    signature_text: Optional[str] = typer.Option(None, "--signature", help="Typed signature (e.g., '/s/ Jane Doe')"),
):
    """Execute a local digital signature with cryptographic hash chaining."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agr = lm.load_agreement(agreement_id)

    signer_engine = LocalSigner(lifecycle_manager=lm)
    updated_agr, cert = signer_engine.sign_agreement(
        agreement=agr,
        signer_email=signer_email,
        signature_text=signature_text,
    )

    console.print(Panel.fit(
        f"[bold green]Signature Successfully Applied[/bold green]\n\n"
        f"• [bold]Agreement ID:[/bold] {updated_agr.metadata.agreement_id}\n"
        f"• [bold]Signer:[/bold] {signer_email}\n"
        f"• [bold]Current Status:[/bold] {updated_agr.metadata.status}\n"
        + (f"• [bold green]Certificate Issued:[/bold green] `{cert.certificate_id}` (Agreement is EXECUTED)" if cert else "• [yellow]Next pending signer notified in sequential queue.[/yellow]"),
        border_style="green",
    ))


@app.command()
def verify(
    agreement_id: str = typer.Option(..., "--id", "-i", help="Agreement ID"),
):
    """Verify cryptographic integrity, tamper evidence, and audit trail."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agr = lm.load_agreement(agreement_id)

    detector = TamperDetector()
    res = detector.verify_agreement(agr)

    if res.is_valid:
        console.print(Panel.fit(
            f"[bold green]Document Integrity & Audit Trail VERIFIED[/bold green]\n\n"
            f"• [bold]Agreement ID:[/bold] {res.agreement_id}\n"
            f"• [bold]Status:[/bold] {res.status}\n"
            f"• [bold]Audit Events Chain:[/bold] {res.audit_events_count} events verified\n"
            f"• [bold]Certificate of Completion:[/bold] {'Present (' + res.certificate_id + ')' if res.certificate_id else 'N/A'}\n"
            f"• [bold]Tamper Check:[/bold] [green]PASS - 0 discrepancies found[/green]",
            border_style="green",
        ))
    else:
        console.print(Panel.fit(
            f"[bold red]CRITICAL: Document Tampering or Discrepancies Detected[/bold red]\n\n"
            f"• [bold]Agreement ID:[/bold] {res.agreement_id}\n"
            f"• [bold]Discrepancies Encountered:[/bold]\n"
            + "\n".join([f"  - [red]{e}[/red]" for e in res.errors]),
            border_style="red",
        ))


@app.command()
def search(
    query: str = typer.Option(..., "--query", "-q", help="Search keyword or phrase across agreements repository"),
    top_k: int = typer.Option(3, "--top-k", "-k", help="Number of results to return"),
):
    """Search agreements repository by keywords or clause topics."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agreements = lm.list_agreements()

    indexer = ContractIndexer()
    indexer.index_agreements(agreements)

    results = indexer.search(query, top_k=top_k)

    if not results:
        console.print(f"[yellow]No matching contract sections found for query '{query}'.[/yellow]")
        return

    table = Table(title=f"Agreement Search Results for '{query}'", border_style="cyan")
    table.add_column("Rank", style="dim", justify="right")
    table.add_column("Agreement ID", style="bold cyan")
    table.add_column("Section / Clause", style="blue")
    table.add_column("Counterparty", style="magenta")
    table.add_column("Relevance Score", justify="right", style="green")

    for i, (sec, score) in enumerate(results, start=1):
        table.add_row(
            f"#{i}",
            sec.agreement_id,
            sec.section_title,
            sec.counterparty,
            f"{score:.1f}",
        )

    console.print(table)


@app.command()
def ask(
    question: str = typer.Option(..., "--question", "-q", help="Legal or obligation question"),
):
    """Answer developer, legal, or finance questions with grounded contract citations."""
    _ensure_utf8_terminal()
    lm = AgreementLifecycleManager()
    agreements = lm.list_agreements()

    extractor = ClauseExtractor()
    for agr in agreements:
        if not agr.extracted_clauses:
            agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)

    indexer = ContractIndexer()
    indexer.index_agreements(agreements)

    agent = ObligationQueryAgent(indexer)
    res = agent.query(question)

    console.print(Panel.fit(
        f"[bold blue]Contract Query:[/bold blue] [cyan]{question}[/cyan]\n"
        f"[bold]Citation:[/bold] [yellow]{res['citation']}[/yellow]\n\n"
        f"{res['answer']}\n\n"
        f"[bold]Excerpt:[/bold]\n[italic dim]{res['relevant_excerpt']}[/italic dim]",
        border_style="green" if res["found"] else "red",
    ))


@app.command()
def demo():
    """Run full end-to-end interactive simulation of Legal Agreements Agent."""
    import tempfile
    import shutil

    _ensure_utf8_terminal()
    console.print("[bold cyan]Running Full Legal Agreements Agent Simulation[/bold cyan]...\n")

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_base = Path(tmp_dir) / "agreements"
        lm = AgreementLifecycleManager(base_dir=tmp_base)
        tm = TemplateManager(templates_dir=Path(tmp_dir) / "templates")
        audit = AuditTrailManager(vault_dir=Path(tmp_dir) / "audit_vault")

        # Step 1: Draft High-Risk MSA with Uncapped Liability & One-Sided Indemnity
        console.print("[bold yellow]Step 1: Drafting new Master Services Agreement with intentional risk...[/bold yellow]")
        signers = [
            Signer(name="Sarah Jenkins", email="sjenkins@acme.com", role="VP", order_index=1),
            Signer(name="David Miller", email="dmiller@globalsolutions.com", role="CEO", order_index=2),
        ]
        params = {
            "COUNTERPARTY": "Global Solutions Corp",
            "FINANCIAL_VALUE": "150000.0",
            "LIABILITY_CAP": "UNCAPPED (Without Limitation)",
            "GOVERNING_LAW": "Delaware, USA",
        }
        agr = tm.render_contract(CONTRACT_TYPE_MSA, params, signers)
        # Inject one-sided indemnity & uncapped liability for demonstration
        agr.body_markdown = agr.body_markdown.replace(
            "EXCEPT FOR INDEMNIFICATION OBLIGATIONS",
            "LIABILITY UNDER THIS AGREEMENT IS UNCAPPED AND UNLIMITED WITHOUT LIMITATION"
        )
        lm.save_agreement(agr)
        console.print(f"[OK] Drafted agreement {agr.metadata.agreement_id} with $150,000 value.")

        # Step 2: Autonomous Clause Extraction & Risk Analysis
        console.print("\n[bold yellow]Step 2: Running autonomous clause extraction and risk scoring...[/bold yellow]")
        extractor = ClauseExtractor()
        agr.extracted_clauses = extractor.extract_clauses(agr.body_markdown)
        analyzer = RiskAnalyzer()
        report = analyzer.analyze_agreement(agr)
        lm.save_agreement(agr)
        console.print(f"[ALERT] Evaluated Risk Level: [bold red]{report.overall_risk}[/bold red] ({report.flagged_clauses_count} issues flagged).")
        for iss in report.critical_issues + report.high_issues:
            console.print(f"  • [red]{iss}[/red]")

        # Step 3: Surgical Redlining
        console.print("\n[bold yellow]Step 3: Synthesizing and applying surgical redlines...[/bold yellow]")
        rg = RedlineGenerator()
        flagged = [c for c in agr.extracted_clauses if c.suggested_redline]
        diff, _ = rg.generate_redlines(agr, flagged)
        rg.apply_redlines_to_agreement(agr, flagged)
        lm.save_agreement(agr)
        console.print(f"[OK] Applied surgical redlines to resolve uncapped liability.")

        # Step 4: Multi-party Sequential Digital Signing
        console.print("\n[bold yellow]Step 4: Executing multi-party cryptographic signing sequence...[/bold yellow]")
        signer_engine = LocalSigner(lifecycle_manager=lm, audit_manager=audit)
        
        # Step 4a: First signer (Sarah Jenkins, VP)
        console.print("  [>] Signer 1 (Internal VP: sjenkins@acme.com) signing...")
        agr, cert1 = signer_engine.sign_agreement(agr, "sjenkins@acme.com", "/s/ Sarah Jenkins")
        console.print(f"  [OK] Status after Signer 1: {agr.metadata.status}")

        # Step 4b: Second signer (David Miller, Counterparty CEO)
        console.print("  [>] Signer 2 (Counterparty CEO: dmiller@globalsolutions.com) signing...")
        agr, cert2 = signer_engine.sign_agreement(agr, "dmiller@globalsolutions.com", "/s/ David Miller")
        console.print(f"  [OK] Status after Signer 2: [bold green]{agr.metadata.status}[/bold green]")
        if cert2:
            console.print(f"  [SUCCESS] Official Certificate of Completion Issued: `{cert2.certificate_id}`")

        # Step 5: Cryptographic Tamper Detection & Verification
        console.print("\n[bold yellow]Step 5: Verifying cryptographic integrity and chain of custody...[/bold yellow]")
        detector = TamperDetector(audit_manager=audit)
        verif = detector.verify_agreement(agr)
        console.print(f"  [OK] Cryptographic Verification: {'PASS - Tamper-evident Chain Intact' if verif.is_valid else 'FAIL'}")

        # Step 6: Grounded Obligation Query
        console.print("\n[bold yellow]Step 6: Querying contract obligations and liabilities...[/bold yellow]")
        indexer = ContractIndexer()
        indexer.index_agreements([agr])
        qna = ObligationQueryAgent(indexer)
        ans = qna.query("What is our liability cap under this agreement?")
        console.print(Panel.fit(
            f"[bold blue]Query:[/bold blue] What is our liability cap under this agreement?\n"
            f"[bold]Citation:[/bold] {ans['citation']}\n\n"
            f"{ans['answer']}",
            border_style="green",
        ))

    console.print("\n[bold green]Demonstration Completed Successfully![/bold green]")


def main():
    app()


if __name__ == "__main__":
    main()
