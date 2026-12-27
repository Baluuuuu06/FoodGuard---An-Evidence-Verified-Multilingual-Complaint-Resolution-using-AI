export function stageState(item, job, current, index) {
  if (current < 0) return 'Pending';
  if (index === 2 && current <= 3 && /failed/i.test(item.status + ' ' + (job?.status || ''))) return 'Failed';
  if (index > current) return 'Pending';
  if (index === 3 && current > 3) {
    if (!item.reviewer_id) return 'Unconfirmed';
    if (item.reviewer_id.startsWith('system:')) return 'Skipped';
  }
  if (index < current || item.status === 'Resolved') return 'Complete';
  if (['Escalated', 'Needs More Evidence'].includes(item.status)) return 'Attention';
  return index === 3 ? 'Review' : 'Current';
}
