import { pathToFileURL } from 'url';
const companyId = 'b7257213-9182-4f87-bb93-d8902fedb24e';
const wanted = new Set(['AJL-340','AJL-341','AJL-342','AJL-343','AJL-344']);
const [{ loadConfig }, { createDb }] = await Promise.all([
  import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/server/dist/config.js').href),
  import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/db/dist/index.js').href),
]);
const { issueService } = await import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/server/dist/services/issues.js').href);
const cfg = loadConfig();
const db = createDb(cfg.databaseUrl);
const svc = issueService(db);
const issues = await svc.list(companyId, {});
const rows = issues.filter((x) => wanted.has(x.identifier)).map((x) => ({identifier:x.identifier,title:x.title,status:x.status,priority:x.priority,assigneeAgentId:x.assigneeAgentId})).sort((a,b)=>a.identifier.localeCompare(b.identifier));
console.log(JSON.stringify(rows, null, 2));
