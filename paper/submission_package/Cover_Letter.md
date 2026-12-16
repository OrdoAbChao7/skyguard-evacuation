# Submission Cover Letter

**Date:** December 13, 2026  
**From:** Junjie Chen (Corresponding Author), Ziming Gao, and Siyi Tian  
**Affiliation:** School of Physics and Mechanics (Optoelectronic Information Science and Engineering), Wuhan University of Technology, Wuhan 430070, China  
**E-mail (Corresponding Author):** 364633@whut.edu.cn  

**To:** Editor-in-Chief and Associate Editors  
**Target Venue:** *IEEE Transactions on Intelligent Transportation Systems* (current IEEEtran PDF layout)  
*(Note: If submitting via Elsevier Editorial Manager to **Simulation Modelling Practice and Theory (SIMPAT)**, adapt the salutation and upload the accompanying editable `SkyGuard_Manuscript.docx` together with standalone high-resolution figure files from `SkyGuard_Source_LaTeX/figures/`.)*

Dear Editor-in-Chief,

Please find enclosed our original research manuscript titled:

**"Fail-Closed Under Uncertainty: Research Architecture and Multi-Testbed Validation for Safety-Governed Urban Crowd Evacuation Decision Support"**

Large-scale open waterfront and stadium crowd management systems increasingly couple crowd-counting predictors, agentic orchestration tools, and receding-horizon route optimizers. However, when observations become stale, conflicting, or uncalibrated, or when mid-event gate closures invalidate temporal route commitments, optimistic coupling can publish hazardous routes into closed exits, unknown links, or saturated bottlenecks.

This manuscript introduces **SkyGuard**, a *research prototype and fail-closed decision-support architecture*—explicitly scoped as a laboratory decision-support research system rather than a field-certified operational emergency command platform—that enforces strict architectural separation between untrusted estimation/planning modules and deterministic verification:
1. **Deterministic Safety Kernel & Proofs:** An independent 14-family, 33-code constraint validator (`validateSafetyPlan`, reading zero planner self-certification flags) paired with a four-state priority dominance machine (`DEGRADED > REJECT > REROUTE > NORMAL`, Theorems 1–2) and convex error-bound guarantees for conflict-, skew-, and staleness-gated multi-sensor fusion (Theorem 3).
2. **Bounded-Agency Human-in-the-Loop (HITL) Dispatch:** A unified 15-tool Model Context Protocol (MCP) boundary capping autonomous agent execution at `PENDING_APPROVAL`, holding atomic soft resource reservations, enforcing `context_version` staleness locks prior to `assignStaff`, and checking conditional SHA-256 request-fingerprinted idempotency.
3. **Multi-Testbed Reproducibility & Preserved Negative Results:** Across an estimated 44-zone, 78-corridor, 11-exit Hankou Riverfront topology (`verified: false`, 600 frozen V7.5.2 runs + 600 Colab E1 Weidmann flow runs + 120 `SC-5` fault-injection trials + endpoint-parity-verified E3-A replay + 20,000-permutation CUDA L4 Holm audit E3-B), V7.5 8-region stress suites, P2PNet ShanghaiTech Part A empirical residual resampling (540 E2 sweeps + 4.4M-draw / 110M-evaluation CUDA L4 surface E3-C), and 1,200 fair V6.4 Value of Information pairs, SkyGuard quantifies both effective protections and six unredacted negative results—including conditional optimality separation (Proposition 4), `V74_COMMITMENT` `ST-02` regression, fusion availability cost, and unverified external blockers.

We confirm that this manuscript is original, has not been published previously, and is not currently under consideration for publication elsewhere. All authors have read and approved the final manuscript for submission and declare no competing financial or personal interests. All fixed random seeds, SHA-256 hashes, and reproduction instructions are documented in the accompanying `Data_Code_Availability.txt`.

Thank you for your time and consideration.

Sincerely,  
**Junjie Chen** (Corresponding Author), **Ziming Gao**, and **Siyi Tian**  
School of Physics and Mechanics (Optoelectronic Information Science and Engineering)  
Wuhan University of Technology  
Wuhan 430070, China  
E-mail: 364633@whut.edu.cn
