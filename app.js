const $=id=>document.getElementById(id);let jobs=[],lastSync='',imported=false,scanNew=null,feedCoverage='No published scan metadata available';
function parseCSV(str){str=str.replace(/^\uFEFF/,'');let rows=[],row=[],value='',quoted=false;for(let i=0;i<str.length;i++){let c=str[i];if(quoted){if(c==='"'&&str[i+1]==='"'){value+='"';i++;}else if(c==='"')quoted=false;else value+=c;}else if(c==='"')quoted=true;else if(c===','){row.push(value);value='';}else if(c==='\n'){row.push(value.replace(/\r$/,''));rows.push(row);row=[];value='';}else value+=c;}if(row.length||value){row.push(value);rows.push(row);}let headers=rows.shift()||[];return rows.filter(r=>r.length>1).map(r=>Object.fromEntries(headers.map((h,i)=>[h,r[i]||''])));}
function baseline(rows){return rows.map((r,i)=>({key:'baseline:'+i,title:r.Title||'',company:r.Company||'',job_id:r['Employer Job ID']||'Not published',location:r.Location||'',experience:r.Experience||'',summary:r.Summary||'',apply_url:r['Apply link']||'',fit:Number(r['Fit /100'])||0,match:r['Why I match']||'',gaps:r['Missing requirements']||'',category:r.Category||'Good Match',role_focus:r['Role focus']||'',first_seen:r['Checked date']||'2026-12-15',status:'Historical baseline — recheck official link',origin:'CSV baseline',progress:r.Progress||'Not started',saved:r.Saved==='Yes'}));}
function escapeHTML(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function safeLink(raw){try{let u=new URL(raw);return u.protocol==='https:'?u.href:''}catch{return ''}}
function key(j){return j.key||j.apply_url||j.company+':'+j.job_id}
function overrides(){try{return JSON.parse(localStorage.getItem('career-radar-tracker-v1'))||{}}catch{return {}}}
function change(j,field,value){let all=overrides(),k=key(j);all[k]={...(all[k]||{}),[field]:value};localStorage.setItem('career-radar-tracker-v1',JSON.stringify(all));render();}
function state(j,field){return overrides()[key(j)]?.[field]??j[field]}
const views = {
 saved:'Saved jobs not yet applied for.', applied:'Your submitted applications.', interview:'Your interviews.', offer:'Your offers.', rejected:'Your rejected applications.',
  review: 'Recent employer openings with unclear experience requirements. Confirm eligibility on the original page.',
  scan: 'Matches from the last search in this browser. Check the source date and availability before applying.',
  matches: 'Recent job portal openings matching your experience. Check availability before applying.',
  alerts: 'Portal listings may have expired. Check the vacancy and India eligibility on the original site.',
  employer: 'Official job board feeds and employer listings. Check the last seen date before applying.',
  history: 'All tracked roles, including older entries outside the current search.'
};
let portalCoverage={};
let view = 'matches', latestKeys=new Set();
const scoped = () => jobs.filter(j => portalJob(j) && !j.closed && recentlySeen(j) && roleState(j)==='match' && !tracked(j));
function tracked(j){return ['Applied','Interview','Offer','Rejected'].includes(state(j,'progress'))}
function portalJob(j){return !!(j.portals?.length || /^(Himalayas|Jobicy|Remotive) feed$/.test(j.origin||''))}
function portalLink(j){return Object.values(j.portal_links||{}).find(safeLink)||j.apply_url}
const cityOptions = j => view === 'history' ? [j.location] : j.cities || [];
function updateLocation(){
  const selected=$('city').value;
  const cities=[...new Set(jobs.flatMap(cityOptions).filter(Boolean))].sort();
  $('city').replaceChildren(new Option('All locations',''),...cities.map(c=>new Option(c,c)));
  $('city').value=cities.includes(selected)?selected:'';
}
function setView(name){
  view=Object.hasOwn(views,name) && (name!=='scan'||!$('scanTab').hidden) ? name : 'matches';
  if(view!=='alerts') $('portal').value='';
  document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(view===b.dataset.view)));
  $('portal').hidden=view==='employer'||view==='history';
  $('viewInfo').textContent=views[view];
  updateLocation();
  render();
}
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>{
  history.replaceState(null,'','#'+b.dataset.view);
  setView(b.dataset.view);
});
function updateSources(){
  const rows=jobs.filter(j=>portalJob(j)&&recentlySeen(j)&&!j.closed&&roleState(j)==='match');
  const options=[new Option('All portals','')];
  for(const a of document.querySelectorAll('.sourceLinks a')){
    const name=a.dataset.name || a.textContent;
    a.dataset.name=name;
    const count=rows.filter(j=>j.portals?.includes(name)).length;
    a.textContent=name+' · '+count+' ↗';
    options.push(new Option(name+' ('+count+')',name));
  }
  $('portal').replaceChildren(...options);
  const monitor=$('portalMonitor'); if(monitor){monitor.replaceChildren(...options.slice(1).map(o=>{const p=document.createElement('p');const found=jobs.filter(j=>j.portals?.includes(o.value));const dates=found.map(j=>j.last_seen||j.first_seen||'').sort();p.textContent=o.text+' | Latest listing seen: '+(dates.at(-1)||'Unknown')+' | Live fetch status: '+(portalCoverage[o.value]?JSON.stringify(portalCoverage[o.value]):'Not reported');return p;}));}
}
function visible(j){
 const stages={applied:'Applied',interview:'Interview',offer:'Offer',rejected:'Rejected'};
 if(stages[view])return state(j,'progress')===stages[view];
 if(tracked(j))return false;
 if(!portalJob(j))return false;
 if(view==='saved')return !!state(j,'saved');
 if(view==='history')return j.closed||!recentlySeen(j);
 if(j.closed||!recentlySeen(j))return false;
 if($('portal').value&&!j.portals?.includes($('portal').value))return false;
 if(view==='review')return roleState(j)==='review';
 if(roleState(j)!=='match')return false;
 return view!=='scan'||latestKeys.has(key(j));
}
function istDate(value=new Date()){let parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(value);return ['year','month','day'].map(k=>parts.find(p=>p.type===k).value).join('-');}
function recentlySeen(j){
  const seen=(j.last_seen||j.first_seen||'').slice(0,10);
  const age=(Date.parse(istDate())-Date.parse(seen))/86400000;
  return Number.isFinite(age)&&age>=0&&age<=7;
}
function freshEmployer(j){
  const link=safeLink(j.apply_url);
  if(!link)return false;
  const url=new URL(link);
  if(/^\/(?:careers|jobs|search)?\/?$/i.test(url.pathname)&&!url.search)return false;
  return !j.closed&&recentlySeen(j)&&
    ['Verified employer listing','Official ATS feed','Employer index'].includes(j.origin);
}
function addedDate(j){let v=j.first_seen||'';if(/^\d{4}-\d{2}-\d{2}$/.test(v))return v;let d=new Date(v);return Number.isNaN(d.getTime())?'':istDate(d);}
function dateMatches(j,filter,today=istDate()){if(!filter)return true;let day=addedDate(j);if(!day)return false;let diff=(Date.parse(today)-Date.parse(day))/86400000;return filter==='today'?diff===0:filter==='yesterday'?diff===1:diff>=0&&diff<Number(filter);}
function render(){let q=$('search').value.trim().toLowerCase(),cat=$('category').value,city=$('city').value;let filtered=jobs.filter(j=>visible(j)&&(!q||[j.title,j.company,j.location,j.job_id,j.role_focus].join(' ').toLowerCase().includes(q))&&(!cat||priorityCategory(j)===cat)&&(!city||cityOptions(j).includes(city))&&dateMatches(j,$('dateFilter').value)&&(!$('savedOnly').checked||state(j,'saved')));let sort=$('sort').value;filtered.sort((a,b)=>sort==='company'?a.company.localeCompare(b.company):sort==='new'?(b.first_seen||'').localeCompare(a.first_seen||''):(['Apply First','Good Match','Stretch'].indexOf(priorityCategory(a))-['Apply First','Good Match','Stretch'].indexOf(priorityCategory(b))||b.fit-a.fit));const pool=view==='history'?jobs:scoped();$('total').textContent=pool.length;$('priority').textContent=pool.filter(j=>priorityCategory(j)==='Apply First').length;let discovered=pool.filter(j=>j.origin!=='CSV baseline');$('new').textContent=discovered.filter(j=>dateMatches(j,'today')).length;$('newCaption').textContent='Added '+istDate()+' (India time)';$('allNew').textContent=jobs.filter(j=>!j.closed&&recentlySeen(j)&&roleState(j)==='match'&&j.portals?.length).length;$('scanNew').textContent=scanNew??'—';$('feedCoverage').textContent=feedCoverage;$('saved').textContent=pool.filter(j=>state(j,'saved')).length;$('showing').textContent='('+filtered.length+')';$('empty').hidden=filtered.length>0;
$('cards').innerHTML=filtered.map(j=>{let k=encodeURIComponent(key(j)),url=safeLink(portalJob(j)?portalLink(j):j.apply_url),status=j.closed?'Closed · '+(j.closed_on||''):j.origin==='CSV baseline'?'Baseline · needs recheck':(j.portals?.join(', ')||j.origin)+' · last seen '+(j.last_seen||j.first_seen||'');let steps=['Not started','Applied','Interview','Offer','Rejected'];return '<article class="card"><div class="cardtop"><div><div class="company">'+escapeHTML(j.company)+'</div><h3>'+escapeHTML(j.title)+'</h3></div><div class="fit"><b>'+escapeHTML(j.fit)+'</b><small>FIT / 100</small></div></div><div class="badges"><span class="badge '+(priorityCategory(j)==='Apply First'?'good':'')+'">'+escapeHTML(priorityCategory(j))+'</span><span class="badge '+(!j.closed&&!j.alert&&j.origin!=='CSV baseline'?'good':'warn')+'">'+escapeHTML(status)+'</span></div><div class="meta">⌖ '+escapeHTML(j.location||'India')+'　•　'+escapeHTML(j.experience||'Experience not specified')+'</div><div class="id"><b>Job ID:</b> '+escapeHTML(j.job_id||'Not published')+'</div><div class="meta">Posted: '+escapeHTML(j.posted_on||'Unknown')+' · Added: '+escapeHTML(addedDate(j)||'Unknown')+'</div><p class="description">'+escapeHTML(j.summary||(j.alert?'Portal alert · Check availability and eligibility on the listing.':'See the original job posting for requirements.'))+'</p><button class="expand" data-key="'+k+'">Show match analysis + gaps ▾</button><div class="details" id="details-'+k+'" hidden><b>Why it matches:</b><br>'+escapeHTML(j.match||'The fit score uses public role keywords. Check the full requirements.')+'<br><br><b>Gaps / limitations:</b><br>'+escapeHTML(j.gaps||'Not individually assessed. Review experience and required technologies.')+'</div>'+Object.entries(j.portal_links||{}).map(([name,link])=>'<div class="meta"><a target="_blank" rel="noopener noreferrer" href="'+escapeHTML(safeLink(link))+'">'+escapeHTML(name)+' listing ↗</a></div>').join('')+(j.source_url?'<div class="meta">Source: <a href="'+escapeHTML(safeLink(j.source_url))+'" target="_blank" rel="noopener noreferrer">'+escapeHTML(j.origin)+'</a></div>':'')+'<div class="cardfoot"><div><button class="save" data-save="'+k+'">'+(state(j,'saved')?'♥ Saved':'♡ Save')+'</button> <select class="track" data-track="'+k+'">'+steps.map(x=>'<option '+(state(j,'progress')===x?'selected':'')+'>'+x+'</option>').join('')+'</select></div>'+(url&&!j.closed?'<a class="apply" href="'+escapeHTML(url)+'" target="_blank" rel="noopener noreferrer">'+(j.alert?'View listing':'Apply')+' ↗</a>':'<span class="badge warn">No verified link</span>')+'</div></article>';}).join('');
document.querySelectorAll('[data-save]').forEach(el=>el.addEventListener('click',()=>{let j=jobs.find(j=>key(j)===decodeURIComponent(el.dataset.save));if(j)change(j,'saved',!state(j,'saved'))}));document.querySelectorAll('[data-track]').forEach(el=>el.addEventListener('change',()=>{let j=jobs.find(j=>key(j)===decodeURIComponent(el.dataset.track));if(j)change(j,'progress',el.value)}));document.querySelectorAll('[data-key]').forEach(el=>el.addEventListener('click',()=>{let id='details-'+el.dataset.key;let box=document.getElementById(id);if(box)box.hidden=!box.hidden;}));}
function toCSV(rows){let hdr=['Rank','Title','Company','Employer Job ID','Location','Experience','Summary','Apply link','Fit /100','Why I match','Missing requirements','Category','Role focus','Checked date','Verification','Progress','Saved'];let vals=rows.map((j,i)=>[i+1,j.title,j.company,j.job_id,j.location,j.experience,j.summary,j.apply_url,j.fit,j.match,j.gaps,j.category,j.role_focus,j.first_seen,j.status,state(j,'progress'),state(j,'saved')?'Yes':'No']);return [hdr,...vals].map(row=>row.map(x=>'"'+String(x??'').replace(/^(?=[=+@\-\t\r])/,"'").replace(/"/g,'""')+'"').join(',')).join('\r\n');}
$('export').onclick=()=>{let blob=new Blob(['\ufeff'+toCSV(jobs)],{type:'text/csv;charset=utf-8'}),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='Career_Radar_Backup_'+new Date().toISOString().slice(0,10)+'.csv';a.click();URL.revokeObjectURL(a.href)};
$('import').onchange=async e=>{let f=e.target.files[0];if(!f)return;let r=parseCSV(await f.text());if(!r.length){alert('No jobs found in file');return;}jobs=baseline(r);$('scanTab').hidden=true;$('seeResults').hidden=true;scanNew=null;feedCoverage='Imported CSV; no automatic scan metadata';imported=true;lastSync='Imported CSV locally · not uploaded to GitHub';$('notice').textContent=lastSync;updateSources();setView('history');};
['portal','search','category','city','sort','savedOnly','dateFilter'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',render));
async function init() {
  const response = await fetch('./data/jobs.json', {cache: 'no-store'});
  if (!response.ok) throw Error('Unable to load the published job feed');
  const feed = await response.json();
  jobs = feed.jobs || [];
  scoutSuggestions();
  scanNew = feed.ats_scan
    ? jobs.filter(j=>freshEmployer(j)&&roleState(j)==='match'&&addedDate(j)===feed.ats_scan).length
    : feed.new_jobs ?? null;
  const failed = feed.sources_failed || [];
  feedCoverage = (feed.sources_ok ?? 0) + ' / ' + (feed.sources_total ?? '?') + ' published feeds checked. ' +
    (failed.length ? 'Failed: ' + failed.join('; ') : 'No reported feed failures.');
  const stamp = feed.updated_at ? new Date(feed.updated_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})+' IST' : 'unknown';
  lastSync = 'Published feeds · ' + stamp +
    ' · ' + (feed.sources_ok ?? 0) + ' feeds loaded';
  $('notice').textContent = lastSync + ' · Employer links may change';
  $('sync').textContent = lastSync;
  if(feed.portal_scan) $('notice').textContent='Portal scan · '+feed.portal_scan+' IST  /  '+lastSync;
  
  const coverage=portalCoverage=feed.portal_coverage||{};
  $('atsCoverage').textContent=Object.keys(coverage).length
    ? Object.entries(coverage).map(([name,result])=>name+': '+result).join(' · ')
    : 'Per-portal fetch status is not yet published. Counts below are stored matches, not proof of live access.';
  restoreScan();
  updateSources();
  setView(location.hash.slice(1));
}
const feedReady=init().catch(e=>{$('notice').textContent='Unable to load job data: '+e.message;restoreScan();updateSources();setView('matches')});

// Company Scout uses public postings only. Profile inputs stay in the browser.
const boards = Object.assign(Object.create(null),{
  'aera technology':['lever','aeratechnology'],mindtickle:['lever','mindtickle'],
  'safe security':['lever','safe'],'100ms':['lever','100ms'],
  'lynx analytics':['greenhouse','lynxanalytics'],uptimeai:['ashby','uptimeai'],
  'sarvam ai':['ashby','sarvam'], 'bolna ai':['ashby','bolna'], sycamore:['ashby','sycamore'],
  trail:['ashby','trailhq'], handshake:['ashby','handshake'], openai:['ashby','openai'],
  brillio:['lever','brillio-2'], rubrik:['greenhouse','rubrik'], okta:['greenhouse','okta'],
  databricks:['greenhouse','databricks']
});
function companyKey(name){
  return String(name||'').toLowerCase().replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim()
    .replace(/(?: (?:private|pvt|ltd|limited|inc|llc|corp|corporation|india))+$/,'');
}

const siteIndexes={wipro:'Wipro',capgemini:'Capgemini',deloitte:'Deloitte',ey:'EY'};
const aliases={'ernst and young':'ey','ernst young':'ey','cap gemini':'capgemini','mind tickle':'mindtickle','uptime ai':'uptimeai','wipro technologies':'wipro','accenture solutions':'accenture','accenture technology':'accenture','accenture plc':'accenture',sarvam:'sarvam ai',bolna:'bolna ai','open ai':'openai'};
function employerId(name){
  const id=companyKey(name);
  return Object.hasOwn(aliases,id)?aliases[id]:id;
}
function scoutSuggestions(){
  const employers=jobs.filter(j=>['Official ATS feed','Verified employer listing'].includes(j.origin)).map(j=>j.company);
  for(const job of jobs){
    if(!['Official ATS feed','Verified employer listing'].includes(job.origin)||!safeLink(job.apply_url))continue;
    const url=new URL(job.apply_url),id=employerId(job.company);
    const provider=({'jobs.lever.co':'lever','jobs.ashbyhq.com':'ashby','job-boards.greenhouse.io':'greenhouse','boards.greenhouse.io':'greenhouse'})[url.hostname];
    const slug=url.pathname.split('/')[1];
    if(provider&&id&&!boards[id]&&/^[a-zA-Z0-9_-]+$/.test(slug)&&url.pathname.split('/')[2])boards[id]=[provider,slug];
  }
  const names=[...new Set(['Accenture',...Object.values(siteIndexes),...employers,...Object.keys(boards)])].filter(Boolean).sort();
  $('employers').replaceChildren(...names.map(n=>new Option(n,n)));
}
function plainText(s){
  return String(s||'').replace(/&lt;/gi,'<').replace(/&gt;/gi,'>').replace(/<[^>]+>/g,' ')
    .replace(/&nbsp;|&#160;/gi,' ').replace(/&amp;/g,'&').replace(/&ndash;|&#8211;/g,'–').replace(/\s+/g,' ').trim();
}
function expText(text){
  const values=[];
  for(const m of text.matchAll(/\b(?:(?:at least|minimum(?: of)?|up to|preferred)\s+)?\d{1,2}(?:\.\d)?\+?(?:\s*(?:-|–|—|to)\s*\d{1,2}\+?)?\s*(?:years?|yrs?|months?)\b/gi)){
    const before=text.slice(Math.max(0,m.index-48),m.index);
    const after=text.slice(m.index+m[0].length,m.index+m[0].length+78);
    if(/^\s*(?:of age|old|ago|of (?:growth|history|service)|parental|paid leave)/i.test(after))continue;
    if(/(?:experience|exp\.?|qualifications|requirements|minimum|must have)\W{0,12}$/i.test(before)||
       /^(?:['’]s?)?\s*(?:of\s+)?(?:(?:\S+\s+){0,6}experience\b|working|developing|building|in\s+(?:a |an |the )?(?:similar|related|software|engineering|technical))/i.test(after)){
      values.push(m[0]+(/preferred\s*[:：]?\s*$/i.test(before)||/^\s*(?:of )?experience (?:is )?preferred/i.test(after)?' (preferred)':''));
    }
  }
  return [...new Set(values)].slice(0,4).join(' · ')||(/no (?:prior )?experience (?:is )?(needed|required)/i.test(text)?'No experience required':'Not specified in available text');
}
// One eligibility check for live boards, snapshots and previous employer records.
const focusTerms=/\b(?:a\.?i|artificial intelligence|gen[ -]?ai|generative ai|agentic|machine[ -]learning|deep learning|ml|mlops|llmops|llms?|large language models?|computer vision|natural language processing|nlp|rag|retrieval[ -]augmented|python[23]?|fastapi|flask|django|pytorch|tensorflow|langchain|langgraph)\b/i;

function aiRole(j){
  const title=String(j.title||'').replace(/[_\/|]/g,' ');
  if(/\b(?:benefit verification|sales|recruiter|marketing|annotation|annotator|trainer|rater|labeling|labelling|writer|manager|director|head|designer|legal|finance|auditor|human resources|governance|data entry|operations associate|business development)\b/i.test(title))return false;
  const topic=/\b(?:a\.?i|artificial intelligence|gen[ -]?ai|generative ai|agentic|machine[ -]learning|deep learning|ml|aiml|mlops|llmops|llms?|nlp|natural language processing|computer vision|neural networks?|rag|large language models?|langchain|pytorch|tensorflow|conversational ai|data scien(?:ce|tist)|data analy(?:st|tics)|python|fastapi)\b/i;
  const technical=/\b(?:engineer|developer|scientist|researcher|intern|programmer|analyst|associate|specialist|trainee|backend|software)\b/i;
  if(topic.test(title)&&technical.test(title))return true;
  const text=j.requirements||j.summary||'';
  return technical.test(title)&&/\b(?:develop(?:ing)?|build(?:ing)?|train(?:ing)?|deploy(?:ing)?|implement(?:ing)?|fine[- ]tun(?:e|ing)|mandatory skills?|must have skills?|experience (?:in|with)|proficien(?:t|cy) (?:in|with))\s*[:–-]?\s*(?:production |scalable |custom |end-to-end |advanced )?(?:ai\b|ml\b|generative ai|machine learning|large language models?|llms?|deep learning|rag\b|genai|nlp\b|python\b|fastapi\b)/i.test(text);
}
function level(j){
  const title=j.title||'';
  if(/\b(?:senior|sr|staff|principal|lead|architect|manager|director|head)\b/i.test(title))return 'excluded';
  const stated=j.experience&&!/not specified|not published|unknown|see official posting/i.test(j.experience)?j.experience:'';
  const info=[title,stated||expText(j.requirements||j.summary||'')].join(' ')
    .replace(/\b(zero|one|two|three|four|five|six|seven|eight|nine|ten)(?=\s*(?:to|-|years?|yrs?|months?))/gi,v=>String('zero one two three four five six seven eight nine ten'.split(' ').indexOf(v.toLowerCase())))
    .replace(/(\d)\s*(?:years?|yrs?)\s*(?:-|–|—|to)\s*(?=\d)/gi,'$1-')
    .replace(/(\d)\s*-\s*(?=years?|yrs?|months?)/gi,'$1 ');
  let match=false;
  for(const m of info.matchAll(/\b(\d{1,3}(?:\.\d+)?)\s*(\+?)\s*(?:(?:-|–|—|to|through|and)\s*(\d{1,3}(?:\.\d+)?)\s*(\+?)\s*)?(years?|yrs?|months?|mos?)\b(?!\s*(?:ago|old|of age))/gi)){
    if(/^\s*(?:\(preferred\)|preferred)/i.test(info.slice(m.index+m[0].length)))continue;
    const scale=/^m/i.test(m[5])?12:1;
    const minimum=/up to\s*$/i.test(info.slice(0,m.index))?0:+m[1];
    if(minimum>2*scale)return 'excluded';
    match=true;
  }
  return match||/\b(?:freshers?|entry[- ]level|interns?|internship|new grad(?:uate)?|graduate trainee|no (?:prior )?experience)\b/i.test(info)?'match':'review';
}

function priorityCategory(j){
  const match=String(j.experience||'').match(/\b(\d+(?:\.\d+)?)\s*(?:\+|(?:[-–—]|to)\s*\d+(?:\.\d+)?\+?)?\s*(years?|yrs?)\b/i);
  return match&&Number(match[1])>=2?'Stretch':j.category;
}
function roleState(j){return aiRole(j)&&scoutLocation(j)?level(j):'excluded'}
function scoutDomain(j){return aiRole(j)}

function scoutLocation(j){
  const loc=(j.location||'').replace(/_/g,' ');
  if(/\b(?:bangalore|bengaluru|hyderabad|chennai|coimbatore)\b/i.test(loc))return !/\bpakistan\b/i.test(loc);
  return /\bindia\b/i.test(loc)&&/\b(remote|work from home|wfh)\b/i.test(loc)&&!/\b(hybrid|non[- ]remote|not remote|no remote|on[- ]?site)\b/i.test(loc);
}
function preferred(j){
  return scoutDomain(j)&&scoutLocation(j)?3:0;
}
function scoutMatches(rows){
  const unique=new Map();
  for(const j of rows){
    const url=safeLink(j.apply_url);
    if(!url||roleState(j)!=='match')continue;
    if(!unique.has(url))unique.set(url,j);
  }
  return [...unique.values()].sort((a,b)=>Number(focusTerms.test(b.title))-Number(focusTerms.test(a.title))||
    (b.posted||'').localeCompare(a.posted||'')||a.title.localeCompare(b.title));
}

async function readBoard(url,signal){
  const res=await fetch(url,{signal,cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'});
  if(!res.ok)throw Error('Unavailable');
  return res.json();
}
function officialRow(x,provider){
  const description=plainText([x.descriptionPlain||x.content||x.description,...(x.lists||[]).map(l=>l.content)].join(' '));
  return {title:x.title||x.text,location:[...new Set([x.location?.name||x.location||x.categories?.location,
    ...(x.secondaryLocations||[]).map(l=>l.location),...(x.categories?.allLocations||[]),x.isRemote?'Remote':''].filter(Boolean))].join(' · '),
    requirements:description.slice(0,16000),summary:description.slice(0,420),experience:expText(description),job_id:x.requisition_id||x.id,
    apply_url:safeLink(x.absolute_url||x.jobUrl||x.hostedUrl),origin:provider,
    department:x.department||x.departments?.[0]?.name||x.categories?.team,type:x.employmentType||x.categories?.commitment};
}
async function publicBoard(name,signal){
  const id=employerId(name), [provider,slug]=boards[id]||['greenhouse',id.replaceAll(' ','')];
  const gh='https://boards-api.greenhouse.io/v1/boards/'+slug;
  if(!boards[id]){
    const meta=await readBoard(gh,signal);
    if(!meta.name||employerId(meta.name)!==id)throw Error('Unverified employer');
  }
  const url=provider==='greenhouse'?gh+'/jobs?content=true':provider==='ashby'?
    'https://api.ashbyhq.com/posting-api/job-board/'+slug:'https://api.lever.co/v0/postings/'+slug+'?mode=json';
  const data=await readBoard(url,signal);
  const rows=(data.jobs||data).filter(x=>x.isListed!==false).map(x=>officialRow(x,provider)).filter(j=>j.title&&j.apply_url);
  return {rows,source:'Live employer board · '+provider};
}
async function smartBoard(name,signal){
  const id=employerId(name),slug=id.replaceAll(' ','');
  const base='https://api.smartrecruiters.com/v1/companies/'+slug+'/postings';
  const rows=[];
  let total=0;
  do{
    const data=await readBoard(base+'?limit=100&offset='+rows.length,signal);
    total=data.totalFound;
    if(!data.content?.length||data.offset!==undefined&&Number(data.offset)!==rows.length)throw Error('Incomplete');
    for(const x of data.content){
      if(employerId(x.company?.name)!==id||!x.id||!x.name)throw Error('Unverified employer');
      const place=x.location||{};
      rows.push({title:x.name,location:[place.city,place.region,place.country==='in'?'India':place.country,place.remote?'Remote':''].filter(Boolean).join(' · '),
        job_id:x.refNumber||x.id,department:x.department?.label,type:x.typeOfEmployment?.label,
        experience:x.experienceLevel?.label||'Not specified in feed',origin:'SmartRecruiters',
        apply_url:'https://jobs.smartrecruiters.com/'+encodeURIComponent(x.company.identifier||slug)+'/'+encodeURIComponent(x.id)});
    }
  }while(rows.length<total);
  return {rows,source:'Live employer board · SmartRecruiters'};
}


const officialCareers={ey:'https://careers.ey.com/',
  infosys:'https://www.infosys.com/careers/',tcs:'https://www.tcs.com/careers',
  'tata consultancy services':'https://www.tcs.com/careers',wipro:'https://careers.wipro.com/',
  accenture:'https://www.accenture.com/in-en/careers/jobsearch',capgemini:'https://careers.capgemini.com/',
  cognizant:'https://careers.cognizant.com/',qualcomm:'https://careers.qualcomm.com/',
  amazon:'https://www.amazon.jobs/',microsoft:'https://careers.microsoft.com/',google:'https://www.google.com/about/careers/applications/jobs/results/',
  ibm:'https://www.ibm.com/careers/search',deloitte:'https://southasiacareers.deloitte.com/'
};
function accentureBoard(data){
  const valid=k=>/^[A-Za-z0-9_-]{3,90}$/.test(k);
  const indexed=new Set(data.ids.filter(valid));
  const rows=Object.entries(data.details).filter(([id,j])=>valid(id)&&j.title&&(!indexed.size||indexed.has(id))).map(([id,j])=>({
    ...j,origin:'Accenture India',last_seen:j.checked,job_id:id,apply_url:accentureLink(id)
  }));
  if(!indexed.size&&!rows.length)throw Error('No snapshot');
  const source=indexed.size?'Official India index · '+data.asof+' IST · Showing matches from processed details. Indexing continues with each published refresh.':
    'India index unavailable. Showing earlier employer records only.';
  return {rows,indexed,source,partial:true};
}
function accentureLink(id){
  return 'https://www.accenture.com/in-en/careers/jobdetails?id='+encodeURIComponent(id)+'_en';
}
async function scoutLookup(name){
  const id=employerId(name), signal=AbortSignal.timeout(15000);
  try{
    if(Object.hasOwn(siteIndexes,id)){
      const data=await readBoard('./data/boards/'+id+'.json',signal);
      if(employerId(data.company)!==id||!Array.isArray(data.rows))throw Error('Unverified index');
      return {rows:data.rows,source:'Official careers index · '+data.asof+' IST · Selected cities. Some requirements are available only on the job page.'};
    }
    if(id==="accenture")return accentureBoard(await readBoard("./data/boards/accenture.json",signal));
    if(boards[id])return await publicBoard(name,signal);
    const results=await Promise.allSettled([publicBoard(name,signal),smartBoard(name,signal)]);
    const found=results.filter(x=>x.status==='fulfilled').map(x=>x.value);
    if(!found.length)throw Error('No supported employer board');
    return {rows:found.flatMap(x=>x.rows),source:found.map(x=>x.source).join(' · ')};
  }catch{
    if(boards[id]){
      try{
        const data=await readBoard('./data/boards/'+boards[id][1]+'.json',AbortSignal.timeout(4500));
        if(employerId(data.company)===id)return {rows:data.rows,source:'Official board snapshot · '+data.asof+' IST · Live lookup unavailable'};
      }catch{}
    }
    const rows=jobs.filter(j=>['Verified employer listing','Official ATS feed'].includes(j.origin)&&employerId(j.company)===id&&safeLink(j.apply_url));
    return {rows,source:'Live board unavailable or unsupported. Showing previously checked employer links only. These may have expired.',partial:true};
  }
}
function scoutCard(j,name){
  const h=escapeHTML, link=safeLink(j.apply_url);
  const meta=[j.department,j.type,j.job_id&&j.job_id!=='Not published'?'ID '+j.job_id:'',j.last_seen?'Last seen '+j.last_seen:''].filter(Boolean);
  const text=j.experience&&!/^Not confirmed/i.test(j.experience)?j.experience:expText(j.summary||'');
  return '<article class="card"><div class="cardtop"><div class="company">'+h(name)+'</div>'+
    (preferred(j)===3?'<span class="badge good">Preferred role & location</span>':'')+'</div><h3>'+h(j.title)+'</h3>'+
    '<div class="meta">'+h(j.location||'Location not listed')+'</div><b>Experience · '+h(text)+'</b>'+
    (meta.length?'<small>'+h(meta.join(' · '))+'</small>':'')+
    (j.summary?'<details><summary>Role overview</summary><p>'+h(j.summary)+'</p></details>':'')+
    '<div class="cardfoot"><small>'+h(j.origin)+'</small>'+(link?'<a class="apply" href="'+h(link)+'" target="_blank" rel="noopener noreferrer">View opening ↗</a>':'')+'</div></article>';
}
function showCompany(name,data){
  const out=$('scoutResults'),id=employerId(name);
  const rows=scoutMatches(data.rows);
  $('scoutStatus').textContent=name+' · '+data.source;
  const careers=Object.hasOwn(officialCareers,id)?officialCareers[id]:'';
  const heading=rows.length?rows.length+' AI · 0–2 years · '+(rows.length===1?'match':'matches'):
    data.partial&&!data.indexed?.size?'Coverage unavailable':'No domain matches found';
  out.innerHTML='<div class="scoutHead"><strong>'+heading+'</strong>'+
    (careers?'<a target="_blank" rel="noopener noreferrer" href="'+escapeHTML(careers)+'">Open official careers site ↗</a>':'')+'</div>';

  if(!rows.length){
    const msg=data.partial&&!data.indexed?.size?'Scout could not verify a matching listing from this employer.':'No early-career AI openings matched your cities or remote India in the available records.';
    out.insertAdjacentHTML('beforeend','<p>'+msg+' Other vacancies may exist.</p>');
    if(!careers){
      const query='"'+name+'" official careers ("AI Engineer" OR "machine learning") (Bengaluru OR Chennai OR Coimbatore OR Hyderabad OR "remote India")';
      out.insertAdjacentHTML('beforeend','<a target="_blank" rel="noopener noreferrer" href="https://www.google.com/search?q='+encodeURIComponent(query)+'">Search the web for matching openings ↗</a>');
    }
    return;
  }
  out.insertAdjacentHTML('beforeend','<input type="search" id="within" aria-label="Filter company openings" placeholder="Filter by title, location, skill or job ID"><div id="range" role="status"></div><div class="cards" id="employerCards"></div><button id="nextRoles" class="button secondary">Show more openings</button>');
  let list=rows,shown=0;
  function more(){
    const page=list.slice(shown,shown+24);
    $('employerCards').insertAdjacentHTML('beforeend',page.map(j=>scoutCard(j,name)).join(''));
    shown+=page.length;
    $('range').textContent='Showing '+shown+' of '+list.length;
    if(!list.length)$('range').textContent='No matches for this filter. Clear it to see the matching company roles.';
    $('nextRoles').hidden=shown>=list.length;
  }
  $('within').oninput=e=>{
    const query=e.target.value.toLowerCase().trim();
    const norm=s=>s.toLowerCase().replaceAll('bangalore','bengaluru');
    list=rows.filter(j=>norm([j.title,j.location,j.department,j.job_id,j.summary].join(' ')).includes(norm(query)));
    shown=0;$('employerCards').replaceChildren();more();
  };
  $('nextRoles').onclick=more;more();
}
function companyURL(name,version){
  const url=new URL(location.href);
  url.hash='company='+encodeURIComponent(name);
  if(version)url.searchParams.set('v',version);
  return url;
}
async function checkRelease(name,run){
  const current=document.documentElement.dataset.release;
  if(!current||imported)return false;
  try{
    const info=await readBoard('./release.json?check='+Math.floor(Date.now()/60000),AbortSignal.timeout(2200));
    const latest=info.release;
    if(run===scoutRun&&!imported&&/^[a-f0-9]{16}$/.test(latest)&&latest!==current&&
        new URL(location.href).searchParams.get('v')!==latest){
      location.replace(companyURL(name,latest));
      return true;
    }
  }catch{ /* Keep the working page usable if release metadata is offline. */ }
  return false;
}
let scoutRun=0;
$('scout').oninput=()=>{scoutRun++;$('scoutResults').replaceChildren();$('scoutStatus').textContent=''};
$('scout').onsubmit=async event=>{
  event.preventDefault();
  const name=$('employerName').value.trim(),run=++scoutRun;
  const status=$('scoutStatus');$('scoutResults').replaceChildren();
  if(!employerId(name)){status.textContent='Enter a company name.';return}
  status.textContent='Checking official openings at '+name+' …';
  const result=scoutLookup(name);
  if(await checkRelease(name,run)||run!==scoutRun)return;
  history.replaceState(null,'',companyURL(name,document.documentElement.dataset.release));
  const data=await result;
  if(run===scoutRun)showCompany(name,data);
};
scoutSuggestions();


// Keep company names in the fragment, which is not sent to the static host.
feedReady.then(()=>{
  return;
  let name;
  try{name=decodeURIComponent(location.hash.slice(9)).trim()}catch{return}
  if(!name||name.length>90||!employerId(name))return;
  $('employerName').value=name;
  $('company').scrollIntoView({block:'start'});
  $('scout').requestSubmit();
});

// Public, user-initiated job search. No GitHub credentials or mailbox access.
const scanStore='career-radar-strict-v2';
const remoteNames=['Himalayas','Jobicy','Remotive'];
function scanCities(loc){
  const found=['Bengaluru','Chennai','Hyderabad','Coimbatore'].filter(c=>new RegExp('\\b'+c+'\\b','i').test(String(loc).replace(/bangalore/gi,'Bengaluru')));
  if(/\b(remote|wfh|work from home)\b/i.test(loc)&&/\bindia\b/i.test(loc)&&!/\b(hybrid|non.remote|not remote|no remote|on.site)\b/i.test(loc))found.push('Remote India');
  return found;
}
function scanIdentity(j){
  const url=safeLink(j.apply_url);
  if(!url)return '';
  const u=new URL(url);
  for(const param of [...u.searchParams.keys()])if(/^(utm_|source$|ref$|mode$|in_iframe$|gh_src$)/i.test(param))u.searchParams.delete(param);
  return u.hostname.replace(/^www\./,'')+u.pathname.replace(/\/(apply|application)\/?$|\/$/,'')+u.search;
}
function scanRow(j,company,origin,date,portal){
  const title=plainText(j.title),location=plainText(j.location),apply_url=safeLink(j.apply_url);
  const eligibility=roleState(j);
  if(!title||!apply_url||!company||eligibility==='excluded')return null;
  const evidence=[title,j.requirements||j.summary||''].join(' ').slice(0,3000);
  let fit=58;
  for(const [re,points] of [[/\bpython\b/i,10],[/\bfastapi\b/i,10],[/\b(rag|retrieval.augmented)\b/i,9],[/\b(mcp|agentic|agents)\b/i,9],[/\b(azure|cosmos db)\b/i,6],[/\b(llm|genai|generative ai)\b/i,8],[/\b(api|backend)\b/i,5]])if(re.test(evidence))fit+=points;
  fit=Math.min(fit,/\b(senior|sr|principal|staff|lead|manager|director|head|architect)\b/i.test(title)?69:96);
  return {key:'manual:'+scanIdentity(j),title,location,company,apply_url,job_id:String(j.job_id||'Not published'),
    in_scope:true,reviewOnly:eligibility==='review',cities:scanCities(location),experience:/\bfreshers?\b/i.test(title)&&(!j.experience||/not specified/i.test(j.experience))?'Freshers welcome':j.experience||'See official posting',summary:plainText(j.summary).slice(0,420),
    origin,first_seen:istDate(),last_seen:date,alert:!!portal,portals:portal?[portal]:[],fit,
    category:fit>=85?'Apply First':fit>=70?'Good Match':'Stretch'};
}
function remoteJob(name,x){
  let url,company,title,body,area;
  const posted=name==='Himalayas'?Number(x.pubDate)*1000:Date.parse(x.pubDate||x.publication_date||'');
  if(posted>0&&posted<Date.now()-14*86400000)return null;
  if(name==='Himalayas'){
    if(x.expiryDate&&Number(x.expiryDate)*1000<Date.now())return null;
    if(x.locationRestrictions?.length&&!x.locationRestrictions.some(c=>/^(india|in)$/i.test(c)))return null;
    url=safeLink(x.guid)||x.applicationLink;company=x.companyName;title=x.title;body=x.description||x.excerpt;area='India';
  }else if(name==='Jobicy'){
    url=x.url;company=x.companyName;title=x.jobTitle;body=x.jobDescription||x.jobExcerpt;area=x.jobGeo;
  }else{
    url=x.url;company=x.company_name;title=x.title;body=x.description;area=x.candidate_required_location;
  }
  if(!/\b(india|worldwide|anywhere|global)\b/i.test(area||'')||/\b(?:except|excluding|outside)\s+india\b/i.test(area))return null;
  const desc=plainText(body);
  return scanRow({title,apply_url:url,location:/\bindia\b/i.test(area)?'Remote India':'Remote India (worldwide · verify eligibility)',
    summary:desc.slice(0,420),requirements:desc.slice(0,16000),experience:x.experience||expText(desc)},company,name+' feed',posted>0?istDate(new Date(posted)):istDate(),name);
}
async function himalayasBackup(){
  try{
    const r=await fetch('https://himalayas.app/jobs/rss',{signal:AbortSignal.timeout(8000),credentials:'omit',referrerPolicy:'no-referrer'});
    if(!r.ok)throw Error('RSS unavailable');
    const segments=(await r.text()).split('<item>').slice(1);
    if(!segments.length)throw Error('Invalid RSS');
    const rows=[];
    for(const item of segments){
      const field=k=>(item.split('<'+k+'>')[1]||'').split('</'+k+'>')[0].replace(/^<!\[CDATA\[|\]\]>$/g,'').trim();
      const locations=[...item.matchAll(/<himalayasJobs:locationRestriction>([^<]+)<\/himalayasJobs:locationRestriction>/g)].map(m=>m[1].trim());
      const row=remoteJob('Himalayas',{title:field('title'),guid:field('link'),locationRestrictions:locations,
        companyName:field('himalayasJobs:companyName'),description:field('content:encoded')||field('description'),pubDate:Date.parse(field('pubDate'))/1000});
      if(row)rows.push(row);
    }
    return {kind:'Live · RSS ('+segments.length+' recent posts)',rows};
  }catch{}
  try{
    const backup=await readBoard('https://tharunbharath05-dev.github.io/career-radar/data/boards/himalayas.json',AbortSignal.timeout(7000));
    const age=Date.now()-Date.parse(backup.asof);
    if(!Number.isFinite(age)||age>86400000||!backup.jobs.length)throw Error('Expired index');
    return {kind:'Backup · '+new Date(backup.asof).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})+' IST · '+backup.jobs.length+' posts',rows:backup.jobs.map(x=>remoteJob('Himalayas',x)).filter(Boolean)};
  }catch{return {kind:'Unavailable',rows:[]}}
}

async function himalayas(){
  const rows=[],signal=AbortSignal.timeout(28000);
  let pages=0;
  const root='https://himalayas.app/jobs/api';
  for(const mode of ['india','browse']){
    try{
      let cursor='';
      for(let i=0;i<20;i++){
        const url=mode==='india'?root+'/search?country=IN&sort=recent&page='+(i+1):
          root+'?limit=20&'+(cursor?'cursor='+encodeURIComponent(cursor):'offset='+20*i);
        const data=await readBoard(url,signal);
        if(!Array.isArray(data.jobs))throw Error('feed');
        pages++;
        let recent=false;
        for(const item of data.jobs){
          if(Number(item.pubDate)>0&&Number(item.pubDate)*1000<Date.now()-14*86400000)continue;
          recent=true;
          const row=remoteJob('Himalayas',item);
          if(row)rows.push(row);
        }
        cursor=data.nextCursor;
        if(!recent||!data.jobs.length||(i+1)*20>=data.totalCount)break;
      }
      return {kind:mode==='india'?'Live':'Live · global feed filtered for India',rows,pages};
    }catch{if(pages||signal.aborted)break}
  }
  return pages?{kind:'Partial live feed',rows,pages}:himalayasBackup();
}

async function remoteScan(name){
  if(name==='Himalayas')return himalayas();
  const signal=AbortSignal.timeout(30000),rows=[];
  const limit=name==='Jobicy'?5:1;
  for(let n=0;n<limit;n++){
    const url=
      name==='Jobicy'?'https://jobicy.com/api/v2/remote-jobs?count=100&tag='+encodeURIComponent(['AI','artificial intelligence','machine learning','LLM','generative ai'][n]):
      'https://remotive.com/api/remote-jobs';
    try{
      const data=await readBoard(url,signal);
      if(!Array.isArray(data.jobs))throw Error('Invalid feed');
      for(const item of data.jobs){
        const row=remoteJob(name,item);
        if(row)rows.push(row);
      }

    }catch{
      return {rows,kind:n?'Partial live feed':'Unavailable'};
    }
  }
  return {rows,kind:'Live'};
}
function scanMerge(base,arrivals,{restore=false}={}){
  const combined=base.slice(),byURL=new Map(),byId=new Map(),keys=new Set();
  const identity=j=>j.job_id&&j.job_id!=='Not published'?employerId(j.company)+'/'+j.job_id:'';
  function index(j){
    const url=scanIdentity(j),id=identity(j);
    if(url)byURL.set(url,j);
    if(id)byId.set(id,j);
    for(const u of Object.values(j.portal_links||{}))if(safeLink(u))byURL.set(scanIdentity({apply_url:u}),j);
  }
  combined.forEach(index);
  for(const j of arrivals){
    if(!j||j.closed||roleState(j)==='excluded'||!safeLink(j.apply_url))continue;
    let old=byURL.get(scanIdentity(j))||byId.get(identity(j));
    if(!old){
      combined.push(j);index(j);old=j;
    }else{
      if(restore){keys.add(key(old));continue}
      if(old.closed&&(!j.last_seen||j.last_seen<=old.closed_on)){continue}
      if(old.closed&&j.last_seen>old.closed_on&&j.origin==='Official ATS feed'){delete old.closed;delete old.closed_on}
      if(j.origin!=='CSV baseline'&&(!old.last_seen||j.last_seen>=old.last_seen||old.origin==='CSV baseline')){
        const preserved={key:key(old),first_seen:old.first_seen||j.first_seen,portals:[...new Set([...(old.portals||[]),...(j.portals||[])])]};
        Object.assign(old,j,preserved);
      }
      if(j.first_seen&&(!old.first_seen||old.first_seen>j.first_seen))old.first_seen=j.first_seen;
      if(j.last_seen&&(!old.last_seen||old.last_seen<j.last_seen))old.last_seen=j.last_seen;
      if(j.experience&&!/not specified|see official|not confirmed/i.test(j.experience))old.experience=j.experience;
      if(!aiRole(old)&&aiRole(j)){old.title=j.title;old.summary=j.summary} if(j.portals?.length)old.portals=[...new Set([...(old.portals||[]),...j.portals])];
      if(!old.in_scope){old.in_scope=true;old.cities=j.cities}
    }
    keys.add(key(old));
  }
  return {combined,keys};
}
function scanReport(entries){
  $('sourceReport').replaceChildren(...entries.map(([name,mode,n])=>{
    const row=document.createElement('div'),label=document.createElement('b'),result=document.createElement('span');
    label.textContent=name;result.textContent=mode+(n==null?'':' · '+n);
    result.className=mode==='Live'?'live':/unavailable|partial|no records/i.test(mode)?'offline':'';
    row.append(label,result);return row;
  }));
}
function scanSummary(report,count,added,stamp){
  const live=report.filter(x=>x[1].startsWith('Live')).length;
  $('scanMessage').textContent=count+(count===1?' match · ':' matches · ')+added+' newly added';
  $('scanHint').textContent=stamp+' IST · '+live+' live feeds. Other sources use published records or are unavailable. See source details below.';
  $('scanTab').hidden=false;$('seeResults').hidden=false;scanNew=added;scanReport(report);
}
function restoreScan(){
  try{
    const saved=JSON.parse(localStorage.getItem(scanStore));
    if(!saved||!Array.isArray(saved.rows)||!Array.isArray(saved.report))return;
    const merged=scanMerge(jobs,saved.rows,{restore:true});
    jobs=merged.combined;latestKeys=merged.keys;
    scanSummary(saved.report,saved.rows.filter(j=>roleState(j)==="match").length,saved.added,saved.stamp);
  }catch{ /* No usable local search yet. */ }
}


async function employerScan(name){
  const result=await scoutLookup(name);
  const live=result.source.startsWith('Live employer board');
  if(result.partial&&!result.rows.length)return {kind:'Unavailable',rows:[]};
  const date=result.source.match(/\d{4}-\d{2}-\d{2}/)?.[0]||'';
  const rows=result.rows.map(j=>scanRow(j,name,live?'Official ATS feed':'Employer index',
    live?istDate():j.last_seen||date||'Unknown')).filter(Boolean);
  return {kind:live?'Live':date?'Index '+date:'Previous records',rows};
}
async function searchLinked(){
  const button=$('runJobs'),progress=$('scanProgress'),message=$('scanMessage'),hint=$('scanHint');
  if(button.disabled)return;
  button.disabled=true;button.querySelector('span').textContent='Searching…';
  $('import').disabled=true;$('seeResults').hidden=true;
  try{
    await feedReady;
    message.textContent='Checking linked sources…';hint.textContent='Fetching public openings and the latest published alerts.';
    let feed;
    try{feed=await readBoard('./data/jobs.json',AbortSignal.timeout(10000))}catch{}
    const archive=Array.isArray(feed?.jobs)?feed.jobs:jobs;
    const previous=new Set(jobs.map(scanIdentity).filter(Boolean));
    const names=[...document.querySelectorAll('.sourceLinks a')].map(el=>el.dataset.name||el.textContent);
    const labels=['Sarvam AI','Bolna AI','Sycamore','Trail','Handshake','OpenAI','Brillio','Rubrik','Okta','Databricks',
      'Aera Technology','Mindtickle','Safe Security','100ms','Lynx Analytics','UptimeAI'];
    const employers=[...new Set([...labels,...Object.values(siteIndexes),'Accenture'])];
    const tasks=[...remoteNames],report=[],matches=[];
    const cached=j=>portalJob(j)&&!j.closed&&recentlySeen(j)&&roleState(j)!=="excluded"&&safeLink(j.apply_url);
    const previousRoles=archive.filter(cached);
    for(const name of names.filter(n=>!remoteNames.includes(n))){
      const rows=previousRoles.filter(j=>j.portals?.includes(name));
      report.push([name,rows.length?(feed?'Published alerts':'Local records'):'No records',rows.filter(j=>roleState(j)==='match').length]);
      matches.push(...rows);
    }
    
    progress.max=tasks.length;progress.value=0;progress.hidden=false;
    let cursor=0;
    async function worker(){
      while(cursor<tasks.length){
        const name=tasks[cursor++],remote=remoteNames.includes(name);
        let result;
        try{result=remote?await remoteScan(name):await employerScan(name)}
        catch{result={kind:'Unavailable',rows:[]}}
        if(result.kind==='Unavailable'||result.kind==='Partial live feed'){
          const fallback=previousRoles.filter(j=>remote?j.portals?.includes(name):employerId(j.company)===employerId(name)&&j.origin!=='CSV baseline');
          if(fallback.length){result.rows.push(...fallback);result.kind+=' · prior records'}
        }
        const unique=new Map(result.rows.map(j=>[scanIdentity(j),j]));
        report.push([name,result.kind,[...unique.values()].filter(j=>roleState(j)==='match').length]);matches.push(...unique.values());
        progress.value++;
        message.textContent='Checked '+progress.value+' of '+tasks.length+' feeds and indexes';
        hint.textContent=name+' · '+result.kind+' · '+report.at(-1)[2]+' matches';
        scanReport(report);
      }
    }
    await Promise.all(Array.from({length:4},worker));
    const merged=scanMerge(jobs,matches);
    jobs=merged.combined;latestKeys=merged.keys;
    const allRows=jobs.filter(j=>latestKeys.has(key(j)));
    const rows=allRows.filter(j=>roleState(j)==='match');
    const added=rows.filter(j=>!previous.has(scanIdentity(j))).length;
    const stamp=new Date().toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'});
    report.sort((a,b)=>a[0].localeCompare(b[0]));
    scanSummary(report,rows.length,added,stamp);
    if(!imported){
      try{localStorage.setItem(scanStore,JSON.stringify({rows:allRows,report,added,stamp}))}
      catch{hint.textContent+=' Storage full. Export CSV to keep these results.'}
    }else{hint.textContent+=' Export CSV to keep the combined results.'}
    updateSources();scoutSuggestions();
    for(const id of ['search','category','city','dateFilter','portal'])$(id).value='';
    $('savedOnly').checked=false;$('sort').value='new';
    setView('scan');history.replaceState(null,'','#scan');
  }catch{
    message.textContent='Search interrupted';hint.textContent='Your existing records are still available. Try refreshing public feeds again.';
  }finally{
    progress.hidden=true;button.disabled=false;$('import').disabled=false;
    button.querySelector('span').textContent='Refresh public feeds';
  }
}
$('runJobs').onclick=searchLinked;

