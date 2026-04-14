import { pathToFileURL } from 'url';

const companyId = 'b7257213-9182-4f87-bb93-d8902fedb24e';
const createdByAgentId = '2cddcb0f-0fab-46c1-bdcf-42495ff72fa6'; // Lisa

const issuesToCreate = [
  {
    title: 'Implement sales-order reconciliation lane for void/cancel/missing-upstream truth',
    description: [
      'Context: overnight parity will eventually handle historical pull, so daytime ERP work should move from create-only backfill to reconciliation.',
      '',
      'Build the smallest safe sales-order reconciliation lane that:',
      '- revisits existing sales orders instead of skipping them',
      '- refreshes status fields for existing records',
      '- picks up void/cancel transitions',
      '- records last_seen_in_gsa_at and missing_upstream_count',
      '- tombstones repeated upstream misses instead of deleting rows',
      '- keeps backfill and reconciliation as separate commands',
      '',
      'Grounding:',
      '- use the saved plan at `/srv/dna-erp/docs/plans/2026-04-13-sync-reconciliation-plan.md`',
      '- schema already has `status`, `cancel_date`, and `workflow_status` on sales_orders',
      '- current create-only skip behavior is the known blocker',
      '',
      'Done when:',
      '- a dedicated reconcile-orders command exists',
      '- existing rows update instead of always skipping',
      '- repeated misses become tombstones / missing_upstream, not destructive deletes',
      '- proof is posted with DB output and exact commands',
    ].join('\n'),
    status: 'todo',
    priority: 'high',
    assigneeAgentId: '163c6fc5-f203-4470-a51f-37032495bb5e', // ERPDev
  },
  {
    title: 'Implement invoice reconciliation lane with lifecycle state separate from payment state',
    description: [
      'Context: invoice pagination blindness is fixed, but lifecycle truth still needs reconciliation instead of assuming list sync alone is enough.',
      '',
      'Build the smallest safe invoice reconciliation lane that:',
      '- keeps `payment_status` for financial state only',
      '- adds lifecycle/workflow state for invoices',
      '- records last_seen_in_gsa_at and missing_upstream_count',
      '- reconciles existing invoices by page window',
      '- picks up void / missing-upstream transitions safely',
      '- uses repeated misses before tombstoning',
      '',
      'Grounding:',
      '- use the saved plan at `/srv/dna-erp/docs/plans/2026-04-13-sync-reconciliation-plan.md`',
      '- invoice pagination is already fixed on `/srv/dna-erp`',
      '- current requirement is lifecycle truth, not just deeper ingestion',
      '',
      'Done when:',
      '- a dedicated reconcile-invoices command exists',
      '- lifecycle state is separate from payment state',
      '- repeated misses tombstone instead of delete',
      '- proof is posted with DB output and exact commands',
    ].join('\n'),
    status: 'todo',
    priority: 'high',
    assigneeAgentId: 'd9037ed9-3ebb-4c30-ab21-e8dc9ebb120b', // DERPdev
  },
  {
    title: 'Build sync exception queue and parity health surfaces for orders + invoices',
    description: [
      'Context: once overnight parity is running, the daytime value shifts to exception handling and proof surfaces.',
      '',
      'Build the first operator-facing surfaces for:',
      '- orders/invoices missing_upstream counts',
      '- void/cancel mismatches',
      '- repeated sync failures',
      '- stale last_seen / last_synced windows',
      '- queue views for records needing manual investigation',
      '',
      'This should favor usefulness over polish. Start with small internal admin surfaces and/or API summaries that can support AJ App parity dashboards later.',
      '',
      'Done when:',
      '- there is a concrete place to see exception counts and representative rows',
      '- the result separates normal backlog from actual parity risk',
      '- proof is posted with curl/DB evidence and screenshots if applicable',
    ].join('\n'),
    status: 'todo',
    priority: 'high',
    assigneeAgentId: '163c6fc5-f203-4470-a51f-37032495bb5e', // ERPDev
  },
  {
    title: 'Build after-hours sync operations lane: start/stop/status/report scaffolding for proven runners',
    description: [
      'Context: we are planning for overnight parity windows. The ops lane needs to make proven runners observable and schedulable without daytime babysitting.',
      '',
      'Build platform scaffolding for proven sync commands/runners:',
      '- clean start/stop/status wrappers',
      '- log paths and state file conventions',
      '- disabled-by-default timer scaffolding where appropriate',
      '- summary/report generation that can be checked the next day',
      '- no duplicate starts, clear stop behavior, restart instructions',
      '',
      'Scope guard:',
      '- this is platform/operations support for proven sync lanes',
      '- do not absorb ERP domain logic here',
      '',
      'Done when:',
      '- the lane can be turned on/off cleanly after proof',
      '- status/report checks are easy and documented',
      '- proof is posted with service/timer/log output',
    ].join('\n'),
    status: 'todo',
    priority: 'medium',
    assigneeAgentId: 'aad79228-d1fa-46ef-86f7-8e70564e9059', // SysOps
  },
  {
    title: 'Define daytime AJL workstack for the post-overnight-parity Paperclip lane',
    description: [
      'Context: once overnight parity owns historical sync load, the daytime Paperclip lane should focus on higher-value work instead of raw ingestion babysitting.',
      '',
      'Produce the operating workstack Boss Baby will route against:',
      '1. reconciliation correctness',
      '2. user-visible ERP parity',
      '3. exception handling and repair',
      '4. operator/reporting surfaces',
      '5. new workflow implementation',
      '',
      'Output should be practical routing guidance, not theory:',
      '- which tasks go to ERPDev',
      '- which go to DERPdev',
      '- which stay with SysOps',
      '- which should be reserved for overnight only',
      '',
      'Done when:',
      '- the board has a clear daytime routing model for the team',
      '- Lisa can use it immediately at 5 PM usage turn',
    ].join('\n'),
    status: 'todo',
    priority: 'medium',
    assigneeAgentId: '8e938ebd-672a-4f05-a394-ed4ce71dbec0', // Boss Baby
  },
];

const [{ loadConfig }, { createDb }] = await Promise.all([
  import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/server/dist/config.js').href),
  import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/db/dist/index.js').href),
]);
const { issueService } = await import(pathToFileURL('/home/lee/paperclip-local/node_modules/@paperclipai/server/dist/services/issues.js').href);

const cfg = loadConfig();
if (!cfg.databaseUrl) throw new Error('No Paperclip database URL resolved at runtime');
const db = createDb(cfg.databaseUrl);
const svc = issueService(db);

const existing = await svc.list(companyId, {});
const existingTitles = new Set(existing.map((x) => x.title));

const results = [];
for (const issue of issuesToCreate) {
  if (existingTitles.has(issue.title)) {
    results.push({ title: issue.title, action: 'skipped_existing' });
    continue;
  }
  const created = await svc.create(companyId, {
    ...issue,
    createdByAgentId,
    createdByUserId: null,
  });
  results.push({
    title: created.title,
    action: 'created',
    id: created.id,
    identifier: created.identifier,
    assigneeAgentId: created.assigneeAgentId,
    status: created.status,
    priority: created.priority,
  });
}

console.log(JSON.stringify(results, null, 2));
process.exit(0);
