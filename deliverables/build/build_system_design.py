from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "deliverables" / "build"
OUT = ROOT / "deliverables" / "Brightbeam_System_Design.docx"

GREEN = "174F3B"
DARK_GREEN = "0F392A"
MID_GREEN = "507A67"
PALE_GREEN = "EAF4EE"
LIGHT_GREEN = "F4F8F5"
INK = "18211D"
MUTED = "66726C"
LINE = "DCE4DF"
GOLD = "B1842D"
PALE_GOLD = "FFF7E3"
RED = "A33030"
PALE_RED = "FFF0F0"


def set_cell_shading(cell, fill):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tc_pr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=90, start=120, bottom=90, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for tag, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{tag}"))
        if node is None:
            node = OxmlElement(f"w:{tag}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    tbl_header = OxmlElement("w:tblHeader")
    tbl_header.set(qn("w:val"), "true")
    tr_pr.append(tbl_header)


def set_table_borders(table, color=LINE, size=6):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        tbl_pr.append(borders)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        element = OxmlElement(f"w:{edge}")
        element.set(qn("w:val"), "single")
        element.set(qn("w:sz"), str(size))
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), color)
        borders.append(element)


def set_table_widths(table, widths):
    table.autofit = False
    for row in table.rows:
        for idx, width in enumerate(widths):
            row.cells[idx].width = Inches(width)
            tc_pr = row.cells[idx]._tc.get_or_add_tcPr()
            tc_w = tc_pr.find(qn("w:tcW"))
            if tc_w is None:
                tc_w = OxmlElement("w:tcW")
                tc_pr.append(tc_w)
            tc_w.set(qn("w:w"), str(int(width * 1440)))
            tc_w.set(qn("w:type"), "dxa")


def set_font(run, size=10.5, color=INK, bold=False, italic=False, name="Aptos"):
    run.font.name = name
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), name)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), name)
    run.font.size = Pt(size)
    run.font.color.rgb = RGBColor.from_string(color)
    run.bold = bold
    run.italic = italic


def add_text(doc, text, bold_lead=None, after=6, italic=False):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(after)
    p.paragraph_format.line_spacing = 1.12
    if bold_lead and text.startswith(bold_lead):
        lead = p.add_run(bold_lead)
        set_font(lead, bold=True)
        rest = p.add_run(text[len(bold_lead):])
        set_font(rest, italic=italic)
    else:
        set_font(p.add_run(text), italic=italic)
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.left_indent = Inches(0.28)
        p.paragraph_format.first_line_indent = Inches(-0.18)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.line_spacing = 1.1
        set_font(p.add_run(item))


def add_numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Number")
        p.paragraph_format.left_indent = Inches(0.3)
        p.paragraph_format.first_line_indent = Inches(-0.2)
        p.paragraph_format.space_after = Pt(5)
        set_font(p.add_run(item))


def add_callout(doc, title, body, fill=PALE_GREEN, title_color=GREEN):
    table = doc.add_table(rows=1, cols=1)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_widths(table, [6.48])
    set_table_borders(table, color=LINE, size=7)
    cell = table.cell(0, 0)
    set_cell_shading(cell, fill)
    set_cell_margins(cell, top=150, start=180, bottom=150, end=180)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(4)
    set_font(p.add_run(title), size=10.5, color=title_color, bold=True)
    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.line_spacing = 1.12
    set_font(p2.add_run(body), size=10.2)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_table(doc, headers, rows, widths, font_size=9.0):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_widths(table, widths)
    set_table_borders(table)
    set_repeat_table_header(table.rows[0])
    for idx, header in enumerate(headers):
        cell = table.rows[0].cells[idx]
        set_cell_shading(cell, GREEN)
        set_cell_margins(cell, top=105, bottom=105)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        set_font(p.add_run(header), size=9, color="FFFFFF", bold=True)
    for row_idx, values in enumerate(rows):
        cells = table.add_row().cells
        if row_idx % 2:
            for cell in cells:
                set_cell_shading(cell, LIGHT_GREEN)
        for idx, value in enumerate(values):
            cell = cells[idx]
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            set_font(p.add_run(str(value)), size=font_size)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return table


