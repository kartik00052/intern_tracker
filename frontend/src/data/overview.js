import { internships, linkChecks } from './internships.js';
import { crawlRuns } from './crawlRuns.js';

const atsProviders = ['greenhouse', 'lever', 'ashby', 'smartrecruiters', 'generic'];
const statuses = ['live', 'redirected', 'closed', 'dead'];
const monthNames = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const dayAtOffset = (offset) => new Date(Date.now() + offset * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
const dateKey = (value) => value.slice(0, 10);

const discoveryDates = Array.from({ length: 30 }, (_, index) => dayAtOffset(index - 29));
const discovery = discoveryDates.map((date) => ({
  date,
  label: `${monthNames[Number(date.slice(5, 7)) - 1]} ${date.slice(8)}`,
  discovered: internships.filter((internship) => dateKey(internship.discovered_at) === date).length,
  published: internships.filter((internship) => dateKey(internship.posted_at) === date).length,
}));

const statusById = new Map(internships.map((internship) => [internship.id, internship.status]));
const linkHealth = statuses.map((status) => {
  const count = linkChecks.filter((check) => statusById.get(check.internship_id) === status).length;
  return {
    status,
    label: status.charAt(0).toUpperCase() + status.slice(1),
    count,
    percent: Math.round((count / linkChecks.length) * 1000) / 10,
  };
});

const discoveredWithin = (hours) => internships.filter((internship) => Date.now() - Date.parse(internship.discovered_at) <= hours * 60 * 60 * 1000).length;
const newIds = internships
  .filter((internship) => internship.status === 'live')
  .sort((a, b) => Date.parse(b.discovered_at) - Date.parse(a.discovered_at))
  .slice(0, 8)
  .map((internship) => internship.id);
const lastCrawlStarted = crawlRuns.reduce((latest, run) => Math.max(latest, Date.parse(run.started_at)), 0);

const medianOf = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[middle - 1] + sorted[middle]) / 2 : sorted[middle];
};

const medianVerifyMinutes = medianOf(internships.map((internship) => (Date.parse(internship.last_verified_at) - Date.parse(internship.discovered_at)) / 60000));
const newCompanies7d = new Set(
  internships
    .filter((internship) => Date.now() - Date.parse(internship.discovered_at) <= 7 * 24 * 60 * 60 * 1000)
    .map((internship) => internship.company_id),
).size;
const verifiedAt = internships.reduce((latest, internship) => (internship.last_verified_at > latest ? internship.last_verified_at : latest), '');

const atsBreakdown = atsProviders.map((ats) => {
  const count = internships.filter((internship) => internship.ats === ats).length;
  return { ats, count, share: Math.round((count / internships.length) * 1000) / 10 };
});

const linkById = new Map(linkChecks.map((check) => [check.internship_id, check]));
const crawledRecords = internships.filter((internship) => internship.source_records.length > 0);
const extractedRecords = crawledRecords.filter((internship) => internship.title && internship.location && internship.apply_url && internship.skills.length > 0);
const normalizedRecords = extractedRecords.filter((internship) => internship.normalized_title && atsProviders.includes(internship.ats) && internship.content_hash);
const verifiedRecords = normalizedRecords.filter((internship) => {
  const check = linkById.get(internship.id);
  return Boolean(check) && Date.parse(check.checked_at) >= Date.parse(internship.discovered_at);
});
const publishedRecords = verifiedRecords.filter((internship) => internship.status === 'live');

const stageRows = [
  ['discover', 'Discover', 'Found public postings across adapters and job boards.', internships],
  ['crawl', 'Crawl', 'Fetched posting pages and ATS payloads.', crawledRecords],
  ['extract', 'Extract', 'Parsed structured fields from each posting.', extractedRecords],
  ['normalize', 'Normalize', 'Mapped titles, locations, stipends, and skills.', normalizedRecords],
  ['verify', 'Verify', 'Checked application links and freshness signals.', verifiedRecords],
  ['publish', 'Publish', 'Published verified internships to the feed.', publishedRecords],
];

const stages = stageRows.map(([key, name, description, records], index) => ({
  key,
  name,
  count: records.length,
  description,
  discarded: index === 0 ? 0 : stageRows[index - 1][3].length - records.length,
}));

export const pipelineData = {
  stages,
  discovered: stages[0].count,
  discarded: stages.reduce((total, stage) => total + stage.discarded, 0),
  published: stages[stages.length - 1].count,
  lastCrawlAt: new Date(lastCrawlStarted).toISOString(),
};

export const overviewData = {
  liveCount: publishedRecords.length,
  totalRecords: internships.length,
  verifiedAt,
  lastCrawlAt: pipelineData.lastCrawlAt,
  discovered24h: discoveredWithin(24),
  discovered7d: discoveredWithin(24 * 7),
  newCompanies7d,
  medianVerifyMinutes,
  discovery,
  atsBreakdown,
  linkHealth,
  stages,
  newIds,
};
