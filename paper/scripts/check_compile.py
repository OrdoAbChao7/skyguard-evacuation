import re
import subprocess
from pathlib import Path

paper = Path(r"e:\Projects\skyguard-evacuation\paper")

# 1. BibTeX & LaTeX cite hygiene check
bib = (paper / "references.bib").read_text(encoding="utf-8")
bib_keys = set(re.findall(r"@\w+\{([^,\s]+)", bib))
tex_files = [paper / "main.tex", paper / "math_commands.tex", paper / "figures" / "latex_includes.tex"] + sorted((paper / "sections").glob("*.tex"))
cites, bad_cite, file_links = set(), 0, 0
for tf in tex_files:
    txt = tf.read_text(encoding="utf-8")
    for m in re.findall(r"\\cite\{([^}]+)\}", txt):
        for k in m.split(","):
            cites.add(k.strip())
    if "\\citep" in txt or "\\citet" in txt:
        bad_cite += 1
    if "file://" in txt:
        file_links += 1

print(f"BIB_KEYS={len(bib_keys)} CITED={len(cites)} UNCITED={sorted(bib_keys-cites)} MISSING={sorted(cites-bib_keys)} bad_cite={bad_cite} file_links={file_links}")

# 2. 4-pass compile
def run(cmd):
    return subprocess.run(cmd, cwd=str(paper), capture_output=True, text=True, encoding="utf-8", errors="replace")

r1 = run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"])
if r1.returncode != 0:
    print("PASS1 FAIL:\n", r1.stdout[-2500:], r1.stderr[-1000:])
    raise SystemExit(1)

r_bib = run(["bibtex", "main"])
if r_bib.returncode != 0:
    print("BIBTEX WARN/ERR:\n", r_bib.stdout, r_bib.stderr)

r2 = run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"])
r3 = run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", "main.tex"])
log = (paper / "main.log").read_text(encoding="utf-8", errors="replace")

errs = [l for l in log.splitlines() if l.startswith("! ")]
overfull = [l for l in log.splitlines() if "Overfull \\hbox" in l]
undef = [l for l in log.splitlines() if ("undefined" in l.lower() and ("reference" in l.lower() or "citation" in l.lower()))]
m_pages = re.search(r"Output written on main\.pdf \((\d+) pages?", log)
pages = int(m_pages.group(1)) if m_pages else -1

print(f"COMPILE_OK: pages={pages}, errs={len(errs)}, overfull={len(overfull)}, undef={len(undef)}")
for l in errs[:5] + overfull[:15] + undef[:10]:
    print("  LOG:", l)

# 3. Render PNG pages via pdftoppm
pages_dir = paper / ".aris" / "pages"
pages_dir.mkdir(parents=True, exist_ok=True)
for old in pages_dir.glob("page*.png"):
    old.unlink()
r_ppm = subprocess.run(["pdftoppm", "-png", "-r", "150", str(paper / "main.pdf"), str(pages_dir / "page")], capture_output=True, text=True)
pngs = sorted(pages_dir.glob("page*.png"))
print(f"PDFTOPPM rc={r_ppm.returncode}, count={len(pngs)}")
if r_ppm.returncode != 0:
    print("PDFTOPPM ERR:", r_ppm.stderr)
