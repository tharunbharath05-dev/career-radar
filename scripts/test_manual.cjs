const fs=require('node:fs'),assert=require('node:assert/strict');
const src=fs.readFileSync(__dirname+'/../app.js','utf8');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const flow=fs.readFileSync(__dirname+'/../.github/workflows/update.yml','utf8');
assert(!/^\s*(?:schedule|push|cron):/m.test(flow));
assert(flow.includes('workflow_dispatch:'));
assert(html.includes('id="runJobs"'));assert(html.includes('id="privateSearch"'));
const code=src.slice(0,src.indexOf('const views'))+src.slice(src.indexOf('function istDate'),src.indexOf('function render'))+
 src.slice(src.indexOf('const boards ='),src.indexOf('let scoutRun'))+
 src.slice(src.indexOf('const scanStore'),src.indexOf('function scanReport'));
const {scanMerge,scanRow,remoteJob,scanIdentity}=Function(code+';return {scanMerge,scanRow,remoteJob,scanIdentity}')();
const job={title:'AI developer',location:'Bangalore',apply_url:'https://example.com/jobs/1',job_id:'1'};
const row=scanRow(job,'Example','Official ATS feed','2026-12-16');
assert.deepEqual(row.cities,['Bengaluru']);
assert.equal(scanRow({...job,location:'Pune'},'Example'),null);
assert.equal(scanRow({...job,apply_url:'javascript:bad()'},'Example'),null);
const prev={...row,key:'saved',first_seen:'2026-01-01',progress:'Applied'};
const merged=scanMerge([prev],[row,{...row,apply_url:job.apply_url+'?utm_source=site'}]);
assert.equal(merged.combined.length,1);
assert.equal(merged.combined[0].progress,'Applied');
assert.equal(merged.combined[0].first_seen,'2026-01-01');
assert(merged.keys.has('saved'));
const sample={title:'AI Engineer',companyName:'Example',guid:job.apply_url,locationRestrictions:['IN']};
assert.equal(remoteJob('Himalayas',sample).portals[0],'Himalayas');
assert.equal(remoteJob('Himalayas',{...sample,locationRestrictions:['US']}),null);
assert.equal(remoteJob('Jobicy',{jobGeo:'US',url:job.apply_url,jobTitle:job.title,companyName:'Example'}),null);
assert.equal(remoteJob('Remotive',{candidate_required_location:'Worldwide',url:job.apply_url,title:job.title,company_name:'Example'}).portals[0],'Remotive');
console.log('Manual scan tests passed');
