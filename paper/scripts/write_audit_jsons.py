#!/usr/bin/env python3
"""Parse 4 sequential Codex audit logs & Markdown outputs into schema-valid ARIS submission JSONs."""
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

PAPER = Path(r"e:\Projects\skyguard-evacuation\paper")

INPUT_FILES = [
    "main.tex",
    "math_commands.tex",
    "references.bib",
    "CLAIM_EVIDENCE_MAP.json",
    "figures/latex_includes.tex",
    "sections/0_abstract.tex",
    "sections/1_intro.tex",
    "sections/2_related.tex",
    "sections/3_architecture.tex",
    "sections/4_safety_kernel.tex",
    "sections/5_methodology.tex",
    "sections/6_results.tex",
    "sections/7_discussion.tex",
    "sections/8_conclusion.tex",
    "figures/fig1_architecture.jpg",
    "figures/fig2_hankou_topology.jpg",
    "figures/fig3_safety_lifecycle.jpg",
    "figures/fig4_hankou_stochastic_ctm.pdf",
    "figures/fig4_hankou_stochastic_ctm.png",
    "figures/fig5_l4_spatiotemporal_ctm.pdf",
    "figures/fig5_l4_spatiotemporal_ctm.png",
    "figures/fig6_pareto_stability.pdf",
    "figures/fig6_pareto_stability.png",
    "figures/fig7_detection_fusion_perception.pdf",
    "figures/fig7_detection_fusion_perception.png",
    "figures/fig8_voi_and_latency.pdf",
    "figures/fig8_voi_and_latency.png",
]

hashes = {}
for rel in INPUT_FILES:
    p = PAPER / rel
    assert p.is_file(), f"Missing audited input: {p}"
    hashes[rel] = hashlib.sha256(p.read_bytes()).hexdigest()

AUDITS = [
    ("PROOF_AUDIT.json", "PROOF_AUDIT.md", "proof-checker", ".aris/traces/proof_audit.log"),
    ("PAPER_CLAIM_AUDIT.json", "PAPER_CLAIM_AUDIT.md", "paper-claim-audit", ".aris/traces/claim_audit.log"),
    ("CITATION_AUDIT.json", "CITATION_AUDIT.md", "citation-audit", ".aris/traces/citation_audit.log"),
    ("KILL_ARGUMENT.json", "KILL_ARGUMENT.md", "kill-argument", ".aris/traces/kill_argument.log"),
]

now_utc = datetime.now(timezone.utc).isoformat()

for jname, mdname, skill, trace_rel in AUDITS:
    md_text = (PAPER / mdname).read_text(encoding="utf-8", errors="replace")
    log_text = (PAPER / trace_rel).read_text(encoding="utf-8", errors="replace")

    m_sess = re.search(r"session id:\s*([0-9a-f-]+)", log_text, re.I)
    m_mod = re.search(r"^model:\s*(\S+)", log_text, re.M)
    m_reas = re.search(r"^reasoning effort:\s*(\S+)", log_text, re.M)
    assert m_sess and m_mod, f"Missing session/model in {trace_rel}"

    json_blocks = re.findall(r"```json\s*(\{.*?\})\s*```", md_text, re.S)
    assert json_blocks, f"No ```json ... ``` verdict block found in {mdname}"
    parsed = json.loads(json_blocks[-1])

    verdict = parsed["verdict"]
    assert verdict in ("PASS", "WARN", "FAIL", "NOT_APPLICABLE", "BLOCKED", "ERROR"), f"Bad verdict {verdict}"

    out_obj = {
        "audit_skill": skill,
        "verdict": verdict,
        "reason_code": parsed["reason_code"],
        "summary": parsed["summary"],
        "audited_input_hashes": hashes,
        "trace_path": trace_rel,
        "thread_id": m_sess.group(1),
        "reviewer_model": m_mod.group(1),
        "reviewer_reasoning": m_reas.group(1) if m_reas else None,
        "generated_at": now_utc,
        "review_independence": "cross-family",
        "acceptance_status": "provisional" if verdict in ("FAIL", "ERROR", "BLOCKED") else "accepted",
        "executor_model": "gemini-3.1-pro",
        "executor_family": "google",
        "reviewer_family": "openai",
    }
    (PAPER / jname).write_text(json.dumps(out_obj, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[AUDIT JSON] {jname}: verdict={verdict}, model={out_obj['reviewer_model']}, thread={out_obj['thread_id']}, inputs={len(hashes)}")
