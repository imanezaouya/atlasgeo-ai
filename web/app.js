"use strict";
const $=id=>document.getElementById(id);
const fmt=n=>Number(n).toLocaleString("fr-FR");
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e};
const clear=e=>e.replaceChildren();
const api=async(path,options)=>{const r=await fetch(path,options);if(!r.ok)throw Error("API "+r.status);return r.json()};
const showToast=message=>{const t=$("toast");t.textContent=message;t.classList.remove("hidden");setTimeout(()=>t.classList.add("hidden"),3000)};
const go=(view)=>{document.querySelectorAll(".view").forEach(s=>s.classList.toggle("hidden",s.id!==view));document.querySelectorAll(".nav").forEach(b=>{b.classList.toggle("active",b.dataset.view===view);b.setAttribute("aria-current",b.dataset.view===view?"page":"false")});$("crumb").textContent={overview:"Vue d'ensemble",directory:"Annuaire national",map:"Laboratoire GeoAI",geocode:"Géocodage",review:"Validation"}[view];document.querySelector(".sidebar").classList.remove("open");window.scrollTo(0,0);if(view==="directory")loadRecords();if(view==="map")setTimeout(()=>{loadClusters();labMap.draw()},30);if(view==="review")loadReview();if(view==="geocode")loadGeocode();if(view==="overview")setTimeout(()=>overviewMap.draw(),30)};
document.querySelectorAll("[data-view],[data-go]").forEach(b=>b.onclick=()=>go(b.dataset.view||b.dataset.go));
$("menu").onclick=()=>document.querySelector(".sidebar").classList.toggle("open");
$("export-top").onclick=()=>location.href="/api/export";
function kpi(label,value,detail,icon){const c=el("div","kpi");c.append(el("span","kpi-icon",icon),el("div","label",label),el("strong","",fmt(value)),el("small","",detail));return c}
function sourceTag(source){return el("span","tag "+(source==="OpenStreetMap"?"blue":source==="Charika.ma"?"amber":""),source)}
function link(url,text){const a=el("a","",text);try{const u=new URL(url);if(["https:","http:"].includes(u.protocol)){a.href=u.href;a.target="_blank";a.rel="noopener noreferrer"}}catch{}return a}
async function loadOverview(){
 const d=await api("/api/overview");const demo=d.dataset_mode==="synthetic_demo";$("demo-notice").classList.toggle("hidden",!demo);$("dataset-label").textContent=demo?"Mode démo fictif":"Dataset local";clear($("kpis"));[
 ["Observations sources",d.records,Object.keys(d.sources).length+" sources consolidées","▤"],["Villes référencées",d.city_count,"Toutes sources, hors conflits","◎"],["Coordonnées GPS",d.geolocated,demo?"Positions simulées":"Coordonnées documentées","⌖"],["Paires à examiner",d.candidates-d.reviewed,"Correspondances potentielles","◇"]].forEach(x=>$("kpis").append(kpi(...x)));
 $("map-count").textContent=fmt(d.geolocated);$("navcount").textContent=d.candidates-d.reviewed;
 clear($("city-bars"));const max=d.city_counts[0]?.[1]||1;
 d.city_counts.slice(0,8).forEach(([name,n])=>{const r=el("div","bar-row");const track=el("div","bar-track");const fill=el("div","bar-fill");fill.style.width=(n/max*100)+"%";track.append(fill);r.append(el("span","bar-label",name),track,el("span","number",fmt(n)));r.title=name+": "+n+" profils";r.onclick=()=>{$("city-filter").value=name;page=1;go("directory")};$("city-bars").append(r)});
 clear($("sources"));Object.entries(d.sources).sort((a,b)=>b[1]-a[1]).forEach(([s,n])=>{const r=el("div","source-row");const tr=el("div","bar-track"),fill=el("div","bar-fill");fill.style.width=n/d.records*100+"%";tr.append(fill);r.append(el("span","",s),el("strong","number",fmt(n)),tr);$("sources").append(r)});
 clear($("quality"));[["Adresses déclarées",fmt(d.addresses)],["GPS manquant",fmt(d.records-d.geolocated)],["Agrément vérifié",fmt(d.verified_licenses)],["Paires examinées",d.reviewed+" / "+d.candidates]].forEach(([label,val])=>{const r=el("div","quality-row");r.append(el("span","",label),el("strong","",val));$("quality").append(r)});
 const sourcePrev=$("source-filter").value;clear($("source-filter"));const sourceAll=el("option","","Toutes les sources");sourceAll.value="";$("source-filter").append(sourceAll);Object.keys(d.sources).sort().forEach(s=>{const o=el("option","",s);o.value=s;$("source-filter").append(o)});$("source-filter").value=sourcePrev;const prev=$("city-filter").value;clear($("city-filter"));$("city-filter").append(el("option","","Toutes les villes"));$("city-filter").firstChild.value="";d.cities.forEach(c=>{const o=el("option","",c);o.value=c;$("city-filter").append(o)});$("city-filter").value=prev;
}
let page=1,total=0,queryToken=0;
function filters(){const p=new URLSearchParams();[["q","search"],["source","source-filter"],["city","city-filter"],["review","review-filter"]].forEach(([name,id])=>{if($(id).value)p.set(name,$(id).value)});return p}
async function loadRecords(){const token=++queryToken,p=filters();p.set("page",page);p.set("size",20);try{const d=await api("/api/records?"+p);if(token!==queryToken)return;total=d.total;clear($("record-rows"));
 d.items.forEach(r=>{const tr=el("tr");const name=el("td"),area=el("td");name.append(el("strong","",r.company_name||"Nom non renseigné"),el("small","",r.record_id));area.append(el("span","",r.city_normalized||r.city_reported||"Ville non renseignée"));if(r.admin_area)area.append(el("small","",r.admin_area));if(r.address_reported)area.append(el("small","",r.address_reported));if(r.declared_activity)name.append(el("small","",r.declared_activity));const src=el("td");src.append(sourceTag(r.source));const gps=el("td");gps.append(el("span","tag "+(r.latitude?"":"gray"),r.latitude?"Disponible":"Absent"));const vr=el("td");vr.append(el("span","tag "+(r.candidate_pair_count!=="0"?"amber":"gray"),r.candidate_pair_count!=="0"?"À rapprocher":"Non vérifié"));if(r.location_basis==="conflicting_city_excluded_from_geography")vr.append(el("small","","Ville contradictoire"));const lk=el("td");lk.append(link(r.source_url,"Voir ↗"));if(r.secondary_source_url)lk.append(el("small","",""),link(r.secondary_source_url,"Source 2 ↗"));tr.append(name,area,src,gps,vr,lk);$("record-rows").append(tr)});
 if(!d.items.length){const tr=el("tr"),td=el("td","empty","Aucun résultat pour ces filtres.");td.colSpan=6;tr.append(td);$("record-rows").append(tr)}
 $("record-count").textContent=fmt(total)+" observations";$("page-text").textContent="Page "+page+" / "+Math.max(1,Math.ceil(total/20));$("prev").disabled=page<=1;$("next").disabled=page*20>=total;
 }catch(e){showToast("Impossible de charger l'annuaire")}}
