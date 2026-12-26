"""Build a standalone report from the local benchmark artifacts."""
import json
from pathlib import Path

ROOT = Path(__file__).parent
PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>When is a smaller model worth it?</title>
<style>
*{box-sizing:border-box}body{max-width:980px;margin:0 auto;padding:5vw 24px;background:#f5f6f1;color:#172b31;font:16px/1.55 system-ui,sans-serif}
small,th,output{font:bold 12px/1.6 ui-monospace,monospace;letter-spacing:.065em;text-transform:uppercase;color:#146958}
h1{font-size:clamp(28px,4vw,43px);line-height:1.1;letter-spacing:-.04em;margin:14px 0 20px}h2{font-size:18px;margin:0 0 10px}
section{border:1px solid #d5ded8;background:white;border-radius:14px;padding:22px;margin:16px 0;overflow:auto}
.grid{display:grid;gap:14px;grid-template-columns:repeat(auto-fit,minmax(165px,1fr))}.grid b{font-size:33px;display:block;color:#07594f;font-variant-numeric:tabular-nums}
table{width:100%;border-collapse:collapse}td,th{text-align:right;border-bottom:1px solid #e5ebe7;padding:12px 7px;font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
label{font-weight:650}select,input{accent-color:#096c5b;font:inherit;padding:6px;background:white;border:1px solid #bbcfc9;border-radius:6px}input[type=range]{width:100%}p{max-width:760px;margin:9px 0;color:#43575d}output{font-size:16px}
.bar{background:#e1ebe7;height:13px;border-radius:5px;margin:5px 0 15px;overflow:hidden}.bar i{display:block;height:100%;background:#157563}
strong{color:#103f42}.marked{background:#e9f7f0}footer{font-size:13px;line-height:1.5;color:#445c62;padding:6px}
</style>
<main><small>Aryan Rajak &nbsp; / &nbsp; AI gateway · simulated workload</small><h1>When is a smaller model worth it?</h1>
<p>Compare a fixed standard tier with a router that sends short, simple tasks to a compact tier. Each setting replays 1,000 synthetic requests against both policies.</p>
<section><label for="mix">Complex requests &nbsp; <output id="pct"></output></label>
<input id="mix" type="range" min="0" max="10" value="4" step="1" oninput="render()">
<div class="grid" id="totals" aria-live="polite"></div></section>
<section><h2>Estimated spend on requests accepted by both</h2><div id="bars"></div>
<p>Same requests, same output limits. Requests declined by either policy stay out of the cost comparison.</p></section>
<section><h2>What happened to the full queue?</h2><table><thead><tr><th>Outcome</th><th>Standard only</th><th>Routed</th></tr></thead><tbody id="queue"></tbody></table></section>
<footer>Simulated prices and throughput from policy.json. The model assumes equal quality for simple tasks. Test that assumption on real tickets before rollout.</footer></main>
<script>
const data = __DATA__;
const el=id=>document.getElementById(id);
function render(){
 const r=data[+el("mix").value];
 el("pct").value=Math.round(r.complex_share*100)+"%";
 el("totals").innerHTML=[["Modeled savings",r.savings_pct+"%"],["Paired requests",r.paired],["Extra accepted",(r.routed.compact||0)+(r.routed.standard||0)-r.paired||0]].map(([k,v])=>"<div><b>"+v+"</b>"+k+"</div>").join("");
 el("bars").innerHTML=[["Standard only",r.standard_usd],["Routed",r.routed_usd]].map(([k,v])=>k+" · $"+v.toFixed(4)+'<div class="bar"><i style="width:'+100*v/r.standard_usd+'%"></i></div>').join("");
 el("queue").innerHTML=["compact","standard","access","budget","deadline"].map((k,i)=>"<tr><td>"+["Compact tier","Standard tier","Access denied","Over budget","Deadline too short"][i]+"</td><td>"+(r.standard[k]||0)+"</td><td>"+(r.routed[k]||0)+"</td></tr>").join("")
}
render()
</script></html>"""


if __name__ == "__main__":
    data = json.loads((ROOT / "results.json").read_text())
    # No external requests are made by the report.
    payload = json.dumps(data, ensure_ascii=True).replace("<", r"\u003c")
    (ROOT / "report.html").write_text(PAGE.replace("__DATA__", payload), encoding="utf8")
