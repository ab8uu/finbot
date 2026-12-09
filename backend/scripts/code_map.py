"""Write docs/code-map.md: where every feature lives, down to the file and line.

Usage (from backend/):  uv run python -m scripts.code_map

The map is generated from the code itself, so line numbers are always current:
rerun it after any change and commit the result (CI does not check it). It has
four parts: what each folder holds, a feature index (feature -> file:line),
every API endpoint and every page, and an index of every source file with its
purpose and its top-level classes and functions.
"""

from __future__ import annotations

import ast
import re
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "code-map.md"
BACKEND_SRC = ROOT / "backend" / "src" / "finbot"
FRONTEND_SRC = ROOT / "frontend" / "src"
API_PREFIX = "/api/v1"
# How many top-level names each file lists before "(+n more)".
MAX_SYMBOLS = 12
SKIP_DIRS = {"__pycache__", "node_modules", ".venv", "dist", ".pytest_cache"}

# --- 1. Folders --------------------------------------------------------------------------

FOLDERS: list[tuple[str, str]] = [
    ("backend/", "The Python server: API, background worker, AI pipelines, database."),
    ("backend/src/finbot/main.py", "Composition root: builds every service and the FastAPI app."),
    ("backend/src/finbot/config.py", "All settings, read from environment variables (`.env`)."),
    (
        "backend/src/finbot/api/",
        "HTTP layer: routers (endpoints), request/response schemas, "
        "dependencies (sign-in, rate limits), error responses.",
    ),
    (
        "backend/src/finbot/application/",
        "Use cases: one service per job the user can do "
        "(register, ask a question, upload a document, reconcile...).",
    ),
    (
        "backend/src/finbot/domain/",
        "Business rules with no I/O: models, enums, password and "
        "name policies, document kinds, tax years.",
    ),
    (
        "backend/src/finbot/interfaces/",
        "Ports: the abstract interfaces the application depends "
        "on (repositories, LLM, OCR, queue, ...).",
    ),
    (
        "backend/src/finbot/infrastructure/",
        "Adapters that implement the ports: PostgreSQL, "
        "Qdrant, Neo4j, Redis, Anthropic, email, encryption, storage.",
    ),
    (
        "backend/src/finbot/orchestration/",
        "LangGraph pipelines and their runners: document "
        "ingestion, question answering, reconciliation, knowledge-base publishing.",
    ),
    (
        "backend/src/finbot/services/",
        "The AI and analysis building blocks the pipelines use: "
        "OCR and extraction, retrieval, reasoning and tax rules, verification, matching.",
    ),
    ("backend/src/finbot/jobs/", "The ARQ background worker and its tasks."),
    ("backend/src/finbot/security/", "Password hashing and screening, tokens, reCAPTCHA."),
    ("backend/alembic/versions/", "Database migrations, in order."),
    ("backend/corpus/", "The curated, verified law: Income Tax Ordinance provisions by year."),
    (
        "backend/scripts/",
        "One-off and maintenance scripts: evaluations, fixtures, seeding, "
        "admin creation, this code map.",
    ),
    ("backend/training/", "Fine-tuning code for BGE-M3 (retrieval) and GLiNER (PII)."),
    (
        "backend/tests/",
        "unit/ (fast, fakes), integration/ (real databases), contract/, "
        "fixtures/ (demo files, recorded LLM replies), fakes/.",
    ),
    ("frontend/", "The React website (Vite, TypeScript, Tailwind)."),
    (
        "frontend/src/routes/",
        "Page frames and the router: landing, chat shell, admin layout, "
        "sign-in guards, legal pages.",
    ),
    (
        "frontend/src/features/",
        "One folder per feature (admin, auth, documents, profile, "
        "reconciliation, tax): its API calls, pages and components.",
    ),
    (
        "frontend/src/shared/",
        "Used everywhere: components (logo, buttons, loading), API "
        "client, session, password meter, field rules, error messages.",
    ),
    ("frontend/tests/e2e/", "Playwright end-to-end journeys and the QA sweep."),
    ("frontend/public/", "Static files served as-is (favicon)."),
    ("deploy/", "Production: Caddy (HTTPS, security headers), backups, monitoring."),
    (
        "docs/",
        "Decisions log, deployment and operations guides, evaluations, credit usage, "
        "this code map.",
    ),
    ("demo/", "Synthetic files to attach during a demo, with a suggested flow."),
    (
        "docker-compose.yml",
        "Local databases and tools (PostgreSQL, Redis, Qdrant, Neo4j, MailHog, Adminer).",
    ),
    ("docker-compose.prod.yml", "The production stack."),
    ("CHANGELOG.md", "Every user-visible change, newest first."),
]

