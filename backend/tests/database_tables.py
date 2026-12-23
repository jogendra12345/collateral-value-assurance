"""The tables of specs/database/spec.md (DB-004 to DB-011) as test data.

One line per column: `name type`, `?` when it may be null, `> table` for a foreign
key. The five common columns are added to every table and `version` where `[v]`.
"""

import re

MONEY = "numeric(18,2)"
AREA = "numeric(14,2)"
COLUMN = re.compile(r"(\w+) ([\w(),]+)(\?)?(?: > (\w+))?")
COMMON = """
id uuid
created_at timestamptz
updated_at timestamptz
created_by uuid? > user
updated_by uuid? > user
"""
VERSIONED = {
    "user",
    "municipality",
    "district",
    "valuer_firm",
    "valuer",
    "borrower_group",
    "property",
    "loan",
    "valuation",
    "data_source",
    "report",
    "comparable",
    "finding",
}
OWN_COLUMNS = {
    "user": """
username text
email text
name text
role text
password_hash text
mfa_secret bytea?
status text
failed_logins integer
locked_until timestamptz?
last_login_at timestamptz?
""",
    "session": """
user_id uuid > user
token_hash text
csrf_token_hash text
last_seen_at timestamptz
expires_at timestamptz
ip inet?
user_agent text?
""",
    "municipality": """
name text
""",
    "district": """
name text
municipality_id uuid > municipality
""",
    "valuer_firm": """
code text
name text
on_panel boolean
panel_expiry_date date
rics_regulated boolean
source_ref text
ingestion_run_id uuid > ingestion_run
""",
    "valuer": """
firm_id uuid > valuer_firm
name text
registration_no text
registration_expiry date
ingestion_run_id uuid > ingestion_run
""",
    "borrower_group": """
ref text
source_ref text
ingestion_run_id uuid > ingestion_run
""",
    "property": """
ref text
source_ref text
district_id uuid > district
property_type text
plot_area_sqm AREA?
bua_sqm AREA?
unit_area_sqm AREA?
plot_no text?
pin text?
ingestion_run_id uuid > ingestion_run
""",
    "loan": """
ref text
source_ref text
borrower_ref text
borrower_group_id uuid > borrower_group
borrower_category text
purpose text
origination_value MONEY
property_id uuid > property
outstanding_amount MONEY
start_date date
ingestion_run_id uuid > ingestion_run
""",
    "valuation": """
property_id uuid > property
valuer_firm_id uuid? > valuer_firm
valuer_id uuid? > valuer
instruction_date date?
inspection_date date?
valuation_date date?
report_date date?
approach text?
method text?
market_value MONEY?
adopted_rate_sqm MONEY?
rate_basis text?
restricted_marketing_value MONEY?
restricted_marketing_period_days integer?
reinstatement_value MONEY?
is_second_valuation boolean
status text
origin text
historic_defect_count integer?
source_ref text?
ingestion_run_id uuid? > ingestion_run
""",
    "data_source": """
name text
adapter text
schedule text?
last_success_at timestamptz?
last_error text?
record_count integer
""",
    "ingestion_run": """
data_source_id uuid > data_source
started_at timestamptz
finished_at timestamptz?
status text
received integer
loaded integer
rejected integer
dq_report jsonb?
source_document_key text?
source_sha256 text?
""",
    "market_transaction": """
data_source_id uuid > data_source
source_reference text
transaction_ref text
parcel_ref text
municipality_id uuid > municipality
district_id uuid > district
source_property_label text
source_planning_label text?
property_type text
area_source_value numeric
area_source_unit text
area_basis text
area_sqm AREA
value_qar MONEY
shares_sold integer?
shares_total integer?
share_area_sqm AREA?
share_value_qar MONEY?
is_partial_share boolean
rate_sqm MONEY
period_start date
period_end date
transaction_date date?
ingestion_run_id uuid > ingestion_run
""",
    "market_rejected_row": """
ingestion_run_id uuid > ingestion_run
raw jsonb
reasons jsonb
""",
    "district_index": """
district_id uuid > district
property_type text
area_basis text
quarter date
median_rate_sqm MONEY
index_value numeric
n integer
method text
confidence text
""",
    "valuer_scorecard": """
valuer_firm_id uuid > valuer_firm
refreshed_at timestamptz
volume integer
value_share_pct numeric
deviation_count integer
mean_deviation_pct numeric?
deviation_ci_lower_pct numeric?
deviation_ci_upper_pct numeric?
over_10_pct numeric?
mean_second_valuation_variance_pct numeric?
historic_defect_count integer
median_turnaround_days numeric?
over_sla_pct numeric?
rotation_count integer
is_flagged boolean
""",
    "report": """
ref text
valuation_id uuid? > valuation
object_key text
sha256 text
original_filename_sanitised text
size_bytes bigint
page_count integer?
av_status text
processing_status text
pipeline_version text?
uploaded_by uuid > user
""",
    "report_page": """
report_id uuid > report
page_no integer
text text
is_ocr boolean
image_object_key text
words jsonb
""",
    "extracted_field": """
report_id uuid > report
field_key text
value_raw text?
value_normalised jsonb?
page_no integer?
quote text?
citation_verified boolean
status text
""",
    "comparable": """
report_id uuid > report
position integer
page_no integer?
quote text?
citation_verified boolean
source_reference text?
district_id uuid? > district
property_type text?
date date?
area_sqm AREA?
area_basis text?
price MONEY?
rate_sqm MONEY?
adjustments jsonb?
adjusted_rate_sqm MONEY?
matched_transaction_id uuid? > market_transaction
match_status text?
""",
    "finding": """
report_id uuid > report
rule_id text
ruleset_version text
severity text
title text
short_title text
explanation text
page_no integer?
quote text?
evidence jsonb?
reviewer_status text
reviewer_reason text?
reviewed_by uuid? > user
reviewed_at timestamptz?
""",
    "audit_log": """
seq bigint
category text
actor_id uuid? > user
action text
entity text?
entity_id text?
before jsonb?
after jsonb?
ip inet?
request_id text?
occurred_at timestamptz
prev_hash text
row_hash text
""",
    "audit_anchor": """
seq_upto bigint
head_hash text
written_at timestamptz
export_object_key text
""",
    "audit_chain_head": """
head_seq bigint
head_hash text
""",
    "job": """
type text
idempotency_key text
entity_id uuid?
status text
attempts integer
progress_pct integer
error text?
dead_lettered boolean
""",
    "config_version": """
name text
version integer
content jsonb
changed_by uuid? > user
reason text
active boolean
""",
    "llm_call": """
prompt_id text
prompt_version integer
input_hash text
provider text
model text
latency_ms integer
tokens_in integer?
tokens_out integer?
response jsonb?
""",
}

Column = tuple[str, bool]


def _lines(table: str) -> list[tuple[str, str, bool, str | None]]:
    text = COMMON + OWN_COLUMNS[table]
    if table in VERSIONED:
        text += "version integer\n"
    parsed = []
    for line in text.replace("MONEY", MONEY).replace("AREA", AREA).split("\n"):
        if line:
            match = COLUMN.fullmatch(line)
            assert match, line
            parsed.append((match[1], match[2], bool(match[3]), match[4]))
    return parsed


def columns(table: str) -> dict[str, Column]:
    """Each column's type and whether it may be null."""
    return {name: (kind, null) for name, kind, null, _ in _lines(table)}


def foreign_keys(table: str) -> dict[str, str]:
    """Each foreign key column and the table it points to."""
    return {name: target for name, _, _, target in _lines(table) if target}