def add_code(doc, text):
    table = doc.add_table(rows=1, cols=1)
    set_table_widths(table, [6.48])
    set_table_borders(table, color="CBD6D0")
    cell = table.cell(0, 0)
    set_cell_shading(cell, "17231E")
    set_cell_margins(cell, top=130, start=160, bottom=130, end=160)
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(0)
    p.paragraph_format.line_spacing = 1.0
    set_font(p.add_run(text), size=8.5, color="E4EFE9", name="Courier New")
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_picture(doc, path, width=6.45):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(5)
    p.add_run().add_picture(str(path), width=Inches(width))


def add_caption(doc, text):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_after = Pt(9)
    set_font(p.add_run(text), size=8.5, color=MUTED, italic=True)


def page_break(doc):
    doc.add_page_break()


doc = Document()
section = doc.sections[0]
section.top_margin = Inches(0.75)
section.bottom_margin = Inches(0.72)
section.left_margin = Inches(1.0)
section.right_margin = Inches(1.0)
section.header_distance = Inches(0.35)
section.footer_distance = Inches(0.35)

styles = doc.styles
normal = styles["Normal"]
normal.font.name = "Aptos"
normal._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
normal._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
normal.font.size = Pt(10.5)
normal.font.color.rgb = RGBColor.from_string(INK)
normal.paragraph_format.space_after = Pt(6)
normal.paragraph_format.line_spacing = 1.12

for name, size, before, after, color in (
    ("Heading 1", 17, 15, 8, GREEN),
    ("Heading 2", 13, 11, 5, GREEN),
    ("Heading 3", 11.5, 8, 4, DARK_GREEN),
):
    style = styles[name]
    style.font.name = "Aptos Display"
    style._element.rPr.rFonts.set(qn("w:ascii"), "Aptos Display")
    style._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos Display")
    style.font.size = Pt(size)
    style.font.bold = True
    style.font.color.rgb = RGBColor.from_string(color)
    style.paragraph_format.space_before = Pt(before)
    style.paragraph_format.space_after = Pt(after)
    style.paragraph_format.keep_with_next = True

header = section.header
hp = header.paragraphs[0]
hp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
set_font(hp.add_run("BRIGHTBEAM AI  |  SYSTEM DESIGN"), size=8, color=MUTED, bold=True)

footer = section.footer
fp = footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(fp.add_run("Privacy-First Insurance Call Analytics  |  June 2026"), size=8, color=MUTED)

# Cover
for _ in range(4):
    doc.add_paragraph()
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(10)
set_font(p.add_run("BRIGHTBEAM AI"), size=11, color=GREEN, bold=True)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(9)
set_font(p.add_run("Privacy-First Insurance\nCall Analytics"), size=32, color=DARK_GREEN, bold=True, name="Aptos Display")
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_after = Pt(24)
set_font(p.add_run("Detailed System Design and Presentation Guide"), size=16, color=MID_GREEN)
add_callout(
    doc,
    "DESIGN THESIS",
    "Retain the source securely, pseudonymise before analytics, restrict re-identification, and combine AI reasoning with deterministic validation and guardrails.",
    fill=PALE_GREEN,
)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.space_before = Pt(28)
set_font(p.add_run("Prepared from the implemented Flask application"), size=10, color=MUTED)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("Architecture baseline: 48 automated tests passing"), size=10, color=MUTED)
p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
set_font(p.add_run("9 June 2026"), size=10, color=MUTED)

page_break(doc)

doc.add_heading("Executive Overview", level=1)
add_text(doc, "The system converts noisy insurance call transcripts into structured summaries, privacy-safe analytical tables, quality findings, agent metrics, dashboards, SQL-accessible data, and transcript-grounded question answering.")
add_callout(
    doc,
    "CORE DECISION",
    "Only the extraction stage receives the original transcript. Once PII is detected and replaced with stable keyed tokens, downstream analysis, summarisation, CRM analytics, SQL queries, and chatbot answers operate on pseudonymised records.",
)

doc.add_heading("Business Outcomes", level=2)
add_bullets(doc, [
    "Reduce the time required to review calls and create CRM notes.",
    "Give claims teams a concise, validated handoff summary and explicit action items.",
    "Measure call demand, agent performance, resolution, and areas of concern.",
    "Enable analysts to query approved data without exposing clear identities.",
    "Support controlled, audited re-identification for authorised product owners.",
    "Provide transcript-only Q&A with prompt-injection and PII guardrails.",
])

