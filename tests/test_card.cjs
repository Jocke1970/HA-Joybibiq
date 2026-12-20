const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");
const fs = require("node:fs");
const code = fs.readFileSync("custom_components/joybibiq/www/joybibiq-card.js","utf8");
const ctx = vm.createContext({HTMLElement:class{attachShadow(){this.shadowRoot={querySelectorAll:()=>[],querySelector:()=>({addEventListener(){}})};}},customElements:{get(){},define(){}},window:{},Date});
vm.runInContext(code+"\nthis.Card=JoybibiqCard;this.merge=mergePoints;this.path=stepPath;this.targetClass=targetClass;",ctx);
const state=(v,t)=>({state:String(v),last_changed:new Date(t).toISOString(),attributes:{unit_of_measurement:"°C"}});
const config={probe:"sensor.probe",target:"sensor.target",connected:"binary_sensor.connected",base_battery_status:"sensor.dock_battery"};
function hass(callApi,connection="on"){
 const now=Date.now();
 return {language:"sv",callApi,states:{"sensor.probe":state(22,now-1000),"sensor.target":state(77,now-1000),"binary_sensor.connected":state(connection,now-2000),"sensor.dock_battery":state("low",now-1000)}};
}
test("history on a new card is loaded from Recorder and merged with live",async()=>{
 const now=Date.now(), recorded=[state(18,now-3600000),state("unavailable",now-3000000),state(21,now-1800000)];
 const card=new ctx.Card();card.setConfig(config);
 let url;
 card.hass=hass(async(method,path)=>{assert.equal(method,"GET");url=path;return [recorded];});
 card.expanded="history";await card.fetchHistory();
 assert.match(url,/filter_entity_id=sensor.probe/);
 assert.match(url,/significant_changes_only=0/);
 assert.equal(card.hours,2);assert.equal(card.history.length,3);
 assert.match(card.shadowRoot.innerHTML,/M[\d.]+,[\d.]+ H[\d.]+ M/);
 assert.match(card.shadowRoot.innerHTML,/Temperatur/);
 const points=ctx.merge(card.history,card.live,now-7200000,Date.now());
 assert.equal(points.at(-1).v,22);
});
test("explicit gaps are discontinuous; constant recorded temperatures remain visible",()=>{
 const points=[{t:0,v:20},{t:100,v:null},{t:300,v:25},{t:400,v:26}];
 assert.equal(ctx.path(points,t=>t,v=>v,500),"M0.0,20.0 H100.0 M300.0,25.0 H400.0 V26.0 H500.0");
 assert.equal(ctx.path([{t:0,v:22}],t=>t,v=>v,500),"M0.0,22.0 H500.0");
});
test("offline card hides both expanders and clears current values",()=>{
 const card=new ctx.Card();card.setConfig(config);card.hass=hass(async()=>[]);card.expanded="diagnostics";card.render();
 assert.match(card.shadowRoot.innerHTML,/Dockans batteri/);
 card.hass=hass(async()=>[],"off");
 assert.doesNotMatch(card.shadowRoot.innerHTML,/data-section=|Dockans batteri/);
 assert.match(card.shadowRoot.innerHTML,/mdi:bluetooth-off/);
 assert.equal(card.expanded,"");
});
test("failed history fetch shows a warning, not a fake graph history",async()=>{
 const card=new ctx.Card();card.setConfig(config);card.hass=hass(async()=>{throw Error("offline");});card.expanded="history";await card.fetchHistory();
 assert.equal(card.history.length,0);assert.match(card.shadowRoot.innerHTML,/Recorder-historik saknas/);
});
test("changing range invalidates pending response",async()=>{
 let resolve;const card=new ctx.Card();card.setConfig(config);card.hass=hass(()=>new Promise(r=>resolve=r));card.expanded="history";const pending=card.fetchHistory();
 card.hours=6;card._hass.callApi=async()=>[[state(33,Date.now()-4000)]];await card.fetchHistory();
 resolve([[state(10,Date.now()-4000)]]);await pending;
 assert.equal(card.history[0].v,33);
});
test("target pulse thresholds and invalid states",()=>{
 assert.equal(ctx.targetClass(null,"°C"),"");
 assert.equal(ctx.targetClass(5.1,"°C"),"");
 assert.equal(ctx.targetClass(5,"°C"),"near slow");
 assert.equal(ctx.targetClass(2,"°C"),"near slow");
 assert.equal(ctx.targetClass(1,"°C"),"near fast");
 assert.equal(ctx.targetClass(0,"°C"),"reached");
 assert.equal(ctx.targetClass(-1,"°C"),"above");
 assert.equal(ctx.targetClass(8,"°F"),"near slow");
 const card=new ctx.Card();card.setConfig(config);card.hass=hass(async()=>[]);
 assert.match(card.shadowRoot.innerHTML,/class="head".*class="metrics"/);
 assert.match(card.shadowRoot.innerHTML,/prefers-reduced-motion/);
});
function controlsHass(callService=async()=>{},connection="on"){
 const h=hass(async()=>[],connection), now=Date.now();
 h.states["number.target"]=state(77,now);
 h.states["switch.sound"]=state("on",now);
 h.states["number.other_target"]=state(50,now);
 h.entities={
  "sensor.probe":{device_id:"dock1",platform:"joybibiq",translation_key:"probe_temperature"},
  "number.target":{device_id:"dock1",platform:"joybibiq",translation_key:"target_setting"},
  "switch.sound":{device_id:"dock1",platform:"joybibiq",translation_key:"sound_setting"},
  "number.other_target":{device_id:"dock2",platform:"joybibiq",translation_key:"target_setting"}
 };
 h.callService=callService;
 return h;
}
test("find controls on the same Joybibiq device without new YAML",async()=>{
 const card=new ctx.Card();card.setConfig(config);card.hass=controlsHass();
 assert.equal(card.controlId("target_control"),"number.target");
 assert.equal(card.controlId("sound_control"),"switch.sound");
 assert.match(card.shadowRoot.innerHTML,/data-sound><ha-icon icon="mdi:volume-high"/);
 card.openTemperature();await new Promise(r=>setImmediate(r));
 assert.equal(card.expanded,"history");
 assert.match(card.shadowRoot.innerHTML,/data-target="74"/);
 assert.match(card.shadowRoot.innerHTML,/mdi:food-drumstick/);
 assert.match(card.shadowRoot.innerHTML,/minst 3 min/);
});
test("quick selection sends once without confirmation and without optimistic state",async()=>{
 const calls=[];let resolve;
 const card=new ctx.Card();card.setConfig(config);card.hass=controlsHass((d,s,v)=>{calls.push([d,s,v]);return new Promise(r=>resolve=r);});
 const pending=card.command("target_control",74);
 await card.command("target_control",63);
 assert.equal(calls.length,1);assert.equal(calls[0][0],"number");assert.equal(calls[0][1],"set_value");assert.equal(calls[0][2].entity_id,"number.target");assert.equal(calls[0][2].value,74);
 assert.equal(card.controlState("target_control").state,"77");
 resolve();await pending;
 assert.equal(card.pending,false);
});
test("sound direct service, error shown, offline blocks all writes",async()=>{
 const calls=[];const card=new ctx.Card();card.setConfig(config);card.hass=controlsHass(async(d,s,v)=>{calls.push([d,s,v]);throw Error("Timeout");});
 await card.command("sound_control",false);assert.equal(calls[0][1],"turn_off");assert.match(card.shadowRoot.innerHTML,/Kommandot bekräftades inte/);
 card.hass=controlsHass(async()=>{calls.push("WRONG");},"off");await card.command("target_control",60);await card.command("sound_control",true);assert.equal(calls.length,1);
});
test("compact registry fallback, custom presets and probe 2 protection",async()=>{
 const card=new ctx.Card();card.setConfig({...config,presets:[{name:"Mash",icon:"mdi:beer",temperature:66}]});
 const h=controlsHass();delete h.entities;h.callWS=async({type})=>{assert.equal(type,"config/entity_registry/list_for_display");return {entities:[{ei:"sensor.probe",di:"dock1",pl:"joybibiq",tk:"probe_temperature"},{ei:"number.target",di:"dock1",pl:"joybibiq",tk:"target_setting"}]}};
 card.hass=h;await new Promise(r=>setImmediate(r));assert.equal(card.controlId("target_control"),"number.target");
 card.openTemperature();assert.match(card.shadowRoot.innerHTML,/data-target="66"/);assert.match(card.shadowRoot.innerHTML,/mdi:beer/);assert.doesNotMatch(card.shadowRoot.innerHTML,/food-drumstick/);
 card.registry["sensor.probe"].tk="probe2_temperature";assert.equal(card.controlId("target_control"),null);
 assert.throws(()=>card.setConfig({...config,presets:[{name:"bad",icon:"mdi:beer",temperature:101}]}));
});
test("quick presets convert to displayed Fahrenheit unit",async()=>{
 const calls=[],h=controlsHass(async(d,s,v)=>calls.push(v));h.states["number.target"].attributes.unit_of_measurement="°F";h.states["number.target"].state="170.6";
 const card=new ctx.Card();card.setConfig(config);card.hass=h;await card.command("target_control",63);assert.equal(calls[0].value,145.4);
});
function selectedPresets(card){
 card.expanded="history";card.render();
 return [...card.shadowRoot.innerHTML.matchAll(/data-preset="(\d+)" aria-pressed="true"/g)].map(m=>Number(m[1]));
}
test("duplicate temperatures mark only the clicked preset; no redundant BLE write",async()=>{
 const calls=[],h=controlsHass(async(d,s,v)=>calls.push(v));h.states["number.target"].state="63";
 const card=new ctx.Card();card.setConfig(config);card.hass=h;
 assert.deepEqual(selectedPresets(card),[]);
 await card.command("target_control",63,0);
 assert.deepEqual(selectedPresets(card),[0]);
 assert.match(card.shadowRoot.innerHTML,/class="preset-check" icon="mdi:check-circle"/);
 await card.command("target_control",63,3);
 assert.deepEqual(selectedPresets(card),[3]);assert.equal(calls.length,0);
 card.hass=h;assert.deepEqual(selectedPresets(card),[3]);
 h.states["number.target"]=state(72,Date.now());card.hass=h;
 assert.deepEqual(selectedPresets(card),[1]);
 h.states["number.target"]=state(63,Date.now());card.hass=h;
 assert.deepEqual(selectedPresets(card),[]);
});
test("preset identity waits for confirmed value; failure does not select",async()=>{
 let fail=false;const h=controlsHass(async()=>{if(fail)throw Error("Timeout");});
 const card=new ctx.Card();card.setConfig(config);card.hass=h;
 await card.command("target_control",63,3);
 assert.deepEqual(selectedPresets(card),[]);
 h.states["number.target"]=state(63,Date.now());card.hass=h;
 assert.deepEqual(selectedPresets(card),[3]);
 fail=true;await card.command("target_control",74,2);
 assert.deepEqual(selectedPresets(card),[3]);
 await card.command("target_control",63);
 assert.deepEqual(selectedPresets(card),[]);
});
test("recreation or disconnect does not invent an ambiguous preset",async()=>{
 const h=controlsHass();h.states["number.target"].state="63";
 const card=new ctx.Card();card.setConfig(config);card.hass=h;
 await card.command("target_control",63,0);assert.deepEqual(selectedPresets(card),[0]);
 h.states["binary_sensor.connected"].state="off";card.hass=h;
 h.states["binary_sensor.connected"].state="on";card.hass=h;
 assert.deepEqual(selectedPresets(card),[]);
});
