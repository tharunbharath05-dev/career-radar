const $=id=>document.getElementById(id);let jobs=[],lastSync='',imported=false,scanNew=null,feedCoverage='No automatic scan metadata available';
function parseCSV(str){str=str.replace(/^\uFEFF/,'');let rows=[],row=[],value='',quoted=false;for(let i=0;i<str.length;i++){let c=str[i];if(quoted){if(c==='"'&&str[i+1]==='"'){value+='"';i++;}else if(c==='"')quoted=false;else value+=c;}else if(c==='"')quoted=true;else if(c===','){row.push(value);value='';}else if(c==='\n'){row.push(value.replace(/\r$/,''));rows.push(row);row=[];value='';}else value+=c;}if(row.length||value){row.push(value);rows.push(row);}let headers=rows.shift()||[];return rows.filter(r=>r.length>1).map(r=>Object.fromEntries(headers.map((h,i)=>[h,r[i]||''])));}
function baseline(rows){return rows.map((r,i)=>({key:'baseline:'+i,title:r.Title||'',company:r.Company||'',job_id:r['Employer Job ID']||'Not published',location:r.Location||'',experience:r.Experience||'',summary:r.Summary||'',apply_url:r['Apply link']||'',fit:Number(r['Fit /100'])||0,match:r['Why I match']||'',gaps:r['Missing requirements']||'',category:r.Category||'Good Match',role_focus:r['Role focus']||'',first_seen:r['Checked date']||'2026-12-15',status:'Historical baseline — recheck official link',origin:'CSV baseline',progress:r.Progress||'Not started',saved:r.Saved==='Yes'}));}
function escapeHTML(s){return String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));}
function safeLink(raw){try{let u=new URL(raw);return u.protocol==='https:'?u.href:''}catch{return ''}}
function key(j){return j.key||j.apply_url||j.company+':'+j.job_id}
function overrides(){try{return JSON.parse(localStorage.getItem('career-radar-tracker-v1'))||{}}catch{return {}}}
function change(j,field,value){let all=overrides(),k=key(j);all[k]={...(all[k]||{}),[field]:value};localStorage.setItem('career-radar-tracker-v1',JSON.stringify(all));render();}
function state(j,field){return overrides()[key(j)]?.[field]??j[field]}
const views = {
  matches: 'AI and Python openings in the four selected cities and remote India. Dates show when a listing was first added.',
  alerts: 'Portal listings may have expired. Check the vacancy and India eligibility on the original site.',
  employer: 'Official job board feeds and employer listings. Check the last seen date before applying.',
  history: 'All tracked roles, including older entries outside the current search.'
};
let view = 'matches';
const scoped = () => jobs.filter(j => j.in_scope === true);
const cityOptions = j => view === 'history' ? [j.location] : j.cities || [];
function updateLocation(){
  const selected=$('city').value;
  const cities=[...new Set(jobs.flatMap(cityOptions).filter(Boolean))].sort();
  $('city').replaceChildren(new Option('All locations',''),...cities.map(c=>new Option(c,c)));
  $('city').value=cities.includes(selected)?selected:'';
}
function setView(name){
  view=Object.hasOwn(views,name) ? name : 'matches';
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
  const rows=scoped();
  const options=[new Option('All portals','')];
  for(const a of document.querySelectorAll('.sourceLinks a')){
    const name=a.dataset.name || a.textContent;
    a.dataset.name=name;
    const count=rows.filter(j=>j.portals?.includes(name)).length;
    a.textContent=name+' · '+count+' ↗';
    options.push(new Option(name+' ('+count+')',name));
  }
  $('portal').replaceChildren(...options);
}
function visible(j){
  if(view==='history')return true;
  if(!j.in_scope)return false;
  if(view==='employer')return ['Verified employer listing','Official ATS feed'].includes(j.origin);
  if(view==='alerts'&&!j.portals?.length)return false;
  return !$('portal').value || j.portals?.includes($('portal').value);
}
function istDate(value=new Date()){let parts=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(value);return ['year','month','day'].map(k=>parts.find(p=>p.type===k).value).join('-');}
function addedDate(j){let v=j.first_seen||'';if(/^\d{4}-\d{2}-\d{2}$/.test(v))return v;let d=new Date(v);return Number.isNaN(d.getTime())?'':istDate(d);}
function dateMatches(j,filter,today=istDate()){if(!filter)return true;let day=addedDate(j);if(!day)return false;let diff=(Date.parse(today)-Date.parse(day))/86400000;return filter==='today'?diff===0:filter==='yesterday'?diff===1:diff>=0&&diff<Number(filter);}
function render(){let q=$('search').value.trim().toLowerCase(),cat=$('category').value,city=$('city').value;let filtered=jobs.filter(j=>visible(j)&&(!q||[j.title,j.company,j.location,j.job_id,j.role_focus].join(' ').toLowerCase().includes(q))&&(!cat||j.category===cat)&&(!city||cityOptions(j).includes(city))&&dateMatches(j,$('dateFilter').value)&&(!$('savedOnly').checked||state(j,'saved')));let sort=$('sort').value;filtered.sort((a,b)=>sort==='company'?a.company.localeCompare(b.company):sort==='new'?(b.first_seen||'').localeCompare(a.first_seen||''):b.fit-a.fit);const pool=view==='history'?jobs:scoped();$('total').textContent=pool.length;$('priority').textContent=pool.filter(j=>j.category==='Apply First').length;let discovered=pool.filter(j=>j.origin!=='CSV baseline');$('new').textContent=discovered.filter(j=>dateMatches(j,'today')).length;$('newCaption').textContent='Added '+istDate()+' (India time)';$('allNew').textContent=pool.filter(j=>j.portals?.length).length;$('scanNew').textContent=scanNew??'—';$('feedCoverage').textContent=feedCoverage;$('saved').textContent=pool.filter(j=>state(j,'saved')).length;$('showing').textContent='('+filtered.length+')';$('empty').hidden=filtered.length>0;
$('cards').innerHTML=filtered.map(j=>{let k=encodeURIComponent(key(j)),url=safeLink(j.apply_url),status=j.origin==='CSV baseline'?'Baseline · needs recheck':(j.origin==='Official ATS feed'?'Official ATS feed':j.origin)+' · last seen '+(j.last_seen||j.first_seen||'');let steps=['Not started','Applied','Interview','Offer','Rejected'];return '<article class="card"><div class="cardtop"><div><div class="company">'+escapeHTML(j.company)+'</div><h3>'+escapeHTML(j.title)+'</h3></div><div class="fit"><b>'+escapeHTML(j.fit)+'</b><small>FIT / 100</small></div></div><div class="badges"><span class="badge '+(j.category==='Apply First'?'good':'')+'">'+escapeHTML(j.category)+'</span><span class="badge '+(!j.alert&&j.origin!=='CSV baseline'?'good':'warn')+'">'+escapeHTML(status)+'</span></div><div class="meta">⌖ '+escapeHTML(j.location||'India')+'　•　'+escapeHTML(j.experience||'Experience not specified')+'</div><div class="id"><b>Job ID:</b> '+escapeHTML(j.job_id||'Not published')+'</div><div class="meta">Added on: '+escapeHTML(addedDate(j)||'Unknown')+'</div><p class="description">'+escapeHTML(j.summary||(j.alert?'Portal alert · Check availability and eligibility on the listing.':'See the original job posting for requirements.'))+'</p><button class="expand" data-key="'+k+'">Show match analysis + gaps ▾</button><div class="details" id="details-'+k+'" hidden><b>Why it matches:</b><br>'+escapeHTML(j.match||'The fit score uses public role keywords. Check the full requirements.')+'<br><br><b>Gaps / limitations:</b><br>'+escapeHTML(j.gaps||'Not individually assessed. Review experience and required technologies.')+'</div>'+Object.entries(j.portal_links||{}).map(([name,link])=>'<div class="meta"><a target="_blank" rel="noopener noreferrer" href="'+escapeHTML(safeLink(link))+'">'+escapeHTML(name)+' listing ↗</a></div>').join('')+(j.source_url?'<div class="meta">Source: <a href="'+escapeHTML(safeLink(j.source_url))+'" target="_blank" rel="noopener noreferrer">'+escapeHTML(j.origin)+'</a></div>':'')+'<div class="cardfoot"><div><button class="save" data-save="'+k+'">'+(state(j,'saved')?'♥ Saved':'♡ Save')+'</button> <select class="track" data-track="'+k+'">'+steps.map(x=>'<option '+(state(j,'progress')===x?'selected':'')+'>'+x+'</option>').join('')+'</select></div>'+(url?'<a class="apply" href="'+escapeHTML(url)+'" target="_blank" rel="noopener noreferrer">'+(j.alert?'View listing':'Apply')+' ↗</a>':'<span class="badge warn">No verified link</span>')+'</div></article>';}).join('');
document.querySelectorAll('[data-save]').forEach(el=>el.addEventListener('click',()=>{let j=jobs.find(j=>key(j)===decodeURIComponent(el.dataset.save));if(j)change(j,'saved',!state(j,'saved'))}));document.querySelectorAll('[data-track]').forEach(el=>el.addEventListener('change',()=>{let j=jobs.find(j=>key(j)===decodeURIComponent(el.dataset.track));if(j)change(j,'progress',el.value)}));document.querySelectorAll('[data-key]').forEach(el=>el.addEventListener('click',()=>{let id='details-'+el.dataset.key;let box=document.getElementById(id);if(box)box.hidden=!box.hidden;}));}
function toCSV(rows){let hdr=['Rank','Title','Company','Employer Job ID','Location','Experience','Summary','Apply link','Fit /100','Why I match','Missing requirements','Category','Role focus','Checked date','Verification','Progress','Saved'];let vals=rows.map((j,i)=>[i+1,j.title,j.company,j.job_id,j.location,j.experience,j.summary,j.apply_url,j.fit,j.match,j.gaps,j.category,j.role_focus,j.first_seen,j.status,state(j,'progress'),state(j,'saved')?'Yes':'No']);return [hdr,...vals].map(row=>row.map(x=>'"'+String(x??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');}
$('export').onclick=()=>{let blob=new Blob(['\ufeff'+toCSV(jobs)],{type:'text/csv;charset=utf-8'}),a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='Career_Radar_Backup_'+new Date().toISOString().slice(0,10)+'.csv';a.click();URL.revokeObjectURL(a.href)};
$('import').onchange=async e=>{let f=e.target.files[0];if(!f)return;let r=parseCSV(await f.text());if(!r.length){alert('No jobs found in file');return;}jobs=baseline(r);scanNew=null;feedCoverage='Imported CSV; no automatic scan metadata';imported=true;lastSync='Imported CSV locally · not uploaded to GitHub';$('notice').textContent=lastSync;updateSources();setView('history');};
['portal','search','category','city','sort','savedOnly','dateFilter'].forEach(id=>$(id).addEventListener(id==='search'?'input':'change',render));
async function init() {
  const response = await fetch('./data/jobs.json', {cache: 'no-store'});
  if (!response.ok) throw Error('Unable to load the published job feed');
  const feed = await response.json();
  jobs = feed.jobs || [];
  scoutSuggestions();
  scanNew = feed.new_jobs ?? null;
  const failed = feed.sources_failed || [];
  feedCoverage = (feed.sources_ok ?? 0) + ' / ' + (feed.sources_total ?? '?') + ' automatic feeds checked. ' +
    (failed.length ? 'Failed: ' + failed.join('; ') : 'No reported feed failures.');
  const stamp = feed.updated_at ? new Date(feed.updated_at).toLocaleString('en-IN',{timeZone:'Asia/Kolkata',day:'numeric',month:'short',hour:'numeric',minute:'2-digit'})+' IST' : 'unknown';
  lastSync = 'Automatic feeds · ' + stamp +
    ' · ' + (feed.sources_ok ?? 0) + ' feeds loaded';
  $('notice').textContent = lastSync + ' · Employer links may change';
  $('sync').textContent = lastSync;
  if(feed.portal_scan) $('notice').textContent='Portal scan · '+feed.portal_scan+' IST  /  '+lastSync;
  updateSources();
  setView(location.hash.slice(1));
}
init().catch(e=>{$('notice').textContent='Unable to load job data: '+e.message;});

// Company Scout uses public postings only. Profile inputs stay in the browser.
const boards = {
  'sarvam ai':['ashby','sarvam'], 'bolna ai':['ashby','bolna'], sycamore:['ashby','sycamore'],
  trail:['ashby','trailhq'], handshake:['ashby','handshake'], openai:['ashby','openai'],
  brillio:['lever','brillio-2'], rubrik:['greenhouse','rubrik'], okta:['greenhouse','okta'],
  databricks:['greenhouse','databricks']
};
function companyKey(name){
  return String(name||'').toLowerCase().replace(/&/g,' and ').replace(/[^a-z0-9]+/g,' ').trim()
    .replace(/(?: (?:private|pvt|ltd|limited|inc|llc|corp|corporation|india))+$/,'');
}
function screening(j,years){
  const title=j.title||'', desc=j.summary||'', loc=j.location||'';
  if(!j.in_scope && !j.live)return null;
  if(j.live){
    const city=/\b(bengaluru|bangalore|chennai|hyderabad|coimbatore)\b/i.test(loc);
    const remote=/\bindia\b/i.test(loc)&&/\b(remote|work from home)\b/i.test(loc)&&!/\b(hybrid|non.remote|not remote|on.site)\b/i.test(loc);
    if(!city&&!remote)return null;
    if(!/\b(ai|gen[ -]?ai|artificial intelligence|machine learning|ml|agentic|llms?|python|rag|fastapi|django|nlp)\b/i.test(title)
      && !(/\b(engineer|developer|scientist)\b/i.test(title)&&/\b(python|fastapi|llms?|langchain|pytorch)\b/i.test(desc.slice(0,1400))))return null;
  }
  if(/\b(senior|sr|staff|principal|lead|manager|director|head|architect|intern|internship|sales|recruiter)\b/i.test(title))return null;
  const exp=[j.experience,title,desc].join(' ');
  const limits=[...exp.matchAll(/\b(\d{1,2})(?:\s*(?:-|–|—|to)\s*(\d{1,2}))?\s*\+?\s*(?:years?|yrs?)\b/gi)]
    .filter(m=>m.index<(j.experience||'').length+title.length+2 || /experience|minimum|at least|working|building|developing|programming/i.test(exp.slice(Math.max(0,m.index-35),m.index+65)));
  if(limits.some(m=>Number(m[1])>years || (m[2]&&Number(m[2])<years)))return null;
  if(/\b(?:ph\.?d|master'?s)\s+(?:degree\s+)?(?:is )?(?:required|mandatory)|\bimmediate joiners? only\b/i.test(exp))return null;
  const skills=[...new Set((title+' '+desc).match(/\b(?:Python|FastAPI|GenAI|AI|OpenAI|LangChain|RAG|SQL|MCP|Azure|AWS|LLMs?|machine learning|agentic)\b/gi)?.map(s=>s.toUpperCase())||[])].slice(0,5);
  const known=limits.length>0||/\b(freshers?|no experience required)\b/i.test(exp);
  const uncertain=/\b(?:notice period|mandatory|only candidates|must have|master'?s|ph\.?d|computer science degree)\b/i.test(exp);
  const likely=known&&skills.length&&!uncertain&&j.origin!=='CSV baseline';
  return {j,likely,reason:[skills.join(' · ')||'Check required skills',limits[0]?.[0]||(known?'Entry level':'Experience unspecified'),uncertain?'Review additional requirements':''].filter(Boolean).join(' · ')};
}
async function boardJobs(name){
  const id=companyKey(name), [provider,slug]=boards[id]||['greenhouse',id.replaceAll(' ','')];
  if(!slug)throw Error('Missing name');
  const signal=AbortSignal.timeout(9500);
  async function read(url){
    const res=await fetch(url,{signal,credentials:'omit',referrerPolicy:'no-referrer'});
    if(!res.ok)throw Error('Board unavailable');
    return res.json();
  }
  const gh='https://boards-api.greenhouse.io/v1/boards/'+slug;
  if(!boards[id]){
    const meta=await read(gh);
    if(!meta.name||companyKey(meta.name)!==id)throw Error('Unverified board');
  }
  const data=await read(provider==='greenhouse'?gh+'/jobs?content=true':provider==='ashby'?
    'https://api.ashbyhq.com/posting-api/job-board/'+slug:'https://api.lever.co/v0/postings/'+slug+'?mode=json');
  return (data.jobs||data).filter(x=>x.isListed!==false).map(x=>({
    live:true,company:name,title:x.title||x.text,
    location:[x.location?.name||x.location||x.categories?.location,...(x.secondaryLocations||[]).map(l=>l.location)].filter(Boolean).join(', '),
    summary:String(x.descriptionPlain||x.content||'').replace(/&lt;.*?&gt;|<[^>]+>|&nbsp;/gi,' '),
    apply_url:x.absolute_url||x.jobUrl||x.hostedUrl,origin:provider
  })).filter(j=>j.title&&safeLink(j.apply_url));
}

function scoutSuggestions(){
  const names=[...new Set([...jobs.filter(j=>j.in_scope).map(j=>j.company),...Object.keys(boards)])].filter(Boolean).sort();
  $('employers').replaceChildren(...names.map(name=>new Option(name,name)));
}
function scoutCard({j,reason}){
  const link=safeLink(j.apply_url);
  const origin=j.live?'Live board · '+j.origin:j.origin+' · '+(j.last_seen||'date unknown');
  return '<article><b>'+escapeHTML(j.title)+'</b><small>'+escapeHTML(j.company+' · '+j.location)+'</small><small>'+escapeHTML(reason)+'</small><small>'+escapeHTML(origin)+'</small>'+
    (link?'<a target="_blank" rel="noopener noreferrer" href="'+escapeHTML(link)+'">Review opening ↗</a>':'')+'</article>';
}
function findMatches(name,years,feed,live){
  const company=companyKey(name);
  const entries=feed.filter(j=>companyKey(j.company)===company);
  const skip=new Set(entries.filter(j=>!['Not started','',undefined,null].includes(state(j,'progress'))).map(j=>j.apply_url));
  const seen=new Set(), result=[];
  for(const j of [...(live||[]),...entries]){
    if(skip.has(j.apply_url)||seen.has(key(j))||seen.has(j.apply_url))continue;
    if(live&&j.origin==='Official ATS feed')continue;
    seen.add(key(j));if(j.apply_url)seen.add(j.apply_url);
    const match=screening(j,years);
    if(match)result.push(match);
  }
  return result;
}
let scoutRun=0;
$('scout').oninput=()=>{scoutRun++;$('scoutResults').replaceChildren();$('scoutStatus').textContent=''};
$('scout').onsubmit=async event=>{
  event.preventDefault();
  const name=$('employerName').value.trim(), years=Number($('years').value),run=++scoutRun;
  const status=$('scoutStatus'),out=$('scoutResults');
  out.replaceChildren();
  if(!companyKey(name)){status.textContent='Enter a company name.';return}
  status.textContent='Checking '+name+' …';
  let live=null;
  try{live=await boardJobs(name)}catch{ /* Keep the local results available. */ }
  if(run!==scoutRun)return;
  const results=findMatches(name,years,jobs,live);
  const likely=results.filter(r=>r.likely),review=results.filter(r=>!r.likely);
  status.textContent=name+' · '+(live?'Checked '+live.length+' live postings and Career Radar.':'Live board unavailable or unsupported. Searched Career Radar only.')+
    ' '+(results.length?'Check the original listing for availability, degree, notice period and pay.':'No matching roles found in these sources. Other openings may exist.');
  const query='"'+name+'" careers ("Python" OR "AI engineer") (Bengaluru OR Chennai OR Hyderabad OR Coimbatore OR "remote India")';
  out.innerHTML='<h3>Likely matches · '+likely.length+'</h3>'+likely.map(scoutCard).join('')+
    (review.length?'<details '+(likely.length?'':'open')+'><summary>Check eligibility · '+review.length+'</summary>'+review.map(scoutCard).join('')+'</details>':'')+
    '<a target="_blank" rel="noopener noreferrer" href="https://www.google.com/search?q='+encodeURIComponent(query)+'">Search the web for more openings ↗</a>';
};
scoutSuggestions();