doc.add_heading("Design Goals", level=2)
add_table(doc, ["Category", "Goals"], [
    ("Functional", "Ingest transcripts; extract structure; summarise; analyse quality; expose CRM, SQL, owner and Q&A views."),
    ("Privacy", "Minimise clear PII exposure, separate mappings, encrypt restricted values, and audit access."),
    ("Reliability", "Validate every boundary, retry transient AI failures, process idempotently, and fail closed."),
    ("Explainability", "Keep evidence, recommendations, quality scores and deterministic validation visible."),
    ("Production path", "Preserve interfaces that can move from local files to object storage, queues and a governed lakehouse."),
], [1.25, 5.23], font_size=9.3)

doc.add_heading("Contents", level=2)
add_numbered(doc, [
    "Architecture and component responsibilities",
    "AI processing and example-based guidance",
    "Privacy, data layers and access boundaries",
    "Product views, chatbot and SQL workbench",
    "Reliability, threat model and production deployment",
    "Scalability, evaluation, testing and presentation talk track",
])

page_break(doc)

doc.add_heading("1. High-Level Architecture", level=1)
add_picture(doc, BUILD / "logical_architecture.png")
add_caption(doc, "Figure 1. Logical data flow, privacy boundary, AI stages and product surfaces.")
add_text(doc, "The architecture is deliberately layered. The web application coordinates deterministic parsing, AI extraction, privacy transformation, durable storage, parallel downstream AI work, and user-facing views.")

doc.add_heading("Key Trust Boundaries", level=2)
add_table(doc, ["Boundary", "What crosses it", "Control"], [
    ("Browser to API", "Transcript, file or user question", "Type, size, encoding and scope validation"),
    ("Raw to refined", "Original text becomes structured records", "PII detection, HMAC tokenisation and encrypted mapping"),
    ("Refined to AI", "Pseudonymised call context", "No raw transcript or clear mapping"),
    ("Analytics access", "Approved tables only", "Catalog allow-list and read-only SQL authorizer"),
    ("Product-owner access", "Resolved identities", "Separate key in demo; SSO/RBAC and audit in production"),
], [1.35, 2.4, 2.73], font_size=8.8)

page_break(doc)

doc.add_heading("2. Main Components", level=1)
doc.add_heading("2.1 Flask Presentation and API Layer", level=2)
add_text(doc, "The Flask application provides the processing page, product-owner view, CRM dashboard, SQL workbench, transcript chatbot, JSON endpoints and health check. It constructs the processing services from configuration so tests can inject fake AI and analytics implementations.")
add_table(doc, ["Route", "Purpose"], [
    ("GET /", "Transcript input, processed result, actions and chatbot"),
    ("POST /summarize", "Run the end-to-end call pipeline"),
    ("GET /product-owner?key=...", "Privileged resolved-data view for the demo"),
    ("GET /crm-analytics?key=...", "Operational KPIs, leaderboard, topics and concerns"),
    ("GET /sql-workbench?key=...", "Athena-style approved-table catalog and editor"),
    ("POST /api/sql/query?key=...", "Execute one bounded read-only query"),
    ("POST /api/calls/{id}/chat", "Ask a guarded question about one processed call"),
    ("GET /api/calls/{id}/pii-mapping", "Header-protected PII mapping endpoint"),
], [2.25, 4.23], font_size=8.6)

doc.add_heading("2.2 Transcript Input and Parser", level=2)
add_text(doc, "Users can paste text, upload a UTF-8 .txt file, or load a supplied sample. The input layer rejects empty, very short, over-size, non-text and invalid-encoding requests before any paid AI call.")
add_bullets(doc, [
    "Normalises line endings and removes null characters.",
    "Extracts interaction metadata, direction, timestamps and transcript duration.",
    "Creates ordered utterances with participant type, speaker label and text.",
    "Provides deterministic structure independently of model interpretation.",
])

doc.add_heading("2.3 Storage Service", level=2)
add_text(doc, "The local implementation writes every logical table to both CSV and Parquet. Stable business keys support upsert and per-call replacement. Temporary files are atomically renamed while a cross-process file lock protects concurrent writers.")

page_break(doc)

doc.add_heading("3. AI Processing Design", level=1)
doc.add_heading("3.1 AI Data Processor", level=2)
add_text(doc, "The extraction model receives the original transcript because participant identity, relationships and exact PII cannot reliably be derived after redaction. It must return a JSON object containing call metadata, participants, topics and PII entities.")
add_callout(
    doc,
    "VALIDATION RULE",
    "AI-extracted PII is accepted only when the exact value is grounded in the transcript. The model cannot introduce an identity that application code cannot locate in the source.",
)

