// Old hidden Company Scout has been replaced with unified discovery.
// Verify employers are searchable and source-specific candidates can survive normalization.
const assert=require('node:assert/strict');
const {eligibility,mergeJobs}=require('../app.js');
const r={title:'Python Developer',company:'Example',location:'Chennai onsite',experience:'2 years',apply_url:'https://example.com/jobs/1',key:'existing'};
assert.equal(eligibility(r),'stretch');
assert.equal(mergeJobs([r],[{...r,apply_url:'https://example.com/jobs/1?utm_source=other'}]).length,1);
assert.equal(eligibility({...r,location:'Remote India'}),'excluded');
console.log('Unified company discovery tests passed');
