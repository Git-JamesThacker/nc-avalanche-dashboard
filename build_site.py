"""Build site/index.html from data/reports.json (static page; all text is escaped when rendered)."""
import json, pathlib

PAGE = r'''<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8">
<title>Northern Cairngorms – recent SAIS reports</title>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<style>
:root{--bg:#f4f6f8;--card:#fff;--ink:#14212b;--mute:#55636f;--line:#d3dae0;--ok:#1f7a3d;--okbg:#e3f3e8;--warn:#8a5a00;--warnbg:#fff3d6;--link:#0b5cad}
@media (prefers-color-scheme:dark){:root{--bg:#0f161c;--card:#18222b;--ink:#e8eef3;--mute:#9fb0bd;--line:#2c3a46;--ok:#6fd08c;--okbg:#17341f;--warn:#f0c060;--warnbg:#3a2c0a;--link:#7ab8f5}}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,Segoe UI,Arial,sans-serif}main{max-width:1100px;margin:auto;padding:16px}
a{color:var(--link)}h1{font-size:1.4rem}.sub{color:var(--mute)}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}
.card,section{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px;margin:10px 0}.lbl{display:block;font-size:.75rem;text-transform:uppercase;color:var(--mute);margin-top:6px}
.b{display:inline-block;font-weight:700;border:2px solid var(--ok);background:var(--okbg);color:var(--ok);border-radius:99px;padding:1px 8px}.b.x{border:2px solid var(--warn);background:var(--warnbg);color:var(--warn)}
.scroll{overflow-x:auto}.note{background:var(--warnbg);border-left:5px solid var(--warn);padding:8px 12px;border-radius:6px;margin:10px 0}
details{border-top:1px solid var(--line);padding:6px 0}dl{display:grid;grid-template-columns:minmax(120px,170px) 1fr;gap:4px 12px}dt{color:var(--mute)}dd{margin:0}
@media(max-width:560px){dl{grid-template-columns:1fr}}</style></head><body><main>
<h1>Northern Cairngorms – recent SAIS reports</h1>
<div id="sticky"></div><p class="sub" id="meta"></p><div id="alerts"></div>
<p class="note"><strong>Decision support only.</strong> Official SAIS information, shown as published. This page never assigns a hazard category: if a value is missing it says so. A missing mention of avalanche activity is not evidence that none occurred.</p>
<div class="grid" id="cards"></div><section><h2>Daily detail</h2><div id="detail"></div></section>
<section><h2>Snow profiles</h2><div id="sp"></div></section></main>
<script id="data" type="application/json">__DATA__</script>
<script>
var D=JSON.parse(document.getElementById('data').textContent);
function e(s){return String(s==null?'':s).replace(/[&<>"]/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function badge(v){return v?'<span class="b">● '+e(v.toUpperCase())+'</span>':'<span class="b x">NOT PUBLISHED</span>'}
function dt(d){return d?new Date(d+'T12:00:00').toLocaleDateString('en-GB',{weekday:'short',day:'numeric',month:'short'}):'Unknown date'}
var gen=new Date(D.generated_at),age=(Date.now()-gen)/36e5;
document.getElementById('meta').textContent='Last collection: '+gen.toLocaleString('en-GB',{timeZone:'Europe/London'})+' (UK time). Source: SAIS RSS and report pages.';
var al=document.getElementById('alerts');
if(age>36)al.innerHTML+='<div class="note"><strong>Stale data:</strong> last successful collection was '+Math.round(age)+' hours ago.</div>';
if(D.reports.some(function(r){return r.not_retrieved}))al.innerHTML+='<div class="note"><strong>Earlier reports not yet collected:</strong> SAIS only serves the latest report page to automated requests, so this dashboard collects each report as it is published and the five-day history builds up over time. Use the links on the dashed cards for missing days.</div>';
D.failures.forEach(function(f){al.innerHTML+='<div class="note"><strong>Collection problem:</strong> '+e(f.source||('report '+f.report_id))+' – '+e(f.error)+'. Older stored data is marked stale where used.</div>'});
D.reports.forEach(function(r){
 if(r.not_retrieved){document.getElementById('cards').innerHTML+='<div class="card" style="border-style:dashed"><strong>'+e(dt(r.feed_date))+'</strong><br><span class="b x">NOT RETRIEVED</span><p>This report has not been collected yet. Open it in a browser:</p><a href="'+e(r.source_url)+'">Original report</a> \u00b7 <a href="'+e((r.pdf_urls||[])[0])+'">PDF</a></div>';return}
 var d=dt(r.observations_date||r.feed_date),st=r.stale?'<span class="b x">STALE – retrieved '+e(r.retrieved_at)+'</span>':'';
 var pn=r.problems.length?r.problems.map(function(p){return e(p.name)}).join(', '):'None listed';
 document.getElementById('cards').innerHTML+='<div class="card"><strong>'+e(d)+'</strong> '+st+'<span class="lbl">Observed hazard</span>'+badge(r.observed_hazard)+'<span class="lbl">Forecast hazard</span>'+badge(r.forecast_hazard)+'<span class="lbl">Avalanche problems</span>'+pn+'<span class="lbl"><a href="'+e(r.source_url)+'">Original report</a></span></div>';
 var pr=r.problems.map(function(p){return e(p.name)+(p.elevation_text?' ('+e(p.elevation_text)+')':'')+(p.trend?', trend '+e(p.trend):'')+(p.trend_note?': '+e(p.trend_note):'')+(p.likely_locations.length?'. Likely locations: '+e(p.likely_locations.join(', ')):'')}).join('<br>')||'None listed';
 var rows=[['Forecast valid',(r.forecast_valid_from||'?').replace('T',' ')+' to '+(r.forecast_valid_to||'?').replace('T',' ')],['Avalanche problems',pr],['Forecast stability',e(r.forecast_stability)],['Forecast weather',e(r.forecast_weather)],['Comments',e(r.forecast_comments)],['Observed weather',e(r.observed_weather)],['Observed snowpack',e(r.observed_stability)],['Mountain conditions',e(r.mountain_conditions)]];
 var dl=rows.map(function(x){return'<dt>'+x[0]+'</dt><dd>'+(x[1]||'Not published')+'</dd>'}).join('');
 var w=r.warnings.length?'<dt>Parser warnings</dt><dd>'+e(r.warnings.join('; '))+'</dd>':'';
 var pdf=(r.pdf_urls||[]).map(function(u){return'<a href="'+e(u)+'">PDF</a>'}).join(' · ');
 document.getElementById('detail').innerHTML+='<details><summary><strong>'+e(d)+'</strong> – observed '+e(r.observed_hazard||'not published')+', forecast '+e(r.forecast_hazard||'not published')+'</summary><dl>'+dl+w+'<dt>Links</dt><dd><a href="'+e(r.source_url)+'">SAIS report '+e(r.report_id)+'</a> '+pdf+'</dd></dl></details>';
});
(function(){
var PR=(D.profiles||[]).slice().sort(function(a,b){return(a.observed_at||'')<(b.observed_at||'')?-1:1}),box=document.getElementById('sp');
if(!PR.length){box.innerHTML='<p>No snow profiles retrieved.</p>';return}
function nv(v,u,d){return v==null?'not published':(d!=null?v.toFixed(d):v)+(u||'')}
function lab(at){return at?new Date(at).toLocaleDateString('en-GB',{day:'numeric',month:'short'}):'Unknown date'}
function tm(at){return at?at.slice(11,16):''}
function c8(a){return a==null?'':' ('+['N','NE','E','SE','S','SW','W','NW'][Math.round(a/45)%8]+')'}
var P=PR.map(function(q){return{id:q.profile_id,url:q.source_url,at:q.observed_at,na:!!q.not_retrieved,stale:!!q.stale,ret:q.retrieved_at,loc:q.location,grid:q.grid,alt:q.altitude_m,asp:q.aspect_deg,inc:q.incline_deg,air:q.air_temp_c,sum:q.summit_air_temp_c,depth:q.snow_depth_cm,grad:q.max_temp_gradient_c_per_10cm,oh:q.observed_hazard,fh:q.forecast_hazard,ws:q.wind_speed_mph,wd:q.wind_dir_deg,rain:q.rain_at_900,obs:q.observer,temps:(q.snow_temps||[]).map(function(t){return[t.depth_cm,t.temp_c]})}});
var vals=[];P.forEach(function(p){if(!p.na){if(p.air!=null)vals.push(Math.abs(p.air));if(p.sum!=null)vals.push(Math.abs(p.sum))}});
var out='';
if(vals.length){var R=Math.max(4,Math.ceil(Math.max.apply(null,vals))+1),X0=110,W=500/P.length,Y0=20,H=160;
 var y=function(v){return Y0+(R-v)/(2*R)*H};
 var s='<div class="scroll"><svg viewBox="0 0 640 235" role="img" aria-label="Air temperature at each snow profile, above and below freezing" style="width:100%;min-width:560px;max-width:720px;height:auto"><style>.tr text{fill:var(--ink);font-size:11px;font-family:system-ui,Arial,sans-serif}</style><g class="tr">';
 s+='<rect x="'+X0+'" y="'+Y0+'" width="500" height="'+(y(0)-Y0)+'" style="fill:var(--warnbg)"/><rect x="'+X0+'" y="'+y(0)+'" width="500" height="'+(Y0+H-y(0))+'" style="fill:var(--bg);stroke:var(--line)"/>';
 [-R,-R/2,R/2,R].forEach(function(v){s+='<line x1="'+X0+'" x2="610" y1="'+y(v)+'" y2="'+y(v)+'" style="stroke:var(--line)"/><text x="'+(X0-6)+'" y="'+(y(v)+4)+'" text-anchor="end">'+(v>0?'+':'')+v+'\u00b0C</text>'});
 s+='<line x1="'+X0+'" x2="610" y1="'+y(0)+'" y2="'+y(0)+'" style="stroke:var(--ink);stroke-width:1.5"/><text x="'+(X0-6)+'" y="'+(y(0)+4)+'" text-anchor="end" style="font-weight:700">0\u00b0C</text><text x="'+(X0+6)+'" y="'+(Y0+13)+'">Air above freezing</text><text x="'+(X0+6)+'" y="'+(Y0+H-6)+'">Air below freezing</text>';
 var ser=function(key,col,obs,off){var pts=[];P.forEach(function(p,i){if(!p.na&&p[key]!=null)pts.push({x:X0+W*i+W/2+off,y:y(p[key]),v:p[key]})});var o='';
  for(var i=0;i<pts.length-1;i++)o+='<line x1="'+pts[i].x+'" y1="'+pts[i].y+'" x2="'+pts[i+1].x+'" y2="'+pts[i+1].y+'" style="stroke:'+col+';stroke-width:2.5"/>';
  pts.forEach(function(q){o+='<circle cx="'+q.x+'" cy="'+q.y+'" r="5.5" style="fill:'+(obs?col:'var(--card)')+';stroke:'+col+';stroke-width:2"/><text x="'+q.x+'" y="'+(obs?q.y-10:q.y+19)+'" text-anchor="middle">'+(q.v>0?'+':'')+q.v.toFixed(1)+'\u00b0</text>'});return o};
 s+=ser('air','var(--link)',true,-12)+ser('sum','var(--warn)',false,12);
 P.forEach(function(p,i){var cx=X0+W*i+W/2;s+='<text x="'+cx+'" y="'+(Y0+H+20)+'" text-anchor="middle" style="font-weight:700;font-size:12px">'+e(lab(p.at))+'</text><text x="'+cx+'" y="'+(Y0+H+34)+'" text-anchor="middle" style="fill:var(--mute)">'+(p.na?'not retrieved':e(tm(p.at)))+'</text>'});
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
var hz=function(v){return v?'<span class="b">\u25cf '+e(v.toUpperCase())+'</span>':'<span class="b x">NOT PUBLISHED</span>'};
out+='<p class="sub">Cards show snow temperature by depth (shading is the measured snow depth, dashed line is 0\u00b0C) and the maximum temperature gradient exactly as SAIS publishes it. Missing values say so.</p><div class="grid">';
P.forEach(function(p){
 if(p.na){out+='<div class="card" style="border-style:dashed"><strong>'+e(lab(p.at))+' '+e(tm(p.at))+'</strong><br><span class="b x">NOT RETRIEVED</span><p>This profile could not be read in the latest collection.</p><a href="'+e(p.url)+'">Open SAIS profile '+e(p.id)+'</a></div>';return}
 out+='<div class="card"><strong>'+e(lab(p.at))+' '+e(tm(p.at))+'</strong> '+(p.stale?'<span class="b x">STALE \u2013 retrieved '+e(p.ret)+'</span>':'')+'<br>'+e(p.loc||'Location not published')+'<dl style="grid-template-columns:110px 1fr"><dt>Grid</dt><dd>'+e(p.grid||'not published')+'</dd><dt>Altitude</dt><dd>'+nv(p.alt,' m')+'</dd><dt>Aspect</dt><dd>'+(p.asp==null?'not published':p.asp+'\u00b0'+c8(p.asp))+'</dd><dt>Incline</dt><dd>'+nv(p.inc,'\u00b0')+'</dd><dt>Air temp</dt><dd>'+nv(p.air,'\u00b0C',1)+' (summit '+nv(p.sum,'\u00b0C',1)+')</dd><dt>Snow depth</dt><dd>'+nv(p.depth,' cm')+'</dd><dt>Wind</dt><dd>'+(p.wd==null?'direction n/a':p.wd+'\u00b0')+', '+nv(p.ws,' mph')+'</dd><dt>Rain at 900 m</dt><dd>'+e(p.rain||'not published')+'</dd><dt>Observer</dt><dd>'+e(p.obs||'not published')+'</dd></dl><span class="lbl">Snow temperature by depth</span>'+mini(p)+'<div><strong>Max temp gradient: '+nv(p.grad,'\u00b0C/10 cm',1)+'</strong> (as published)</div><span class="lbl">Observed hazard</span>'+hz(p.oh)+'<span class="lbl">Forecast hazard</span>'+hz(p.fh)+'<span class="lbl"><a href="'+e(p.url)+'">Original profile '+e(p.id)+'</a></span></div>'});
box.innerHTML=out+'</div>';
})();
(function(){var S=D.sticky,b=document.getElementById('sticky');
function uk(t){return new Date(t).toLocaleString('en-GB',{timeZone:'Europe/London'})}
if(!S){b.innerHTML='<div class="note"><strong>Sticky notice status unknown:</strong> no check has been recorded. See the <a href="https://www.sais.gov.uk/">SAIS home page</a>.</div>';return}
var age=(Date.now()-new Date(S.checked_at))/36e5;
if(!S.ok||age>5){b.innerHTML='<div class="note"><strong>Sticky notice status unknown:</strong> '+(S.ok?'the last check ('+e(uk(S.checked_at))+' UK time) is more than 5 hours old.':'the last check failed ('+e(S.error||'error')+').')+(S.last_success_at?' Last successful check: '+e(uk(S.last_success_at))+'.':'')+' See the <a href="https://www.sais.gov.uk/">SAIS home page</a>.</div>';return}
if(S.live){var t=String(S.text||'').split('\n');if(t[0]===S.title)t.shift();
 b.innerHTML='<div class="note" role="status" style="border-left-width:10px"><strong>STICKY IS LIVE</strong> \u2013 SAIS home page notice, checked '+e(uk(S.checked_at))+' UK time'+(S.first_seen?', first seen by this dashboard '+e(uk(S.first_seen)):'')+'.<br><strong>'+e(S.title)+'</strong><div style="white-space:pre-line">'+e(t.join('\n'))+'</div><a href="'+e(S.source_url)+'">Open the SAIS home page</a></div>'}
else{document.getElementById('meta').textContent+=' Sticky notice: none live when checked at '+uk(S.checked_at)+' UK time.'}
})();
</script></body></html>'''


def build(data_path="data/reports.json", out="site/index.html", sticky_path="data/sticky.json"):
    dp = pathlib.Path(data_path)
    data = json.loads(dp.read_text()) if dp.exists() else {"generated_at": "1970-01-01T00:00:00+00:00", "reports": [], "profiles": [], "failures": [{"source": "no data yet", "error": "no report collection has run yet"}]}
    sp = pathlib.Path(sticky_path)
    data["sticky"] = json.loads(sp.read_text()) if sp.exists() else None
    blob = json.dumps(data).replace("</", "<\\/")
    p = pathlib.Path(out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(PAGE.replace("__DATA__", blob))


if __name__ == "__main__":
    build()
    print("site/index.html written")