doc.add_heading("3.2 Content Analyzer", level=2)
add_text(doc, "The analyzer receives the refined payload only. It creates compliance, conduct, vulnerability and process findings plus empathy, clarity, compliance and resolution scores.")
add_bullets(doc, [
    "Routine collection or confirmation of name, email, phone, postcode, date of birth, address or claim reference is not automatically a failure.",
    "A finding requires an additional risk signal such as disclosure before verification, unnecessary bank-detail exposure, insecure transmission, excessive collection or unauthorised record change.",
    "Evidence and recommended action remain pseudonymised.",
])

doc.add_heading("3.3 Summarizer", level=2)
add_text(doc, "The summarizer produces the required caller, subject, executive summary and next-step structure. Conditional sections appear only when supported by the call.")
add_code(doc, """Caller: [participant], [relationship], [direction]

Subject:
[one-line subject]

Executive Summary:
[short handoff paragraph]
- [key fact]

Next Steps:
[COMPANY]: [action]
Other: [action or None]""")
add_text(doc, "Deterministic validation checks the caller line, required sections, paragraph-plus-bullet structure, action ownership, conditional-section fields and 1,500-character limit. A failed draft receives one repair pass and is rejected if it remains invalid.")

page_break(doc)

doc.add_heading("4. Human-Reviewed Example Strategy", level=1)
add_text(doc, "The supplied dataset contains ten good summaries, five okay summaries, five bad summaries and human reviewer feedback. They are used as in-context reference data and evaluation criteria, not as model fine-tuning.")
add_table(doc, ["Example class", "Use in the system", "What it teaches"], [
    ("Good", "Positive few-shot response patterns", "Structure, tone, caller identification, useful detail and handoff quality"),
    ("Okay", "Reviewer lessons for minor defects", "Omissions, speech-to-text ambiguity, spelling and non-critical accuracy"),
    ("Bad", "Negative guidance and evaluation rules", "Wrong parties, hallucinated sections, incorrect references and liability errors"),
    ("Test transcripts", "Held-out benchmark only", "Final quality assessment without prompt leakage"),
], [1.05, 2.05, 3.38], font_size=9.0)
add_callout(
    doc,
    "IMPORTANT DISTINCTION",
    "This is few-shot or in-context learning. The underlying model weights are not retrained. Examples guide output quality but cannot provide facts about the current call.",
    fill=PALE_GOLD,
    title_color=GOLD,
)
doc.add_heading("Reviewer Feedback Converted to Controls", level=2)
add_bullets(doc, [
    "Verify the caller, client and insurer relationships before writing the caller line.",
    "Do not create liability, negotiation, injury, property or loss-of-earnings sections unless discussed.",
    "Preserve claim references, amounts, dates and parties exactly.",
    "Distinguish completed actions from promised or outstanding actions.",
    "Prefer an explicit statement of uncertainty over inventing meaning from poor speech-to-text.",
])

page_break(doc)

doc.add_heading("5. Privacy Architecture", level=1)
doc.add_heading("5.1 Detection and Pseudonymisation", level=2)
add_text(doc, "PII detection combines deterministic regular expressions with grounded AI entities. Supported types include names, email, phone, postcode, date of birth, addresses, claim references, IBANs, bank details, vehicle registrations, organisations and speaker labels.")
add_code(doc, """digest = HMAC-SHA256(secret_key, normalised_value)
token  = "[" + entity_type + "_" + digest[0:10].upper() + "]"

Examples:
[NAME_5D8BAD3E33]
[EMAIL_428D5656B8]
[CLAIM_REFERENCE_28D0CC53E6]""")
add_text(doc, "A keyed HMAC is preferred to a plain hash because an attacker cannot pre-compute common names or contact details without the secret key. Stable tokens still support cross-record analytics.")

doc.add_heading("5.2 Encrypted Identity Mapping", level=2)
add_text(doc, "The token-to-original mapping is stored separately using Fernet authenticated encryption. Refined tables contain tokens; only the restricted layer contains encrypted values required for authorised re-identification.")

