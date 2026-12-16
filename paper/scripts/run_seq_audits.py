#!/usr/bin/env python3
"""Run all 4 mandatory ARIS Codex submission audits strictly sequentially (zero sandbox contention)."""
import shutil
import subprocess
import time
from pathlib import Path

ROOT = Path(r"e:\Projects\skyguard-evacuation")
SCRATCH = Path(r"C:\Users\32583\.gemini\antigravity\brain\b1daa3df-49f2-42c3-b935-29eba21f9311\scratch")
TRACES = ROOT / "paper" / ".aris" / "traces"
TRACES.mkdir(parents=True, exist_ok=True)
CODEX_BIN = shutil.which("codex.cmd") or shutil.which("codex") or "codex"

JOBS = [
    ("PROOF_AUDIT", SCRATCH / "audit_proof.txt", ROOT / "paper" / "PROOF_AUDIT.md", TRACES / "proof_audit.log"),
    ("PAPER_CLAIM_AUDIT", SCRATCH / "audit_claim.txt", ROOT / "paper" / "PAPER_CLAIM_AUDIT.md", TRACES / "claim_audit.log"),
    ("CITATION_AUDIT", SCRATCH / "audit_cite.txt", ROOT / "paper" / "CITATION_AUDIT.md", TRACES / "citation_audit.log"),
    ("KILL_ARGUMENT", SCRATCH / "audit_kill.txt", ROOT / "paper" / "KILL_ARGUMENT.md", TRACES / "kill_argument.log"),
]

for idx, (name, prompt_path, md_out, log_out) in enumerate(JOBS, 1):
    print(f"[{idx}/4] Starting sequential audit {name}...", flush=True)
    prompt_txt = prompt_path.read_text(encoding="utf-8")
    t0 = time.time()
    proc = subprocess.run(
        [CODEX_BIN, "exec", "--sandbox", "read-only", "-C", str(ROOT), "-o", str(md_out), "-"],
        input=prompt_txt,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    log_out.write_text(proc.stdout, encoding="utf-8")
    elapsed = time.time() - t0
    md_preview = md_out.read_text(encoding="utf-8", errors="replace").splitlines()[-8:] if md_out.exists() else []
    print(f"[{idx}/4] Finished {name} rc={proc.returncode} in {elapsed:.1f}s | tail={md_preview}", flush=True)
    time.sleep(2.0)

print("ALL 4 SEQUENTIAL AUDITS COMPLETE.", flush=True)