# --- 2. Features ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Feature:
    """One row of the feature index."""

    area: str
    what: str
    path: str  # relative to the repository root
    pattern: str  # a regex matching the line where it starts


B = "backend/src/finbot/"
F = "frontend/src/"
FEATURES: list[Feature] = [
    # Accounts
    Feature(
        "Accounts", "Sign-up endpoint", B + "api/routers/auth_router.py", r"^async def register"
    ),
    Feature(
        "Accounts",
        "Sign-up logic",
        B + "application/registration_service.py",
        r"async def register\(",
    ),
    Feature("Accounts", "Sign-in endpoint", B + "api/routers/auth_router.py", r"^async def log_in"),
    Feature(
        "Accounts",
        "Sign-in logic and lockout",
        B + "application/authentication_service.py",
        r"async def login\(",
    ),
    Feature(
        "Accounts",
        "reCAPTCHA check (server)",
        B + "security/recaptcha.py",
        r"^class RecaptchaHumanCheck",
    ),
    Feature(
        "Accounts",
        "reCAPTCHA box (browser)",
        F + "shared/components/HumanCheck.tsx",
        r"^export const HumanCheck",
    ),
    Feature(
        "Accounts",
        "Password rules",
        B + "domain/password_policy.py",
        r"^def find_password_violations",
    ),
    Feature(
        "Accounts",
        "Password guessability + breach check",
        B + "security/password_screen.py",
        r"^class PasswordScreen",
    ),
    Feature(
        "Accounts",
        "Password strength meter (browser)",
        F + "shared/password/PasswordStrength.tsx",
        r"^export function PasswordStrength",
    ),
    Feature(
        "Accounts", "Full-name rules", B + "domain/name_policy.py", r"^def find_name_violations"
    ),
    Feature(
        "Accounts",
        "Full-name rules (browser)",
        F + "shared/lib/fieldSchemas.ts",
        r"^export function fullNameProblem",
    ),
    Feature(
        "Accounts",
        "Email confirmation",
        B + "application/registration_service.py",
        r"async def confirm_email",
    ),
    Feature(
        "Accounts",
        "Password reset",
        B + "application/password_reset_service.py",
        r"^class PasswordResetService",
    ),
    Feature(
        "Accounts",
        "Profile changes",
        B + "application/profile_service.py",
        r"async def update_profile",
    ),
    Feature(
        "Accounts",
        "Consent give / withdraw",
        B + "application/consent_service.py",
        r"^class ConsentService",
    ),
    Feature(
        "Accounts",
        "Sign-in page",
        F + "features/auth/pages/LoginPage.tsx",
        r"^export function LoginPage",
    ),
    Feature(
        "Accounts",
        "Sign-up page",
        F + "features/auth/pages/RegisterPage.tsx",
        r"^export function RegisterPage",
    ),
    Feature(
        "Accounts",
        "Profile page",
        F + "features/profile/pages/ProfilePage.tsx",
        r"^export function ProfilePage",
    ),
    # Chat and questions
    Feature(
        "Chat",
        "Chat page (messages, send, attachments)",
        F + "features/tax/chat/ChatPage.tsx",
        r"^export function ChatPage",
    ),
    Feature(
        "Chat",
        "Message box (composer)",
        F + "features/tax/chat/Composer.tsx",
        r"^export function Composer",
    ),
    Feature(
        "Chat",
        "Attachment cards in the composer",
        F + "features/tax/chat/Attachments.tsx",
        r"^export function AttachmentTray",
    ),
    Feature(
        "Chat",
        "Item menu: remove / delete",
        F + "features/tax/chat/ItemActions.tsx",
        r"^export function ItemActions",
    ),
    Feature("Chat", "+ menu (upload choices)", F + "routes/ChatRoute.tsx", r"^function PlusMenu"),
    Feature(
        "Chat",
        "Sidebar: chat list, rename, pin, delete",
        F + "features/tax/chat/ConversationList.tsx",
        r"^export function ConversationList",
    ),
    Feature(
        "Chat",
        "Answer bubble and citations",
        F + "features/tax/chat/ChatMessages.tsx",
        r"^export function AssistantMessage",
    ),
    Feature(
        "Chat",
        "Chats (start, rename, link, unlink)",
        B + "application/conversation_service.py",
        r"^class ConversationService",
    ),
    Feature(
        "Questions",
        "Ask a question (queue it)",
        B + "application/tax_question_service.py",
        r"async def ask\(",
    ),
    Feature(
        "Questions",
        "Question pipeline (graph)",
        B + "orchestration/reasoning_graph.py",
        r"^def build",
    ),
    Feature(
        "Questions",
        "Hello / small-talk replies",
        B + "services/reasoning/general_replier.py",
        r"^class GeneralReplier",
    ),
    Feature(
        "Questions",
        "Urdu / Roman Urdu translation",
        B + "services/reasoning/question_translator.py",
        r"^class QuestionTranslator",
    ),
    Feature(
        "Questions",
        "Law retrieval (Qdrant + Neo4j)",
        B + "services/retrieval/retriever.py",
        r"^class EvidenceRetriever",
    ),
    Feature(
        "Questions",
        "Answer drafting (Claude)",
        B + "services/reasoning/explanation_drafter.py",
        r"^class ExplanationDrafter",
    ),
    Feature(
        "Questions",
        "Fact-checking each claim",
        B + "services/verification/verification_service.py",
        r"^class VerificationService",
    ),
    Feature(
        "Questions",
        "Claude API client",
        B + "infrastructure/llm/anthropic_llm_service.py",
        r"^class ",
    ),
    Feature(
        "Questions",
        "Spending budget for Claude",
        B + "infrastructure/llm/budgeted_llm_service.py",
        r"^class ",
    ),
    # Calculation
    Feature(
        "Calculation",
        "Request a calculation",
        B + "application/tax_calculation_service.py",
        r"async def request\(",
    ),
    Feature(
        "Calculation",
        "Tax rules by year (registry)",
        B + "services/reasoning/rule_registry.py",
        r"^class RuleRegistry",
    ),
    Feature(
        "Calculation",
        "Salary tax rule, TY2026",
        B + "services/reasoning/rules/salary_tax_ty2026_v1.py",
        r"^RULE",
    ),
    Feature(
        "Calculation",
        "Calculation card in chat",
        F + "features/tax/chat/CalculationCard.tsx",
        r"^export function CalculationCard",
    ),
    # Documents
    Feature(
        "Documents", "Upload endpoint", B + "api/routers/document_router.py", r"^async def upload"
    ),
    Feature(
        "Documents",
        "Upload checks and encrypted storage",
        B + "application/document_service.py",
        r"^class DocumentService",
    ),
    Feature(
        "Documents",
        "Ingestion pipeline (graph)",
        B + "orchestration/ingestion_graph.py",
        r"^def build",
    ),
    Feature(
        "Documents",
        "OCR",
        B + "services/document_intelligence/ocr_engine.py",
        r"^class PaddleOcrEngine",
    ),
    Feature(
        "Documents",
        "Masking ID numbers and names",
        B + "services/document_intelligence/pii_masker.py",
        r"^class GlinerPiiMasker",
    ),
    Feature(
        "Documents",
        "Field extraction",
        B + "services/document_intelligence/field_extractor.py",
        r"^def extract|^class ",
    ),
    Feature(
        "Documents",
        "Document kinds and their fields",
        B + "domain/document_kinds.py",
        r"^SALARY_CERTIFICATE =",
    ),
    Feature(
        "Documents",
        "Review and confirm values",
        B + "application/document_review_service.py",
        r"^class DocumentReviewService",
    ),
    Feature(
        "Documents",
        "Document review page",
        F + "features/documents/pages/DocumentReviewPage.tsx",
        r"^export function DocumentReviewPage",
    ),
    # Reconciliation
    Feature(
        "Reconciliation",
        "Bank-record import",
        B + "application/transaction_import_service.py",
        r"^class TransactionImportService",
    ),
    Feature(
        "Reconciliation",
        "Column mapping",
        B + "services/reconciliation/column_mapper.py",
        r"^def |^class ",
    ),
    Feature(
        "Reconciliation",
        "Run a reconciliation",
        B + "application/reconciliation_service.py",
        r"^class ReconciliationService",
    ),
    Feature(
        "Reconciliation",
        "Reconciliation pipeline (graph)",
        B + "orchestration/reconciliation_graph.py",
        r"^def build",
    ),
    Feature(
        "Reconciliation",
        "Fuzzy name matching",
        B + "services/reconciliation/fuzzy_matcher.py",
        r"^def |^class ",
    ),
    Feature(
        "Reconciliation",
        "Finding classes (missing, duplicate...)",
        B + "services/reconciliation/discrepancy_classifier.py",
        r"^def |^class ",
    ),
    Feature(
        "Reconciliation",
        "Accept / resolve / escalate a finding",
        B + "application/finding_service.py",
        r"^class FindingService",
    ),
    # Admin
    Feature(
        "Admin",
        "Admin service (all controls)",
        B + "application/admin_service.py",
        r"^class AdminService",
    ),
    Feature("Admin", "Admin endpoints", B + "api/routers/admin_router.py", r"^router = "),
    Feature(
        "Admin",
        "Counts, user list, filters (SQL)",
        B + "infrastructure/database/admin_queries.py",
        r"^class SqlAdminQueries",
    ),
    Feature(
        "Admin",
        "Overview tile detail pages (SQL)",
        B + "infrastructure/database/admin_insights.py",
        r"^async def build_insight",
    ),
    Feature(
        "Admin",
        "Dashboard pages (all sections)",
        F + "features/admin/pages/AdminSections.tsx",
        r"^function OverviewTab",
    ),
    Feature(
        "Admin",
        "Users page with filters",
        F + "features/admin/pages/AdminSections.tsx",
        r"^function UsersTab",
    ),
    Feature(
        "Admin",
        "Tile detail page",
        F + "features/admin/pages/AdminSections.tsx",
        r"^function InsightTab",
    ),
    Feature(
        "Admin",
        "Admin frame and sidebar",
        F + "routes/AdminLayout.tsx",
        r"^export function AdminLayout",
    ),
    Feature(
        "Admin",
        "Create the admin account",
        "backend/scripts/create_admin.py",
        r"^def main|^async def main",
    ),
    # Website shell
    Feature(
        "Website", "All routes (URL -> page)", F + "routes/router.tsx", r"^export const routes"
    ),
    Feature(
        "Website", "Landing page", F + "routes/LandingPage.tsx", r"^export function LandingPage"
    ),
    Feature(
        "Website",
        "Landing hero: FinBot name and orbit",
        F + "routes/LandingPage.tsx",
        r"hero-frame",
    ),
    Feature(
        "Website", "Scroll-reveal animations", F + "routes/LandingPage.tsx", r"^function useReveal"
    ),
    Feature(
        "Website",
        "Logo (Fb monogram)",
        F + "shared/components/Logo.tsx",
        r"^export function Monogram",
    ),
    Feature(
        "Website",
        "Back button",
        F + "shared/components/BackButton.tsx",
        r"^export function BackButton",
    ),
    Feature(
        "Website",
        "Loading screens",
        F + "shared/components/Loading.tsx",
        r"^export function PageLoader",
    ),
    Feature("Website", "Theme colours and animations (CSS)", F + "index.css", r"^@theme|^:root"),
    Feature(
        "Website",
        "Error messages shown to users",
        F + "shared/lib/problemMessages.ts",
        r"^const MESSAGES_BY_REASON",
    ),
    Feature(
        "Website",
        "Privacy policy and terms",
        F + "routes/LegalPage.tsx",
        r"^export function PrivacyPage",
    ),
    # Platform
    Feature("Platform", "App assembly (every service wired)", B + "main.py", r"^def create_app"),
    Feature("Platform", "Settings (.env)", B + "config.py", r"^class Settings"),
    Feature("Platform", "Background worker", B + "jobs/worker.py", r"^def build_worker_settings"),
    Feature("Platform", "Rate limits", B + "api/dependencies.py", r"^def rate_limited"),
    Feature(
        "Platform", "Error responses (problem+json)", B + "api/errors.py", r"^def |^async def "
    ),
    Feature("Platform", "Health checks", B + "api/routers/health_router.py", r"^router = "),
]