doc.add_heading("5.3 Separation of Duties", level=2)
add_table(doc, ["Role", "Refined data", "Analytics", "Clear PII", "Re-identify"], [
    ("Claims handler", "Yes", "Limited", "As needed", "No"),
    ("Analyst", "Yes", "Yes", "No", "No"),
    ("Product owner", "Yes", "Yes", "Authorised", "Yes"),
    ("Chat assistant", "Selected call", "No", "No", "No"),
    ("Pipeline service", "Yes", "Writes", "Temporary", "Controlled"),
], [1.35, 1.15, 1.1, 1.25, 1.63], font_size=8.7)

page_break(doc)

doc.add_heading("6. Data Architecture", level=1)
add_table(doc, ["Layer", "Tables", "Purpose and access"], [
    ("Raw", "calls", "Encrypted source transcript, ingestion metadata, hash and source name. Restricted to ingestion and reprocessing."),
    ("Refined", "call_details; participant_details; topics; content", "Pseudonymised operational records used by analysis, summary, dashboards, SQL and chat."),
    ("Analysis", "findings; agent_performance", "Evidence, recommended actions, quality scores, strengths and coaching opportunities."),
    ("Summary", "call_summaries", "Validated CRM-ready summary, generated timestamp, character count and validity."),
    ("Restricted", "pii_mapping; access_audit", "Encrypted identity mapping and an audit trail of privileged reads."),
], [0.9, 2.2, 3.38], font_size=8.7)

doc.add_heading("Representative Refined Content Record", level=2)
add_code(doc, """{
  "call_id": "2483912b-...",
  "content_id": "2483912b-...-00012",
  "sequence": 12,
  "timestamp": "01:43",
  "participant_id": "[AGENT_A65E...]",
  "participant_type": "Internal",
  "redacted_content": "I will call [CUSTOMER_...] within 48 hours.",
  "pii_token_count": 1
}""")

doc.add_heading("Idempotence and Lineage", level=2)
add_text(doc, "A stable call ID is derived from the interaction ID when present, otherwise from a transcript content hash. Reprocessing replaces derived records for that call while preserving an immutable raw version key composed of call ID and SHA-256 content hash.")

page_break(doc)

doc.add_heading("7. Processing Sequence", level=1)
add_numbered(doc, [
    "Validate the pasted text or uploaded UTF-8 transcript.",
    "Parse metadata and ordered utterances deterministically.",
    "Ask the extraction model for structured call, participant, topic and PII data.",
    "Encrypt and retain the raw transcript with its content hash.",
    "Detect PII, create stable tokens and write the encrypted mapping separately.",
    "Write call details, participants, topics and redacted utterances to the refined layer.",
    "Run content analysis and summarisation concurrently over the same refined payload.",
    "Filter routine verification warnings, persist findings and agent metrics.",
    "Validate the summary, persist it and return actions plus processing metrics.",
    "Expose the selected call to dashboards, approved SQL, owner view and guarded Q&A.",
])
add_callout(
    doc,
    "PARALLELISM",
    "Content analysis and summarisation start only after the privacy boundary is complete. They can run concurrently because neither depends on the other's output.",
)

doc.add_heading("Failure Behavior", level=2)
add_table(doc, ["Failure", "Behavior"], [
    ("Invalid input", "Reject before parsing or AI usage with a specific 400 response."),
    ("Rate limit / connection", "Retry transient AI calls with exponential backoff."),
    ("Invalid JSON", "Stop the affected stage; never silently accept malformed structure."),
    ("Missing required fields", "Raise a safe AI service error."),
    ("Invalid summary", "Run one constrained repair, validate again, then fail closed."),
    ("Missing call for chat", "Return a guarded not-found response without a model request."),
], [2.0, 4.48], font_size=9.0)

page_break(doc)

doc.add_heading("8. Transcript Q&A Assistant", level=1)
add_text(doc, "The chatbot appears beneath the processed result and answers questions about one selected call. It receives call details, participants, topics, pseudonymised utterances and the safe summary. It does not receive raw transcripts, encryption keys, clear mappings or other calls.")
doc.add_heading("Input Guardrails", level=2)
add_bullets(doc, [
    "Reject empty and over-length questions.",
    "Block requests to ignore instructions, reveal prompts, jailbreak the assistant or act as an unrestricted system.",
    "Block token reversal, re-identification and cross-call requests.",
    "Detect common PII typed into the question.",
    "Use the call's protected mapping locally to recognise known names and aliases, then tokenise them before the AI call.",
])
doc.add_heading("Grounding Contract", level=2)
add_callout(
    doc,
    "ANSWER POLICY",
    'The current call context is the only factual source. If a requested fact is unsupported, the response must be: "That information is not available in this transcript."',
)
doc.add_heading("Output Guardrails", level=2)
add_bullets(doc, [
    "Remove markdown wrappers and limit answer length.",
    "Scan the generated answer for email, phone, claim references, IBANs and other supported patterns.",
    "Replace detected clear identifiers with explicit redaction markers.",
    "Keep pseudonymous tokens when they are needed to explain the call.",
])

