"""Build site/index.html from data/reports.json (static page; all text is escaped when rendered)."""
import json, os, pathlib

PAGE = r'''<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<title>Northern Cairngorms – SAIS reports dashboard</title>
<meta name="theme-color" content="#07090a">
<meta name="robots" content="noindex, nofollow">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
:root{color-scheme:dark;--bg:#07090a;--card:#12171a;--card2:#181f23;--ink:#ffffff;--body:#e8eef0;--mute:#a9b6bc;--line:#27323a;--ok:#3ddc84;--okbg:#0e2a1b;--warn:#ffb84d;--warnbg:#2a2008;--link:#5cf0a0}
*{box-sizing:border-box}
body{margin:0;background:radial-gradient(900px 420px at 8% -8%,#0f2a1c 0,transparent 62%),var(--bg);color:var(--body);font:16px/1.6 Inter,system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif;-webkit-font-smoothing:antialiased}
main{max-width:1180px;margin:auto;padding:30px 18px 70px}
a{color:var(--link);text-underline-offset:3px}a:hover{color:#fff}:focus-visible{outline:2px solid var(--ok);outline-offset:3px;border-radius:4px}
.top{display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;align-items:flex-end;margin-bottom:18px;padding-bottom:16px;border-bottom:1px solid var(--line)}
.eyebrow{color:var(--ok);font-size:.78rem;font-weight:700;letter-spacing:.14em;text-transform:uppercase}
h1{margin:.15rem 0 .2rem;font-size:2.1rem;line-height:1.15;font-weight:800;letter-spacing:-.02em;color:var(--ink)}
h2{margin:0 0 .9rem;font-size:1.15rem;font-weight:750;letter-spacing:-.005em;color:var(--ink);padding-left:12px;border-left:3px solid var(--ok)}
.sub,.mut{color:var(--mute)}.sub{margin:.2rem 0 .9rem}.sm{font-size:.78rem}
.stamp{color:var(--mute);font-size:.85rem;border:1px solid var(--line);border-radius:999px;padding:6px 14px;background:var(--card)}
.stamp i{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--ok);box-shadow:0 0 10px var(--ok);margin-right:8px}
section,.card{background:linear-gradient(180deg,var(--card2),var(--card));border:1px solid var(--line);border-radius:16px;box-shadow:0 1px 0 rgba(255,255,255,.04) inset,0 14px 34px rgba(0,0,0,.45)}
section{padding:20px 20px 16px;margin:18px 0}.card{padding:16px;transition:border-color .2s,box-shadow .2s}.card:hover{border-color:#2f6b4b;box-shadow:0 1px 0 rgba(255,255,255,.05) inset,0 14px 34px rgba(0,0,0,.45),0 0 0 1px rgba(61,220,132,.25)}
.card.dashed{border-style:dashed;box-shadow:none}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(215px,1fr));gap:14px}.scroll{overflow-x:auto}
.date{font-size:1.05rem;font-weight:750;color:var(--ink)}.valid{margin:.35rem 0 .2rem;padding:8px 10px;border-radius:10px;background:#0b1110;border:1px solid var(--line);font-size:.86rem;color:var(--body)}
.lbl{display:block;margin-top:10px;font-size:.7rem;font-weight:650;letter-spacing:.1em;text-transform:uppercase;color:var(--mute)}.valid .lbl{margin:0 0 2px}
.b{display:inline-block;margin-top:4px;padding:2px 12px;border-radius:999px;font-weight:800;font-size:.84rem;letter-spacing:.04em;background:var(--okbg);color:#7dffb4;border:1.5px solid var(--ok)}
.b.x{background:var(--warnbg);color:#ffd9a0;border-color:var(--warn)}.b.h-low{background:#ccff66;color:#000;border-color:#ccff66}.b.h-moderate{background:#ffff00;color:#000;border-color:#ffff00}.b.h-considerable{background:#ff9900;color:#000;border-color:#ff9900}.b.h-high{background:#ff0000;color:#000;border-color:#ff0000}.b.h-very-high{background:#000;color:#fff;border-color:#ff0000;border-width:2px}
.roses{display:flex;flex-wrap:wrap;gap:12px;margin-top:6px}.rose{text-align:center;width:104px;line-height:1.35}.rose svg{display:block;margin:0 auto 2px;max-width:100%;height:auto}.asp{font-weight:700;color:var(--ink);font-size:.82rem}.none{margin-top:4px;color:var(--mute)}
.links{margin-top:12px;font-size:.9rem}
.note{background:var(--warnbg);color:#ffe9c4;border-left:5px solid var(--warn);padding:11px 14px;border-radius:10px;margin:12px 0}
.strip{display:grid;gap:10px 8px;align-items:center;min-width:660px}.strip .h{color:var(--mute);font-size:.7rem;font-weight:650;letter-spacing:.1em;text-transform:uppercase}.strip .c{text-align:center;color:var(--ink)}
.facts{margin:16px 0 4px;padding-left:20px}.facts li{margin:.25rem 0}.facts strong{color:var(--ink)}
details.more{border-top:0;padding:14px 0 0}details.more>summary{margin-bottom:14px;font-weight:700;color:var(--link)}details{border-top:1px solid var(--line);padding:10px 0}details:first-of-type{border-top:0}summary{cursor:pointer;color:var(--ink);list-style:revert}summary strong{font-weight:750}
dl{margin:.7rem 0 .3rem;display:grid;grid-template-columns:minmax(150px,210px) 1fr;gap:6px 16px}dt{color:var(--mute)}dd{margin:0;color:var(--body)}
@media(max-width:600px){dl{grid-template-columns:1fr}h1{font-size:1.6rem}}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;margin:6px 0 4px}
.tile{position:relative;display:block;padding:14px 40px 14px 16px;border:1px solid var(--line);border-radius:14px;background:#0f1417;color:var(--body);text-decoration:none;transition:border-color .2s,box-shadow .2s,transform .2s}
.tile:hover,.tile:focus-visible{border-color:var(--ok);box-shadow:0 0 0 1px rgba(61,220,132,.3),0 10px 24px rgba(0,0,0,.4);transform:translateY(-1px);color:var(--body)}
.tile .g{display:block;font-size:.68rem;font-weight:700;letter-spacing:.12em;text-transform:uppercase;color:var(--ok)}
.tile .t{display:block;margin:2px 0 3px;font-weight:750;color:var(--ink);font-size:1.02rem}.tile .d{display:block;color:var(--mute);font-size:.86rem;line-height:1.4}
.tile .go{position:absolute;top:12px;right:14px;color:var(--ok);font-size:1.1rem}
.tile .chip{display:inline-block;margin-top:8px;padding:1px 10px;border-radius:999px;font-size:.72rem;font-weight:700;background:var(--warnbg);color:#ffd9a0;border:1px solid var(--warn)}
.tiles.small{grid-template-columns:repeat(auto-fit,minmax(200px,1fr))}.tiles.small .tile{padding:10px 36px 10px 14px}.tiles.small .t{font-size:.95rem;margin:0}
.ctl{display:flex;flex-wrap:wrap;gap:14px;margin:8px 0}.ctl label{color:var(--mute);font-size:.85rem}.ctl input{margin-left:8px;background:#0b1110;color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font:inherit;color-scheme:dark}
.btns{display:flex;flex-wrap:wrap;gap:10px;margin:12px 0 6px}.btn{display:inline-block;border:1.5px solid var(--ok);background:var(--ok);color:#04120a;font:inherit;font-weight:800;padding:9px 18px;border-radius:12px;cursor:pointer;text-decoration:none}.btn.alt{background:transparent;color:var(--link)}.btn:hover{filter:brightness(1.12)}
textarea#sm_txt,textarea#dl_txt{width:100%;margin-top:10px;background:#0b1110;color:var(--body);border:1px solid var(--line);border-radius:10px;padding:12px;font:.82rem/1.5 ui-monospace,SFMono-Regular,Menlo,monospace}
.ctl select{margin-left:8px;background:#0b1110;color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:6px 10px;font:inherit;color-scheme:dark}
table{border-collapse:collapse;width:100%;min-width:640px}th,td{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top;font-size:.9rem}th{background:#0d1214;color:var(--ink)}
.foot{max-width:1180px;margin:0 auto;padding:18px 18px 40px;border-top:1px solid var(--line);color:var(--mute);font-size:.85rem;text-align:center}
.sticky-live{background:#38bdf8;color:#031018;border-radius:14px;padding:14px 18px;margin:14px 0;line-height:1.5;box-shadow:0 0 0 3px rgba(56,189,248,.3),0 12px 30px rgba(0,0,0,.45)}
.sticky-live .tag{display:inline-block;background:#031018;color:#7dd3fc;font-weight:800;letter-spacing:.1em;padding:3px 12px;border-radius:999px;margin-right:10px}.sticky-live .when{font-size:.88rem}.sticky-live .st{margin-top:8px;font-size:1.05rem}
.sticky-live a,.sticky-live a:hover{color:#031018;font-weight:700;text-decoration:underline}
[hidden]{display:none!important}
.tabs{display:flex;gap:8px;margin:18px 0 0;border-bottom:1px solid var(--line)}
.tab{background:transparent;color:var(--mute);border:1px solid var(--line);border-bottom:0;border-radius:12px 12px 0 0;padding:10px 26px;font:inherit;font-weight:800;letter-spacing:.04em;cursor:pointer}
.tab:hover{color:var(--ink)}.tab.on{background:var(--ok);border-color:var(--ok);color:#04120a}
.dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin:12px 0}
.dl .fld{background:#0b1110;border:1px solid var(--line);border-radius:12px;padding:12px 14px}.dl .fld b{display:block;color:var(--ok);font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;margin-bottom:6px}
.dl input,.dl select,.dl textarea{background:#05090a;color:var(--ink);border:1px solid var(--line);border-radius:8px;padding:7px 10px;font:inherit;color-scheme:dark;max-width:100%}.dl input[type=number]{width:5.5em}.dl textarea{width:100%;min-height:92px}
.dl .wide{grid-column:1/-1}.dl .hint{display:block;color:var(--mute);font-size:.8rem;margin-top:6px}
.pubbox{border:1px solid var(--line);border-radius:12px;padding:12px 14px;margin:10px 0;background:#0b1110}.pubbox dt{color:var(--ok);font-size:.72rem;letter-spacing:.1em;text-transform:uppercase;margin-top:8px}.pubbox dd{margin:2px 0 0;white-space:pre-line}
</style></head><body><main>
<header class="top"><div><div class="eyebrow">Scottish Avalanche Information Service &middot; Northern Cairngorms</div><h1>Avalanche Reports Dashboard</h1><p class="sub" id="meta"></p></div><div class="stamp" id="stamp"></div></header>
<div id="sticky"></div><div id="alerts"></div>
<nav class="tabs" role="tablist" aria-label="Dashboard sections"><button type="button" role="tab" id="tab_data" class="tab on" onclick="showTab('data')">Data</button><button type="button" role="tab" id="tab_tools" class="tab" onclick="showTab('tools')">Tools</button></nav>
<div id="panel_data" role="tabpanel">
<section><h2>Timeline</h2><p class="sub">Reports are dated by the day SAIS published them; each shows the forecast for the next period. Each rose shows the aspects of an avalanche problem (green wedges, N at the top), read from the SAIS compass graphic.</p><div id="cards"></div></section>
<p class="note"><strong>Decision support only.</strong> Official SAIS information, shown as published and dated by the day each report was published. This page never assigns a hazard category: where a value is missing it says so, and a missing mention of avalanche activity is not evidence that none occurred.</p>
<section><h2>Daily detail</h2><div id="detail"></div></section>
<section><h2>Snow profiles</h2><div id="sp"></div></section>
<section><h2>Source and data quality</h2><div class="scroll" id="dq"></div></section>
</div>
<div id="panel_tools" role="tabpanel" hidden>
<section><h2>Information for the Daily Log</h2><div id="dlog"></div></section>
<section><h2>Forecaster links</h2><div id="links"></div></section>
<section><h2>Weekly snowpack summary: draft with Copilot</h2><div id="summary"></div></section>
</div>
</main>
<footer class="foot">&copy; 2026 Scottish Avalanche Information Service / James Thacker. Internal Use Only.</footer>
<script id="data" type="application/json">__DATA__</script>
<script>
var D=JSON.parse(document.getElementById('data').textContent);
function e(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function fdate(d,o){return d?new Date(d+'T12:00:00').toLocaleDateString('en-GB',o||{weekday:'short',day:'numeric',month:'short'}):'Unknown date'}
function hm(iso){if(!iso)return'?';var d=new Date(iso),h=d.getHours(),m=d.getMinutes(),ap=h>=12?'pm':'am';h=h%12||12;return h+(m?'.'+('0'+m).slice(-2):'')+ap+' '+d.toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'})}
function pub(r){return r.feed_date||r.observations_date||(r.forecast_valid_from||'').slice(0,10)||null}
function valid(r){return r.forecast_valid_from?hm(r.forecast_valid_from)+' \u2192 '+hm(r.forecast_valid_to):'period not published'}
function hcls(v){var m=/^(very high|high|considerable|moderate|low)/i.exec(v||'');return m?m[1].toLowerCase().replace(/ /g,'-'):'x'}
function badge(v,pdf){return v?'<span class="b h-'+e(hcls(v))+'">\u25cf '+e(v.toUpperCase())+'</span>':(pdf?'<span class="b x">NOT IN PDF</span>':'<span class="b x">NOT PUBLISHED</span>')}
var gen=new Date(D.generated_at),age=(Date.now()-gen)/36e5;
document.getElementById('meta').textContent='Source: SAIS RSS, latest report page, report PDFs and snow profile pages.';
document.getElementById('stamp').innerHTML='<i></i>Last collection '+e(gen.toLocaleString('en-GB',{timeZone:'Europe/London',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}))+' UK time';
var al=document.getElementById('alerts');
if(age>36)al.innerHTML+='<div class="note"><strong>Stale data:</strong> last successful collection was '+Math.round(age)+' hours ago.</div>';
if(D.reports.some(function(r){return r.not_retrieved}))al.innerHTML+='<div class="note"><strong>Some reports not yet collected:</strong> SAIS only serves the latest report page to automated requests, so earlier days come from the official report PDF where possible. Use the links on the dashed cards for missing days.</div>';
D.failures.forEach(function(f){al.innerHTML+='<div class="note"><strong>Collection problem:</strong> '+e(f.source||(f.profile_id?('profile '+f.profile_id):('report '+f.report_id)))+' \u2013 '+e(f.error)+'. Older stored data is marked stale where used.</div>'});
var R=D.reports.slice().sort(function(a,b){return(pub(a)||'')<(pub(b)||'')?1:-1});
function more(items,cls){if(!items.length)return'<p class="mut">Nothing collected yet.</p>';var h='<div class="grid">'+items.slice(0,4).join('')+'</div>';if(items.length>4)h+='<details class="more"><summary>See the next four</summary><div class="grid">'+items.slice(4,8).join('')+'</div></details>';return h}
function rose(a,sz,dim){var c=sz/2,r=c-12,ord=['N','NE','E','SE','S','SW','W','NW'],sel=a||[],o='<svg viewBox="0 0 '+sz+' '+sz+'" width="'+sz+'" height="'+sz+'" role="img" aria-label="'+(dim?'No aspects apply':'Aspects: '+(a?(a.length?a.join(', '):'none'):'not read'))+'"'+(dim?' style="opacity:.55"':'')+'>';
 ord.forEach(function(n,i){var on=sel.indexOf(n)>=0,a0=(i*45-22.5-90)*Math.PI/180,a1=(i*45+22.5-90)*Math.PI/180;
  o+='<path d="M'+c+' '+c+' L'+(c+r*Math.cos(a0)).toFixed(1)+' '+(c+r*Math.sin(a0)).toFixed(1)+' A'+r+' '+r+' 0 0 1 '+(c+r*Math.cos(a1)).toFixed(1)+' '+(c+r*Math.sin(a1)).toFixed(1)+' Z" style="fill:'+(on?'var(--ok)':'#26313a')+';stroke:var(--card);stroke-width:1.5"><title>'+n+(on?' (selected)':'')+'</title></path>'});
 [['N',c,9],['E',sz-4,c+3],['S',c,sz-2],['W',4,c+3]].forEach(function(l){o+='<text x="'+l[1]+'" y="'+l[2]+'" text-anchor="middle" style="fill:#fff;font:700 9px system-ui,Arial,sans-serif">'+l[0]+'</text>'});
 return o+'</svg>'}
function prob(r){var P=r.problems||[];if(!P.length)return'<div class="none">None listed</div>';
 return'<div class="roses">'+P.map(function(p){var a=p.aspects;if(/no distinct/i.test(p.name||''))return'<div class="rose">'+rose([],100,1)+'<strong>'+e(p.name)+'</strong><div class="asp">No aspects apply</div></div>';return'<div class="rose">'+rose(a,100)+'<strong>'+e(p.name)+'</strong><div class="asp">'+(a?(a.length?e(a.join(' ')):'no aspects'):'aspects not read')+'</div><div class="mut sm">'+e([p.elevation_text?p.elevation_text+(p.elevation_band_m?' band':''):'',p.trend].filter(Boolean).join(' \u00b7 '))+'</div><div class="mut sm">'+(a?'SAIS graphic':'see original report')+'</div></div>'}).join('')+'</div>'}
function pdet(r){var P=r.problems||[];return P.length?P.map(function(p){return'<strong>'+e(p.name)+'</strong>'+(p.elevation_text?' \u00b7 '+e(p.elevation_text)+(p.elevation_band_m?' (elevation band)':''):'')+(p.trend?' \u00b7 trend '+e(p.trend):'')+(p.trend_note?': '+e(p.trend_note):'')+(p.aspects?'<br>Aspects: '+e(p.aspects.join(' ')):'')+(p.likely_locations&&p.likely_locations.length?'<br>Likely locations: '+e(p.likely_locations.join(', ')):'')}).join('<br><br>'):'None listed'}
// ---- timeline cards
var cards=[];
R.forEach(function(r){var dd=fdate(pub(r));
 if(r.not_retrieved){cards.push('<div class="card dashed"><div class="date">Published '+e(dd)+'</div><span class="b x">NOT RETRIEVED</span><p class="mut">This report has not been collected yet. Open it in a browser:</p><a href="'+e(r.source_url)+'">Original report</a> \u00b7 <a href="'+e((r.pdf_urls||[])[0])+'">PDF</a></div>');return}
 cards.push('<div class="card"><div class="date">Published '+e(dd)+'</div><div class="valid"><span class="lbl">Forecast for the next period</span>'+e(valid(r))+'</div>'+(r.stale?'<span class="b x">STALE \u2013 retrieved '+e(r.retrieved_at)+'</span>':'')+(r.pdf_only?'<div class="mut sm">From the official PDF: forecast part only</div>':'')+'<span class="lbl">Observed hazard</span>'+badge(r.observed_hazard,r.pdf_only)+'<span class="lbl">Forecast hazard</span>'+badge(r.forecast_hazard)+'<span class="lbl">Avalanche problems</span>'+prob(r)+'<div class="links"><a href="'+e(r.source_url)+'">Original report</a></div></div>')});
document.getElementById('cards').innerHTML=more(cards);
// ---- daily detail
var det='';
R.forEach(function(r){if(r.not_retrieved)return;
 var rows=[['Published',e(fdate(pub(r),{weekday:'long',day:'numeric',month:'long',year:'numeric'}))],['Forecast for the next period',e(valid(r))],['Avalanche problems',pdet(r),1],['Forecast stability',e(r.forecast_stability)],['Forecast weather',e(r.forecast_weather)],['Comments',e(r.forecast_comments)],['Observed weather',e(r.observed_weather)],['Observed snowpack',e(r.observed_stability)],['Mountain conditions',e(r.mountain_conditions)]];
 var dl=rows.map(function(x){return'<dt>'+x[0]+'</dt><dd>'+(x[1]||(r.pdf_only?'Not in the PDF':'Not published'))+'</dd>'}).join('');
 var w=r.warnings&&r.warnings.length?'<dt>Parser warnings</dt><dd>'+e(r.warnings.join('; '))+'</dd>':'';
 var pdf=(r.pdf_urls||[]).map(function(u){return' \u00b7 <a href="'+e(u)+'">PDF</a>'}).join('');
 det+='<details><summary><strong>Published '+e(fdate(pub(r)))+'</strong> \u2013 observed '+e(r.observed_hazard||(r.pdf_only?'not in PDF':'not published'))+', forecast '+e(r.forecast_hazard||'not published')+'</summary><dl>'+dl+w+'<dt>Links</dt><dd><a href="'+e(r.source_url)+'">SAIS report '+e(r.report_id)+'</a>'+pdf+'</dd></dl></details>'});
document.getElementById('detail').innerHTML=det||'<p class="mut">No reports retrieved yet.</p>';
(function(){
var PR=(D.profiles||[]).slice().sort(function(a,b){return(a.observed_at||'')<(b.observed_at||'')?1:-1}),box=document.getElementById('sp');
if(!PR.length){box.innerHTML='<p>No snow profiles retrieved.</p>';return}
function nv(v,u,d){return v==null?'not published':(d!=null?v.toFixed(d):v)+(u||'')}
function lab(at){return at?new Date(at).toLocaleDateString('en-GB',{day:'numeric',month:'short'}):'Unknown date'}
function tm(at){return at?at.slice(11,16):''}
function c8(a){return a==null?'':' ('+['N','NE','E','SE','S','SW','W','NW'][Math.round(a/45)%8]+')'}
var P=PR.map(function(q){return{id:q.profile_id,url:q.source_url,at:q.observed_at,na:!!q.not_retrieved,stale:!!q.stale,ret:q.retrieved_at,loc:q.location,grid:q.grid,alt:q.altitude_m,asp:q.aspect_deg,inc:q.incline_deg,air:q.air_temp_c,sum:q.summit_air_temp_c,depth:q.snow_depth_cm,grad:q.max_temp_gradient_c_per_10cm,oh:q.observed_hazard,fh:q.forecast_hazard,ws:q.wind_speed_mph,wd:q.wind_dir_deg,rain:q.rain_at_900,obs:q.observer,temps:(q.snow_temps||[]).map(function(t){return[t.depth_cm,t.temp_c]})}});
var PC=P.slice().reverse(),vals=[];P.forEach(function(p){if(!p.na){if(p.air!=null)vals.push(Math.abs(p.air));if(p.sum!=null)vals.push(Math.abs(p.sum))}});
var out='';
if(vals.length){var R=Math.max(4,Math.ceil(Math.max.apply(null,vals))+1),X0=110,W=500/PC.length,Y0=20,H=160;
 var y=function(v){return Y0+(R-v)/(2*R)*H};
 var s='<div class="scroll"><svg viewBox="0 0 640 235" role="img" aria-label="Air temperature at each snow profile, above and below freezing" style="width:100%;min-width:560px;max-width:720px;height:auto"><style>.tr text{fill:var(--ink);font-size:11px;font-family:system-ui,Arial,sans-serif}</style><g class="tr">';
 s+='<rect x="'+X0+'" y="'+Y0+'" width="500" height="'+(y(0)-Y0)+'" style="fill:var(--warnbg)"/><rect x="'+X0+'" y="'+y(0)+'" width="500" height="'+(Y0+H-y(0))+'" style="fill:var(--bg);stroke:var(--line)"/>';
 [-R,-R/2,R/2,R].forEach(function(v){s+='<line x1="'+X0+'" x2="610" y1="'+y(v)+'" y2="'+y(v)+'" style="stroke:var(--line)"/><text x="'+(X0-6)+'" y="'+(y(v)+4)+'" text-anchor="end">'+(v>0?'+':'')+v+'\u00b0C</text>'});
 s+='<line x1="'+X0+'" x2="610" y1="'+y(0)+'" y2="'+y(0)+'" style="stroke:var(--ink);stroke-width:1.5"/><text x="'+(X0-6)+'" y="'+(y(0)+4)+'" text-anchor="end" style="font-weight:700">0\u00b0C</text><text x="'+(X0+6)+'" y="'+(Y0+13)+'">Air above freezing</text><text x="'+(X0+6)+'" y="'+(Y0+H-6)+'">Air below freezing</text>';
 var ser=function(key,col,obs,off){var pts=[];PC.forEach(function(p,i){if(!p.na&&p[key]!=null)pts.push({x:X0+W*i+W/2+off,y:y(p[key]),v:p[key]})});var o='';
  for(var i=0;i<pts.length-1;i++)o+='<line x1="'+pts[i].x+'" y1="'+pts[i].y+'" x2="'+pts[i+1].x+'" y2="'+pts[i+1].y+'" style="stroke:'+col+';stroke-width:2.5"/>';
  pts.forEach(function(q){o+='<circle cx="'+q.x+'" cy="'+q.y+'" r="5.5" style="fill:'+(obs?col:'var(--card)')+';stroke:'+col+';stroke-width:2"/><text x="'+q.x+'" y="'+(obs?q.y-10:q.y+19)+'" text-anchor="middle">'+(q.v>0?'+':'')+q.v.toFixed(1)+'\u00b0</text>'});return o};
 s+=ser('air','var(--link)',true,-12)+ser('sum','var(--warn)',false,12);
 PC.forEach(function(p,i){var cx=X0+W*i+W/2;s+='<text x="'+cx+'" y="'+(Y0+H+20)+'" text-anchor="middle" style="font-weight:700;font-size:12px">'+e(lab(p.at))+'</text><text x="'+cx+'" y="'+(Y0+H+34)+'" text-anchor="middle" style="fill:var(--mute)">'+(p.na?'not retrieved':e(tm(p.at)))+'</text>'});
 out+=s+'</g></svg></div><p class="sub"><span style="color:var(--link);font-weight:700">\u25cf\u2501 Air temperature at the profile site</span> &nbsp; <span style="color:var(--warn);font-weight:700">\u25cb\u2501 Summit station air temperature</span>, as recorded on each profile. Above the zero line the air is above freezing, below it sub-zero.</p>'}
else out+='<p>No air temperatures published in the retrieved profiles.</p>';
function mini(p){if(!p.temps.length)return'<p class="sub">No snow temperatures published.</p>';
 var tmin=Math.min.apply(null,p.temps.map(function(t){return t[1]}).concat([-4])),xl=tmin-1,xr=1,dm=Math.max(p.depth||0,p.temps[p.temps.length-1][0])+10;
 var X=function(t){return 30+(t-xl)/(xr-xl)*130},Yd=function(d){return 10+d/dm*95};
 var o='<svg viewBox="0 0 180 135" role="img" aria-label="Snow temperature by depth" style="width:100%;max-width:240px;height:auto"><style>.mn text{fill:var(--ink);font-size:9px;font-family:system-ui,Arial,sans-serif}</style><g class="mn"><rect x="30" y="10" width="130" height="95" style="fill:var(--bg);stroke:var(--line)"/>';
 if(p.depth!=null)o+='<rect x="30" y="10" width="130" height="'+(Yd(p.depth)-10)+'" style="fill:var(--line);opacity:.7"/>';
 o+='<line x1="'+X(0)+'" x2="'+X(0)+'" y1="10" y2="105" stroke-dasharray="4 3" style="stroke:var(--ink)"/><text x="'+X(0)+'" y="118" text-anchor="middle">0\u00b0C</text><text x="30" y="118" text-anchor="middle">'+xl.toFixed(0)+'\u00b0</text><text x="26" y="14" text-anchor="end">0</text><text x="26" y="'+(Yd(dm)+3)+'" text-anchor="end">'+dm+'</text>';
 o+='<polyline fill="none" points="'+p.temps.map(function(t){return X(t[1])+','+Yd(t[0])}).join(' ')+'" style="stroke:var(--link);stroke-width:2"/>';
 p.temps.forEach(function(t){o+='<circle cx="'+X(t[1])+'" cy="'+Yd(t[0])+'" r="3" style="fill:var(--link)"><title>'+t[0]+' cm: '+t[1].toFixed(1)+'\u00b0C</title></circle>'});
 return o+'</g></svg>'}
var hz=function(v){return v?'<span class="b h-'+e(hcls(v))+'">\u25cf '+e(v.toUpperCase())+'</span>':'<span class="b x">NOT PUBLISHED</span>'};
out+='<p class="sub">Cards show snow temperature by depth (shading is the measured snow depth, dashed line is 0\u00b0C) and the maximum temperature gradient exactly as SAIS publishes it. Missing values say so. Newest first, top left.</p>';
var pc=[];
P.forEach(function(p){
 if(p.na){pc.push('<div class="card" style="border-style:dashed"><strong>'+e(lab(p.at))+' '+e(tm(p.at))+'</strong><br><span class="b x">NOT RETRIEVED</span><p>This profile could not be read in the latest collection.</p><a href="'+e(p.url)+'">Open SAIS profile '+e(p.id)+'</a></div>');return}
 pc.push('<div class="card"><strong>'+e(lab(p.at))+' '+e(tm(p.at))+'</strong> '+(p.stale?'<span class="b x">STALE \u2013 retrieved '+e(p.ret)+'</span>':'')+'<br>'+e(p.loc||'Location not published')+'<dl style="grid-template-columns:110px 1fr"><dt>Grid</dt><dd>'+e(p.grid||'not published')+'</dd><dt>Altitude</dt><dd>'+nv(p.alt,' m')+'</dd><dt>Aspect</dt><dd>'+(p.asp==null?'not published':p.asp+'\u00b0'+c8(p.asp))+'</dd><dt>Incline</dt><dd>'+nv(p.inc,'\u00b0')+'</dd><dt>Air temp</dt><dd>'+nv(p.air,'\u00b0C',1)+' (summit '+nv(p.sum,'\u00b0C',1)+')</dd><dt>Snow depth</dt><dd>'+nv(p.depth,' cm')+'</dd><dt>Wind</dt><dd>'+(p.wd==null?'direction n/a':p.wd+'\u00b0')+', '+nv(p.ws,' mph')+'</dd><dt>Rain at 900 m</dt><dd>'+e(p.rain||'not published')+'</dd><dt>Observer</dt><dd>'+e(p.obs||'not published')+'</dd></dl><span class="lbl">Snow temperature by depth</span>'+mini(p)+'<div><strong>Max temp gradient: '+nv(p.grad,'\u00b0C/10 cm',1)+'</strong> (as published)</div><span class="lbl">Observed hazard</span>'+hz(p.oh)+'<span class="lbl">Forecast hazard</span>'+hz(p.fh)+'<span class="lbl"><a href="'+e(p.url)+'">Original profile '+e(p.id)+'</a></span></div>')});
box.innerHTML=out+more(pc);
})();
(function(){var S=D.sticky,b=document.getElementById('sticky');
function uk(t){return new Date(t).toLocaleString('en-GB',{timeZone:'Europe/London'})}
if(!S){b.innerHTML='<div class="note"><strong>Sticky notice status unknown:</strong> no check has been recorded. See the <a href="https://www.sais.gov.uk/">SAIS home page</a>.</div>';return}
var age=(Date.now()-new Date(S.checked_at))/36e5;
if(!S.ok||age>5){b.innerHTML='<div class="note"><strong>Sticky notice status unknown:</strong> '+(S.ok?'the last check ('+e(uk(S.checked_at))+' UK time) is more than 5 hours old.':'the last check failed ('+e(S.error||'error')+').')+(S.last_success_at?' Last successful check: '+e(uk(S.last_success_at))+'.':'')+' See the <a href="https://www.sais.gov.uk/">SAIS home page</a>.</div>';return}
if(S.live){var t=String(S.text||'').split('\n');if(t[0]===S.title)t.shift();
 b.innerHTML='<div class="sticky-live" role="status"><span class="tag">STICKY IS LIVE</span><span class="when">SAIS home page notice, checked '+e(uk(S.checked_at))+' UK time'+(S.first_seen?', first seen by this dashboard '+e(uk(S.first_seen)):'')+'</span><div class="st"><strong>'+e(S.title)+'</strong></div><div style="white-space:pre-line">'+e(t.join('\n'))+'</div><a href="'+e(S.source_url)+'">Open the SAIS home page</a></div>'}
else{document.getElementById('meta').textContent+=' Sticky notice: none live when checked at '+uk(S.checked_at)+' UK time.'}
})();
function showTab(t){var d=t!=='tools';document.getElementById('panel_data').hidden=!d;document.getElementById('panel_tools').hidden=d;document.getElementById('tab_data').className='tab'+(d?' on':'');document.getElementById('tab_tools').className='tab'+(d?'':' on');
 try{if(typeof location!=='undefined')location.hash=d?'':'tools'}catch(x){}}
try{if(typeof location!=='undefined'&&location.hash==='#tools')showTab('tools')}catch(x){}
(function(){
var box=document.getElementById('dlog');
var today=new Date().toLocaleDateString('en-CA',{timeZone:'Europe/London'});
var DIRS=['N','NNE','NE','ENE','E','ESE','SE','SSE','S','SSW','SW','WSW','W','WNW','NW','NNW'];
var H=(D.history||D.reports||[]).filter(function(r){return!r.not_retrieved&&!r.pdf_only}).sort(function(a,b){return(pub(a)||'')<(pub(b)||'')?1:-1});
var L=H[0],pd='';
if(L){var rows=[['Observed weather',L.observed_weather],['Forecast weather',L.forecast_weather],['Mountain conditions',L.mountain_conditions]].filter(function(x){return x[1]});
 pd='<div class="pubbox"><strong>Published by SAIS, report of '+e(fdate(pub(L)))+'</strong> (<a href="'+e(L.source_url)+'">original report</a>)<dl>'+(rows.length?rows.map(function(x){return'<dt>'+x[0]+'</dt><dd>'+e(x[1])+'</dd>'}).join(''):'<dt>Weather and conditions</dt><dd>Not published in the report collected.</dd>')+'</dl></div>'}
else pd='<div class="pubbox">No full SAIS report has been collected yet, so no published weather or conditions text can be shown here. Use the links below.</div>';
var M=D.met,mo='',PRE={},mok=false;
function when(o){return o?e(o.time)+' '+e(fdate(o.date))+' (as labelled on the Met Office page)':''}
function ftxt(o){return o.temp||o.wind?o:null}
if(M&&(M.ok||M.last_good)){var O=M.ok?M:M.last_good,age=(Date.now()-new Date(M.checked_at))/36e5,fresh=M.ok&&age<=5;
 mo='<div class="pubbox"><strong>Recorded at '+e(M.station||'Cairn Gorm Summit')+'</strong> (<a href="'+e(M.source_url)+'">Met Office observations</a>)<dl>'
 +'<dt>Air temperature</dt><dd>'+(O.temp?e(O.temp.c.toFixed(1))+'\u00b0C, recorded '+when(O.temp):'No recorded value')+'</dd>'
 +'<dt>Wind speed to gust</dt><dd>'+(O.wind?e(O.wind.mph)+'\u2013'+e(O.wind.gust_mph)+' mph, recorded '+when(O.wind):'No recorded value')+'</dd>'
 +'<dt>Wind direction</dt><dd>'+(O.wind&&O.wind.dir?e(O.wind.dir)+' (as published, 16-point)':'Not available')+'</dd></dl>'
 +'<div class="mut sm">Read by the dashboard at '+e(new Date(O.checked_at).toLocaleString('en-GB',{timeZone:'Europe/London'}))+' UK time. These are recorded values, not forecast.</div>'
 +(fresh?'':'<div class="note" style="margin-top:8px"><strong>Not current:</strong> '+(M.ok?'the last read was more than 5 hours ago.':'the latest read failed ('+e(M.error||'error')+'); this is the last good reading.')+' Check the Met Office page and type the values in.</div>')+'</div>';
 if(fresh){mok=true;if(O.temp)PRE.t=String(O.temp.c);if(O.wind){PRE.w1=String(O.wind.mph);PRE.w2=String(O.wind.gust_mph);if(O.wind.dir)PRE.d=O.wind.dir}PRE.tt=O.temp&&O.temp.time;PRE.wt=O.wind&&O.wind.time}}
else if(M){mo='<div class="note"><strong>Met Office observations not available:</strong> '+e(M.error||'no data')+'. Use the link in box 1 and type the values in.</div>'}
else mo='<div class="note"><strong>Met Office observations not collected yet.</strong> Use the link in box 1 and type the values in.</div>';
box.innerHTML='<p class="sub">First task in the forecasting workflow: complete the Daily Log. The recorded temperature and wind are read from the Met Office page and filled in below; you can overtype them. Weather considerations, ground conditions and warnings are typed in. Nothing is estimated.</p>'+mo
+'<div class="dl">'
+'<div class="fld"><b>1. Summit air temp</b><input id="dl_t" type="number" step="0.1" aria-label="Summit air temperature in degrees C"> \u00b0C<span class="hint">Cairn Gorm summit (Moray). Use the latest <em>recorded</em> value: <a href="https://weather.metoffice.gov.uk/observations/gfjkvjeuz#?date='+today+'">Met Office observations for today</a> (the forecast page also has a last three days tab).</span></div>'
+'<div class="fld"><b>2. Wind speed (gusts)</b><input id="dl_w1" type="number" min="0" aria-label="Wind speed from"> \u2013 <input id="dl_w2" type="number" min="0" aria-label="Gust to"> mph<span class="hint">Shown as a range, for example 12\u201320.</span></div>'
+'<div class="fld"><b>3. Wind direction</b><select id="dl_d" aria-label="Wind direction"><option value="">Not entered</option>'+DIRS.map(function(d){return'<option>'+d+'</option>'}).join('')+'</select></div>'
+'<div class="fld wide"><b>4. Weather considerations and ground conditions for the excursion</b><textarea id="dl_c" aria-label="Weather considerations and ground conditions"></textarea></div>'
+'<div class="fld wide"><b>Snow or weather warnings in place</b><textarea id="dl_x" aria-label="Warnings in place" style="min-height:60px"></textarea><span class="hint">Check the <a href="https://www.metoffice.gov.uk/weather/warnings-and-advice/uk-warnings">Met Office warnings page</a> and the SAIS home page. Type \u201cnone in place\u201d only once you have checked.</span></div>'
+'</div>'
+pd
+'<div class="btns"><button type="button" class="btn" id="dl_copy">Copy log text</button><span class="mut sm" id="dl_msg" role="status"></span></div>'
+'<textarea id="dl_txt" readonly rows="6" aria-label="Daily log text" style="min-height:130px"></textarea>';
var g=function(i){return document.getElementById(i)};
if(mok){[['dl_t','t'],['dl_w1','w1'],['dl_w2','w2'],['dl_d','d']].forEach(function(p){if(PRE[p[1]]!=null)g(p[0]).value=PRE[p[1]]})}
function text(){var v=function(i){return String(g(i).value||'')},t=v('dl_t'),a=v('dl_w1'),z=v('dl_w2'),d=v('dl_d'),c=v('dl_c').trim(),x=v('dl_x').trim();
 var w=a!==''&&z!==''?a+'\u2013'+z+' mph':(a!==''||z!==''?(a!==''?a:z)+' mph':'not entered');
 return['Daily Log \u2013 '+fdate(today,{weekday:'long',day:'numeric',month:'long',year:'numeric'}),
 'Summit air temp (Cairn Gorm): '+(t!==''?t+'\u00b0C'+(mok&&t===PRE.t?' (Met Office, recorded '+PRE.tt+')':''):'not entered'),'Wind speed (gusts): '+w+(mok&&a===PRE.w1&&z===PRE.w2?' (Met Office, recorded '+PRE.wt+')':''),'Wind direction: '+(d||'not entered')+(mok&&d&&d===PRE.d?' (Met Office, 16-point)':''),
 'Weather considerations and ground conditions: '+(c||'not entered'),'Snow or weather warnings in place: '+(x||'not entered')].join('\n')}
function upd(){g('dl_txt').value=text()}
['dl_t','dl_w1','dl_w2','dl_d','dl_c','dl_x'].forEach(function(i){var el=g(i);el.oninput=upd;el.onchange=upd});
g('dl_copy').onclick=function(){upd();var t=g('dl_txt').value,m=g('dl_msg');
 function done(ok){m.textContent=ok?'Copied.':'Could not copy: select the text and copy it.'}
 try{navigator.clipboard.writeText(t).then(function(){done(1)},function(){done(0)})}catch(x){var s=g('dl_txt');s.select();try{done(document.execCommand('copy'))}catch(y){done(0)}}};
upd();
})();
(function(){
function esc(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
var today=new Date().toLocaleDateString('en-CA',{timeZone:'Europe/London'});
var MAIN=[
{g:'Satellite imagery',t:'Copernicus Browser',d:'Sentinel satellite imagery. Opens centred on Cairn Gorm, cloud cover limited to 30%.',u:'https://browser.dataspace.copernicus.eu/?zoom=11&lat=57.1169&lng=-3.6439&demSource3D=%22MAPZEN%22&cloudCoverage=30&dateMode=SINGLE&panel=layers'},
{g:'Weather forecast',t:'Met Office: Cairn Gorm summit',d:'Met Office forecast for the Cairn Gorm summit location (the one SAIS links to). Opens on today\u2019s date.',u:'https://weather.metoffice.gov.uk/forecast/gfjkvjeuz#?date='+today},
{g:'Observations',t:'Met Office Observation Viewer',d:'Met Office observation viewer.',u:'https://observation-viewer.metoffice.cloud/',n:'Sign-in required'},
{g:'Mountain conditions',t:'Cairngorm Mountain: mountain report',d:'Cairngorm Mountain\u2019s mountain report.',u:'https://www.cairngormmountain.co.uk/mountain-report/'},
{g:'Weather',t:'Met Office MAVIS',d:'Met Office MAVIS.',u:'https://mavis.metoffice.gov.uk/',n:'Sign-in required'},
{g:'Snow data',t:'SIMBA data (sncrgme)',d:'Snow Ice Mass Balance Apparatus (SIMBA) data page for \u201csncrgme\u201d.',u:'https://simba.sams-enterprise.com/data/sncrgme',n:'Sign-in required'}];
var SAIS=[
{t:'Live weather stations',u:'https://www.sais.gov.uk/mountain-weather-stations/'},
{t:'Avalanche map',u:'https://www.sais.gov.uk/avalanche_map/'},
{t:'Snow profile search',u:'https://www.sais.gov.uk/snow-profiles/'},
{t:'Forecast archive',u:'https://www.sais.gov.uk/forecast-archive/'},
{t:'Met Office North Grampian mountain forecast',u:'https://www.metoffice.gov.uk/public/weather/mountain-forecasts/north-grampian'},
{t:'About SIMBA (SAMS Enterprise)',u:'https://www.sams-enterprise.com/simba/'}];
function tile(x,small){return'<a class="tile" href="'+esc(x.u)+'" target="_blank" rel="noopener noreferrer">'+(x.g?'<span class="g">'+esc(x.g)+'</span>':'')+'<span class="t">'+esc(x.t)+'</span>'+(x.d?'<span class="d">'+esc(x.d)+'</span>':'')+(x.n?'<span class="chip">'+esc(x.n)+'</span>':'')+'<span class="go" aria-hidden="true">\u2197</span><span class="sr" style="position:absolute;left:-9999px"> (opens in a new tab)</span></a>'}
var box=document.getElementById('links');
box.innerHTML='<div class="tiles">'+MAIN.map(tile).join('')+'</div><span class="lbl" style="margin-top:16px">More information</span><div class="tiles small">'+SAIS.map(tile).join('')+'</div>';
})();
(function(){
var COPILOT=((D.config||{}).copilot_url)||'https://m365.cloud.microsoft/chat',LONG={weekday:'long',day:'numeric',month:'long',year:'numeric'};
var HAZ=/(?:the\s+)?avalanche\s+hazard\s+(?:will\s+be|is|remains?|was)\s+(?:very\s+high|high|considerable|moderate|low)\.?|(?:very\s+high|high|considerable|moderate|low)\s+avalanche\s+hazard\.?/gi;
function strip(t){return t?String(t).replace(HAZ,'').replace(/\s{2,}/g,' ').replace(/\s+([.,;])/g,'$1').trim():''}
function clip(t,n){t=strip(t);if(!n||t.length<=n)return t;var c=t.slice(0,n),i=Math.max(c.lastIndexOf('. '),c.lastIndexOf('; '));return i>n*0.5?c.slice(0,i+1):c.replace(/\s+\S*$/,'')+'\u2026'}
function ukToday(){return new Date().toLocaleDateString('en-CA',{timeZone:'Europe/London'})}
function add(iso,n){var d=new Date(iso+'T12:00:00Z');d.setUTCDate(d.getUTCDate()+n);return d.toISOString().slice(0,10)}
function dow(iso){return new Date(iso+'T12:00:00Z').getUTCDay()}
function defaults(today){var k=(dow(today)-4+7)%7;return{start:add(today,k===0?-7:-k),end:today}}
// ---- prompt text (Goal, Context, Source, Expectations: the structure Microsoft recommends for Copilot prompts)
var FULL=['Title: pithy, 2 to 6 words.','Summary text: maximum 500 characters including spaces. Aim for 300 to 400.','Plain British English, one paragraph, no bullet points or headings inside the summary.','Cover, in time order: the main weather influences and what they did to the snowpack, then how the snowpack is now (stability, how much snow, where it lies by aspect and altitude).','Do not state or imply any avalanche hazard level or category (Low, Moderate, Considerable, High, Very High). Do not give advice.','Do not invent anything. Leave out what the evidence does not cover.','Reports marked "forecast only" contain forecasts, not observations. Never describe a forecast as something that happened.','Do not say that no avalanches occurred. Mention avalanche activity only if the evidence reports it.','Add a brief outlook only if the latest forecast supports it and it fits the limit.','Do not copy sentences from previous summaries.'];
var LEAN=['Title 2 to 6 words. Summary: one paragraph, maximum 500 characters including spaces (aim for 300 to 400), plain British English.','Time order: weather influences and their effect on the snowpack, then the current state and where snow lies (aspect, altitude).','No hazard level or category, no advice, no invented detail.','"Forecast only" reports are forecasts, not events.','Never say no avalanches occurred; mention avalanche activity only if reported.','Outlook only if the latest forecast supports it. Do not copy previous summaries.'];
var STYLE='Short title. Then one paragraph: what the weather did early in the period, what happened next and its effect on the snowpack, then how things are now ("Currently ...") and where the snow lies. Past tense for what happened, present tense for the current state. Specific about aspect and altitude (for example "mainly on north-west to north-east aspects above 1000 metres"). Calm and factual.';
var STYLE_LEAN='If no previous summaries are available: short title, then what happened early, what happened next, then "Currently ..." with aspect and altitude. Past tense for events, present for the current state. Calm, factual.';
var FORMAT='TITLE: <title>\nSUMMARY: <text, maximum 500 characters>\nCHARACTERS: <number of characters in the summary text>\nCHECKS: up to 4 short bullets for the forecaster (statements resting on one source or on forecasts only; gaps in the evidence; anything to confirm against the SAIS avalanche map and recorded avalanche activity)\nSOURCES: the report and profile dates the summary draws on';
var END='REMEMBER: no hazard level; summary maximum 500 characters (aim for 300 to 400); use only the evidence above.';
function head(s,e2,lean){var bl=function(a){return a.map(function(x){return'- '+x}).join('\n')};
 return 'GOAL\nWrite a draft of the weekly snowpack summary for the Northern Cairngorms, covering '+fdate(s,LONG)+' to '+fdate(e2,LONG)+'.\n\nCONTEXT\nI am a SAIS avalanche forecaster. The summary is published each Thursday and describes the general conditions since the previous Thursday. It never includes an avalanche hazard level. I will check and edit your draft before publication, so this is a draft and not an official SAIS publication.\n\nSOURCE\nUse only the evidence below. If previous weekly snowpack summaries are attached or available to you here, match their voice and structure. Otherwise use the style guide.\n\nEXPECTATIONS\n'+bl(lean?LEAN:FULL)+'\n\n'+(lean?'STYLE GUIDE\n'+STYLE_LEAN:'STYLE GUIDE (use if no previous summaries are available)\n'+STYLE)+'\n\nOUTPUT FORMAT (exactly)\n'+FORMAT}
// ---- evidence
function inWin(r,s,e2){var p=pub(r);return!!p&&p>=s&&p<=e2}
function collect(s,e2){var H=(D.history||D.reports||[]).filter(function(r){return!r.not_retrieved&&inWin(r,s,e2)}).sort(function(a,b){return pub(a)<pub(b)?-1:1});
 var have={},gaps=[],d=s,i=0;H.forEach(function(r){have[pub(r)]=1});while(d<=e2&&i<40){if(!have[d])gaps.push(fdate(d));d=add(d,1);i++}
 var P=(D.profiles||[]).filter(function(p){var o=(p.observed_at||'').slice(0,10);return!p.not_retrieved&&o>=s&&o<=e2});return{H:H,gaps:gaps,P:P}}
function pplain(r){var P=r.problems||[];return P.length?P.map(function(p){return p.name+(p.elevation_text?' ('+(p.elevation_band_m?'elevation band ':'')+p.elevation_text+')':'')+(p.trend?', trend '+p.trend:'')+(p.trend_note?' - '+p.trend_note:'')+(p.aspects?', aspects '+p.aspects.join(' '):'')}).join('; '):'none listed'}
function pshort(r){var P=r.problems||[];return P.length?P.map(function(p){return p.name+(p.trend?', '+p.trend:'')+(p.aspects?', '+p.aspects.join(' '):'')}).join('; '):'no problem listed'}
function pline(p,temps){var t=temps?(p.snow_temps||[]).map(function(x){return x.depth_cm+' cm '+x.temp_c.toFixed(1)+'\u00b0C'}).join(', '):'';
 return fdate(p.observed_at.slice(0,10))+' '+p.observed_at.slice(11,16)+': '+(p.location||'location not published')+(p.altitude_m!=null?', '+p.altitude_m+' m':'')+(p.aspect_deg!=null?', aspect '+p.aspect_deg+'\u00b0':'')+(p.snow_depth_cm!=null?'; snow depth '+p.snow_depth_cm+' cm':'')+(p.air_temp_c!=null?'; air '+p.air_temp_c.toFixed(1)+'\u00b0C':'')+(p.rain_at_900?'; rain at 900 m: '+p.rain_at_900:'')+(t?'; snow temperatures '+t:'')+(p.max_temp_gradient_c_per_10cm!=null?'; max temperature gradient '+p.max_temp_gradient_c_per_10cm.toFixed(1)+'\u00b0C/10 cm (as published)':'')}
function trend(c,bd){var H=c.H,full=H.filter(function(r){return!r.pdf_only}).length,L=['TREND SUMMARY FOR THIS PERIOD (from the dashboard)'];
 L.push('- Reports collected: '+H.length+' ('+full+' full, '+(H.length-full)+' forecast only). No report collected for: '+(c.gaps.length?c.gaps.join(', '):'none')+'.');
 var names={},asp={};H.forEach(function(r){(r.problems||[]).forEach(function(p){(names[p.name]=names[p.name]||[]).push(p.trend||'no trend');(p.aspects||[]).forEach(function(a){asp[a]=(asp[a]||0)+1})})});
 var nk=Object.keys(names);if(!nk.length&&H.length)L.push('- No avalanche problems were listed in these reports.');
 nk.forEach(function(n){var m={};names[n].forEach(function(x){m[x]=(m[x]||0)+1});L.push('- '+n+' listed in '+names[n].length+' of '+H.length+' reports (trend: '+Object.keys(m).map(function(x){return x+' x'+m[x]}).join(', ')+').')});
 var ak=Object.keys(asp).sort(function(a,b){return asp[b]-asp[a]});if(ak.length)L.push('- Aspects named in the problems (number of reports): '+ak.map(function(a){return a+' '+asp[a]}).join(', ')+'.');
 if(H.length&&bd)L.push('- By day: '+H.map(function(r){return fdate(pub(r))+': '+pshort(r)}).join(' | '));
 return L}
var LV=[{obs:0,f:0,com:1,t:1,ff:1,ps:1,pw:1,np:99,fp:1,bd:1},{obs:450,f:320,com:0,t:1,ff:0,ps:1,pw:1,np:99,fp:1,bd:1},{obs:260,f:200,com:0,t:0,ff:0,ps:1,pw:1,np:99,fp:1,bd:1},{obs:200,f:150,com:0,t:0,ff:0,ps:0,pw:1,np:99,fp:1,bd:1},{obs:170,f:120,com:0,t:0,ff:0,ps:0,pw:0,np:3,fp:0,bd:0}];
function evidence(s,e2,c,lvl){var C=LV[lvl],full=c.H.filter(function(r){return!r.pdf_only}).length,L=[];
 L.push('PERIOD: '+fdate(s,LONG)+' to '+fdate(e2,LONG)+' (reports are dated by the day SAIS published them)');
 L.push('REPORTS COLLECTED: '+c.H.length+' ('+full+' full, '+(c.H.length-full)+' forecast only)');
 L.push('DAYS WITH NO REPORT COLLECTED: '+(c.gaps.length?c.gaps.join(', '):'none'));
 L.push('AVALANCHE ACTIVITY: not collected by this dashboard. Mention avalanche activity only if a report below mentions it.','');
 trend(c,C.bd).forEach(function(x){L.push(x)});
 c.H.forEach(function(r){L.push('','--- REPORT PUBLISHED '+fdate(pub(r),LONG).toUpperCase()+' ('+(r.pdf_only?'FORECAST ONLY, from the official PDF':'full report')+') ---',(C.fp?'Forecast period: '+valid(r):'Problems: '+pshort(r)));if(C.fp)L.push('Avalanche problems listed: '+pplain(r));
  var rows=[];
  if(!r.pdf_only){rows=[['Observed weather',r.observed_weather,C.obs],['Observed snowpack',r.observed_stability,C.obs],['Mountain conditions',r.mountain_conditions,C.obs]];
   if(C.ff)rows=rows.concat([['Forecast stability',r.forecast_stability,C.f],['Forecast weather',r.forecast_weather,C.f],['Forecaster comment',r.forecast_comments,C.f]])}
  else{if(C.ps)rows.push(['Forecast stability',r.forecast_stability,C.f]);if(C.pw)rows.push(['Forecast weather',r.forecast_weather,C.f]);if(C.com)rows.push(['Forecaster comment',r.forecast_comments,C.f])}
  rows.forEach(function(x){var v=clip(x[1],x[2]);if(v)L.push(x[0]+': '+v)})});
 L.push('','SNOW PROFILES IN THE PERIOD: '+(c.P.length?c.P.length+(c.P.length>C.np?' (latest '+C.np+' shown)':''):'none retrieved'));c.P.slice(-C.np).forEach(function(p){L.push(pline(p,C.t))});
 return L.join('\n')}
function compose(s,e2,lim){var c=collect(s,e2),lvl,out;for(lvl=0;lvl<LV.length;lvl++){out=head(s,e2,lim<6000||lvl>=2)+'\n\nEVIDENCE'+(lvl?' (shortened to fit the prompt length)':'')+'\n'+evidence(s,e2,c,lvl)+'\n\n'+END;if(out.length<=lim)break}
 if(lvl>=LV.length)lvl=LV.length-1;return{text:out,level:lvl,over:out.length>lim,chars:out.length}}
function prompt(s,e2){return compose(s,e2,8000).text}
function $(id){return document.getElementById(id)}
function on(id,ev,fn){var el=$(id);if(el&&el.addEventListener)el.addEventListener(ev,fn)}
function say(m){var el=$('sm_msg');if(el)el.textContent=m}
function cur(){var s=$('sm_s'),e2=$('sm_e'),l=$('sm_lim'),df=defaults(ukToday());return{s:(s&&s.value)||df.start,e:(e2&&e2.value)||df.end,lim:parseInt(l&&l.value,10)||8000}}
function num(n){return n.toLocaleString('en-GB')}
function copy(text,msg){function ok(){say(msg)}function fb(){var ta=$('sm_txt');ta.hidden=false;ta.value=text;ta.select();try{document.execCommand('copy');ok()}catch(x){say('Select the text in the box and copy it manually.')}}
 if(typeof navigator!=='undefined'&&navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(text).then(ok,fb);else fb()}
function refresh(){var c=cur();if(c.s>c.e){say('The start date is after the end date.');return}var k=collect(c.s,c.e),r=compose(c.s,c.e,c.lim),st=$('sm_st');
 if(st)st.innerHTML='<strong>'+k.H.length+'</strong> report'+(k.H.length===1?'':'s')+' collected ('+k.H.filter(function(x){return x.pdf_only}).length+' forecast only), <strong>'+k.P.length+'</strong> snow profile'+(k.P.length===1?'':'s')+(k.gaps.length?'. <span style="color:var(--warn)">No report collected for: '+e(k.gaps.join(', '))+'.</span>':'. No gaps.')+'<br>Prompt length: <strong>'+num(r.chars)+'</strong> of '+num(c.lim)+' characters'+(r.level?' (evidence shortened, level '+r.level+')':'')+(r.over?'. <span style="color:#ff8a8a">Still too long for this limit: shorten the dates or use Download as file.</span>':'.');
 var ta=$('sm_txt');if(ta)ta.value=r.text;say('')}
var box=$('summary'),df=defaults(ukToday());
box.innerHTML='<p class="sub">Builds a ready-to-paste prompt for <strong>Microsoft 365 Copilot</strong> from the reports and profiles collected for the period, including the trend summary. The draft must be <strong>checked and edited by a forecaster</strong> before it is published: it is not an official SAIS publication. Nothing is sent from this page.</p>'
+'<div class="ctl"><label>From<input type="date" id="sm_s" value="'+df.start+'"></label><label>To<input type="date" id="sm_e" value="'+df.end+'"></label><label>Copilot prompt limit<select id="sm_lim"><option value="4000">4,000 characters</option><option value="8000" selected>8,000 characters</option><option value="16000">16,000 characters</option></select></label></div><p id="sm_st"></p>'
+'<div class="btns"><button class="btn" id="sm_copy" type="button">Copy Prompt</button><a class="btn alt" href="'+e(COPILOT)+'" target="_blank" rel="noopener noreferrer">Open Copilot \u2197</a><button class="btn alt" id="sm_dl" type="button">Download as file</button><button class="btn alt" id="sm_show" type="button">Show prompt</button></div>'
+'<div class="mut sm" id="sm_msg" role="status" aria-live="polite"></div><textarea id="sm_txt" readonly hidden rows="18" aria-label="Prompt to copy into Copilot"></textarea>'
+'<details><summary>Using your previous summaries in Copilot, and prompt limits</summary><ul><li>If your library of previous weekly summaries is stored where Copilot can use it (for example a file you attach, or a Copilot notebook), attach or select it before you paste the prompt. The prompt tells Copilot to match their style, and to use the built-in style guide if there is nothing to match.</li><li>Copilot\u2019s prompt length limit has varied between apps, licences and dates (reports from 2,000 to 18,000 characters). Choose the limit that applies to you above: the evidence is shortened automatically to fit. If it still does not fit, use <em>Download as file</em>, attach the file in Copilot and send: \u201cFollow the instructions in the attached file.\u201d</li><li>Use your organisation\u2019s Microsoft 365 Copilot (the address starts m365.cloud.microsoft), not the personal Copilot, so that your organisation\u2019s data protection applies.</li><li>Hazard categories are deliberately left out of the prompt so they cannot appear in the summary.</li></ul></details>'
;
on('sm_s','change',refresh);on('sm_e','change',refresh);on('sm_lim','change',refresh);
on('sm_copy','click',function(){var c=cur(),r=compose(c.s,c.e,c.lim);copy(r.text,'Prompt copied ('+num(r.chars)+' characters). Open Copilot and paste it into the chat box.'+(r.over?' It is over your limit: use Download as file instead.':''))});
on('sm_dl','click',function(){var c=cur(),r=compose(c.s,c.e,16000);if(typeof Blob==='undefined'){say('Download is not available here.');return}var a=document.createElement('a');a.href=URL.createObjectURL(new Blob([r.text],{type:'text/plain'}));a.download='weekly-snowpack-prompt-'+c.e+'.txt';document.body.appendChild(a);a.click();a.remove();say('Downloaded. In Copilot, attach the file and send: Follow the instructions in the attached file.')});
on('sm_show','click',function(){var ta=$('sm_txt');ta.hidden=!ta.hidden;if(!ta.hidden){var c=cur();ta.value=compose(c.s,c.e,c.lim).text}});
refresh();
if(typeof __test!=='undefined'){__test.prompt=prompt;__test.compose=compose;__test.defaults=defaults;__test.strip=strip}
})();
(function(){
function uk(t){return t?new Date(t).toLocaleString('en-GB',{timeZone:'Europe/London',day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}):'\u2013'}
function src(r){return r.not_retrieved?'Not retrieved':r.pdf_only?'Official PDF (forecast part only)':r.manual_upload?'Saved page (added manually)':'Latest report page (full report)'}
var R=D.reports.slice().sort(function(a,b){return(pub(a)||'')<(pub(b)||'')?1:-1}),h='<table><tr><th>Published</th><th>Report</th><th>Source</th><th>Retrieved (UK time)</th><th>Notes</th></tr>';
R.forEach(function(r){var n=[];if(r.stale)n.push('stale copy');(r.warnings||[]).forEach(function(w){n.push(w)});if(r.not_retrieved)n.push('not collected yet');
 h+='<tr><td>'+e(fdate(pub(r)))+'</td><td><a href="'+e(r.source_url)+'">'+e(r.report_id)+'</a>'+((r.pdf_urls||[]).length?' \u00b7 <a href="'+e(r.pdf_urls[0])+'">PDF</a>':'')+'</td><td>'+e(src(r))+'</td><td>'+e(r.not_retrieved?'\u2013':uk(r.retrieved_at))+'</td><td>'+(n.length?e(n.join('; ')):'None')+'</td></tr>'});
h+='</table>';
var PF=D.profiles||[],ok=PF.filter(function(p){return!p.not_retrieved}).length,st=PF.filter(function(p){return p.stale}).length;
h+='<ul class="facts"><li><strong>Last collection:</strong> '+e(uk(D.generated_at))+' UK time.</li>'
 +'<li><strong>Snow profiles:</strong> '+ok+' of '+PF.length+' retrieved'+(st?', '+st+' stale':'')+'.</li>'
 +'<li><strong>Collection problems:</strong> '+(D.failures.length?D.failures.map(function(f){return e(f.source||(f.profile_id?'profile '+f.profile_id:'report '+f.report_id))+': '+e(f.error)}).join('; '):'none in the last collection')+'.</li>'
 +'<li><strong>Sticky notice check:</strong> '+(D.sticky?(D.sticky.ok?(D.sticky.live?'a notice is live':'no notice live')+', checked '+e(uk(D.sticky.checked_at))+' UK time':'last check failed ('+e(D.sticky.error||'error')+')'):'no check recorded')+'.</li>'
 +'<li>Observed weather and snowpack come only from full reports. Forecast-only PDFs cover the forecast part. Avalanche activity records are not collected here: check the SAIS avalanche map.</li>'
+'</ul>';
document.getElementById('dq').innerHTML=h;
})();
</script></body></html>'''