# --- helpers -------------------------------------------------------------------------------


def _rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def _link(rel: str, line: int | None = None) -> str:
    target = f"../{rel}" + (f"#L{line}" if line else "")
    label = f"{rel}:{line}" if line else rel
    return f"[{label}]({target})"


def _find(rel: str, pattern: str) -> int:
    lines = (ROOT / rel).read_text("utf-8").splitlines()
    regex = re.compile(pattern)
    for number, line in enumerate(lines, start=1):
        if regex.search(line):
            return number
    raise SystemExit(f"code map: {pattern!r} not found in {rel}")


def _walk(base: Path, suffixes: tuple[str, ...]) -> Iterable[Path]:
    for path in sorted(base.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and path.suffix in suffixes:
            yield path


def _python_summary(path: Path) -> tuple[str, list[tuple[str, int]]]:
    tree = ast.parse(path.read_text("utf-8"))
    doc = (ast.get_docstring(tree) or "").strip().splitlines()
    symbols = [
        (node.name, node.lineno)
        for node in tree.body
        if isinstance(node, ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef)
        and not node.name.startswith("_")
    ]
    return (doc[0] if doc else ""), symbols


_TS_EXPORT = re.compile(
    r"^export\s+(?:default\s+)?(?:async\s+)?(?:function|const|class|interface|type)\s+(\w+)"
)


def _ts_summary(path: Path) -> tuple[str, list[tuple[str, int]]]:
    lines = path.read_text("utf-8").splitlines()
    comment: list[str] = []
    for line in lines:
        stripped = line.strip()
        if stripped.startswith("//"):
            comment.append(stripped.lstrip("/ ").strip())
        elif stripped.startswith(("/*", "*")):
            comment.append(stripped.strip("/* ").strip())
        else:
            break
    symbols = [
        (match.group(1), number)
        for number, line in enumerate(lines, start=1)
        if (match := _TS_EXPORT.match(line))
    ]
    first = next((c for c in comment if c), "")
    return first, symbols


_ROUTE = re.compile(r'^@router\.(get|post|put|patch|delete)\(\s*"([^"]*)"')
_ROUTE_OPEN = re.compile(r"^@router\.(get|post|put|patch|delete)\(\s*$")
_PREFIX = re.compile(r'APIRouter\(prefix="([^"]*)"')


def _endpoints() -> list[tuple[str, str, str, int, str]]:
    found = []
    for path in _walk(BACKEND_SRC / "api" / "routers", (".py",)):
        lines = path.read_text("utf-8").splitlines()
        prefix = next((m.group(1) for line in lines if (m := _PREFIX.search(line))), "")
        for index, line in enumerate(lines):
            method, route = None, None
            if match := _ROUTE.match(line):
                method, route = match.groups()
            elif (match := _ROUTE_OPEN.match(line)) and index + 1 < len(lines):
                route_line = re.search(r'"([^"]*)"', lines[index + 1])
                method, route = match.group(1), route_line.group(1) if route_line else ""
            if method is None:
                continue
            def_line = next(
                (
                    j
                    for j in range(index, min(index + 40, len(lines)))
                    if re.match(r"^async def |^def ", lines[j])
                ),
                index,
            )
            name = re.sub(r"^(async )?def (\w+).*", r"\2", lines[def_line])
            found.append(
                (method.upper(), f"{API_PREFIX}{prefix}{route}", _rel(path), def_line + 1, name)
            )
    return found


_PAGE = re.compile(r"path:\s*'([^']+)'")


def _pages() -> list[tuple[str, int, str]]:
    rel = "frontend/src/routes/router.tsx"
    lines = (ROOT / rel).read_text("utf-8").splitlines()
    pages = []
    for number, line in enumerate(lines, start=1):
        if match := _PAGE.search(line):
            window = " ".join(lines[number - 1 : number + 6])
            target = re.search(r"'(\w+(?:Page|Section|Insight|Route|Layout))'|<(\w+) />", window)
            component = next((g for g in target.groups() if g), "") if target else ""
            path = match.group(1)
            if path == "*":
                path = "(any other address)"
            elif not path.startswith("/"):
                path = f"/admin/{path}"
            pages.append((path, number, component))
    return pages


# --- writing -------------------------------------------------------------------------------


def build() -> str:
    """The whole map, as Markdown."""
    out: list[str] = [
        "# FinBot code map",
        "",
        "Where every part of FinBot lives, down to the file and line. Generated from the",
        "code by `backend/scripts/code_map.py`; regenerate it after changing code",
        "(`cd backend && uv run python -m scripts.code_map`). Links open the file at the line.",
        "",
        "## Contents",
        "",
        "1. [What each folder holds](#1-what-each-folder-holds)",
        "2. [Feature index](#2-feature-index)",
        "3. [API endpoints](#3-api-endpoints)",
        "4. [Website pages](#4-website-pages)",
        "5. [Every source file](#5-every-source-file)",
        "",
        "## 1. What each folder holds",
        "",
        "| Folder or file | What it holds |",
        "|---|---|",
    ]
    out += [f"| `{path}` | {text} |" for path, text in FOLDERS]
    out += [
        "",
        "**How a request flows through the backend:** `api/routers` (HTTP) -> `application`",
        "(the use case) -> `domain` (rules) and `interfaces` (ports) -> `infrastructure`",
        "(databases, AI providers). Slow work is queued to `jobs/worker.py`, which runs the",
        "`orchestration` graphs built from `services`.",
        "",
        "## 2. Feature index",
        "",
    ]
    area = None
    for feature in FEATURES:
        if feature.area != area:
            area = feature.area
            out += ["", f"### {area}", "", "| Feature | Where |", "|---|---|"]
        line = _find(feature.path, feature.pattern)
        out.append(f"| {feature.what} | {_link(feature.path, line)} |")
    out += ["", "## 3. API endpoints", "", "| Method | Path | Handler |", "|---|---|---|"]
    for method, route, rel, line, name in _endpoints():
        out.append(f"| {method} | `{route}` | {_link(rel, line)} `{name}` |")
    out += ["", "## 4. Website pages", "", "| URL | Defined at | Page |", "|---|---|---|"]
    for path, line, component in _pages():
        out.append(f"| `{path}` | {_link('frontend/src/routes/router.tsx', line)} | {component} |")
    out += [
        "",
        "## 5. Every source file",
        "",
        "Each file with its first line of documentation and its top-level classes,",
        "functions and exports (`name:line`). Tests are left out.",
    ]
    sections = [
        ("Backend", BACKEND_SRC, (".py",), _python_summary),
        ("Frontend", FRONTEND_SRC, (".ts", ".tsx"), _ts_summary),
    ]
    for title, base, suffixes, summarise in sections:
        out += ["", f"### {title}"]
        folder = None
        for source in _walk(base, suffixes):
            name = source.name
            if ".test." in name or name in {"__init__.py", "apiTypes.ts"}:
                continue
            rel = _rel(source)
            parent = source.parent.relative_to(ROOT).as_posix()
            if parent != folder:
                folder = parent
                out += ["", f"#### `{folder}/`", ""]
            doc, symbols = summarise(source)
            names = ", ".join(f"`{s}`:{n}" for s, n in symbols[:MAX_SYMBOLS])
            extra = len(symbols) - MAX_SYMBOLS
            more = f" (+{extra} more)" if extra > 0 else ""
            entry = f"- **[{name}](../{rel})**"
            if doc:
                entry += f" - {doc}"
            if names:
                entry += f"  \n  {names}{more}"
            out.append(entry)
    return "\n".join(out) + "\n"


def main() -> None:
    """Write the map."""
    OUT.write_text(build(), "utf-8")
    sys.stdout.write(f"wrote {_rel(OUT)}\n")


if __name__ == "__main__":
    main()