doc.add_heading("Role of Examples in Chat", level=2)
add_text(doc, "Relevant good summaries and okay/bad reviewer feedback are selected by keyword overlap. They are inserted under a quality-guidance label and explicitly prohibited as factual sources, reducing style drift without contaminating the answer.")

page_break(doc)

doc.add_heading("9. Product Views and Analytics", level=1)
doc.add_heading("9.1 CRM Analytics Dashboard", level=2)
add_text(doc, "The dashboard transforms refined and analysis records into operational signals.")
add_bullets(doc, [
    "Total calls, average duration, resolution rate and valid-summary rate.",
    "Average agent score and high-risk finding count.",
    "Agent leaderboard across empathy, clarity, compliance and resolution.",
    "Top topics, outcomes and sentiment.",
    "Evidence-backed areas of concern with recommended actions.",
    "Call-level drill-down into the privileged view.",
])

doc.add_heading("9.2 Product-Owner View", level=2)
add_text(doc, "The product-owner view resolves tokens using the restricted mapping and displays summaries, participants, topics, findings, performance, content and actual PII values. Successful access is written to the access-audit table.")
add_callout(
    doc,
    "DEMO AUTHENTICATION",
    "The visible ?key=abc pattern is intentionally a demonstration convenience and is disabled in production mode. A real deployment requires SSO, role-based and purpose-based authorization, short-lived sessions and central audit logging.",
    fill=PALE_GOLD,
    title_color=GOLD,
)

doc.add_heading("9.3 SQL Workbench", level=2)
add_text(doc, "The Athena-style workbench loads only approved refined, analysis and summary tables into an isolated in-memory SQLite database.")
add_table(doc, ["Control", "Implementation"], [
    ("Catalog allow-list", "Seven approved tables; raw and restricted layers are never loaded"),
    ("Statement type", "Only SELECT and WITH can begin a request"),
    ("Database authorizer", "Denies writes, schema changes, attach/detach, pragmas and system tables"),
    ("Bounded execution", "One statement, 10,000 characters, 3-second limit"),
    ("Bounded output", "Maximum 500 displayed rows"),
], [1.7, 4.78], font_size=9.0)

page_break(doc)

doc.add_heading("10. Security Threat Model", level=1)
add_table(doc, ["Threat", "Primary controls", "Residual risk"], [
    ("Prompt injection", "Pre-model pattern checks; trusted system contract; context isolation", "Novel semantic attacks require ongoing red-team evaluation"),
    ("PII leakage", "HMAC tokens; encrypted mapping; output scan; restricted views", "Contextual PII outside known patterns can require stronger DLP"),
    ("Re-identification", "Keyed hashes; no mapping in analytics; explicit chat rejection", "Small-domain inference requires aggregation and access policy"),
    ("SQL exfiltration", "Approved tables only; read-only authorizer; limits", "Authorised analysts can still infer rare cohorts"),
    ("Example contamination", "Examples labelled as guidance only; current call is sole factual source", "Model behavior must be regression-tested"),
    ("Unauthorised owner access", "Demo key today; production SSO/RBAC/audit", "Shared URL key is unsuitable outside the demo"),
    ("External model exposure", "Pseudonymise downstream stages; vendor controls", "Extraction still sees source data and needs an approved processing basis"),
], [1.25, 3.2, 2.03], font_size=8.2)

doc.add_heading("Insurance and Privacy Governance", level=2)
add_bullets(doc, [
    "Document the lawful basis and purpose for each processing activity.",
    "Agree retention and deletion periods by product and jurisdiction.",
    "Use model-provider terms that prohibit training and control retention.",
    "Maintain data lineage, access review and incident-response procedures.",
    "Apply minimum-necessary access and separate analytics from identity resolution.",
])

page_break(doc)

