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
 assert.match(card.shadowRoot.innerHTML,/Temperaturgraf/);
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
