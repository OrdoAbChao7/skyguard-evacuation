import subprocess, sys, time

t0 = time.time()
r1 = subprocess.run([
    sys.executable, "/content/run_colab_e1_hankou_ctm.py",
    "--base", "/content/hankou-marshland-v752-base.json",
    "--stress", "/content/hankou-v752-stress.json",
    "--out-dir", "/content/out_e12",
], capture_output=True, text=True)
print("E1 rc:", r1.returncode)
print(r1.stdout)
if r1.stderr:
    print("E1 stderr:", r1.stderr)
if r1.returncode != 0:
    sys.exit(r1.returncode)

r2 = subprocess.run([
    sys.executable, "/content/run_colab_e2_perception_propagation.py",
    "--results", "/content/RESULTS.json",
    "--base", "/content/hankou-marshland-v752-base.json",
    "--out-dir", "/content/out_e12",
], capture_output=True, text=True)
print("E2 rc:", r2.returncode)
print(r2.stdout)
if r2.stderr:
    print("E2 stderr:", r2.stderr)
if r2.returncode != 0:
    sys.exit(r2.returncode)

print(f"Total Colab elapsed: {time.time() - t0:.2f}s")