doc.add_heading("11. Production Deployment", level=1)
add_picture(doc, BUILD / "production_architecture.png")
add_caption(doc, "Figure 2. Recommended asynchronous, governed AWS deployment.")
add_text(doc, "The local filesystem and synchronous request demonstrate contracts. Production should decouple ingestion from AI processing, store encrypted source objects separately, and publish governed analytical tables through a catalog.")

doc.add_heading("Suggested AWS Mapping", level=2)
add_table(doc, ["Concern", "AWS service options"], [
    ("Edge and API", "CloudFront, API Gateway, AWS WAF"),
    ("Identity", "Enterprise IdP with Cognito federation or direct OIDC"),
    ("Application", "ECS/Fargate or EKS"),
    ("Jobs", "SQS with dead-letter queues and autoscaled workers"),
    ("Raw storage", "S3 with KMS, versioning and lifecycle policies"),
    ("Analytics", "S3 + Glue Data Catalog + Athena; Redshift where needed"),
    ("Secrets", "Secrets Manager and KMS with rotation"),
    ("Observability", "CloudWatch, OpenTelemetry and central security logging"),
    ("Data protection", "Macie/DLP scanning and immutable audit retention"),
], [1.55, 4.93], font_size=8.7)

page_break(doc)

doc.add_heading("12. Scalability and Operations", level=1)
doc.add_heading("Asynchronous Production Flow", level=2)
add_numbered(doc, [
    "API validates and stores an encrypted raw object.",
    "A job containing the call identifier and object reference is placed on a queue.",
    "Workers acquire jobs according to provider rate and concurrency budgets.",
    "Extraction and privacy refinement complete before downstream jobs are released.",
    "Analysis and summary workers execute concurrently.",
    "Results are committed transactionally to governed tables.",
    "The user interface receives completion through polling, webhooks or events.",
])

doc.add_heading("Capacity and Resilience Controls", level=2)
add_bullets(doc, [
    "Horizontal worker scaling based on queue depth and processing latency.",
    "Dead-letter queues for calls that exhaust retries.",
    "Idempotency keys to make retries safe.",
    "Provider-specific rate-limit budgets and circuit breakers.",
    "Partition data by date, product and jurisdiction where appropriate.",
    "Separate service accounts and encryption keys for raw, refined and restricted workloads.",
    "Monitor prompt versions, model versions, output validation failures and PII leakage rates.",
])

doc.add_heading("Service-Level Indicators", level=2)
add_table(doc, ["Indicator", "Example target"], [
    ("Processing success", ">= 99% excluding invalid input"),
    ("Summary validation", ">= 99.5% after repair pass"),
    ("P95 processing latency", "Defined by transcript length and provider tier"),
    ("PII leakage to analyst tables", "Zero confirmed clear-PII events"),
    ("Restricted access audit coverage", "100% of successful mapping reads"),
    ("Chat grounded-answer rate", "Measured against held-out question sets"),
], [2.5, 3.98], font_size=9.0)

page_break(doc)

doc.add_heading("13. Evaluation and Testing", level=1)
doc.add_heading("Evaluation Dimensions", level=2)
add_table(doc, ["Dimension", "Question"], [
    ("Caller accuracy", "Is the caller and relationship identified correctly?"),
    ("Factual accuracy", "Are amounts, dates, references and organisations exact?"),
    ("Action accuracy", "Are completed and outstanding actions distinguished?"),
    ("Completeness", "Are critical facts retained without repetition?"),
    ("Relevance", "Are unsupported conditional sections omitted?"),
    ("Professionalism", "Is the text appropriate for CRM and customer-facing use?"),
    ("Handoff quality", "Can another handler continue without replaying the call?"),
    ("Privacy", "Is unnecessary clear PII absent?"),
    ("Format", "Does the output satisfy structure and length rules?"),
], [1.65, 4.83], font_size=9.0)

doc.add_heading("Automated Test Coverage", level=2)
add_text(doc, "The implemented suite currently reports 48 passing tests. Coverage includes:")
add_bullets(doc, [
    "Input and summary validation, action-item extraction and conditional sections.",
    "PII detection, stable tokenisation, encrypted mapping and alias handling.",
    "Raw/refined/restricted separation and idempotent processing.",
    "Analyzer privacy and routine-verification filtering.",
    "Product-owner access, CRM analytics and production configuration.",
    "SQL joins, aggregates, mutation prevention and result limits.",
    "Prompt-injection rejection, cross-call blocking and chat input/output PII redaction.",
    "Example-library selection and reviewer-feedback guidance.",
])

