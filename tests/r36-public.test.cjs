'use strict';
const test=require('node:test'),assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
function js(file,key){const s=fs.readFileSync(path.join(__dirname,'..',file),'utf8').trim();return JSON.parse(s.replace(new RegExp('^window\\.'+key+'='),'').replace(/;$/,''));}
const D=js('data.js','APP_DATA'),F=js('current-facts.js','APP_CURRENT_FACTS');
const manifestFiles={'2026-10-25-r36':'r36-public-manifest.json','2026-11-01-r37':'r37-public-manifest.json','2026-11-16-r41':'r41-public-manifest.json','2026-11-17-r42':'r42-public-manifest.json','2026-12-03-r44':'r44-public-manifest.json','2026-12-08-r47':'r47-public-manifest.json'};
assert.ok(manifestFiles[D.meta.revision],'unsupported CURRENT revision');
const M=JSON.parse(fs.readFileSync(path.join(__dirname,'..','config',manifestFiles[D.meta.revision]),'utf8'));
const oldProfile=D.meta.revision==='2026-10-25-r36'?{schema_version:'1.2',app_version:'0.20',model_version:'r36',decision_date:'2026-10-25'}:{};
const profile={...oldProfile,...M};
test('CURRENT approved single evaluation revision and exact counts',()=>{
 assert.equal(D.meta.revision,M.revision);
 assert.equal(D.meta.schemaVersion,profile.schema_version);
 assert.equal(D.meta.modelVersion,profile.model_version);
 assert.equal(D.meta.appVersion,profile.app_version);
 assert.equal(D.meta.sourceSha256,M.source_sha256);
 if(D.meta.revision==='2026-11-01-r37'||['2026-11-16-r41','2026-11-17-r42','2026-12-03-r44','2026-12-08-r47'].includes(D.meta.revision)){
   assert.equal(profile.seed_model_version,'seed-v1');
   assert.equal(D.meta.seedModelVersion,profile.seed_model_version);
   assert.equal(profile.game_data_version,'seed-effects-2026-11-01-v1');
   assert.equal(D.meta.gameDataVersion,profile.game_data_version);
 }
 assert.equal(D.individuals.length,M.individuals);assert.equal(D.individuals.filter(p=>p.primaryPR!=null).length,M.active_pr);
 assert.equal(D.inactiveIndividualIds.length,M.inactive);assert.equal(D.roles.length,M.roles);
 assert.equal(D.coverageMatrix.length,M.coverage);assert.equal(D.speciesAssessments.length,M.assessments);
 assert.equal(D.speciesMaster.length,D.meta.revision==='2026-12-08-r47'?113:(D.meta.revision==='2026-12-03-r44'?112:(['2026-11-16-r41','2026-11-17-r42'].includes(D.meta.revision)?108:98)));assert.equal(D.meta.sourceMeasurementCount,D.meta.revision==='2026-12-08-r47'?339:219);
});
test('no retired role or coverage holders',()=>{
 const ids=new Set(D.individuals.map(x=>x.id));
 for(const r of D.roles)for(const id of [r.incumbent,r.backup])if(id)assert.ok(ids.has(id),r.id+':'+id);
 for(const c of D.coverageMatrix)for(const val of [c.holder,c.backup])for(const id of String(val||'').match(/IND-\d{4}/g)||[])assert.ok(ids.has(id),c.id+':'+id);
});
test('missing PR values remain null and all current decisions have evidence',()=>{
 for(const id of D.meta.revision==='2026-12-08-r47'?['IND-0042','IND-0053','IND-0058','IND-0062','IND-0063']:['IND-0030','IND-0032','IND-0041','IND-0042','IND-0043',...(['2026-11-16-r41','2026-11-17-r42','2026-12-03-r44'].includes(D.meta.revision)?Array.from({length:D.meta.revision==='2026-12-03-r44'?18:(D.meta.revision==='2026-11-17-r42'?12:11)},(_,i)=>'IND-'+String(44+i).padStart(4,'0')):[])]){
   const p=D.individuals.find(x=>x.id===id);assert.ok(p);assert.equal(p.primaryPR,null);assert.equal(p.topPercent,null);
 }
 for(const p of D.individuals){assert.ok(p.currentDecisionDate>=profile.decision_date);assert.ok(p.investmentWindow);assert.ok(p.roleFit);assert.ok(p.cookingContribution)}
});
test('provisional tiers are never silently formal',()=>{
 const find=(sk,rk)=>D.speciesAssessments.find(x=>x.speciesKey===sk&&x.roleKey===rk);
 for(const [sk,rk] of [['blastoise','milk_specialist'],['raichu','berry_electric']]){
  const a=find(sk,rk);assert.equal(a.grade,'S');assert.equal(a.status,'provisional');
 }
 for(const r of D.roles)for(const a of r.targetCandidates){assert.ok('status' in a);assert.ok('confidence' in a)}
});
test('Phase6 classes are explicitly provisional, physical upgrade not invented',()=>{
 const foods=D.coverageMatrix.filter(c=>c.domain==='食材');
 assert.equal(foods.length,19);
 assert.equal(foods.filter(c=>c.phase6FoodClass&&c.cookingEvidence==='P6_R23_PROVISIONAL').length,19);
 assert.equal(D.meta.cookingPhase6,'qualitative-adopted-quantitative-model-gap');
});
test('historic measured numbers and levels survive supported CURRENT conversion',()=>{
 const old=new Map(F.individuals.map(x=>[x.id,x]));
 for(const p of D.individuals){const q=old.get(p.id);if(!q){if(D.meta.revision!=='2026-12-08-r47'){assert.equal(p.primaryPR,null);assert.deepEqual(p.measurements,[]);}continue;}
 const key=m=>m.lv+'|'+m.metric+'|'+m.pr;
 const now=p.measurements.map(key),prev=q.measurements.map(key);
 if(D.meta.revision==='2026-12-08-r47'){for(const value of prev)assert.ok(now.includes(value),p.id+': '+value);}
 else {assert.equal(p.primaryPR,q.primaryPR);assert.deepEqual(now.sort(),prev.sort());}}
});
test('coverage views use enriched roles and current species identity is exported',()=>{
 for(const [key,type] of [['food','食材'],['berry','きのみ'],['skill','スキル']]){
   assert.deepEqual(D.coverage[key],D.roles.filter(r=>r.type===type));
 }
 assert.ok(D.individuals.every(p=>typeof p.currentSpeciesKey==='string'&&p.currentSpeciesKey));
});
test('live app has no legacy evaluation sidecars',()=>{
 const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
 assert.ok(!html.includes('<script src="./current-facts.js'));
 assert.ok(!html.includes('<script src="./current-decisions.js'));
 assert.ok(html.includes('id="coverageList"'));
});