DEFAULT_COPILOT = "https://m365.cloud.microsoft/chat"   # Microsoft 365 Copilot Chat (work account, enterprise data protection)


def _copilot_url(url):
    """Only Microsoft 365 hosts are accepted, so the button can never point at the personal (unprotected) Copilot."""
    from urllib.parse import urlparse
    try:
        u = urlparse(url or "")
    except ValueError:
        return DEFAULT_COPILOT
    host = (u.hostname or "").lower()
    ok = u.scheme == "https" and any(host == h or host.endswith("." + h) for h in ("cloud.microsoft", "microsoft365.com", "office.com"))
    return url if ok else DEFAULT_COPILOT


def build(data_path="data/reports.json", out="site/index.html", sticky_path="data/sticky.json", met_path="data/met_obs.json"):
    dp = pathlib.Path(data_path)
    data = json.loads(dp.read_text()) if dp.exists() else {"generated_at": "1970-01-01T00:00:00+00:00", "reports": [], "profiles": [], "failures": [{"source": "no data yet", "error": "no report collection has run yet"}]}
    sp = pathlib.Path(sticky_path)
    data["sticky"] = json.loads(sp.read_text()) if sp.exists() else None
    mp = pathlib.Path(met_path)
    data["met"] = json.loads(mp.read_text()) if mp.exists() else None
    data["config"] = {"copilot_url": _copilot_url(os.environ.get("COPILOT_URL"))}
    blob = json.dumps(data).replace("</", "<\\/")
    p = pathlib.Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(PAGE.replace("__DATA__", blob))


if __name__ == "__main__":
    build()
    print("site/index.html written")