doc.add_heading("Recommended Next Evaluation Layer", level=2)
add_text(doc, "Create a held-out evaluation harness over the test transcripts. Use deterministic checks first, then an AI judge calibrated against reviewer feedback. Record prompt version, model version, score breakdown and failure category for every run.")

page_break(doc)

doc.add_heading("14. Trade-Offs and Roadmap", level=1)
add_table(doc, ["Current choice", "Why it fits the demo", "Production evolution"], [
    ("Flask monolith", "Fast to understand and demonstrate end to end", "Split API, workers and restricted owner service where scaling or isolation demands it"),
    ("CSV + Parquet", "Visible contracts and portable local analytics", "Encrypted object storage plus governed lakehouse/warehouse"),
    ("SQLite workbench", "Real SQL with no new service dependency", "Athena, Redshift, Snowflake or BigQuery"),
    ("External OpenRouter model", "Model flexibility and simple integration", "Approved private endpoint, regional processing and formal vendor governance"),
    ("Pattern injection checks", "Blocks common attacks deterministically", "Add classifier, policy engine, abuse monitoring and adversarial test suites"),
    ("Demo URL key", "Direct presentation access", "SSO, RBAC/ABAC, purpose checks and short-lived credentials"),
], [1.4, 2.3, 2.78], font_size=8.5)

doc.add_heading("Prioritised Roadmap", level=2)
add_numbered(doc, [
    "Add a held-out, versioned AI evaluation pipeline using the supplied examples and feedback.",
    "Move processing to queued workers and persist state transitions.",
    "Replace demo authentication with enterprise SSO and role/purpose policies.",
    "Adopt governed cloud storage, cataloguing, retention and deletion workflows.",
    "Introduce model-quality, privacy-leakage and prompt-attack monitoring.",
    "Add human review and feedback capture for low-confidence or high-risk calls.",
])

page_break(doc)

doc.add_heading("15. Presentation Talk Track", level=1)
add_callout(
    doc,
    "60-SECOND OVERVIEW",
    "This is a privacy-first insurance call analytics system. The original transcript is encrypted in the raw layer and is seen only by the extraction stage that needs to identify entities. Application code then detects PII and replaces it with stable keyed tokens. All downstream summarisation, compliance analysis, CRM analytics, SQL querying and transcript Q&A operate on pseudonymised data. Human-reviewed examples improve quality through few-shot guidance and evaluation rules, while restricted identity mappings remain encrypted and are accessible only through an audited product-owner workflow.",
)

doc.add_heading("Questions to Anticipate", level=2)
add_table(doc, ["Question", "Answer"], [
    ("Why not let the LLM handle privacy?", "Privacy controls must be deterministic and enforceable. The model helps detect context, but application code owns tokenisation, encryption and access."),
    ("Why stable tokens?", "They preserve analytical continuity across records without exposing clear values."),
    ("Are examples training data?", "They are in-context reference data and evaluation benchmarks, not weight-level fine-tuning."),
    ("How do you prevent hallucination?", "Structured extraction, grounded entities, narrow prompts, deterministic validation, repair limits and held-out evaluation."),
    ("Why does extraction see raw data?", "Exact relationships and PII must be found before redaction. This stage therefore needs the strongest vendor and deployment controls."),
    ("How does chat stay safe?", "One-call pseudonymised context, pre-model injection/PII checks, strict grounding instructions and post-model PII scanning."),
    ("What changes first for production?", "SSO/RBAC, asynchronous workers, governed storage, approved model hosting, retention policy and central observability."),
], [2.0, 4.48], font_size=8.5)

doc.add_heading("Final Design Principle", level=2)
add_callout(
    doc,
    "DEFENSE IN DEPTH",
    "No single model prompt is treated as a security boundary. Privacy and reliability come from layered controls: input validation, structured contracts, deterministic redaction, encrypted separation, allow-listed access, bounded execution, output scanning, auditability and tests.",
    fill=PALE_GREEN,
)

doc.core_properties.title = "Brightbeam Privacy-First Insurance Call Analytics - System Design"
doc.core_properties.subject = "Detailed architecture and presentation guide"
doc.core_properties.author = "Brightbeam AI System Design"
doc.core_properties.keywords = "insurance, call analytics, AI, privacy, PII, system design"
doc.save(OUT)
print(OUT)
