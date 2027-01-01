// DOM regression only: mock every request; never crawl, classify or change live data.
// npm install --prefix .local/dashboard-checks jsdom
const { createRequire } = require('node:module');
const path = require('node:path');
const fs = require('node:fs');
const assert = require('node:assert/strict');
const localRequire = createRequire(path.resolve('.local/dashboard-checks/package.json'));
const { JSDOM, VirtualConsole } = localRequire('jsdom');
const html = fs.readFileSync('projects/kol_content_intelligence/src/kol/static/v2.html', 'utf8');
const simulationHtml = fs.readFileSync('projects/kol_content_intelligence/src/kol/static/simulation.html', 'utf8');
const streamingHtml = fs.readFileSync('projects/kol_content_intelligence/src/kol/static/streaming.html', 'utf8');
const taxonomy = JSON.parse(fs.readFileSync('data/taxonomies/kol-topics-draft-v0.2.json', 'utf8'));
const errors = [], calls = [], scrollEvents=[], sourceClicks=[];
const previewUrl='/v2/pipeline/jobs/'+'a'.repeat(64)+'/thumbnail?sha256='+'b'.repeat(64);
let simulation=null,trainedConfigured=false,driveUnavailable=false,watchRemoved=false,attentionRetried=false;
const mutations=[];
let manualScenario=false,manualSaved=false,batchScenario=false;
const batchRequests=[];
let releaseProfile, holdProfile=false, overviewFailure=false, sourceFailure=false, mobile=false, schedulerOnline=true, profileStatus=200;
let releaseSecondProfile;
let snapshot={checked_at:'2026-12-15T09:00:00Z',current:{total:30,completed:22,failed:0,needs_review:0},processing:{running:2,queued:4},watches:{enabled:1,next_run_at:'2026-12-15T15:00:00Z'},recent:[{title:'<img src=x onerror=alert(1)>',source:'tiktok',state:'running',updated_at:'2026-12-15T09:00:00Z'}]};
snapshot.recent[0].url='https://www.tiktok.com/@fixture/video/123';snapshot.recent[0].thumbnail_url=previewUrl;
snapshot.recent[0].content_key='active-post';snapshot.active_items=[{...snapshot.recent[0],created_at:'2026-12-15T08:59:00Z'}];
snapshot.active_items.push(...Array.from({length:6},(_,i)=>({...snapshot.active_items[0],state:'queued',content_key:'queued-'+i,title:'Queued '+i})));
snapshot.processing.queued=6;
snapshot.recent_results=[{...snapshot.recent[0],state:'completed',content_key:'finished-post'}];
const avatarUrl='https://p16.tiktokcdn.com/avatar.jpeg';
const profile={creator:{creator_id:'native-id',display_name:'Creator thử nghiệm',source:'tiktok',avatar_url:avatarUrl},total_contents:10,processing_states:{completed:8,running:1,failed:1},coverage:{total_contents:10,with_analysis:8},partitions:[],evidence:[],run_ids:['fixture-only']};
const topicAnalysis={status:'classified',taxonomy_version:'draft-0.2',model_version:'fixture-only',topic_paths:[['food'],['beauty'],['technology','technology.devices','technology.devices.smartphones'],['travel']]};
profile.evidence=[{content_key:'fixture-post',creator_id:'native-id',title:'Bài thử nhiều chủ đề',published_at:'2026-12-15T09:00:00Z',url:'https://www.tiktok.com/@fixture/video/123',analysis:topicAnalysis}];
profile.evidence[0].thumbnail_url=previewUrl;
const vc=new VirtualConsole();vc.on('jsdomError',e=>errors.push(e.message));
const dom=new JSDOM(html,{url:'http://localhost:8000',runScripts:'dangerously',pretendToBeVisual:true,virtualConsole:vc,beforeParse(w){
  w.AbortSignal=global.AbortSignal;w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=function(){scrollEvents.push(this.id);};
  w.matchMedia=()=>({get matches(){return mobile;},addEventListener(){}});
  w.setInterval=()=>0;w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};
  w.fetch=async(url,options)=>{
    assert(!options?.method||['/simulations','/reprocess','/automation/watches','/manual-label'].some(p=>url.includes(p)),'Only explicit mocked form mutations allowed');calls.push(url);
    if(options?.method)mutations.push({url,body:options.body?JSON.parse(options.body):undefined,method:options.method});
    if(url.endsWith('/automation/watches/fixture')&&options?.method==='DELETE'){
      assert.equal(options.body,undefined);watchRemoved=true;return Response.json({watch_id:'fixture'});
    }
    if(url.endsWith('/classifiers'))return Response.json({default:'ollama',classifiers:[{id:'ollama',configured:true},{id:'trained',configured:trainedConfigured}]});
    if(url.endsWith('/attention-posts/current/reprocess')){
      assert.equal(options.method,'POST');assert.equal(options.body,undefined);
      attentionRetried=true;return Response.json({job_id:'retried',state:'queued'},{status:202});
    }
    if(url.endsWith('/attention-posts/reprocess-candidates'))return Response.json({job_ids:Array.from({length:21},(_,i)=>'job-'+i)});
    if(url.endsWith('/attention-posts/reprocess-batch')){
      const {job_ids}=JSON.parse(options.body);batchRequests.push(job_ids);
      return Response.json({queued:job_ids.length,skipped:0},{status:202});
    }
    if(url.endsWith('/dashboard/manual-taxonomy'))return Response.json({document:taxonomy,checksum:'a'.repeat(64)});
    if(url.endsWith('/attention-posts/current/manual-label')){
      assert.deepEqual(JSON.parse(options.body),{annotator:'Người thử',taxonomy_checksum:'a'.repeat(64),node_ids:['food','technology.devices.smartphones.android_phones']});
      manualSaved=true;return Response.json({job_id:'manual',state:'completed'},{status:201});
    }
    if(url.endsWith('/reprocess'))return Response.json({jobs:['mock-job']});
    if(url.endsWith('/automation/watches')&&options?.method==='POST')return Response.json({url:'https://www.tiktok.com/@fixture'});
    if(url.endsWith('/automation/watches/fixture/classifier'))return Response.json({watch_id:'fixture'});
    if(url.endsWith('/dashboard/status')){if(overviewFailure)throw Error('Simulated unavailable snapshot');return Response.json(snapshot);}
    if(url.includes('/dashboard/attention-posts?'))return Response.json({items:(batchScenario?batchRequests.length===2:manualScenario?manualSaved:attentionRetried)?[]:[{content_key:'fixture-post',run_id:'attention-run',desired_job_id:'current',title:'Bài cần xử lý',source:'tiktok',status:'failed',http_status:'502'}],has_more:false});
    if(url.endsWith('/automation/status'))return Response.json({collector:{online:true,available:true,detail:'ready'},scheduler:{owner:'airflow',online:schedulerOnline}});
    if(url.endsWith('/automation/watches'))return Response.json(watchRemoved?[]:[{watch_id:'fixture',url:'https://www.tiktok.com/@fixture',enabled:true,interval_hours:6,content_limit:10,last_state:sourceFailure?'failed':'completed',next_run_at:'2026-12-15T15:00:00Z',last_report:{accepted:sourceFailure?0:10,quarantined:0,source_access:{discovered:10,metadata_ready:10,issue_code:sourceFailure?'source_rate_limited':null}}}]);
    if(url.endsWith('/health'))return Response.json({status:'ok'});
    if(url.endsWith('/taxonomies'))return Response.json([{version:'draft-0.2',document:taxonomy}]);
    if(url.endsWith('/runs'))return Response.json([{run_id:'fixture-only',contents:10}]);
    if(url.includes('/people?')||url.includes('/creators?'))return Response.json(watchRemoved&&url.includes('hide_unfollowed=true')?[]:[{creator_key:'p1-fixture',source:'tiktok',creator_id:'native-id',display_name:'Creator thử nghiệm',avatar_url:avatarUrl,total_contents:10,completed:8,failed:1,running:1,run_count:3,last_observed_at:'2026-12-15T09:00:00Z'}]);
    if(manualScenario&&url.includes('/contents/fixture-post')){
      const current={job_id:'current',state:'failed',attempts:1,updated_at:'2026-12-15T09:00:00Z'};
      const manual={...current,job_id:'manual',state:'completed',result:{manual_review:{annotator:'Người thử',reviewed_at:current.updated_at},result:{analysis:{...topicAnalysis,model_version:'human/manual-v1',topic_paths:[['food']]}}}};
      return Response.json({content:{desired_job_id:manualSaved?'manual':'current',request:{content:{title:'Bài cần xử lý',source:'tiktok',creator_id:'native-id',source_revision:'r1',published_at:current.updated_at}}},history:manualSaved?[current,manual]:[current]});
    }
    if(url.includes('/contents/fixture-post'))return Response.json({content:{desired_job_id:'current',request:{content:{title:'Bài thử nhiều chủ đề',source:'tiktok',creator_id:'native-id',source_revision:'r1',published_at:'2026-12-15T09:00:00Z'}}},history:[{job_id:'older',state:'completed',attempts:1,updated_at:'2026-12-14T09:00:00Z',result:{result:{analysis:{...topicAnalysis,topic_paths:[['beauty']]}}}},{job_id:'current',state:'completed',attempts:1,updated_at:'2026-12-15T09:00:00Z',result:{result:{analysis:topicAnalysis}}}]});
    if(url.includes('/people/p1-second/profile')){
      await new Promise(resolve=>{releaseSecondProfile=resolve;});
      return Response.json({...profile,creator:{...profile.creator,display_name:'Creator thứ hai',creator_id:'second-id',avatar_url:null}});
    }
    if(url.includes('/profile')){if(!releaseProfile&&holdProfile)await new Promise(resolve=>{releaseProfile=resolve;});if(profileStatus!==200)return Response.json({detail:'Person not found'},{status:profileStatus});return Response.json(profile);}
    if(url.startsWith('/v2/pipeline/automation/tasks?'))return Response.json([{watch_id:'source-fixture',state:'completed',updated_at:'2026-12-15T09:00:00Z',report:{accepted:1}}]);
    if(url.includes('/jobs'))return Response.json(Array.from({length:11},(_,index)=>({
      job_id:index?'fixture-job-'+index:'older',title:'Bài thử lịch sử '+(index+1),run_id:'fixture-only',
      content_key:'fixture-post',state:'failed',attempts:1,error:{http_status:502},updated_at:'2026-12-14T09:00:00Z',
    })));
    if(url.endsWith('/drive-runs'))return driveUnavailable?Response.json({detail:'Drive connection unavailable'},{status:503}):Response.json([{name:'Drive fixture'},{name:'Empty fixture'}]);
    if(url.includes('/drive-run-creators?')&&url.includes('Empty+fixture'))return Response.json([]);
    if(url.includes('/drive-run-creators?'))return Response.json([
      {source:'tiktok',creator_id:'creator-a',sample_url:'https://www.tiktok.com/@fixture/video/123',posts:3},
      {source:'youtube',creator_id:'creator-a',sample_url:'https://www.youtube.com/watch?v=test',posts:1},
    ]);
    if(url.endsWith('/simulations/history'))return Response.json({items:simulation?[simulation]:[]});
    if(url.endsWith('/simulations')){
      if(options?.method==='POST'){
        const body=JSON.parse(options.body);assert.equal(body.source_run,'Drive fixture');assert.equal(body.interval_seconds,30);
        assert.equal(body.continuous,true);assert.deepEqual(body.creator,{source:'tiktok',creator_id:'creator-a'});simulation={continuous:true,simulation_id:'simulation-fixture',state:'running',source_run:body.source_run,creator_source:body.creator.source,creator_id:body.creator.creator_id,sent:1,total:3,content_limit:3,processing:{}};
        return Response.json({simulation_id:simulation.simulation_id});
      }
      return Response.json({simulation});
    }
    if(url.endsWith('/simulations/simulation-fixture/pause')){simulation.state='paused';return Response.json({paused:true});}
    if(url.endsWith('/simulations/simulation-fixture/resume')){simulation.state='running';return Response.json({resumed:true});}
    if(url.endsWith('/simulations/simulation-fixture/stop')){simulation.state='stopped';return Response.json({stopped:true});}
    throw Error('Unexpected URL '+url);
  };
}});
const w=dom.window,$=id=>w.document.getElementById(id);
let simulationDom;
w.document.addEventListener('click',event=>{const link=event.target.closest('a[target="_blank"]');if(link){event.preventDefault();sourceClicks.push(link.href);}},true);
async function waitFor(predicate){for(let i=0;i<150;i++){if(predicate())return;await new Promise(r=>setTimeout(r,10));}throw Error('DOM check timed out');}
function clickView(name){w.document.querySelector('nav [data-view="'+name+'"]').click();}
(async()=>{
  await waitFor(()=>$('globalTotal').textContent==='30'&&$('creatorCards').querySelector('.creator-card'));
  assert.equal($('creatorDirectory').hidden,false);
  assert.equal($('creatorProfile').hidden,true);
  assert.equal($('partition'),null);
  assert.equal(w.preferredPartition([
    {model_version:'ollama/fallback',contents:100},
    {model_version:'trained/main',contents:99},
  ]).model_version,'trained/main');
  assert.equal(w.preferredPartition([{model_version:'ollama/fallback',contents:1}]).model_version,'ollama/fallback');
  assert.equal($('featuredCreator').hidden,false);
  assert.equal($('featuredCreator').querySelector('.creator-platform').textContent,'10 bài');
  assert($('creatorCards').closest('.directory-list').classList.contains('single-featured'));
  assert.equal($('operations').hidden,true);
  clickView('operations');assert.equal($('reviewWorkspace').hidden,false);
  $('activity-working').click();
  holdProfile=true;$('creatorAccount').value='p1-fixture';$('creatorAccount').onchange();
  assert.equal($('operations').hidden,false);
  await waitFor(()=>releaseProfile);
  clickView('operations');$('activity-working').click();
  const insightResult=w.eval(`(()=>{
    const partition={taxonomy_version:'draft-0.2',model_version:'a'};
    const row=(key,date,paths,status='classified',model='a')=>({content_key:key,published_at:date,analysis:{taxonomy_version:'draft-0.2',model_version:model,status,topic_paths:paths}});
    const rows=[
      row('old-tech','2026-11-20T00:00:00Z',[['technology']]),
      row('old-food','2026-11-21T00:00:00Z',[['food']]),
      row('new-tech','2026-12-20T00:00:00Z',[['technology'],['technology','technology.ai']]),
      row('new-tech','2026-12-20T00:00:00Z',[['technology'],['technology','technology.ai']]),
      row('new-tech2','2026-12-21T00:00:00Z',[['technology']]),
      row('new-food','2026-12-25T00:00:00Z',[['food']]),
      row('review','2026-12-30T00:00:00Z',[],'needs_review'),
      row('other-version','2026-12-30T00:00:00Z',[['food']],'classified','b')];
    const result=creatorInsightData({evidence:rows},partition,trees[0].document);
    const boundary=row('new-year','2026-12-31T17:15:00Z',[['food']]);
    const gap=row('gap','2027-03-01T00:00:00Z',[],'needs_review');
    const months=monthlyTopicData([...result.evidence,boundary,gap],'technology');
    return {classified:result.classified.length,evidence:result.evidence.length,
      recent:result.recent.length,previous:result.previous.length,top:result.topics[0].id,
      topCount:result.topics[0].posts.length,deltas:result.changes.map(({id,delta})=>({id,delta})),
      months:months.map(m=>({label:monthlyLabel(m.month),total:m.total,labeled:m.labeled,posts:m.posts.length,ratio:m.ratio,delta:m.delta})),
      empty:creatorInsightData({evidence:[]},partition,trees[0].document).topics.length};
  })()`);
  assert.equal(insightResult.classified,5);assert.equal(insightResult.evidence,6);
  assert.equal(insightResult.top,'technology');assert.equal(insightResult.topCount,3);
  assert.equal(insightResult.recent,3);assert.equal(insightResult.previous,2);
  assert.equal(insightResult.deltas.length,2);
  assert.equal(insightResult.deltas[0].id,'technology');
  assert(Math.abs(insightResult.deltas[0].delta-16.6666667)<0.001);
  assert.equal(insightResult.deltas[1].id,'food');
  assert(Math.abs(insightResult.deltas[1].delta+16.6666667)<0.001);
  assert.equal(insightResult.empty,0);
  const months=JSON.parse(JSON.stringify(insightResult.months));
  assert.deepEqual(months.map(m=>m.label),['03/2027','01/2027','12/2026','11/2026']);
  assert.equal(months[0].ratio,null);assert.equal(months[0].delta,null);
  assert.equal(months[1].ratio,0);assert(Math.abs(months[1].delta+66.6666667)<0.001);
  assert.equal(months[2].total,4);assert.equal(months[2].labeled,3);assert.equal(months[2].posts,2);
  assert(Math.abs(months[2].delta-16.6666667)<0.001);

  assert.equal($('overview').hidden,false);assert.equal($('creatorDirectory').hidden,true);assert.equal($('operations').hidden,false);
  assert.match($('activityTitle').textContent,/2 bài.*6 bài chờ/);
  assert.match($('activityRows').textContent,/<img/);
  assert.equal($('activityRows').querySelectorAll('.activity-row.running').length,1);
  assert.equal($('activityRows').querySelector('[aria-current=step] span').textContent,'Phân tích');
  const liveCard=$('activityRows').firstChild;w.renderOverview();assert.equal($('activityRows').firstChild,liveCard);
  $('activity-working').dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
  assert.equal($('activity-queued').getAttribute('aria-selected'),'true');
  assert.equal($('activityRows').querySelectorAll('.activity-row.queued').length,4);
  assert($('activityRows').querySelector('[data-live-time]').textContent.startsWith('Chờ '));
  $('activityNext').click();assert.equal($('activityRows').querySelectorAll('.activity-row.queued').length,2);
  assert.match($('activityRows').textContent,/Queued 4/);
  assert.equal($('activityNext').disabled,true);
  $('activity-results').click();assert.equal($('activityRows').querySelectorAll('.activity-row.completed').length,1);
  assert.notEqual($('metricTotal').textContent,'10'); // A slow selected profile cannot block global progress.
  releaseProfile();await waitFor(()=>$('metricTotal').textContent==='10');
  assert.equal($('globalTotal').textContent,'30'); // Creator scope cannot overwrite global counts.
  assert(!calls.some(url=>url.endsWith('/jobs')));
  assert.equal($('attentionItems').textContent.includes('bài đang có lỗi'),false); // Old failed jobs stay in history.
  assert.equal($('activityRows').querySelectorAll('img').length,1);assert.match($('activityRows').querySelector('strong').textContent,/<img/);
  $('activityRows').querySelector('a.activity-item-title').click();assert.equal(sourceClicks.length,1);assert.equal($('detailDialog').open,false);
  const ids=[...w.document.querySelectorAll('[id]')].map(n=>n.id);assert.equal(ids.length,new Set(ids).size);
  for(const prefix of ['reprocess','watch']){
    assert.equal($(prefix+'Classifier').value,'ollama');
    assert.equal($(prefix+'Classifier').options[1].disabled,true);
    assert.equal($(prefix+'FallbackRow').hidden,true);
    assert.match($(prefix+'ClassifierNote').textContent,/chưa được cấu hình/);
  }
  assert.equal($('simulationForm'),null);assert(!calls.some(url=>url.includes('/simulations')));
  assert.equal(w.document.querySelector('a[href="/simulation"]'),null);
  assert.doesNotMatch(streamingHtml,/href=["']\/simulation/);
  driveUnavailable=true;
  simulationDom=new JSDOM(simulationHtml,{url:'http://localhost:8000/simulation',runScripts:'dangerously',virtualConsole:vc,beforeParse(window){
    window.AbortSignal=global.AbortSignal;window.fetch=w.fetch;window.setInterval=()=>0;
  }});
  const sim=id=>simulationDom.window.document.getElementById(id);
  await waitFor(()=>!sim('simulationDriveRetry').hidden);
  assert.equal(sim('simulationDrive').disabled,true);assert.equal(sim('simulationCreator').disabled,true);
  assert.equal(sim('simulationStart').disabled,true);
  assert.match(sim('simulationDriveStatus').textContent,/đăng nhập lại Google Drive/);
  driveUnavailable=false;await sim('simulationDriveRetry').onclick();
  assert.equal(sim('simulationDrive').disabled,false);assert.equal(sim('simulationDriveRetry').hidden,true);
  sim('simulationDrive').value='Empty fixture';await sim('simulationDrive').onchange();
  assert.equal(sim('simulationCreator').disabled,true);assert.equal(sim('simulationStart').disabled,true);
  assert.match(sim('simulationCreatorStatus').textContent,/chọn một lượt Drive khác/);
  sim('simulationDrive').value='Drive fixture';
  await sim('simulationDrive').onchange();
  assert.match(sim('simulationCreatorStatus').textContent,/Tìm thấy 2 creator/);
  assert.equal(sim('simulationCreator').options.length,3);
  assert.match(sim('simulationCreator').options[1].textContent,/@fixture/);
  sim('simulationCreator').selectedIndex=1;
  assert.equal(sim('simulationStt').checked,true);
  await sim('simulationForm').onsubmit({preventDefault(){}});
  assert.equal(mutations.findLast(m=>m.url.endsWith('/simulations')).body.policy.stt,true);
  assert.match(sim('simulationText').textContent,/1\/3/);
  assert.equal(sim('simulationSetup').hidden,true);assert.equal(sim('simulationProgressPanel').hidden,false);
  assert.equal(sim('simulationStart').disabled,true);
  await sim('simulationPause').onclick();assert.equal(simulation.state,'paused');
  await sim('simulationPause').onclick();assert.equal(simulation.state,'running');
  await sim('simulationStop').onclick();assert.match(sim('simulationText').textContent,/Đã dừng/);
  assert.equal(sim('simulationStart').disabled,false);
  trainedConfigured=true;await w.loadClassifierOptions();
  for(const prefix of ['reprocess','watch']){
    assert.equal($(prefix+'Classifier').options[1].disabled,false);
    $(prefix+'Classifier').value='trained';$(prefix+'Classifier').onchange();
    $(prefix+'Fallback').checked=false;
    assert.equal($(prefix+'FallbackRow').hidden,false);
    assert.match($(prefix+'ClassifierNote').textContent,/Không đọc trực tiếp hình ảnh/);
  }
  await simulationDom.window.loadClassifierOptions();
  assert.equal(sim('simulationClassifier').options[1].disabled,false);
  sim('simulationClassifier').value='trained';sim('simulationClassifier').onchange();
  sim('simulationFallback').checked=false;
  sim('simulationStt').checked=false;
  await sim('simulationForm').onsubmit({preventDefault(){}});
  assert.deepEqual(mutations.findLast(m=>m.url.endsWith('/simulations')).body.policy,{stt:false,ocr:true,classifier_backend:'trained',trained_fallback:false});
  await sim('simulationStop').onclick();
  await $('reprocessForm').onsubmit({preventDefault(){}});
  assert.equal(mutations.findLast(m=>m.url.endsWith('/reprocess')).body.policy.trained_fallback,false);
  assert.equal($('watchSettings').open,false);
  $('watchInterval').value='0';
  assert.equal($('watchInterval').checkValidity(),false);
  assert.equal($('watchSettings').open,true);
  $('watchInterval').value='6';
  await $('watchForm').onsubmit({preventDefault(){}});
  const watchRequest=mutations.findLast(m=>m.url.endsWith('/automation/watches')).body;
  assert.equal(watchRequest.classifier_backend,'trained');
  assert.equal(watchRequest.interval_hours,6);
  assert.equal(watchRequest.content_limit,10);
  $('source-fixtureClassifier').value='trained';$('source-fixtureClassifier').onchange();
  $('source-fixtureFallback').checked=false;
  const sourceControls=$('source-fixtureClassifier').closest('details');await sourceControls.querySelector('button').onclick();
  assert.deepEqual(mutations.findLast(m=>m.url.endsWith('/classifier')).body,{classifier_backend:'trained',trained_fallback:false});
  for(const prefix of ['reprocess','watch']){$(prefix+'Classifier').value='ollama';$(prefix+'Classifier').onchange();}
  clickView('creators');assert.equal($('creatorDirectory').hidden,false);assert.equal($('creatorProfile').hidden,true);assert.equal($('operations').hidden,true);
  assert.equal(w.document.querySelector('nav [aria-current=page]').dataset.view,'creators');assert.equal($('creatorCards').querySelector('[role=progressbar]').getAttribute('aria-valuenow'),'80');
  const creatorCard=$('creatorCards').querySelector('.creator-card');
  assert.match(creatorCard.textContent,/Creator thử nghiệm/);
  const creatorImage=creatorCard.querySelector('.creator-initials img');
  assert.equal(creatorImage.src,avatarUrl);assert.equal(creatorImage.referrerPolicy,'no-referrer');
  creatorImage.dispatchEvent(new w.Event('error'));
  assert.equal(creatorCard.querySelector('.creator-initials img'),null);
  assert.equal(creatorCard.querySelector('.creator-initials').textContent,'CT');
  creatorCard.click();await waitFor(()=>$('profileLoading').hidden&&$('contextTitle').textContent==='Creator thử nghiệm');
  assert.equal($('creatorDirectory').hidden,true);assert.equal($('creatorProfile').hidden,false);
  assert.equal($('contextTitle').textContent,'Creator thử nghiệm');
  assert.equal($('contextAvatar').querySelector('img').src,avatarUrl);
  assert.equal($('profileByline').textContent,'native-id');
  assert.equal($('creatorOverview').hidden,false);assert.equal($('source').hidden,false);
  assert.match($('monthlySources').textContent,/Chưa có bài/);
  w.chooseCreator('p1-second');
  await waitFor(()=>releaseSecondProfile);
  assert.equal($('creatorProfile').dataset.profilePending,'true');
  assert.equal($('contextTitle').textContent,'Hồ sơ creator');
  assert.equal($('contextAvatar').querySelector('img'),null);
  releaseSecondProfile();
  await waitFor(()=>$('profileLoading').hidden&&$('contextTitle').textContent==='Creator thứ hai');
  w.chooseCreator('p1-fixture');
  await waitFor(()=>$('profileLoading').hidden&&$('contextTitle').textContent==='Creator thử nghiệm');
  const monthFixture=structuredClone(profile.evidence[0]);
  monthFixture.content_key='older-month';monthFixture.published_at='2026-11-15T00:00:00Z';
  monthFixture.url='https://www.tiktok.com/@fixture/video/456';monthFixture.analysis.topic_paths=[['technology']];
  profile.evidence.push(monthFixture);
  profile.partitions=[{taxonomy_version:'draft-0.2',model_version:'fixture-only',contents:2,nodes:{technology:2,food:1,beauty:1,travel:1},statuses:{classified:2}}];
  await w.view();
  assert.equal($('monthlyTopic').value,'technology');
  assert.equal($('creatorInsights').closest('details'),null);
  assert.equal($('creatorInsights').hidden,false);
  assert.match($('insightsTopics').querySelector('.insight-pie').style.backgroundImage,/conic-gradient/);
  assert.match($('insightsTopics').querySelector('.insight-topic').textContent,/2 lượt · 40%/);
  assert.match($('insightsTopics').querySelector('.insight-other').textContent,/Các chủ đề còn lại1 lượt · 20%/);
  assert.equal($('monthlyRows').querySelectorAll('button').length,2);
  assert.equal($('monthlyChart').querySelectorAll('.month-trend').length,1);
  const technologyStart=$('monthlyChart').querySelector('.month-trend').getAttribute('y1');
  assert.match($('monthlyRows').firstChild.textContent,/12\/2026.*100%.*1 \/ 1.*0 điểm %/);
  $('monthlyRows').lastChild.click();assert.equal($('monthlySources').hidden,false);
  assert.equal($('monthlySources').querySelector('a').href,monthFixture.url);
  await w.view({quiet:true});assert.equal($('monthlySources').hidden,false);
  $('monthlyTopic').value='food';$('monthlyTopic').onchange();
  assert.equal($('monthlyChart').querySelectorAll('.month-trend').length,1);
  assert.notEqual($('monthlyChart').querySelector('.month-trend').getAttribute('y1'),technologyStart);
  assert.match($('monthlySources').textContent,/Chưa có bài nguồn/);assert.equal($('monthlyRows').lastChild.disabled,false);
  assert($('monthlyChart').querySelector('svg'));
  assert.match($('monthlyRows').firstChild.textContent,/\+100 điểm %/);
  const chart=$('monthlyChart').firstChild,selectedMonth=$('monthlyPeriod').value;
  assert.equal($('monthlyTopics').nextElementSibling.getAttribute('role'),'tablist');
  for(const tab of ['posts','topics','overview']){
    $('creatorTab-'+tab).click();
    assert.equal($('monthlyTopics').hidden,false);
    assert.equal($('monthlyTopics').closest('[data-creator-panel]'),null);
    assert.equal($('monthlyChart').firstChild,chart);
    assert.equal($('monthlyPeriod').value,selectedMonth);
  }
  profile.evidence.pop();profile.partitions=[];await w.view();
  $('creatorTab-posts').click();assert.equal($('creatorOverview').hidden,true);assert.equal($('source').hidden,false);
  $('creatorTab-posts').dispatchEvent(new w.KeyboardEvent('keydown',{key:'ArrowRight',bubbles:true}));
  assert.equal($('topics').hidden,false);assert.equal($('creatorTab-topics').getAttribute('aria-selected'),'true');
  $('creatorTab-posts').click();
  const original=$('contents').querySelector('.post-link');assert.equal(original.href,'https://www.tiktok.com/@fixture/video/123');assert.equal(original.target,'_blank');assert.match(original.rel,/noopener/);
  const cover=original.querySelector('img');assert(cover);assert.equal(cover.loading,'lazy');cover.click();assert.equal(sourceClicks.length,2);assert.equal($('detailDialog').open,false);
  cover.dispatchEvent(new w.Event('error'));assert.equal(original.querySelector('img'),null);assert.match(original.textContent,/Chưa có ảnh/);
  assert.equal($('contents').querySelectorAll('.paths .topic-result').length,4);$('contents').querySelector('.paths button').click();await waitFor(()=>$('detailBody').querySelector('.history-item'));
  assert.match($('detailBody').querySelector('.analysis-paths').textContent,/Công nghệ → .* → Điện thoại thông minh/);
  assert.equal($('detailBody').querySelectorAll('div.history-item .paths .pill').length,4);assert.equal($('detailBody').querySelector('details.history-item').open,false);assert.match($('detailBody').querySelector('div.history-item').textContent,/Kết quả hiện hành/);$('detailDialog').close();
  await w.showContent('fixture-post','older');assert.equal($('detailBody').querySelector('details.history-item').open,true);assert.match($('detailBody').querySelector('.history-item').textContent,/Kết quả đang xem/);$('detailDialog').close();
  $('contents').querySelector('.detail-post').click();await waitFor(()=>$('detailBody').querySelector('.history-item'));assert($('detailDialog').open);$('detailDialog').close();
  profile.evidence[0].url='javascript:alert(1)';profile.evidence[0].thumbnail_url='https://untrusted.example/image.jpg';await w.view();assert.equal($('contents').querySelector('.post-link'),null);assert.equal($('contents').querySelector('img'),null);
  profile.evidence[0].url='https://www.tiktok.com/@fixture/video/123';profile.evidence[0].thumbnail_url=previewUrl;await w.view();
  clickView('operations');assert.equal($('creatorProfile').hidden,true);assert.equal($('operations').hidden,false);assert.equal($('contextBar').hidden,false);assert.equal(w.document.querySelector('.watch-audit').open,false);
  $('activity-working').click();$('openAttentionPosts').click();
  assert.equal(w.location.hash,'#attention-posts');assert.equal($('operations').hidden,false);
  assert(scrollEvents.includes('attention-posts'));
  await waitFor(()=>$('attentionPostRows').textContent.includes('Bài cần xử lý'));
  $('attentionPostRows').querySelector('button').click();
  assert(calls.some(url=>url.includes('/contents/fixture-post?run_id=attention-run')));
  await waitFor(()=>$('detailBody').querySelector('.history-item'));
  assert($('reviewInspector').contains($('detailDialog')));assert($('reviewWorkspace').classList.contains('has-inspector'));
  w.closeReview();assert.equal($('reviewInspector').hidden,true);
  const attentionRetry=$('attentionPostRows').querySelector('.watch-actions button:last-child');
  w.confirm=()=>false;await attentionRetry.onclick();assert.equal(attentionRetried,false);
  w.confirm=()=>true;await attentionRetry.onclick();assert.equal(attentionRetried,true);
  assert.match($('attentionPostActionStatus').textContent,/Đã xếp hàng/);
  assert.match($('attentionPostRows').textContent,/Không có bài/);
  manualScenario=true;await w.loadAttentionPosts();
  $('attentionPostRows').querySelector('button').click();
  await waitFor(()=>$('detailBody').querySelector('button'));
  [...$('detailBody').querySelectorAll('button')].find(button=>button.textContent==='Gán chủ đề thủ công').click();
  await waitFor(()=>$('manualNode1')?.options.length>1);
  assert.equal($('manualLabelDialog').open,true);
  const selectManual=(level,id)=>{
    const select=$('manualNode'+level);select.value=id;assert.equal(select.value,id);
    select.dispatchEvent(new w.Event('change',{bubbles:true}));
  };
  assert.equal($('manualNode2'),null);
  assert.deepEqual([...$('manualNode1').options].slice(1).map(o=>o.value),
    taxonomy.nodes.filter(n=>n.parent_id===taxonomy.root_id).map(n=>n.id));
  selectManual(1,'technology');selectManual(2,'technology.devices');selectManual(3,'technology.devices.smartphones');
  assert($('manualNode4'));
  selectManual(1,'food');assert.equal($('manualNode3'),null);assert.equal($('manualNode2').options[0].textContent,'Dừng ở cấp 1');
  $('manualAnnotator').value='Người thử';$('manualAdd').click();
  assert.match($('manualSelections').textContent,/Ẩm thực/);
  assert.equal($('manualNode1').value,'');assert.equal($('manualNode2'),null);
  selectManual(1,'technology');selectManual(2,'technology.devices');selectManual(3,'technology.devices.smartphones');
  selectManual(4,'technology.devices.smartphones.android_phones');
  await $('manualLabelForm').onsubmit({preventDefault(){}});
  assert.equal($('manualLabelDialog').open,false);
  assert.match($('detailBody').textContent,/Người gán: Người thử/);
  assert.match($('detailBody').textContent,/Gán thủ công/);
  w.closeReview();manualScenario=false;
  batchScenario=true;await w.loadAttentionPosts();
  const closeBatch=value=>{$('batchDialog').returnValue=value;$('batchDialog').close();$('batchDialog').dispatchEvent(new w.Event('close'));};
  const cancelledBatch=$('attentionReprocessAll').onclick();await waitFor(()=>$('batchDialog').open);
  closeBatch('cancel');await cancelledBatch;assert.equal(batchRequests.length,0);
  const confirmedBatch=$('attentionReprocessAll').onclick();await waitFor(()=>$('batchDialog').open);
  assert.match($('batchDescription').textContent,/21 bài/);closeBatch('confirm');await confirmedBatch;
  assert.deepEqual(batchRequests.map(batch=>batch.length),[20,1]);
  assert.equal(new Set(batchRequests.flat()).size,21);
  assert.match($('attentionPostActionStatus').textContent,/Đã xếp hàng 21 bài/);
  assert.equal($('attentionReprocessAll').disabled,true);
  batchScenario=false;
  $('operationHistory').open=true;await w.loadJobs();assert(calls.some(url=>url.includes('/jobs')));
  assert.equal($('contextBar').querySelector('.advanced-controls').open,true);
  assert.equal($('openReprocess').hidden,true);
  assert.match($('jobs').textContent,/Bài thử lịch sử/);
  assert.equal($('jobs').rows.length,5);
  assert.equal($('jobsPrev').disabled,true);
  $('jobsNext').click();
  assert.equal($('jobs').rows.length,5);
  assert.match($('jobsInfo').textContent,/6–10/);
  await w.loadJobs();
  assert.match($('jobsInfo').textContent,/6–10/);
  $('jobsNext').click();
  assert.equal($('jobs').rows.length,1);
  assert.equal($('jobsNext').disabled,true);
  $('jobsPrev').click();$('jobsPrev').click();
  $('jobs').querySelector('button').click();
  await waitFor(()=>$('detailBody').querySelector('details.history-item')?.open);
  assert(calls.some(url=>url.endsWith('/contents/fixture-post?run_id=fixture-only')));
  $('detailDialog').close();
  for(const id of ['navImport','openImport','importDialog'])assert.equal($(id),null);
  assert.doesNotMatch($('operations').textContent,/Nhập Drive/);
  $('activity-results').click();
  overviewFailure=true;await w.loadOverview();assert.equal($('activityHero').dataset.stale,'true');assert.match($('activityTitle').textContent,/Chưa đọc được/);await w.loadAutomation();assert.match($('activityTitle').textContent,/Chưa đọc được/);
  overviewFailure=false;
  snapshot={...snapshot,active_items:[],recent_results:[{...snapshot.recent[0],state:'completed'}]};
  await w.loadOverview();assert.match($('liveNotice').textContent,/Đã xử lý xong/);assert.equal($('activityRows').querySelectorAll('.activity-row.completed').length,1);
  snapshot={...snapshot,processing:{awaiting_sink:1},current:{...snapshot.current,failed:1}};await w.loadOverview();assert.match($('activityTitle').textContent,/Đang lưu/);assert.match($('attentionItems').textContent,/1 bài đang có lỗi/);
  sourceFailure=true;await w.loadAutomation();assert.match($('attentionItems').textContent,/1 nguồn chưa thu thập thành công/);assert.match($('watchRows').textContent,/HTTP 429/);
  schedulerOnline=false;await w.loadAutomation();assert.match($('attentionItems').textContent,/Airflow chưa cập nhật lịch/);
  schedulerOnline=true;await w.loadAutomation();assert.equal($('attentionItems').textContent.includes('Airflow chưa cập nhật lịch'),false);
  mobile=true;
  assert.deepEqual([...w.document.querySelectorAll('.product-nav a:not([hidden])')].map(link=>link.getAttribute('href')),['#creators','#operations','#sources']);
  assert.equal(new w.URL(w.location.href).searchParams.get('creator'),'p1-fixture');
  profileStatus=503;await w.view();assert.equal($('message').classList.contains('error'),true);
  assert.equal(new w.URL(w.location.href).searchParams.get('creator'),'p1-fixture');
  profileStatus=200;await w.view({quiet:true});assert.equal($('message').classList.contains('error'),false);
  profileStatus=404;await w.view();assert.equal($('overview').hidden,false);
  assert.equal(new w.URL(w.location.href).searchParams.has('creator'),false);
  assert.equal($('message').classList.contains('error'),false);assert.equal($('message').textContent,'');
  clickView('sources');await w.loadAutomation();
  assert.equal($('sources').hidden,false);assert.equal($('operations').hidden,true);
  const removeWatch=$('watchRows').querySelector('.watch-remove');
  const removeFromDetails=$('watchInspector').querySelector('.watch-actions button:last-child');
  assert.equal(removeWatch.getAttribute('aria-label'),removeFromDetails.getAttribute('aria-label'));
  w.confirm=()=>false;await removeFromDetails.onclick();assert.equal(watchRemoved,false);
  w.confirm=prompt=>{assert.match(prompt,/@fixture/);return true;};
  await removeWatch.onclick();assert.equal(watchRemoved,true);
  assert.match($('watchRows').textContent,/Chưa có nguồn theo dõi/);
  assert.equal($('creatorCards').querySelectorAll('.creator-card').length,0);
  assert.equal(errors.length,0,errors.join('\n'));assert(calls.some(c=>c.endsWith('/dashboard/status')));
  $('operationHistory').ontoggle=null;
  simulationDom.window.close();dom.window.close();console.log('PASS: dashboard navigation, separate simulation page, progress, previews, source links, analysis, stale recovery, and mobile navigation.');
})().catch(error=>{simulationDom?.window.close();dom.window.close();console.error(error);process.exitCode=1;});
