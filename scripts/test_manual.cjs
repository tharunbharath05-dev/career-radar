const fs=require('node:fs'),assert=require('node:assert/strict');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const flow=fs.readFileSync(__dirname+'/../.github/workflows/update.yml','utf8');
assert(!/^\s*(?:schedule|cron):/m.test(flow));
assert(flow.includes('workflow_dispatch:'));
assert(html.includes('id="runJobs"'));
assert(html.includes('id="importJob"'));
assert(html.includes('data-tab="hiring"'));
require('./test_workspace.cjs');
