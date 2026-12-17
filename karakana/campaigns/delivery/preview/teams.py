"""Build the opt-in team summary preview without changing the V1 assets."""

from pathlib import Path

from . import runner

_SUMMARY = b"""
 el('team-counts')?.remove();
 if(data.count) {
  const summary=document.createElement('section');
  summary.id='team-counts';
  const title=document.createElement('h2');
  title.textContent='People by team';
  summary.append(title);
  const counts=document.createElement('dl');
  counts.style.cssText='display:grid;grid-template-columns:1fr auto;gap:6px 16px;margin:12px 0 0';
  for(const [team,n] of Object.entries(data.teams)) {
   const label=document.createElement('dt'), total=document.createElement('dd');
   label.textContent=team;
   label.style.overflowWrap='anywhere';
   total.textContent=n;
   total.style.cssText='margin:0;color:var(--accent);font-weight:700;text-align:right';
   counts.append(label,total);
  }
  summary.append(counts);
  el('list').before(summary);
 }
"""


def assets():
    files = runner.assets()
    files["roster_v1.py"] = files.pop("roster.py")
    files["roster.py"] = Path(__file__).with_name("roster_v2.py").read_bytes()
    anchor = b" el('list').hidden=false;"
    runner.require(files["page.html"].count(anchor) == 1, "Review the roster summary insertion point")
    files["page.html"] = files["page.html"].replace(anchor, anchor + _SUMMARY)
    return files