let timer;["search","source-filter","city-filter","review-filter"].forEach(id=>$(id).addEventListener(id==="search"?"input":"change",()=>{clearTimeout(timer);page=1;timer=setTimeout(loadRecords,150)}));$("prev").onclick=()=>{if(page>1){page--;loadRecords()}};$("next").onclick=()=>{if(page*20<total){page++;loadRecords()}};$("export-filter").onclick=()=>location.href="/api/export?"+filters();

const merc=lat=>180/Math.PI*Math.log(Math.tan(Math.PI/4+Math.max(-85,Math.min(85,lat))*Math.PI/360));
const colors=["#5ee2ae","#f0b86c","#78aee8","#ed8a9a","#c4a5f5","#81e5dd","#f1da77","#dca4a0"];
class GeoMap{
 constructor(canvas,interactive){this.canvas=canvas;this.interactive=interactive;this.points=[];this.zoom=1;this.center=[-9.1,(merc(20.2)+merc(36.5))/2];this.projections=[];this.tiles=new Map();this.tileMode=false;this.frame=0;this.observer=new ResizeObserver(()=>this.draw());this.observer.observe(canvas);if(interactive){canvas.addEventListener("wheel",e=>{e.preventDefault();this.zoomBy(e.deltaY<0?1.25:.8)},{passive:false});let drag=null;canvas.addEventListener("pointerdown",e=>{drag={x:e.clientX,y:e.clientY,c:[...this.center],moved:false};canvas.setPointerCapture(e.pointerId)});canvas.addEventListener("pointermove",e=>{if(!drag)return;const dx=e.clientX-drag.x,dy=e.clientY-drag.y;if(Math.abs(dx)+Math.abs(dy)>4){drag.moved=true;this.center=[drag.c[0]-dx/this.scale,drag.c[1]+dy/this.scale];this.draw()}});canvas.addEventListener("pointerup",e=>{if(drag&&!drag.moved){const box=canvas.getBoundingClientRect();const x=e.clientX-box.left,y=e.clientY-box.top;let best=null,dist=14;for(const p of this.projections){const d=Math.hypot(p.x-x,p.y-y);if(d<dist){best=p;dist=d}}if(best)this.select(best.point)}drag=null});canvas.addEventListener("pointercancel",()=>drag=null)}}
 setPoints(pts){this.points=pts;this.draw()}
 reset(){this.zoom=1;this.center=[-9.1,(merc(20.2)+merc(36.5))/2];this.draw()}
 zoomBy(n){this.zoom=Math.min(14,Math.max(1,this.zoom*n));this.draw()}
 select(p){const d=$("map-detail");clear(d);d.append(el("strong","",p.name||"Observation sans nom"),el("div","",p.admin_area||"Zone non renseignée"),el("div","",p.lat.toFixed(5)+", "+p.lon.toFixed(5)+" · "+(p.cluster<0?"Point isolé":"Cluster "+(p.cluster+1))),link(p.url,"Fiche source ↗"));if(p.geocode_evidence_url)d.append(el("span",""," · "),link(p.geocode_evidence_url,"Preuve GPS ↗"))}
 draw(){const canvas=this.canvas;const b=canvas.getBoundingClientRect();if(!b.width||!b.height)return;const w=b.width,h=b.height,dpr=Math.min(devicePixelRatio||1,2);canvas.width=w*dpr;canvas.height=h*dpr;const ctx=canvas.getContext("2d");ctx.scale(dpr,dpr);this.scale=Math.min((w-48)/18,(h-46)/(merc(36.5)-merc(20.2)+1))*this.zoom;const s=this.scale;const xy=(lon,lat)=>[w/2+(lon-this.center[0])*s,h/2-(merc(lat)-this.center[1])*s];ctx.fillStyle="#123430";ctx.fillRect(0,0,w,h);
 // Coordinate grid, not an invented country boundary.
 ctx.strokeStyle="#497068";ctx.lineWidth=.6;ctx.font="10px system-ui";ctx.fillStyle="#8eb9a9";
 const step=this.zoom>5?1:this.zoom>2?2:4;
 for(let l=-40;l<=20;l+=step){const [x]=xy(l,0);if(x>0&&x<w){ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,h);ctx.stroke();ctx.fillText(Math.abs(l)+"°"+(l<0?"W":"E"),x+3,h-6)}}
 for(let a=10;a<=48;a+=step){const [,y]=xy(0,a);if(y>0&&y<h){ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(w,y);ctx.stroke();ctx.fillText(a+"°N",5,y-4)}}
 if(this.tileMode){
 const z=Math.max(2,Math.min(10,Math.round(Math.log2(360*s/256)))),n=2**z,unit=360/n,size=unit*s;
 const x0=Math.max(0,Math.floor((this.center[0]-w/2/s+180)/unit)),x1=Math.min(n-1,Math.floor((this.center[0]+w/2/s+180)/unit));
 const y0=Math.max(0,Math.floor((180-this.center[1]-h/2/s)/unit)),y1=Math.min(n-1,Math.floor((180-this.center[1]+h/2/s)/unit));
 for(let tx=x0;tx<=x1;tx++)for(let ty=y0;ty<=y1;ty++){
   const key=z+"/"+tx+"/"+ty;let img=this.tiles.get(key);
   if(!img){img=new Image();img.onload=()=>this.draw();img.onerror=()=>{};this.tiles.set(key,img);img.src="https://tile.openstreetmap.org/"+key+".png"}
   if(img.complete&&img.naturalWidth){const x=w/2+(-180+tx*unit-this.center[0])*s,y=h/2-(180-ty*unit-this.center[1])*s;ctx.drawImage(img,x,y,size,size)}
 }
 }
 ctx.fillStyle="#8fb5a7";ctx.font="600 11px system-ui";ctx.textAlign="center";
 const scopeLabels=[[-9.1,36.05,"NORD · TANGER"],[-9.1,20.55,"SUD · LAGOUIRA"]];
 if(!this.tileMode)scopeLabels.forEach(([lo,la,t])=>{const [x,y]=xy(lo,la);if(x>0&&x<w&&y>10&&y<h-5)ctx.fillText(t,x,y)});
 this.projections=[];
 this.points.filter(p=>p.lat!=null&&p.lon!=null).forEach(p=>{const [x,y]=xy(p.lon,p.lat);if(x<0||x>w||y<0||y>h)return;const color=p.cluster===undefined?"#79e5b7":p.cluster<0?"#829c94":colors[p.cluster%colors.length];ctx.beginPath();ctx.arc(x,y,this.interactive?4.6:4,0,Math.PI*2);ctx.fillStyle=color;ctx.globalAlpha=.82;ctx.fill();ctx.globalAlpha=1;ctx.lineWidth=1;ctx.strokeStyle="#113c34";ctx.stroke();this.projections.push({x,y,point:p})});ctx.textAlign="left";
 }
}
const overviewMap=new GeoMap($("overview-map"),false),labMap=new GeoMap($("lab-map"),true);
$("tiles").onclick=()=>{labMap.tileMode=!labMap.tileMode;$("tiles").classList.toggle("active",labMap.tileMode);$("attribution").classList.toggle("hidden",!labMap.tileMode);labMap.draw();showToast(labMap.tileMode?"Fond OSM activé (connexion requise)":"Vue hors ligne")};
$("plus").onclick=()=>labMap.zoomBy(1.35);$("minus").onclick=()=>labMap.zoomBy(.74);$("map-reset").onclick=()=>labMap.reset();
let clusterTimer,clusterToken=0,modelAvailability={dbscan:true,optics:false,hdbscan:false},experimentRows=[];
const pct=n=>n==null?"n.d.":n.toLocaleString("fr-FR",{maximumFractionDigits:2})+" %";
const descriptions={dbscan:"Rayon fixe et densité minimale, en kilomètres.",optics:"Ordonnancement par accessibilité et extraction xi : densités variables, sans rayon DBSCAN fixe.",hdbscan:"Hiérarchie de densité et sélection EOM : taille minimale des clusters, sans rayon fixe."};
function modelControls(){
 const alg=$("algorithm").value;$("model-description").textContent=descriptions[alg];
 $("eps-control").classList.toggle("hidden",alg!=="dbscan");$("xi-control").classList.toggle("hidden",alg!=="optics");$("size-control").classList.toggle("hidden",alg==="dbscan");
}
async function initModels(){
 try{modelAvailability=await api("/api/models");for(const o of $("algorithm").options){o.disabled=!modelAvailability[o.value];if(o.disabled)o.textContent+=" (installer requirements.txt)"}$("all-experiments").disabled=!modelAvailability.optics&&!modelAvailability.hdbscan}catch(e){showToast("Disponibilité des modèles inconnue")}
}
async function loadClusters(){
 const id=++clusterToken,alg=$("algorithm").value,eps=+$("eps").value,min=+$("minpts").value,xi=+$("xi").value,size=+$("cluster-size").value;
 modelControls();$("eps-value").textContent=eps.toLocaleString("fr-FR")+" km";$("min-value").textContent=min;$("xi-value").textContent=xi.toFixed(2);$("size-value").textContent=size;
 try{
  const d=await api("/api/clusters?"+new URLSearchParams({algorithm:alg,eps,min_samples:min,xi,min_cluster_size:size}));if(id!==clusterToken)return;
  labMap.setPoints(d.points);overviewMap.setPoints(d.points);$("lab-count").textContent=d.total+" positions GPS · "+alg.toUpperCase();
  clear($("cluster-kpi"));
  [["Clusters",d.clusters],["Silhouette",d.silhouette===null?"n.d.":d.silhouette],["Taux de bruit",pct(d.noise_pct)],["Taux groupé",pct(d.clustered_pct)],["Positions isolées",d.noise],["Positions groupées",d.clustered]].forEach(([k,v])=>{const c=el("div","small-kpi");c.append(el("strong","",v),el("small","",k));$("cluster-kpi").append(c)});
  $("coverage-note").textContent=d.geolocated_observations+" / "+d.dataset_records+" observations GPS ("+pct(d.gps_coverage_pct)+"). "+d.total+" positions distinctes dans le modèle. Silhouette sur "+(d.silhouette===null?"aucun ensemble valide":d.silhouette_n+" points groupés")+". Une silhouette élevée ne signifie pas une couverture nationale.";
 }catch(e){if(id===clusterToken)showToast("Calcul impossible : vérifier les dépendances et paramètres")}
}
["eps","minpts","xi","cluster-size"].forEach(id=>$(id).oninput=()=>{clearTimeout(clusterTimer);clusterTimer=setTimeout(loadClusters,160)});
$("algorithm").onchange=()=>{modelControls();loadClusters()};
function applyExperiment(r){
 $("algorithm").value=r.algorithm;$("minpts").value=r.min_samples;
 if(r.eps_km!=null)$("eps").value=r.eps_km;if(r.xi!=null)$("xi").value=r.xi;if(r.min_cluster_size!=null)$("cluster-size").value=r.min_cluster_size;loadClusters();
}
function renderExperiments(rows){
 const cont=$("experiment-result");clear(cont);cont.classList.remove("empty");
 const note=el("p","experiment-note",rows.length+" configurations · comparez silhouette et couverture groupée. Les lignes « compromis » ne sont dominées par aucune autre configuration sur ces deux métriques (valeurs affichées).");
 cont.append(note);
 const wrap=el("div","table-scroll"),t=el("table"),head=el("thead"),hr=el("tr");
 ["Modèle","Rayon km / xi / taille","Min. pts","Clusters","Isolés","Bruit %","Groupés %","Silhouette","Compromis","Carte"].forEach(k=>hr.append(el("th","",k)));head.append(hr);const body=el("tbody");
 rows.forEach(r=>{const row=el("tr");if(r.pareto)row.className="pareto-row";
 const param=r.algorithm==="dbscan"?r.eps_km+" km":r.algorithm==="optics"?"xi "+r.xi+" / taille "+r.min_cluster_size:"taille "+r.min_cluster_size;
 [r.algorithm.toUpperCase(),param,r.min_samples,r.clusters,r.noise,pct(r.noise_pct),pct(r.clustered_pct),r.silhouette===null?"n.d.":r.silhouette,r.pareto?"Oui":"—"].forEach(v=>row.append(el("td","",v)));
 const td=el("td"),b=el("button","btn secondary","Afficher");b.onclick=()=>applyExperiment(r);td.append(b);row.append(td);body.append(row)});
 t.append(head,body);wrap.append(t);cont.append(wrap);$("export-experiments").classList.remove("hidden");
}
async function compare(algorithm){
 const buttons=[$("experiments"),$("all-experiments")];buttons.forEach(b=>b.disabled=true);
 $("experiment-result").textContent="Calcul en cours…";$("export-experiments").classList.add("hidden");
 try{experimentRows=await api("/api/experiments?algorithm="+algorithm);renderExperiments(experimentRows)}catch(e){$("experiment-result").textContent="Comparaison indisponible.";showToast("Comparaison indisponible")}finally{buttons[0].disabled=false;buttons[1].disabled=!modelAvailability.optics&&!modelAvailability.hdbscan}
}
$("experiments").onclick=()=>compare($("algorithm").value);$("all-experiments").onclick=()=>compare("all");
$("export-experiments").onclick=()=>{
 const fields=["algorithm","eps_km","xi","min_cluster_size","min_samples","clusters","total","noise","clustered","noise_pct","clustered_pct","silhouette","silhouette_n","pareto","geolocated_observations","dataset_records","gps_coverage_pct","runtime_ms"];
 const csv=[fields.join(","),...experimentRows.map(r=>fields.map(k=>r[k]??"").join(","))].join("\n");
 const url=URL.createObjectURL(new Blob([csv],{type:"text/csv;charset=utf-8"})),a=el("a");a.href=url;a.download="atlasgeo_experiments.csv";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
let queueRows=[];
const statusLabel={pending:"À traiter",candidate:"Candidat à vérifier",approved_source_match:"Documentée",rejected:"Rejetée"};
function renderGeocode(){
 const q=$("geocode-search").value.toLocaleLowerCase("fr"),status=$("geocode-status").value;
 const rows=queueRows.filter(r=>(!status||r.geocode_review_status===status)&&[r.company_name,r.city_normalized,r.address_reported].join(" ").toLocaleLowerCase("fr").includes(q));
 $("geocode-count").textContent=rows.length+" / "+queueRows.length+" adresses";const body=$("geocode-rows");clear(body);
 rows.forEach(r=>{const tr=el("tr"),name=el("td"),address=el("td","queue-address",r.address_reported),st=el("td"),evidence=el("td");
 name.append(el("strong","",r.company_name),el("small","",r.city_normalized));address.title=r.address_reported;
 st.append(el("span","tag "+(r.geocode_review_status==="approved_source_match"?"":"amber"),statusLabel[r.geocode_review_status]||r.geocode_review_status));
 evidence.append(link(r.source_url,"Adresse source"));if(r.geocode_evidence_url){evidence.append(el("small"),link(r.geocode_evidence_url,"Preuve GPS"));evidence.title=r.geocode_review_note||""}
 tr.append(name,address,st,el("td","",r.latitude&&r.longitude?r.latitude+", "+r.longitude:"—"),evidence);body.append(tr)});
}
async function loadGeocode(){
 try{const d=await api("/api/geocoding");queueRows=d.items;clear($("geocode-kpis"));[["Adresses",d.stats.total,"File documentée","⌖"],["Correspondances",d.stats.approved,"Acceptées pour le modèle","✓"],["Candidats",d.stats.candidate,"Non intégrés","◇"],["À traiter",d.stats.pending,"Sans preuve GPS","▤"]].forEach(x=>$("geocode-kpis").append(kpi(...x)));renderGeocode()}catch(e){showToast("File de géocodage indisponible")}
}
$("geocode-search").oninput=renderGeocode;$("geocode-status").onchange=renderGeocode;$("export-queue").onclick=()=>location.href="/api/geocoding/export";
async function loadReview(){try{const rows=await api("/api/review"),done=rows.filter(r=>r.decision!=="pending").length;$("review-progress").textContent=done+" / "+rows.length+" examinées";$("navcount").textContent=rows.length-done;const list=$("review-list");clear(list);const selected=$("review-state").value;const filtered=rows.filter(r=>!selected||r.decision===selected);if(!filtered.length)list.append(el("div","empty","Aucune paire dans cette catégorie."));
 filtered.forEach(r=>{const card=el("div","review-card"),header=el("div","reviewhead");header.append(el("span","tag amber","Similarité "+Math.round(+r.name_similarity*100)+" %"),el("span","muted",{"same_reported_city":"Même ville déclarée","same_ADM2":"Même zone administrative","directory_city_name_overlaps_ADM2":"Ville et zone correspondantes","different_reported_cities":"Villes différentes","location_not_comparable":"Lieu à vérifier"}[r.geography_evidence]||r.geography_evidence));const compare=el("div","compare");["a","b"].forEach(s=>{const pane=el("div");pane.append(el("h3","",r["company_name_"+s]||"Sans nom"),el("p","",r["city_"+s]||r["admin_area_"+s]||"Localisation non renseignée"),sourceTag(r["source_"+s]),el("p",""));pane.lastChild.append(link(r["source_url_"+s],"Consulter la fiche ↗"));compare.append(pane)});const acts=el("div","review-actions");[["different_entity","Entités différentes"],["pending","À examiner"],["same_entity","Même entité"]].forEach(([value,txt])=>{const b=el("button","btn "+(value==="same_entity"?"primary":"secondary")+(r.decision===value?" selected":""),txt);b.onclick=async()=>{b.disabled=true;try{await api("/api/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pair_id:r.pair_id,decision:value})});showToast("Décision enregistrée");await loadReview();await loadOverview()}catch(e){showToast("Impossible d'enregistrer");b.disabled=false}};acts.append(b)});card.append(header,compare,acts);list.append(card)})}catch(e){showToast("Impossible de charger les paires")}}
$("review-state").onchange=loadReview;
Promise.all([loadOverview(),loadClusters(),initModels()]).catch(()=>showToast("Données indisponibles"));
