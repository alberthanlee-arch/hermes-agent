from pathlib import Path

p = Path('/home/lee/mission-control/app.py')
text = p.read_text()
old = '''DB_PATH = BASE_DIR / "data" / "sales.db"
FINANCE_VAULT_DIR = Path("/Users/lee/Library/Mobile Documents/iCloud~md~obsidian/Documents/Lisa's Vault/06-Finance")
VENDOR_INVOICES_DIR = FINANCE_VAULT_DIR / "05-Archive" / "2026" / "Vendor-Invoices"
SOFIA_HANDOFF_EVENTS_PATH = BASE_DIR.parent / "data" / "sofia_handoff_events.jsonl"
SOFIA_OUTREACH_EVENTS_PATH = BASE_DIR.parent / "data" / "sofia_outreach_events.jsonl"
SOFIA_IDENTITY_EXPORTS_DIR = BASE_DIR.parent / "exports" / "sofia_identity"
SOFIA_IDENTITY_PREP_DIR = SOFIA_IDENTITY_EXPORTS_DIR / "prep_v2"
SOFIA_IDENTITY_DELTA_PROPOSAL_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_allowlist_delta_proposal.json"
SOFIA_IDENTITY_DELTA_SUMMARY_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_allowlist_delta_summary.json"
SOFIA_IDENTITY_REVIEW_SHEET_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_review_sheet.md"
SOFIA_IDENTITY_DECISIONS_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_operator_decisions.json"
SOFIA_CONTACT_SUPPRESSION_PATH = SOFIA_IDENTITY_EXPORTS_DIR / "contact_suppression.json"
SOFIA_CONTACT_STATE_OVERRIDES_PATH = SOFIA_IDENTITY_EXPORTS_DIR / "contact_state_overrides.json"
CUSTOMER_REVIEW_DIR = BASE_DIR.parent / "exports" / "customer_review"
HERMES_AGENT_REPO_DIR = BASE_DIR.parent / "hermes-agent"'''
new = '''DB_PATH = BASE_DIR / "data" / "sales.db"
LEGACY_FINANCE_VAULT_DIR = Path("/Users/lee/Library/Mobile Documents/iCloud~md~obsidian/Documents/Lisa's Vault/06-Finance")
FINANCE_VAULT_DIR = Path(os.environ.get("MISSION_CONTROL_FINANCE_DIR") or (str(LEGACY_FINANCE_VAULT_DIR) if LEGACY_FINANCE_VAULT_DIR.exists() else str(BASE_DIR / "finance")))
VENDOR_INVOICES_DIR = FINANCE_VAULT_DIR / "05-Archive" / "2026" / "Vendor-Invoices"
SOFIA_HANDOFF_EVENTS_PATH = BASE_DIR / "data" / "sofia_handoff_events.jsonl"
SOFIA_OUTREACH_EVENTS_PATH = BASE_DIR / "data" / "sofia_outreach_events.jsonl"
SOFIA_IDENTITY_EXPORTS_DIR = BASE_DIR / "exports" / "sofia_identity"
SOFIA_IDENTITY_PREP_DIR = SOFIA_IDENTITY_EXPORTS_DIR / "prep_v2"
SOFIA_IDENTITY_DELTA_PROPOSAL_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_allowlist_delta_proposal.json"
SOFIA_IDENTITY_DELTA_SUMMARY_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_allowlist_delta_summary.json"
SOFIA_IDENTITY_REVIEW_SHEET_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_v3_review_sheet.md"
SOFIA_IDENTITY_DECISIONS_PATH = SOFIA_IDENTITY_PREP_DIR / "sofia_identity_operator_decisions.json"
SOFIA_CONTACT_SUPPRESSION_PATH = SOFIA_IDENTITY_EXPORTS_DIR / "contact_suppression.json"
SOFIA_CONTACT_STATE_OVERRIDES_PATH = SOFIA_IDENTITY_EXPORTS_DIR / "contact_state_overrides.json"
CUSTOMER_REVIEW_DIR = BASE_DIR / "exports" / "customer_review"
HERMES_AGENT_REPO_DIR = BASE_DIR.parent / "hermes-agent"'''
if old not in text:
    raise SystemExit('target block not found')
p.write_text(text.replace(old, new, 1))
print('PATCHED')
