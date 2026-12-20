/* Joybibiq premium card – no external dependencies. */
const labels = {
 en: {probe:"Temperature",target:"Target",remaining:"To target (Δ)",history:"Temperature",diagnostics:"Diagnostics",connected:"Connected",offline:"Disconnected",unknown:"Unknown",waiting:"Waiting for measurements",loading:"Loading history…",error:"Recorder history unavailable; showing live data",empty:"No recorded history; showing live data if available",rssi:"Signal",invalid:"Invalid frames",valid:"Valid frames",attempts:"Connection attempts",sessions:"Sessions",rawProbe:"Probe raw byte",rawBase:"Dock raw byte",sound:"Sound",soundOn:"Sound on",soundOff:"Sound off",presets:"Quick presets",controlsUnavailable:"Enable the target number to adjust here",writeError:"Command not confirmed",rest:"Whole cuts: rest for at least 3 min after reaching the target.",decrease:"Decrease target",increase:"Increase target",baseBattery:"Dock battery",probeBattery:"Probe battery",battery:{full:"Full",half:"Half",low:"Low",alarm:"Alarm"}},
 sv: {probe:"Temperatur",target:"Måltemperatur",remaining:"Δ till mål",history:"Temperatur",diagnostics:"Diagnostik",connected:"Ansluten",offline:"Frånkopplad",unknown:"Okänd",waiting:"Inväntar mätvärden",loading:"Hämtar historik…",error:"Recorder-historik saknas; visar livedata",empty:"Ingen sparad historik; visar eventuell livedata",rssi:"Signalstyrka",invalid:"Felaktiga paket",valid:"Giltiga paket",attempts:"Anslutningsförsök",sessions:"Sessioner",rawProbe:"Probens råvärde",rawBase:"Dockans råvärde",sound:"Ljud",soundOn:"Ljud på",soundOff:"Ljud av",presets:"Snabbval",controlsUnavailable:"Aktivera styrentiteten för måltemperatur",writeError:"Kommandot bekräftades inte",rest:"Hela köttbitar: låt vila minst 3 min när måltemperaturen uppnåtts.",decrease:"Sänk måltemperatur",increase:"Höj måltemperatur",baseBattery:"Dockans batteri",probeBattery:"Probens batteri",battery:{full:"Full",half:"Medel",low:"Låg",alarm:"Kritisk"}}
};
const esc = v => String(v ?? "—").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const numeric = s => s && !["unknown","unavailable",""].includes(s.state) && Number.isFinite(Number(s.state)) ? Number(s.state) : null;
const periods = [1,2,6,12,24];
// Temperature-only presets (not OEM food IDs). Whole-cut minimum includes rest.
const defaultPresets = [
 {sv:"Helt nöt/fläsk",en:"Whole beef/pork",icon:"mdi:food-steak",temperature:63,rest:true},
 {sv:"Nöt-/fläskfärs",en:"Ground beef/pork",icon:"mdi:hamburger",temperature:72},
 {sv:"Kyckling/fågel",en:"Poultry",icon:"mdi:food-drumstick",temperature:74},
 {sv:"Fisk",en:"Fish",icon:"mdi:fish",temperature:63}
];
const toC=(v,u)=>u==="°F"?(v-32)*5/9:v;
const fromC=(v,u)=>u==="°F"?Math.round((v*9/5+32)*10)/10:v;
function resolveControl(config,hass,registry,key){
 const target=key==="target_control",domain=target?"number":"switch",translation=target?"target_setting":"sound_setting";
 if(config[key])return typeof config[key]==="string"&&config[key].startsWith(domain+".")?config[key]:null;
 const source=registry[config.probe];
 if(!source || (source.platform||source.pl)!=="joybibiq")return null;
 const dev=source.device_id||source.di;
 if(!dev)return null;
 // Target control is probe 1 only: never attach it to a probe 2 card.
 if(target&&(source.translation_key||source.tk)!=="probe_temperature")return null;
 const candidates=Object.entries(registry).filter(([id,e])=>id.startsWith(domain+".")&&(e.device_id||e.di)===dev&&(e.platform||e.pl)==="joybibiq"&&(e.translation_key||e.tk)===translation&&!e.disabled_by&&hass.states[id]);
 return candidates.length===1?candidates[0][0]:null;
}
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
 constructor(){super();this.attachShadow({mode:"open"});this.history=[];this.live=[];this.expanded="";this.hours=2;this.request=0;this.loading=false;this.lastFetch=0;this.registry={};this.registryFetch=0;this.pending=false;this.controlGeneration=0;this.commandError="";this.selectedPreset=null;this.lastPresetTarget=null;}
 setConfig(config){
  if(!config.probe || !config.target || !config.connected) throw Error("Configure probe, target and connected entity IDs");
  if(config.presets!==undefined&&(!Array.isArray(config.presets)||config.presets.some(p=>!p||typeof p.name!=="string"||!p.name.trim()||typeof p.icon!=="string"||!/^mdi:[a-z0-9-]+$/.test(p.icon)||!Number.isInteger(p.temperature)||p.temperature<0||p.temperature>100)))throw Error("Presets require name, mdi icon and whole Celsius temperature (0–100)");
  this.controlGeneration++;this.selectedPreset=null;this.lastPresetTarget=null;this.pending=false;this.commandError="";this.registry={};this.registryFetch=0;this.request++;this.config={...config};this.history=[];this.live=[];this.expanded="";this.hours=periods.includes(config.history_hours)?config.history_hours:2;this.lastFetch=0;this.loading=false;this.historyStatus="";this.wasConnected=false;this.unit=null;this.render();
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
  if(!connected&&this.wasConnected){this.expanded="";this.request++;this.loading=false;this.lastFetch=0;this.commandError="";}
  this.wasConnected=connected;
  if(connected)this.discoverControls();
  const control=this.controlState("target_control"), raw=numeric(control);
  const target=connected&&raw!==null?Math.round(toC(raw,control.attributes?.unit_of_measurement)):null;
  if(target===null||(target!==this.lastPresetTarget&&this.selectedPreset!==null&&(this.config.presets??defaultPresets)[this.selectedPreset]?.temperature!==target))this.selectedPreset=null;
  this.lastPresetTarget=target;
  if(connected&&this.expanded==="history"&&!this.loading&&Date.now()-this.lastFetch>300000)this.fetchHistory();
  if(!connected||this.shadowRoot.activeElement?.id!=="manual-target")this.render();
 }
 disconnectedCallback(){this.request++;this.loading=false;this.lastFetch=0;}
 getCardSize(){return 2;}
 getGridOptions(){return {columns:12,min_columns:6,rows:"auto"};}
 state(key){return this._hass?.states[this.config?.[key]];}
 controlId(key){
  const combined={...this.registry};
  for(const [id,e] of Object.entries(this._hass.entities||{}))combined[id]={...combined[id],...e};
  return resolveControl(this.config,this._hass,combined,key);
 }
 controlState(key){return this._hass?.states[this.controlId(key)];}
 async discoverControls(){
  if(!this._hass.callWS||Date.now()-this.registryFetch<60000||(["target_control","sound_control"].every(k=>this.controlId(k))))return;
  this.registryFetch=Date.now();
  const generation=this.controlGeneration;
  try{
   const result=await this._hass.callWS({type:"config/entity_registry/list_for_display"});
   if(generation!==this.controlGeneration)return;
   this.registry=Object.fromEntries((result.entities||[]).map(e=>[e.ei,e]));
   if(this.shadowRoot.activeElement?.id!=="manual-target")this.render();
  }catch(e){/* Read-only fallback if registry metadata is not available. */}
 }
 async command(key,value,presetIndex=null){
  if(this.pending||this.state("connected")?.state!=="on")return;
  const id=this.controlId(key), current=this._hass.states[id];
  const target=key==="target_control";
  if(target){
   if(numeric(current)===null||!Number.isInteger(value)||value<0||value>100)return;
   if(presetIndex!==null&&(this.config.presets??defaultPresets)[presetIndex]?.temperature!==value)return;
   value=fromC(value,current.attributes?.unit_of_measurement);
   if(value===numeric(current)){
    this.selectedPreset=presetIndex;this.commandError="";this.render();return;
   }
  }else if(!["on","off"].includes(current?.state)||typeof value!=="boolean")return;
  const generation=this.controlGeneration;
  this.pending=true;this.commandError="";this.render();
  try{
   if(target){
    await this._hass.callService("number","set_value",{entity_id:id,value});
    if(generation===this.controlGeneration&&this.state("connected")?.state==="on"){
     const actual=numeric(this.controlState(key));
     // Service completion may precede the HA state event. Only render the
     // marker once the actual value matches; don't retain an unrelated choice.
     if(actual===value||actual===numeric(current))this.selectedPreset=presetIndex;
    }
   }
   else await this._hass.callService("switch",value?"turn_on":"turn_off",{entity_id:id});
  }catch(e){
   if(generation===this.controlGeneration)this.commandError=e?.message||"BLE error";
  }finally{
   if(generation===this.controlGeneration){this.pending=false;this.render();}
  }
 }
 openTemperature(){
  if(this.state("connected")?.state!=="on")return;
  this.expanded="history";
  if(!this.loading&&Date.now()-this.lastFetch>300000)this.fetchHistory();
  else this.render();
 }
 temperatureControls(l,locale){
  const control=this.controlState("target_control"),v=numeric(control),u=control?.attributes?.unit_of_measurement||"°C";
  if(v===null)return '<small class="notice">'+esc(l.controlsUnavailable)+'</small>';
  const c=Math.round(toC(v,u)),disabled=this.pending?" disabled":"";
  const list=this.config.presets??defaultPresets;
  const display=v=>fromC(v,u);
  const matches=list.map((p,i)=>p.temperature===c?i:-1).filter(i=>i!==-1);
  const selected=matches.includes(this.selectedPreset)?this.selectedPreset:matches.length===1?matches[0]:null;
  const presetButtons=list.map((p,i)=>{
   const name=p.name||p[locale];
   return '<button class="preset" data-target="'+p.temperature+'" data-preset="'+i+'" aria-pressed="'+(i===selected)+'" title="'+esc(name+(p.rest?" – "+l.rest:""))+'"'+disabled+'>'+(i===selected?'<ha-icon class="preset-check" icon="mdi:check-circle" aria-hidden="true"></ha-icon>':"")+'<ha-icon icon="'+esc(p.icon)+'"></ha-icon><b>'+esc(display(p.temperature))+'°</b><small>'+esc(name)+'</small></button>';
  }).join("");
  return '<section class="temp-controls"><div class="adjust"><b>'+l.target+'</b><button class="step" data-target="'+(c-1)+'" title="'+l.decrease+'"'+(c<=0?" disabled":disabled)+'><ha-icon icon="mdi:minus"></ha-icon></button><input id="manual-target" type="number" step="'+(u==="°F"?1.8:1)+'" min="'+display(0)+'" max="'+display(100)+'" value="'+esc(v)+'" aria-label="'+l.target+'"'+disabled+'><span class="unit">'+esc(u)+'</span><button class="step" data-target="'+(c+1)+'" title="'+l.increase+'"'+(c>=100?" disabled":disabled)+'><ha-icon icon="mdi:plus"></ha-icon></button></div>'+(presetButtons?'<small class="preset-label">'+l.presets+'</small><div class="presets">'+presetButtons+'</div>':"")+(list.some(p=>p.rest)?'<small class="rest-note">'+esc(l.rest)+'</small>':"")+'</section>';
 }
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
  const locale=(this._hass.language||"en").startsWith("sv")?"sv":"en",l=labels[locale];
  const status=this.state("connected")?.state, connected=status==="on", statusLabel=connected?l.connected:status==="off"?l.offline:l.unknown;
  const p=this.state("probe"),t=this.state("target"),pv=connected?numeric(p):null,tv=connected?numeric(t):null,unit=p?.attributes?.unit_of_measurement||"°C";
  const same=unit===(t?.attributes?.unit_of_measurement||unit);
  const delta=pv!==null&&tv!==null&&same?Math.round((tv-pv)*10)/10:null;
  const progress=pv!==null&&tv!==null&&same&&tv>0?Math.max(0,Math.min(100,pv/tv*100)):null;
  const alarmClass=targetClass(delta,unit);
  const sound=this.controlState("sound_control")?.state;
  const soundReady=connected&&["on","off"].includes(sound);
  const soundIcon=connected?'<button class="sound-button '+(sound==="on"?"sound-on":"")+'" title="'+esc(sound==="on"?l.soundOn:sound==="off"?l.soundOff:l.unknown)+'" aria-label="'+esc(sound==="on"?l.soundOn:sound==="off"?l.soundOff:l.sound)+'" data-sound'+(!soundReady||this.pending?" disabled":"")+'><ha-icon icon="mdi:volume-'+(sound==="on"?"high":"off")+'"></ha-icon></button>':"";
  const graph=connected&&this.expanded==="history"?this.graph(same?tv:null,unit,l):"";
  const diagnostics=[["base_battery_status",l.baseBattery],["probe_battery_status",l.probeBattery],["rssi",l.rssi],["invalid_frames",l.invalid],["valid_frames",l.valid],["connection_attempts",l.attempts],["sessions",l.sessions],["probe_raw_5",l.rawProbe],["base_raw_6",l.rawBase]].filter(([k])=>this.config[k]).map(([k,name])=>'<div class="tile"><small>'+esc(name)+'</small><b>'+esc(l.battery[this.state(k)?.state]||this.state(k)?.state)+' '+esc(this.state(k)?.attributes?.unit_of_measurement||"")+'</b></div>').join("");
  const value=(v,u)=>v===null?"—":esc(v)+'<span class="unit"> '+esc(u)+'</span>';
  const targetValue='<span class="value target '+alarmClass+'">'+value(tv,t?.attributes?.unit_of_measurement||unit)+'</span>';
  const expand=(key,icon,name)=>'<button class="expander" data-section="'+key+'" aria-expanded="'+(this.expanded===key)+'"><ha-icon icon="'+icon+'"></ha-icon><span>'+esc(name)+'</span><ha-icon class="chevron" icon="mdi:chevron-'+(this.expanded===key?"up":"down")+'"></ha-icon></button>';
  this.shadowRoot.innerHTML=`<style>
  :host{--joy-accent:#e69b45;display:block}ha-card{padding:14px;overflow:hidden}.head{display:flex;align-items:center;gap:4px;font-weight:600;min-width:0}.name{font-size:13px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0;flex:0 1 auto}.metrics{margin-left:auto;display:flex;align-items:center;justify-content:space-evenly;gap:4px;flex:1;min-width:0}.metric{display:inline-flex;align-items:center;white-space:nowrap}.metric-button{padding:0;border:0;background:none;color:inherit;cursor:pointer;font:inherit}.target.near{color:var(--joy-accent)}.target.near.slow{animation:joy-pulse 1.8s ease-in-out infinite}.target.near.fast{animation:joy-pulse .9s ease-in-out infinite}.target.reached{color:var(--success-color,#43a047)}.target.above{color:var(--error-color,#db4437)}@keyframes joy-pulse{0%,100%{opacity:1}50%{opacity:.42}}@media(prefers-reduced-motion:reduce){.target.near.slow,.target.near.fast{animation:none}}.brand-icon{width:26px;height:26px;object-fit:contain;border-radius:5px;flex-shrink:0}.brand-fallback{color:var(--joy-accent)}.brand-fallback[hidden]{display:none}.status{flex-shrink:0;color:${connected?"var(--success-color,#43a047)":"var(--disabled-text-color)"};display:flex;align-items:center}.value{font-size:clamp(15px,4vw,23px);font-weight:650;line-height:1.35;font-variant-numeric:tabular-nums;white-space:nowrap}.probe{color:var(--joy-accent)}.delta{color:var(--secondary-text-color);font-size:clamp(13px,3vw,18px)}.unit{font-size:10px;font-weight:400}.track{height:4px;background:var(--divider-color);border-radius:8px;overflow:hidden;margin-top:10px}.track span{display:block;height:100%;background:var(--joy-accent)}small{display:block;color:var(--secondary-text-color);font-size:11px}.buttons,.grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:8px;margin-top:12px}.expander,.period{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:none;cursor:pointer;border-radius:8px;padding:8px}.expander{display:flex;align-items:center;gap:4px;min-width:0;font-size:12px;text-align:left}.expander span{flex:1;overflow-wrap:anywhere}.expander ha-icon{--mdc-icon-size:16px;color:var(--secondary-text-color);flex-shrink:0}.expander[aria-expanded=true],.period[aria-pressed=true]{color:var(--joy-accent);outline:1px solid var(--joy-accent)}.tile{background:var(--secondary-background-color);border-radius:8px;padding:8px;min-width:0}.tile b{display:block;margin-top:3px;overflow-wrap:anywhere}.periods{display:flex;gap:5px;margin-top:12px;flex-wrap:wrap}.period{flex:1;font-size:12px;padding:5px}.notice{margin-top:8px}svg{width:100%;display:block;margin-top:6px}.axis{fill:var(--secondary-text-color);font-size:8px}.sound-button{flex-shrink:0;background:none;color:var(--secondary-text-color);border:0;padding:0;cursor:pointer;display:flex;align-items:center}.sound-button.sound-on{color:var(--primary-text-color)}.sound-button ha-icon,.status ha-icon{--mdc-icon-size:20px}.sound-button:disabled{opacity:.42;cursor:default}.temp-controls{border-top:1px solid var(--divider-color);padding-top:10px;margin-top:8px}.adjust{display:flex;align-items:center;gap:6px;flex-wrap:wrap;font-size:13px}.adjust b{margin-right:auto}.adjust input{width:3.6em;min-width:0;padding:6px 3px;text-align:center;border:1px solid var(--divider-color);border-radius:8px;background:var(--secondary-background-color);color:var(--primary-text-color);font:inherit;font-weight:650;appearance:textfield}.adjust input::-webkit-inner-spin-button{appearance:none}.step,.preset{font:inherit;color:var(--primary-text-color);background:var(--secondary-background-color);border:0;cursor:pointer;border-radius:8px;padding:7px}.step{display:flex;align-items:center;justify-content:center}.step ha-icon{--mdc-icon-size:18px}.presets{display:grid;grid-template-columns:repeat(auto-fit,minmax(65px,1fr));gap:6px}.preset{position:relative;display:flex;flex-direction:column;align-items:center;gap:3px;text-align:center;min-width:0}.preset b{font-size:18px}.preset small{font-size:10px;overflow-wrap:anywhere}.preset[aria-pressed=true]{background:var(--joy-accent);color:#24180b;outline:2px solid var(--joy-accent);outline-offset:-2px}.preset[aria-pressed=true] small{color:#24180b;font-weight:600}.preset-check{position:absolute;right:4px;top:4px;--mdc-icon-size:14px}.preset:disabled,.step:disabled{opacity:.5;cursor:default}.preset-label,.rest-note{margin-top:8px;margin-bottom:4px}.error{color:var(--error-color)}
  </style><ha-card><div class="head"><img class="brand-icon" src="/joybibiq/icon.png" alt=""><ha-icon class="brand-fallback" icon="mdi:thermometer" hidden></ha-icon><span class="name" title="${esc(this.config.title||"Joybibiq")}">${esc(this.config.title||"Joybibiq")}</span><div class="metrics"><span class="metric value probe" title="${l.probe}">${value(pv,unit)}</span><span class="metric value delta" title="${l.remaining}">Δ${value(delta,unit)}</span>${connected?'<button class="metric metric-button" data-open-temperature title="'+l.target+'">'+targetValue+'</button>':'<span class="metric" title="'+l.target+'">'+targetValue+'</span>'}</div>${soundIcon}<span class="status" title="${esc(statusLabel)}" aria-label="${esc(statusLabel)}"><ha-icon icon="mdi:bluetooth${connected?"":"-off"}"></ha-icon></span></div>
  ${connected?(progress===null?"":'<div class="track" role="progressbar" aria-label="Temperature relative to target" aria-valuenow="'+Math.round(progress)+'"><span style="width:'+progress+'%"></span></div>')+'<div class="buttons">'+expand("history","mdi:chart-line",l.history)+expand("diagnostics","mdi:information-outline",l.diagnostics)+'</div>':""}
  ${connected&&this.expanded==="history"?'<div class="periods">'+periods.map(h=>'<button class="period" data-hours="'+h+'" aria-pressed="'+(h===this.hours)+'">'+h+' h</button>').join("")+'</div>'+(this.loading?'<small class="notice">'+l.loading+'</small>':this.historyStatus?'<small class="notice">'+l[this.historyStatus]+'</small>':"")+(graph||'<small class="notice">'+l.waiting+'</small>')+this.temperatureControls(l,locale):""}
  ${connected&&this.expanded==="diagnostics"?'<div class="grid">'+(diagnostics||'<small>'+esc(l.waiting)+'</small>')+'</div>':""}${connected&&this.commandError?'<small class="notice error" role="alert">'+esc(l.writeError)+': '+esc(this.commandError)+'</small>':""}</ha-card>`;
  for(const button of this.shadowRoot.querySelectorAll("[data-section]"))button.onclick=()=>this.toggle(button.dataset.section);
  for(const button of this.shadowRoot.querySelectorAll("[data-hours]"))button.onclick=()=>{const hours=Number(button.dataset.hours);if(hours===this.hours)return;this.hours=hours;this.history=[];this.fetchHistory();};
  for(const button of this.shadowRoot.querySelectorAll("[data-open-temperature]"))button.onclick=()=>this.openTemperature();
  for(const button of this.shadowRoot.querySelectorAll("[data-sound]"))button.onclick=()=>this.command("sound_control",this.controlState("sound_control")?.state!=="on");
  for(const button of this.shadowRoot.querySelectorAll("[data-target]"))button.onclick=()=>this.command("target_control",Number(button.dataset.target),button.dataset.preset===undefined?null:Number(button.dataset.preset));
  const input=this.shadowRoot.querySelector("#manual-target");
  if(input&&input.id==="manual-target"){
   input.onchange=()=>{if(input.value.trim()===""||!input.validity.valid)return this.render();const c=Math.round(toC(Number(input.value),this.controlState("target_control")?.attributes?.unit_of_measurement));this.command("target_control",c);};
   input.onkeydown=e=>{if(e.key==="Enter")input.blur();};
   input.onblur=()=>{if(!this.pending)this.render();};
  }
  const brand=this.shadowRoot.querySelector(".brand-icon"),fallback=this.shadowRoot.querySelector(".brand-fallback");
  const showFallback=()=>{brand.hidden=true;brand.style.display="none";fallback.hidden=false;};
  brand.addEventListener("error",showFallback,{once:true});
  if(brand.complete&&brand.naturalWidth===0)showFallback();
 }
}
if(!customElements.get("joybibiq-card"))customElements.define("joybibiq-card",JoybibiqCard);
window.customCards=window.customCards||[];
if(!window.customCards.some(c=>c.type==="joybibiq-card"))window.customCards.push({type:"joybibiq-card",name:"Joybibiq Premium",description:"Compact Bluetooth thermometer dashboard"});
