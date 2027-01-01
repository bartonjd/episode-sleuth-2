"""Portable, offline review of a completed audit. No media operations."""

import json
from pathlib import Path

from .model import checkpoint


def save_report(report, destination: Path, stop):
    payload = json.dumps(report, ensure_ascii=True)
    if destination.suffix.lower() == ".html":
        # Never interpolate names or paths as markup, including script end tags.
        payload = PAGE.replace("/*DATA*/", payload.replace("<", r"\u003c"))
    elif destination.suffix.lower() != ".json":
        raise ValueError("Choose an HTML or JSON report")
    checkpoint(stop)
    with destination.open("x", encoding="utf-8") as out:
        out.write(payload)


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Season Audit | EpisodeSleuth</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f6f7;color:#182e3d;font:15px/1.5 system-ui,sans-serif}
main,header>div{max-width:1460px;margin:auto;padding:24px 4%}header{background:#112e40;color:white}
header small{letter-spacing:.15em;color:#85dfce;font-weight:700}h1{font-size:30px;margin:6px 0}
p{margin:5px 0 14px}#stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(142px,1fr));gap:12px}
button,select,input{font:inherit;background:white;color:inherit;border:1px solid #c4d2d8;border-radius:7px;padding:9px 13px;max-width:100%}
button,select,summary{cursor:pointer}button:hover,button[aria-pressed=true]{color:white;background:#08665f;border-color:#08665f}
button:focus-visible,summary:focus-visible{outline:3px solid #d68d22}
#stats button{text-align:left;font-size:13px}strong{display:block;font-size:25px;line-height:1.35}
#filters{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin:20px 0 12px}
input{flex:1;min-width:170px}table{width:100%;border-collapse:collapse;text-align:left;background:white;font-size:14px}
th{background:#e3ecef;font-size:13px}th,td{padding:12px;vertical-align:top;border-bottom:1px solid #dce5ea}
td{overflow-wrap:anywhere}tbody tr:hover{background:#f6fbfb}small{font-size:12px;color:#526776}
.note{background:#fff2da;color:#7c4500;padding:12px;margin-top:16px;border-radius:6px}
.tag{font-weight:650;color:#07655b}.warn{color:#904407;font-weight:650}
#wrap{overflow:auto;border-radius:8px}#count{font-weight:600}summary{font-weight:600}details div{margin-top:6px;white-space:pre-line}
#meta{color:#506675;margin:12px 0}td:first-child{min-width:95px}td:nth-child(2){min-width:210px}
@media print{#filters,button{display:none}#wrap{overflow:visible}body{font-size:11px}tr{break-inside:avoid}}
</style>
<header><div><small>EPISODESLEUTH &nbsp; / &nbsp; SEASON AUDIT</small>
<h1 id="title"></h1>Read-only report &nbsp; &middot; &nbsp; Subtitle catalog order &nbsp; &middot; &nbsp; No media changes</div></header>
<main>
<div id="stats"></div>
<div id="notice" class="note" hidden></div>
<details style="margin-top:16px"><summary>Coverage by subtitle season</summary>
<div style="overflow:auto"><table><thead><tr><th>Season</th><th>Catalog</th><th>Full</th><th>Parts complete</th><th>Partial</th><th>Review</th><th>Missing candidates</th></tr></thead><tbody id="seasons"></tbody></table></div></details>
<div id="filters">
<select id="view" aria-label="View"><option>Videos</option><option>Catalog</option></select>
<select id="season" aria-label="Subtitle season"><option value="">All seasons</option></select>
<select id="directory" aria-label="Video folder" style="max-width:220px"><option value="">All folders</option></select>
<select id="filter" aria-label="Findings"></select>
<input id="query" type="search" placeholder="Search episode, title or path" aria-label="Search">
<button id="reset">Reset</button><button id="csv">Export filtered CSV</button></div>
<div id="meta"><span id="count" aria-live="polite"></span> &nbsp; <span id="help"></span></div>
<div id="wrap"><table><thead id="head"></thead><tbody id="body"></tbody></table></div>
<p id="footer"></p>
</main>
<script>
"use strict";
const data=/*DATA*/, $=id=>document.getElementById(id), V=$("view"), S=$("season"), F=$("filter"), Q=$("query");
const files=data.files, episodes=data.episodes, flagged=r=>r.flagged, same=r=>r.naming==="Matches",
changes=r=>["Number","Title","Number and title"].includes(r.naming),
unclear=r=>["Unidentified","Review","Possible extra content"].includes(r.coverage),
multi=r=>r.relationship==="Combined"||r.relationship.startsWith("Part "),
exact=r=>r.exact_peers.length>0, missing=r=>r.coverage==="Missing candidate";
const filters=[
{"All videos":()=>true,"Number or title":changes,"Number only":r=>r.naming==="Number","Title only":r=>r.naming==="Title",
"Number and title":r=>r.naming==="Number and title","Matches":same,"Other naming differences":r=>["Formatting","Series or year","Check name"].includes(r.naming),
"Unidentified":r=>r.coverage==="Unidentified","Review evidence":unclear,"Exact copies":exact,
"Same coverage":r=>r.relationship==="Same coverage","Multipart":multi,"Partial":r=>r.coverage==="Partial",
"Shared proposed names":r=>r.shared_name,"Flagged subtitles":flagged,"Alternate SRT numbering":r=>r.alternate_numbers.length>0},
{"All subtitles":()=>true,"Missing candidates":missing,"Full":r=>r.coverage==="Full","Parts complete":r=>r.coverage==="Parts complete",
"Partial":r=>r.coverage==="Partial","Review":r=>r.coverage==="Review","Flagged subtitles":flagged,"Alternate SRT numbering":r=>r.alternate_numbers.length>0,"Multiple files":r=>r.files>1}];
function el(parent,tag,value,cls=""){let node=document.createElement(tag);node.textContent=value;node.className=cls;parent.append(node);return node}
function choose(view,filter){$("directory").value="";V.selectedIndex=view;options();F.value=filter;Q.value=S.value="";draw()}
function options(){$("directory").hidden=V.selectedIndex===1;F.replaceChildren();for(const key of Object.keys(filters[V.selectedIndex]))F.add(new Option(key,key))}
const folderOf=r=>r.path.split(/[\\/]/).slice(0,-1).join("/");
const folders=[...new Set(files.map(folderOf))].sort();
let prefix=folders[0]?.split("/")||[];
while(prefix.length&&!folders.every(p=>p.startsWith(prefix.join("/")+"/")))prefix.pop();
for(const p of folders)$("directory").add(new Option(p.split("/").slice(prefix.length).join(" / "),p));
$("directory").onchange=()=>draw();
$("title").textContent=data.show+"  /  Season Audit";
for(const n of [...new Set(episodes.map(e=>e.season))].sort((a,b)=>a-b)){
 S.add(new Option("Season "+n,n));
 const rows=episodes.filter(e=>e.season===n),tr=el($("seasons"),"tr","");
 const b=el(el(tr,"td",""),"button","Season "+n);
 b.onclick=()=>{choose(1,"All subtitles");S.value=String(n);draw()};
 el(tr,"td",rows.length);
 for(const kind of ["Full","Parts complete","Partial","Review","Missing candidate"])el(tr,"td",rows.filter(e=>e.coverage===kind).length);
}
for(const [ix,key] of [[0,"All videos"],[1,"All subtitles"],[0,"Number or title"],[0,"Exact copies"],[0,"Unidentified"],[1,"Missing candidates"]]){
 let b=el($("stats"),"button","");el(b,"strong",(ix?episodes:files).filter(filters[ix][key]).length);b.append(key);b.onclick=()=>choose(ix,key);
}
const notes=data.issues.slice(),n=episodes.filter(flagged).length;
const conflicts=episodes.filter(r=>r.alternate_numbers.length).length;
if(conflicts)notes.push(conflicts+" catalog entries share substantial text with differently numbered SRT files. These comparisons do not change video matches.");
if(n)notes.unshift(n+" subtitle assignments flagged by the catalog notes. Verify these titles independently.");
if(notes.length){$("notice").hidden=false;for(let s of notes)el($("notice"),"div",s)}
function clock(t){t=Math.round(t);return Math.floor(t/60)+":"+String(t%60).padStart(2,"0")}
let shown=[];
function draw(){
 const catalog=V.selectedIndex, term=Q.value.toLowerCase().trim(), test=filters[catalog][F.value];
 shown=(catalog?episodes:files).filter(r=>(catalog||!$("directory").value||folderOf(r)===$("directory").value)&&(!S.value||String(r.season)===S.value)&&test(r)&&
 (/^s\d{2}e\d{2,3}$/.test(term)?r.code.toLowerCase()===term:[r.code,r.path,r.title,r.subtitle,r.proposed].join(" ").toLowerCase().includes(term)));
 $("count").textContent=shown.length+(catalog?" catalog entries":" videos");
 $("help").textContent=catalog?"Missing candidate means no usable match in this scan. Unidentified videos may fill gaps.":"Expand a video to inspect the evidence. Season follows the matched subtitle.";
 $("footer").textContent=catalog?"Only episodes represented by the selected subtitle catalog can appear here.":"Proposals are for review. Similar coverage can include different cuts. Exact copies have equal SHA-256 hashes.";
 const head=$("head"),body=$("body");head.replaceChildren();body.replaceChildren();
 let h=el(head,"tr","");
 for(let t of catalog?["Episode","Subtitle title","Coverage","Videos"]:["Episode","Current video","Subtitle-based proposal","Name check","Coverage"])el(h,"th",t);
 for(const r of shown){
  let tr=el(body,"tr",""),id=el(tr,"td",r.code||"Unknown");
  if(r.alternate_numbers.length){let d=el(id,"details","");el(d,"summary","SRT numbering","warn");for(let s of r.alternate_numbers)el(d,"div",s)}
  if(r.flagged)el(id,"div","Verify SRT","warn");
  if(catalog){
   el(tr,"td",r.title);el(tr,"td",r.coverage,["Full","Parts complete"].includes(r.coverage)?"tag":"warn");
   let td=el(tr,"td","");if(r.files){let b=el(td,"button",r.files+" files");b.onclick=()=>{choose(0,"All videos");Q.value=r.code;draw()}}else td.textContent="0";
   continue;
  }
  let td=el(tr,"td",""),parts=r.path.split(/[\\/]/),name=parts.pop(),d=el(td,"details","");
  el(d,"summary",name);el(td,"small",parts.join(" / "));
  const lines=[r.subtitle||"No candidate", (r.method||"No evidence")+" | "+r.regions+" dialogue regions",r.reason];
  if(r.reference_s)lines.push("Estimated coverage "+clock(r.start_s)+" to "+clock(r.end_s)+" of "+clock(r.reference_s));
  if(r.caption_checks)lines.push("Caption timing "+r.caption_checks+"/5");
  if(r.audio_checks)lines.push("Audio "+r.audio_checks+"/3 with "+r.compared_with);
  for(const other of r.exact_peers)lines.push("Identical bytes with "+other);
  for(const other of r.alternatives)lines.push("Alternative "+other);
  el(d,"div",lines.join("\n"));
  let target=el(tr,"td",r.proposed||"No proposal");
  if(!r.proposed&&r.subtitle)el(target,"div","Candidate only: "+r.subtitle);
  if(r.shared_name)el(target,"div","Shared proposed name","warn");
  el(tr,"td",r.naming,same(r)?"tag":"warn");
  let cell=el(tr,"td",r.coverage,unclear(r)||r.coverage==="Partial"?"warn":"tag");
  if(!["Matched",r.coverage,"Exact copy"].includes(r.relationship))el(cell,"div",r.relationship);
  if(exact(r))el(cell,"div","Exact copy");
 }
 if(!shown.length)el(el(body,"tr",""),"td","No rows match these filters.").colSpan=5;
}
$("csv").onclick=()=>{
 if(!shown.length)return;
 const keys=Object.keys(shown[0]), quote=v=>{let s=Array.isArray(v)?v.join(" | "):String(v??"");if(/^\s*[=+@-]/.test(s))s="'"+s;return '"'+s.replaceAll('"','""')+'"'};
 const content=[keys.join(","),...shown.map(r=>keys.map(k=>quote(r[k])).join(","))].join("\r\n");
 const url=URL.createObjectURL(new Blob(["\ufeff",content],{type:"text/csv;charset=utf-8"})),a=document.createElement("a");
 a.href=url;a.download="season-audit.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),3000)
};
V.onchange=()=>{options();draw()};S.onchange=F.onchange=Q.oninput=draw;$("reset").onclick=()=>choose(0,"All videos");
choose(0,"All videos");
</script></html>"""
