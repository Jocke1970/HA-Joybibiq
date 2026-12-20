/* Joybibiq premium card – no external dependencies. */
const labels = {
 en: {probe:"Temperature",target:"Target",remaining:"To target (Δ)",history:"Temperature graph",diagnostics:"Diagnostics",connected:"Connected",offline:"Disconnected",unknown:"Unknown",waiting:"Waiting for measurements",loading:"Loading history…",error:"Recorder history unavailable; showing live data",empty:"No recorded history; showing live data if available",rssi:"Signal",invalid:"Invalid frames",valid:"Valid frames",attempts:"Connection attempts",sessions:"Sessions",rawProbe:"Probe raw byte",rawBase:"Dock raw byte",sound:"Sound",baseBattery:"Dock battery",probeBattery:"Probe battery",battery:{full:"Full",half:"Half",low:"Low",alarm:"Alarm"}},
 sv: {probe:"Temperatur",target:"Måltemperatur",remaining:"Δ till mål",history:"Temperaturgraf",diagnostics:"Diagnostik",connected:"Ansluten",offline:"Frånkopplad",unknown:"Okänd",waiting:"Inväntar mätvärden",loading:"Hämtar historik…",error:"Recorder-historik saknas; visar livedata",empty:"Ingen sparad historik; visar eventuell livedata",rssi:"Signalstyrka",invalid:"Felaktiga paket",valid:"Giltiga paket",attempts:"Anslutningsförsök",sessions:"Sessioner",rawProbe:"Probens råvärde",rawBase:"Dockans råvärde",sound:"Ljud",baseBattery:"Dockans batteri",probeBattery:"Probens batteri",battery:{full:"Full",half:"Medel",low:"Låg",alarm:"Kritisk"}}
};
const esc = v => String(v ?? "—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const numeric = s => s && !["unknown","unavailable",""].includes(s.state) && Number.isFinite(Number(s.state)) ? Number(s.state) : null;
const periods = [1,2,6,12,24];
function targetClass(delta, unit){
 if(delta===null)return "";
 const c=unit==="°F"?delta*5/9:delta;
 return c<0?"above":c===0?"reached":c<2?"near fast":c<=5?"near slow":"";
}
const point = s => ({t:Date.parse(s?.last_changed || s?.last_updated),v:numeric(s)});
function mergePoints(history, live, start, end){
 const byTime=new Map();
 for(const p of [...history,...live]) if(Number.isFinite(p.t)&&p.t<=end)byTime.set(p.t,p);
 const sorted=[...byTime.values()].sort((a,b)=>a.t-b.t);
 const first=sorted.findIndex(p=>p.t>=start);
 if(first===-1)return sorted.length?[{...sorted.at(-1),t:start}]:[];
 const tail=sorted.slice(first);
 if(first>0&&tail[0].t>start)tail.unshift({...sorted[first-1],t:start});
 return tail;
}
function stepPath(points,x,y,end){
 // Recorder stores state changes, not periodic readings. Do not treat
 // unchanged values as missing; explicit unavailable states break the line.
 let path="",previous=null;
 for(const p of points){
  if(previous!==null)path+="H"+x(p.t).toFixed(1)+" ";
  if(p.v===null){previous=null;continue;}
  path+=(previous===null?"M"+x(p.t).toFixed(1)+","+y(p.v).toFixed(1):"V"+y(p.v).toFixed(1))+" ";
  previous=p.v;
 }
 if(previous!==null)path+="H"+x(end).toFixed(1);
 return path;
}
class JoybibiqCard extends HTMLElement {
 constructor(){super();this.attachShadow({mode:"open"});this.history=[];this.live=[];this.expanded="";this.hours=2;this.request=0;this.loading=false;this.lastFetch=0;}
 setConfig(config){
  if(!config.probe || !config.target || !config.connected) throw Error("Configure probe, target and connected entity IDs");
  this.request++;this.config={...config};this.history=[];this.live=[];this.expanded="";this.hours=periods.includes(config.history_hours)?config.history_hours:2;this.lastFetch=0;this.loading=false;this.historyStatus="";this.wasConnected=false;this.unit=null;this.render();
 }
 set hass(hass){
  this._hass=hass;
  if(!this.config)return;
  const connected=this.state("connected")?.state==="on";
  const s=this.state("probe"), unit=s?.attributes?.unit_of_measurement;
  if(unit&&this.unit&&unit!==this.unit){this.history=[];this.live=[];this.lastFetch=0;this.request++;this.loading=false;}
  if(unit)this.unit=unit;
  const p=point(s);
  // An unavailable or disconnected probe must not extend a stale temperature.
  if(!connected || !s){p.v=null;p.t=Date.parse(this.state("connected")?.last_changed)||Date.now();}
  const previous=this.live.at(-1);
  if(Number.isFinite(p.t)&&(!previous||previous.t!==p.t||previous.v!==p.v)){
   this.live.push(p);
   this.live=mergePoints([],this.live,Date.now()-86400000,Date.now());
  }
  if(!connected&&this.wasConnected){this.expanded="";this.request++;this.loading=false;this.lastFetch=0;}
  this.wasConnected=connected;
  if(connected&&this.expanded==="history"&&!this.loading&&Date.now()-this.lastFetch>300000)this.fetchHistory();
  this.render();
 }
 disconnectedCallback(){this.request++;this.loading=false;this.lastFetch=0;}
 getCardSize(){return 2;}
 getGridOptions(){return {columns:12,min_columns:6,rows:"auto"};}
 state(key){return this._hass?.states[this.config?.[key]];}
 async fetchHistory(){
  if(!this._hass||!this.config)return;
  const id=++this.request, end=Date.now(), start=end-this.hours*3600000;
  this.loading=true;this.lastFetch=end;this.historyStatus="";this.render();
  try{
   const query="history/period/"+encodeURIComponent(new Date(start).toISOString())+"?filter_entity_id="+encodeURIComponent(this.config.probe)+"&end_time="+encodeURIComponent(new Date(end).toISOString())+"&no_attributes&significant_changes_only=0";
   const response=await this._hass.callApi("GET",query);
   if(id!==this.request)return;
   if(!Array.isArray(response)||response.some(r=>!Array.isArray(r)))throw Error("Invalid history");
   this.history=(response[0]||[]).map(point).filter(p=>Number.isFinite(p.t));
   this.historyStatus=this.history.length?"":"empty";
  }catch(e){if(id!==this.request)return;this.historyStatus="error";}
  finally{if(id===this.request){this.loading=false;this.render();}}
 }
 toggle(section){
  this.expanded=this.expanded===section?"":section;
  if(this.expanded==="history"&&!this.loading)this.fetchHistory();
  else this.render();
 }
 graph(target,unit,l){
  const end=Date.now(),start=end-this.hours*3600000;
  const points=mergePoints(this.history,this.live,start,end);
  const vals=points.filter(p=>p.v!==null).map(p=>p.v);
  if(!vals.length)return "";
  if(target!==null)vals.push(target);
  let min=Infinity,max=-Infinity;for(const v of vals){min=Math.min(min,v);max=Math.max(max,v);}
  const lo=min-2,hi=max+2;
  const x=t=>42+Math.max(0,Math.min(1,(t-start)/(end-start)))*266;
  const y=v=>100-(v-lo)/(hi-lo)*84;
  const format=t=>new Date(t).toLocaleTimeString(this._hass.language,{hour:"2-digit",minute:"2-digit"});
  const ticks=[lo,(lo+hi)/2,hi].map(v=>'<text x="37" y="'+(y(v)+3)+'" text-anchor="end">'+esc(Math.round(v*10)/10)+'</text>').join("");
  return '<svg viewBox="0 0 320 122" role="img" aria-label="'+esc(l.history+" "+unit)+'"><g class="axis">'+ticks+'<text x="42" y="115">'+esc(format(start))+'</text><text x="308" y="115" text-anchor="end">'+esc(format(end))+'</text></g><path d="M42 16H308 M42 58H308 M42 100H308" stroke="var(--divider-color)" fill="none"/>'+(target===null?"":'<path d="M42 '+y(target)+'H308" stroke="var(--secondary-text-color)" stroke-dasharray="5 4"/>')+'<path d="'+stepPath(points,x,y,end)+'" stroke="var(--joy-accent)" stroke-width="2" fill="none" stroke-linecap="round"/></svg>';
 }
 render(){
  if(!this.config||!this._hass)return;
  const l=labels[(this._hass.language||"en").startsWith("sv")?"sv":"en"];
  const status=this.state("connected")?.state, connected=status==="on", statusLabel=connected?l.connected:status==="off"?l.offline:l.unknown;
  const p=this.state("probe"),t=this.state("target"),pv=connected?numeric(p):null,tv=connected?numeric(t):null,unit=p?.attributes?.unit_of_measurement||"°C";
  const same=unit===(t?.attributes?.unit_of_measurement||unit);
  const delta=pv!==null&&tv!==null&&same?Math.round((tv-pv)*10)/10:null;
  const progress=pv!==null&&tv!==null&&same&&tv>0?Math.max(0,Math.min(100,pv/tv*100)):null;
  const alarmClass=targetClass(delta,unit);
  const targetControl=connected&&numeric(this.state("target_control"))!==null;
  const soundControl=connected&&["on","off"].includes(this.state("sound_control")?.state);
  const graph=connected&&this.expanded==="history"?this.graph(same?tv:null,unit,l):"";
  const diagnostics=[["base_battery_status",l.baseBattery],["probe_battery_status",l.probeBattery],["rssi",l.rssi],["invalid_frames",l.invalid],["valid_frames",l.valid],["connection_attempts",l.attempts],["sessions",l.sessions],["probe_raw_5",l.rawProbe],["base_raw_6",l.rawBase]].filter(([k])=>this.config[k]).map(([k,name])=>'<div class="tile"><small>'+esc(name)+'</small><b>'+esc(l.battery[this.state(k)?.state]||this.state(k)?.state)+' '+esc(this.state(k)?.attributes?.unit_of_measurement||"")+'</b></div>').join("");
  const value=(v,u)=>v===null?"—":esc(v)+'<span class="unit"> '+esc(u)+'</span>';
  const targetValue='<span class="value target '+alarmClass+'">'+value(tv,t?.attributes?.unit_of_measurement||unit)+'</span>';
  const expand=(key,icon,name)=>'<button class="expander" data-section="'+key+'" aria-expanded="'+(this.expanded===key)+'"><ha-icon icon="'+icon+'"></ha-icon><span>'+esc(name)+'</span><ha-icon class="chevron" icon="mdi:chevron-'+(this.expanded===key?"up":"down")+'"></ha-icon></button>';
  this.shadowRoot.innerHTML=`<style>
  :host{--joy-accent:#e69b45;display:block}ha-card{padding:14px;overflow:hidden}.head{display:flex;align-items:center;gap:6px;font-weight:600;min-width:0}.name{font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0;flex:0 1 auto}.metrics{margin-left:auto;display:flex;align-items:center;justify-content:space-evenly;gap:8px;flex:1;min-width:0}.metric{display:inline-flex;align-items:center;white-space:nowrap}.metric-button{padding:0;border:0;background:none;color:inherit;cursor:pointer;font:inherit}.target.near{color:var(--joy-accent)}.target.near.slow{animation:joy-pulse 1.8s ease-in-out infinite}.target.near.fast{animation:joy-pulse .9s ease-in-out infinite}.target.reached{color:var(--success-color,#43a047)}.target.above{color:var(--error-color,#db4437)}@keyframes joy-pulse{0%,100%{opacity:1}50%{opacity:.42}}@media(prefers-reduced-motion:reduce){.target.near.slow,.target.near.fast{animation:none}}.brand-icon{width:26px;height:26px;object-fit:contain;border-radius:5px;flex-shrink:0}.brand-fallback{color:var(--joy-accent)}.brand-fallback[hidden]{display:none}.status{flex-shrink:0;color:${connected?"var(--success-color,#43a047)":"var(--disabled-text-color)"};display:flex;align-items:center}.value{font-size:clamp(15px,4vw,23px);font-weight:650;line-height:1.35;font-variant-numeric:tabular-nums;white-space:nowrap}.probe{color:var(--joy-accent)}.delta{color:var(--secondary-text-color);font-size:clamp(13px,3vw,18px)}.unit{font-size:10px;font-weight:400}.track{height:4px;background:var(--divider-color);border-radius:8px;overflow:hidden;margin-top:10px}.track span{display:block;height:100%;background:var(--joy-accent)}small{display:block;color:var(--secondary-text-color);font-size:11px}.buttons,.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}.expander,.period{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:none;cursor:pointer;border-radius:8px;padding:8px}.expander{display:flex;align-items:center;gap:4px;min-width:0;font-size:12px;text-align:left}.expander span{flex:1;overflow-wrap:anywhere}.expander ha-icon{--mdc-icon-size:16px;color:var(--secondary-text-color);flex-shrink:0}.expander[aria-expanded=true],.period[aria-pressed=true]{color:var(--joy-accent);outline:1px solid var(--joy-accent)}.tile{background:var(--secondary-background-color);border-radius:8px;padding:8px;min-width:0}.tile b{display:block;margin-top:3px;overflow-wrap:anywhere}.periods{display:flex;gap:5px;margin-top:12px;flex-wrap:wrap}.period{flex:1;font-size:12px;padding:5px}.notice{margin-top:8px}svg{width:100%;display:block;margin-top:6px}.axis{fill:var(--secondary-text-color);font-size:8px}
  </style><ha-card><div class="head"><img class="brand-icon" src="/joybibiq/icon.png" alt=""><ha-icon class="brand-fallback" icon="mdi:thermometer" hidden></ha-icon><span class="name" title="${esc(this.config.title||"Joybibiq")}">${esc(this.config.title||"Joybibiq")}</span><div class="metrics"><span class="metric value probe" title="${l.probe}">${value(pv,unit)}</span><span class="metric value delta" title="${l.remaining}">Δ${value(delta,unit)}</span>${targetControl?'<button class="metric metric-button" data-control="target_control" title="'+l.target+'">'+targetValue+'</button>':'<span class="metric" title="'+l.target+'">'+targetValue+'</span>'}</div><span class="status" title="${esc(statusLabel)}" aria-label="${esc(statusLabel)}"><ha-icon icon="mdi:bluetooth${connected?"":"-off"}"></ha-icon></span></div>
  ${connected?(progress===null?"":'<div class="track" role="progressbar" aria-label="Temperature relative to target" aria-valuenow="'+Math.round(progress)+'"><span style="width:'+progress+'%"></span></div>')+'<div class="buttons">'+expand("history","mdi:chart-line",l.history)+expand("diagnostics","mdi:information-outline",l.diagnostics)+'</div>':""}
  ${connected&&this.expanded==="history"?'<div class="periods">'+periods.map(h=>'<button class="period" data-hours="'+h+'" aria-pressed="'+(h===this.hours)+'">'+h+' h</button>').join("")+'</div>'+(this.loading?'<small class="notice">'+l.loading+'</small>':this.historyStatus?'<small class="notice">'+l[this.historyStatus]+'</small>':"")+(graph||'<small class="notice">'+l.waiting+'</small>'):""}
  ${connected&&this.expanded==="diagnostics"?'<div class="grid">'+(diagnostics+(soundControl?'<button class="expander" data-control="sound_control"><ha-icon icon="mdi:volume-high"></ha-icon><span>'+l.sound+': '+esc(this.state("sound_control").state)+'</span></button>':"")||'<small>'+esc(l.waiting)+'</small>')+'</div>':""}</ha-card>`;
  for(const button of this.shadowRoot.querySelectorAll("[data-section]"))button.onclick=()=>this.toggle(button.dataset.section);
  for(const button of this.shadowRoot.querySelectorAll("[data-hours]"))button.onclick=()=>{const hours=Number(button.dataset.hours);if(hours===this.hours)return;this.hours=hours;this.history=[];this.fetchHistory();};
  for(const button of this.shadowRoot.querySelectorAll("[data-control]"))button.onclick=()=>this.dispatchEvent(new CustomEvent("hass-more-info",{detail:{entityId:this.config[button.dataset.control]},bubbles:true,composed:true}));
  const brand=this.shadowRoot.querySelector(".brand-icon"),fallback=this.shadowRoot.querySelector(".brand-fallback");
  const showFallback=()=>{brand.hidden=true;brand.style.display="none";fallback.hidden=false;};
  brand.addEventListener("error",showFallback,{once:true});
  if(brand.complete&&brand.naturalWidth===0)showFallback();
 }
}
if(!customElements.get("joybibiq-card"))customElements.define("joybibiq-card",JoybibiqCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="joybibiq-card"))window.customCards.push({type:"joybibiq-card",name:"Joybibiq Premium",description:"Compact Bluetooth thermometer dashboard"});
