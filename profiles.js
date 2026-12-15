/* Browser-local profiles: no resume or personal details are published to the GitHub repository. */
const CareerProfiles=(()=>{
 const KEY='career-radar-profiles-v1',ACTIVE='career-radar-active-profile-v1';
 const load=()=>{try{let v=JSON.parse(localStorage.getItem(KEY)||'[]');return Array.isArray(v)?v:[]}catch{return []}};
 let profiles=load(),active=localStorage.getItem(ACTIVE)||'bharath',editing=null;
 const split=v=>String(v||'').split(',').map(s=>s.trim()).filter(Boolean);
 const current=()=>active==='bharath'?null:profiles.find(p=>p.id===active)||null;
 const tokens=v=>String(v||'').toLowerCase().replace(/[^a-z0-9+#. ]/g,' ').split(/\s+/).filter(x=>x.length>=2);
 function score(job){
  let p=current();if(!p)return Number(job.fit)||0;
  const title=String(job.title||'').toLowerCase(),combined=(title+' '+String(job.summary||'')+' '+String(job.role_focus||'')).toLowerCase();
  let roles=split(p.roles),skills=split(p.skills),places=split(p.locations);
  let roleMatches=roles.filter(r=>title.includes(r.toLowerCase())||tokens(r).filter(t=>title.includes(t)).length>=Math.max(1,Math.ceil(tokens(r).length*.75)));
  let skillMatches=skills.filter(s=>combined.includes(s.toLowerCase()));
  let locOk=!places.length||places.some(l=>String(job.location||'').toLowerCase().includes(l.toLowerCase())||l.toLowerCase()==='india'&&/india|bengaluru|bangalore|pune|hyderabad|chennai|mumbai|delhi|noida|gurugram|kochi/i.test(job.location||''));
  let n=roleMatches.length?58:skills.length&&skillMatches.length?38:10;
  n+=Math.min(25,roleMatches.length*12)+Math.min(22,skillMatches.length*5);
  if(locOk)n+=8;else n-=30;
  return Math.max(0,Math.min(96,n));
 }
 function relevant(job){let p=current();return !p||score(job)>=35}
 function decorate(job){if(!current())return job;let fit=score(job),category=fit>=85?'Apply First':fit>=70?'Good Match':'Stretch';return {...job,fit,category,match:'Profile-specific keyword match based on entered target roles, skills, and location; not an individual requirements audit.',gaps:'Review job description, required experience and degree. This profile uses the existing AI job feed, not a separate employer-wide search.'}}
 function sync(){
  if(active!=='bharath'&&!current())active='bharath';
  let s=document.getElementById('profileSelect');s.innerHTML='<option value="bharath">Bharath (Original)</option>'+profiles.map(p=>'<option value="'+p.id+'">'+escapeText(p.name)+'</option>').join('');
  s.value=active;document.getElementById('activeProfileName').textContent=current()?.name||'Bharath';
  document.getElementById('editProfile').hidden=!current();
  document.getElementById('profileHelp').textContent=current()?'Separate browser-local tracking. Matches are ranked from the same existing AI job feed; jobs in other fields require additional sources.':'Original Career Radar is preserved. Add a friend profile with separate matches, saved jobs, and tracking. Profile data stays in this browser.';
 }
 function escapeText(x){return String(x).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;','\'':'&#39;'}[c]))}
 function begin(p){editing=p?.id||null;let f=document.getElementById('profileForm');f.hidden=false;document.getElementById('profileName').value=p?.name||'';document.getElementById('profileRoles').value=p?.roles||'';document.getElementById('profileSkills').value=p?.skills||'';document.getElementById('profileLocations').value=p?.locations||'';document.getElementById('profileExperience').value=p?.experience??'';document.getElementById('profileName').focus();}
 function init(){
  sync();document.getElementById('profileSelect').addEventListener('change',e=>{active=e.target.value;localStorage.setItem(ACTIVE,active);sync();if(typeof updateLocation==='function')updateLocation();if(typeof render==='function')render()});
  document.getElementById('addProfile').addEventListener('click',()=>begin(null));
  document.getElementById('editProfile').addEventListener('click',()=>begin(current()));
  document.getElementById('cancelProfile').addEventListener('click',()=>document.getElementById('profileForm').hidden=true);
  document.getElementById('profileForm').addEventListener('submit',e=>{e.preventDefault();let v={id:editing||('profile-'+Date.now().toString(36)),name:document.getElementById('profileName').value.trim(),roles:document.getElementById('profileRoles').value.trim(),skills:document.getElementById('profileSkills').value.trim(),locations:document.getElementById('profileLocations').value.trim(),experience:document.getElementById('profileExperience').value};if(!v.name||!v.roles)return;profiles=profiles.filter(x=>x.id!==v.id);profiles.push(v);active=v.id;localStorage.setItem(KEY,JSON.stringify(profiles));localStorage.setItem(ACTIVE,active);document.getElementById('profileForm').hidden=true;sync();if(typeof updateLocation==='function')updateLocation();if(typeof render==='function')render()});
 }
 return {init,current,score,relevant,decorate,id:()=>active};
})();
document.addEventListener('DOMContentLoaded',()=>CareerProfiles.init());