test('acceptance UI distinguishes individual unrated, PR unmeasured, provisional Tier and MODEL_GAP',()=>{
 const app=fs.readFileSync(path.join(__dirname,'..','app.js'),'utf8');
 const html=fs.readFileSync(path.join(__dirname,'..','index.html'),'utf8');
 assert.match(app,/q\|\|"未評価"/);
 assert.match(app,/PR未測定≠0/);
 assert.match(app,/function renderSpeciesAssessments\(/);
 assert.match(app,/model-gap-chip/);
 assert.ok(html.includes('id="speciesTierList"'));
 assert.ok(html.includes('id="speciesTierCount"'));
 assert.equal(D.speciesAssessments.filter(x=>x.status==='provisional').length,11);
 const oil=D.roles.find(x=>x.id==='ROLE-018');
 assert.match(oil.investmentGate,/MODEL_GAP/);
 const unmeasured=D.individuals.filter(x=>x.primaryPR==null);
 assert.equal(unmeasured.length,D.meta.revision==="2026-12-08-r47"?5:(D.meta.revision==="2026-12-03-r44"?23:(D.meta.revision==="2026-11-17-r42"?17:(D.meta.revision==="2026-11-16-r41"?16:5))));
 assert.ok(unmeasured.filter(x=>x.quality==null).length>=(D.meta.revision==='2026-12-08-r47'?1:3));
});

test('all individuals expose resource investment gates and detail renderer includes them',()=>{
 const app=fs.readFileSync(path.join(__dirname,'..','app.js'),'utf8');
 assert.equal(D.individuals.filter(x=>x.resourceGate&&Object.keys(x.resourceGate).length).length,M.individuals);
 assert.match(app,/function resourceGateHtml\(/);
 assert.match(app,/資源投資ゲート/);
 for(const p of D.individuals){
   assert.ok(p.resourceGate);
   assert.ok(Object.prototype.hasOwnProperty.call(p.resourceGate,'universalCandy'));
 }
});

test('r41 personal updates and special Darkrai rule are preserved',()=>{if(!['2026-11-16-r41','2026-11-17-r42','2026-12-03-r44'].includes(D.meta.revision))return;
 const st=D.individuals.find(x=>x.id==='IND-0054'),dk=D.individuals.find(x=>x.id==='IND-0053');
 assert.equal(st.level,14);assert.equal(st.quality,null);assert.equal(st.primaryPR,null);assert.equal(st.subskills[0].name,'おてつだいボーナス');assert.equal(st.disposition,'キープ（条件付き）');
 assert.equal(dk.level,27);assert.equal(dk.mainSkillLv,1);assert.equal(dk.mainSkill,'ナイトメア（エナジーチャージM）');assert.deepEqual(dk.foods,['マメミート',null,null]);assert.equal(dk.primaryPR,null);
 assert.equal(D.individuals.filter(x=>x.id==='IND-0050').length,1);
 assert.ok(D.inactiveIndividualIds.includes('IND-0027'));assert.equal(D.roles.find(r=>r.id==='ROLE-019').backup,'IND-0041');
});

test('r44 cross-chat roster keeps six new PR values unmeasured',()=>{if(D.meta.revision!=='2026-12-03-r44')return;
 for(let n=56;n<=61;n++){const p=D.individuals.find(x=>x.id==='IND-'+String(n).padStart(4,'0'));assert.ok(p);assert.equal(p.primaryPR,null);assert.equal(p.quality,null);assert.equal(p.roleId,null);}
 assert.equal(D.resources.main_skill_seed.value,10);assert.equal(D.resources.poke_biscuit.value,16);
 assert.equal(D.resources.sleep_point.value,6272);assert.equal(D.resources.doduo_napping_return.value,null);
 assert.ok(D.individuals.find(p=>p.id==='IND-0055').resourceNextStep.includes('11/23預け入れ実行済み'));
});

test('r47 measures 46 active PRs but never invents five unmeasured values',()=>{if(D.meta.revision!=='2026-12-08-r47')return;
 assert.equal(D.individuals.length,51);assert.equal(D.inactiveIndividualIds.length,12);assert.equal(D.meta.sourceMeasurementCount,339);
 assert.equal(D.individuals.filter(p=>p.primaryPR!=null).length,46);
 assert.equal(D.individuals.reduce((n,p)=>n+p.measurements.length,0),279);
 for(const p of D.individuals.filter(x=>x.primaryPR!=null))assert.ok(p.measurements.some(m=>m.lv===30&&m.metric===p.primaryMetric&&m.pr===p.primaryPR),p.id);
 const doduo=D.individuals.find(x=>x.id==='IND-0055');assert.equal(doduo.level,19);assert.equal(doduo.primaryPR,88.8);
 const shiny=D.individuals.find(x=>x.id==='IND-0062');assert.equal(shiny.shiny,true);assert.ok(shiny.disposition.includes('色違い'));assert.equal(shiny.primaryPR,null);
 const quaxly=D.individuals.find(x=>x.id==='IND-0063');assert.equal(quaxly.primaryPR,null);assert.equal(quaxly.mainSkill,'エナジーチャージM');
 assert.ok(D.speciesMaster.some(s=>s.key==='quaxly'));assert.equal(D.resources.doduo_candy.value,224);
 assert.equal(D.resources.universal_candy_s.value,108);assert.equal(D.resources.universal_candy_m.value,21);
 assert.equal(D.resources.dream_shard.value,890000);assert.equal(D.resources.main_skill_seed.value,10);
 assert.equal(D.resources.main_skill_seed.observedAt,'2026-12-01');
});
