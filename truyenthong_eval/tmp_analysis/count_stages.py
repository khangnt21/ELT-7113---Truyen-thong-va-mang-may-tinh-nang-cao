import sys, os
stages = {
 "baseline": 1797748821.341814,
 "first_ping": (1797748821.38196, 1797748821.4228568),
 "next_ping": (1797748821.4231815, 1797748822.265651),
 "idle_wait": (1797748822.2661676, 1797748834.316086),
 "after_timeout_ping": (1797748834.3164833, 1797748834.3502152),
 "pingall": (1797748834.3506207, 1797748835.9640102),
}
d = os.path.dirname(os.path.abspath(__file__))
def load(f):
    with open(os.path.join(d, f)) as fh:
        return sorted(float(x) for x in fh if x.strip())
files = {"PACKET_IN": "packet_in_epochs.txt", "FLOW_MOD": "flow_mod_epochs.txt", "PACKET_OUT": "packet_out_epochs.txt"}
data = {k: load(v) for k, v in files.items()}
def count(ts, lo, hi):
    return sum(1 for t in ts if lo <= t < hi)
print(f"{'stage':22} {'PI':>5} {'FM':>5} {'PO':>5}")
for name, w in stages.items():
    lo, hi = (w, float('inf')) if isinstance(w, float) else w
    print(f"{name:22} {count(data['PACKET_IN'],lo,hi):>5} {count(data['FLOW_MOD'],lo,hi):>5} {count(data['PACKET_OUT'],lo,hi):>5}")
print(f"{'TOTAL':22} {len(data['PACKET_IN']):>5} {len(data['FLOW_MOD']):>5} {len(data['PACKET_OUT']):>5}")
