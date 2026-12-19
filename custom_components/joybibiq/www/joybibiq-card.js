/* Joybibiq premium card – no external dependencies. */
const labels = {
 en: {probe:"Probe temperature",target:"Target",history:"Temperature history",diagnostics:"Diagnostics",connected:"Connected",offline:"Disconnected",unknown:"Unknown",waiting:"Waiting for measurements",remaining:"To target",rssi:"Signal",invalid:"Invalid frames",valid:"Valid frames",attempts:"Connection attempts",sessions:"Sessions",rawProbe:"Probe raw byte",rawBase:"Base raw byte"},
 sv: {probe:"Kärntemperatur",target:"Måltemperatur",history:"Temperaturhistorik",diagnostics:"Diagnostik",connected:"Ansluten",offline:"Frånkopplad",unknown:"Okänd",waiting:"Inväntar mätvärden",remaining:"Kvar till mål",rssi:"Signalstyrka",invalid:"Felaktiga paket",valid:"Giltiga paket",attempts:"Anslutningsförsök",sessions:"Sessioner",rawProbe:"Probens råvärde",rawBase:"Basens råvärde"}
};
const esc = v => String(v ?? "—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const numeric = s => s && !["unknown","unavailable",""].includes(s.state) && Number.isFinite(Number(s.state)) ? Number(s.state) : null;
class JoybibiqCard extends HTMLElement {
 constructor(){super();this.attachShadow({mode:"open"});this.samples=[];this.open={};}
 setConfig(config){
  if(!config.probe || !config.target || !config.connected) throw Error("Configure probe, target and connected entity IDs");
  this.config={...config};this.samples=[];this.lastSample=null;this.render();
 }
 set hass(hass){
  this._hass=hass;
  if(!this.config)return;
  const s=hass.states[this.config.probe], v=numeric(s);
  if(s && s.last_updated!==this.lastSample){
   this.lastSample=s.last_updated;
   const t=Date.parse(s.last_updated);
   if(Number.isFinite(t))this.samples.push({t,v});
  }
  this.samples=this.samples.filter(p=>p.t>=Date.now()-7200000).slice(-1800);
  this.render();
 }
 getCardSize(){return 3;}
 getGridOptions(){return {columns:12,min_columns:6,rows:"auto"};}
 state(key){return this._hass?.states[this.config?.[key]];}
 graph(target){
  const points=this.samples.filter(p=>p.v!==null);
  if(points.length<2)return "";
  const vals=points.map(p=>p.v);if(target!==null)vals.push(target);
  const lo=Math.min(...vals)-2,hi=Math.max(...vals)+2;
  const end=Date.now(),start=end-7200000;
  const x=t=>12+Math.max(0,Math.min(1,(t-start)/(end-start)))*296;
  const y=v=>100-(v-lo)/(hi-lo)*84;
  let path="",prev=null;
  for(const p of this.samples){if(p.v===null){prev=null;continue;}path+=(prev===null||p.t-prev>30000?"M":"L")+x(p.t).toFixed(1)+","+y(p.v).toFixed(1)+" ";prev=p.t;}
  return '<svg viewBox="0 0 320 116" role="img" aria-label="Temperature history"><path d="M12 16H308 M12 58H308 M12 100H308" stroke="var(--divider-color)" fill="none"/>'+(target===null?"":'<path d="M12 '+y(target)+'H308" stroke="var(--secondary-text-color)" stroke-dasharray="5 4"/>')+'<path d="'+path+'" stroke="var(--joy-accent)" stroke-width="2.5" fill="none" stroke-linecap="round"/></svg>';
 }
 render(){
  if(!this.config||!this._hass)return;
  const l=labels[(this._hass.language||"en").startsWith("sv")?"sv":"en"];
  const p=this.state("probe"),t=this.state("target"),pv=numeric(p),tv=numeric(t),unit=p?.attributes?.unit_of_measurement||"°C";
  const same=unit===(t?.attributes?.unit_of_measurement||unit);
  const status=this.state("connected")?.state, color=status==="on"?"var(--success-color,#43a047)":status==="off"?"var(--error-color,#db4437)":"var(--disabled-text-color)";
  const delta=pv!==null&&tv!==null&&same?Math.max(0,tv-pv):null;
  const graph=this.graph(same?tv:null);
  const progress=pv!==null&&tv!==null&&same&&tv>0?Math.max(0,Math.min(100,pv/tv*100)):null;
  const diagnostics=[["rssi",l.rssi],["invalid_frames",l.invalid],["valid_frames",l.valid],["connection_attempts",l.attempts],["sessions",l.sessions],["probe_raw_5",l.rawProbe],["base_raw_6",l.rawBase]].filter(([k])=>this.config[k]).map(([k,name])=>'<div class="tile"><small>'+esc(name)+'</small><b>'+esc(this.state(k)?.state)+' '+esc(this.state(k)?.attributes?.unit_of_measurement||"")+'</b></div>').join("");
  for(const d of this.shadowRoot.querySelectorAll("details"))this.open[d.dataset.key]=d.open;
  this.shadowRoot.innerHTML=`<style>
  :host{--joy-accent:#e69b45;display:block}ha-card{padding:16px;overflow:hidden}.head{display:flex;align-items:center;gap:10px;font-weight:600}.head ha-icon{color:var(--joy-accent)}.brand-icon{width:30px;height:30px;object-fit:contain;border-radius:6px;flex-shrink:0}.brand-fallback[hidden]{display:none}.status{margin-left:auto;color:${color};display:flex;align-items:center;gap:5px;font-size:12px}.status ha-icon{color:inherit}.grid{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}.tile{background:var(--secondary-background-color);border-radius:12px;padding:12px;min-width:0}small{display:block;color:var(--secondary-text-color);font-size:12px}.value{font-size:clamp(24px,5vw,36px);font-weight:650;line-height:1.3;font-variant-numeric:tabular-nums}.probe{color:var(--joy-accent)}.unit{font-size:13px;font-weight:400}.track{height:5px;background:var(--divider-color);border-radius:8px;overflow:hidden;margin-top:8px}.track span{display:block;height:100%;background:var(--joy-accent)}.remaining{font-size:12px;color:var(--secondary-text-color);margin:12px 0 4px}details{border-top:1px solid var(--divider-color);margin-top:12px;padding-top:10px}summary{cursor:pointer;font-weight:500;list-style:none;display:flex;justify-content:space-between}summary:after{content:"⌄"}details[open] summary:after{content:"⌃"}svg{width:100%;display:block;margin-top:8px}.tile b{display:block;margin-top:4px;overflow-wrap:anywhere}
  </style><ha-card><div class="head"><img class="brand-icon" src="/joybibiq/icon.png" alt=""><ha-icon class="brand-fallback" icon="mdi:thermometer" hidden></ha-icon>${esc(this.config.title||"Joybibiq")}<span class="status"><ha-icon icon="mdi:bluetooth"></ha-icon>${esc(status==="on"?l.connected:status==="off"?l.offline:l.unknown)}</span></div>
  <div class="grid"><div class="tile"><small>${l.probe}</small><div class="value probe">${pv===null?"—":esc(pv)} <span class="unit">${esc(unit)}</span></div></div><div class="tile"><small>${l.target}</small><div class="value">${tv===null?"—":esc(tv)} <span class="unit">${esc(t?.attributes?.unit_of_measurement||unit)}</span></div></div></div>
  ${delta===null?"":'<div class="remaining">'+l.remaining+': '+esc(Math.round(delta*10)/10)+' '+esc(unit)+'</div>'}
  ${progress===null?"":'<div class="track" role="progressbar" aria-label="Temperature relative to target" aria-valuenow="'+Math.round(progress)+'"><span style="width:'+progress+'%"></span></div>'}
  <details data-key="history" ${this.open.history?"open":""}><summary>${l.history}</summary>${graph||'<small>'+l.waiting+'</small>'}</details>
  ${diagnostics?'<details data-key="diagnostics" '+(this.open.diagnostics?"open":"")+'><summary>'+l.diagnostics+'</summary><div class="grid">'+diagnostics+'</div></details>':""}</ha-card>`;
  const brand=this.shadowRoot.querySelector(".brand-icon");
  const fallback=this.shadowRoot.querySelector(".brand-fallback");
  const showFallback=()=>{brand.hidden=true;brand.style.display="none";fallback.hidden=false;};
  brand.addEventListener("error",showFallback,{once:true});
  if(brand.complete&&brand.naturalWidth===0)showFallback();
 }
}
if(!customElements.get("joybibiq-card"))customElements.define("joybibiq-card",JoybibiqCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="joybibiq-card"))window.customCards.push({type:"joybibiq-card",name:"Joybibiq Premium",description:"Compact Bluetooth thermometer dashboard"});

