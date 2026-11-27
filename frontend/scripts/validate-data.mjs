import { internships, linkChecks } from '../src/data/internships.js';
import { companies } from '../src/data/companies.js';
import { crawlRuns } from '../src/data/crawlRuns.js';
import { overviewData, pipelineData } from '../src/data/overview.js';

const failures = [];
const fail = (id, message) => failures.push(`FAIL ${id}: ${message}`);

const statusSet = new Set(['live', 'redirected', 'closed', 'dead']);
const atsProviders = ['greenhouse', 'lever', 'ashby', 'smartrecruiters', 'generic'];
const atsSet = new Set(atsProviders);
const runStatuses = new Set(['success', 'partial', 'failed']);
const provenanceTokens = new Set(['ats_api', 'json_ld', 'html']);
const nullableFields = ['stipend_min', 'stipend_max', 'currency', 'duration_months', 'deadline', 'experience'];
const nullableTypes = { stipend_min: 'number', stipend_max: 'number', currency: 'string', duration_months: 'number', deadline: 'string', experience: 'string' };
const requiredTypes = {
  id: 'string',
  company_id: 'string',
  company_name: 'string',
  title: 'string',
  location: 'string',
  remote: 'boolean',
  status: 'string',
  ats: 'string',
  apply_url: 'string',
  skills: 'array',
  posted_at: 'string',
  discovered_at: 'string',
  last_verified_at: 'string',
  source_records: 'array',
  content_hash: 'string',
};
const placeholderValues = new Set(['', 'N/A', 'TBD']);

const typeOf = (value) => (Array.isArray(value) ? 'array' : value === null ? 'null' : typeof value);
const isPlainObject = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);
const isFiniteNumber = (value) => typeof value === 'number' && Number.isFinite(value);
const parseDate = (value) => (typeof value === 'string' && value.length > 0 ? Date.parse(value) : NaN);
const dayAtOffset = (offset) => new Date(Date.now() + offset * 24 * 60 * 60 * 1000).toISOString().slice(0, 10);
const labelForDate = (date) => `${['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][Number(date.slice(5, 7)) - 1]} ${date.slice(8)}`;
const medianOf = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  return sorted.length % 2 === 0 ? (sorted[middle - 1] + sorted[middle]) / 2 : sorted[middle];
};

const allowedHosts = new Set(['boards.greenhouse.io', 'jobs.lever.co', 'jobs.ashbyhq.com', 'jobs.smartrecruiters.com']);
for (const company of companies) {
  allowedHosts.add(company.domain.toLowerCase());
  allowedHosts.add(`www.${company.domain.toLowerCase()}`);
}

const isHttpsUrl = (value) => {
  if (typeof value !== 'string' || !value.startsWith('https://') || value.includes('#')) return false;
  const lower = value.toLowerCase();
  if (lower.includes('example.com') || lower.includes('localhost') || lower.includes('127.0.0.1')) return false;
  try {
    const parsed = new URL(value);
    return parsed.protocol === 'https:' && Boolean(parsed.hostname) && !parsed.username && !parsed.password;
  } catch {
    return false;
  }
};

const checkUrl = (value, id, label, requireKnownHost = true) => {
  if (!isHttpsUrl(value)) {
    fail(id, `${label} is not a valid https URL (${String(value)})`);
    return;
  }
  if (!requireKnownHost) return;
  const host = new URL(value).hostname.toLowerCase();
  if (!allowedHosts.has(host) && ![...allowedHosts].some((domain) => host.endsWith(`.${domain}`))) fail(id, `${label} host ${host} is not derived from a company domain or ATS`);
};

const checkUniqueIds = (records, key, collection) => {
  const counts = new Map();
  for (const record of records) counts.set(record[key], (counts.get(record[key]) || 0) + 1);
  for (const [id, count] of counts) {
    if (count > 1) fail(String(id), `duplicate ${key} in ${collection} (${count} occurrences)`);
  }
};

const placeholderPattern = /\b(?:lorem|acme|todo|foo)\b/i;
const localUrlPattern = /example\.com|localhost|127\.0\.0\.1/i;
const checkText = (value, id) => {
  const text = typeof value === 'string' ? value : JSON.stringify(value);
  if (placeholderPattern.test(text)) fail(id, 'contains placeholder text (Lorem/Acme/TODO/foo)');
  if (localUrlPattern.test(text)) fail(id, 'contains placeholder or local URL text');
};

checkUniqueIds(internships, 'id', 'internships');
checkUniqueIds(companies, 'id', 'companies');
checkUniqueIds(crawlRuns, 'id', 'crawl_runs');
checkUniqueIds(linkChecks, 'internship_id', 'link_checks');

const internshipById = new Map(internships.map((internship) => [internship.id, internship]));
const companyById = new Map(companies.map((company) => [company.id, company]));
const checkById = new Map(linkChecks.map((check) => [check.internship_id, check]));
const missing = Object.fromEntries(nullableFields.map((field) => [field, 0]));
const hashGroups = new Map();

for (const internship of internships) {
  const id = internship.id;
  if (!isPlainObject(internship)) {
    fail(String(id), 'internship record must be an object');
    continue;
  }

  for (const [field, expected] of Object.entries(requiredTypes)) {
    if (typeOf(internship[field]) !== expected) fail(id, `required field ${field} must be ${expected}, got ${typeOf(internship[field])}`);
  }
  if (Array.isArray(internship.skills) && internship.skills.some((skill) => typeof skill !== 'string' || skill.trim() === '')) fail(id, 'skills must contain non-empty strings');
  if (!statusSet.has(internship.status)) fail(id, `invalid status ${String(internship.status)}`);
  if (!atsSet.has(internship.ats)) fail(id, `invalid ats ${String(internship.ats)}`);
  if (!companyById.has(internship.company_id)) fail(id, `company_id ${String(internship.company_id)} does not exist`);
  if (!checkById.has(id)) fail(id, 'missing link_check');

  for (const field of nullableFields) {
    const value = internship[field];
    if (value == null) {
      missing[field] += 1;
      continue;
    }
    if (typeof value !== nullableTypes[field]) {
      fail(id, `${field} must be ${nullableTypes[field]} or null`);
      continue;
    }
    if (typeof value === 'string' && (placeholderValues.has(value) || placeholderValues.has(value.trim().toUpperCase()))) fail(id, `${field} has placeholder value ${JSON.stringify(value)}`);
    if ((field === 'stipend_min' || field === 'stipend_max' || field === 'duration_months') && !(value > 0)) fail(id, `${field} must be greater than zero`);
    if (field === 'currency' && !['INR', 'USD'].includes(value)) fail(id, `currency ${value} is not a supported code`);
  }

  const hasMin = internship.stipend_min != null;
  const hasMax = internship.stipend_max != null;
  const hasCurrency = internship.currency != null;
  if (hasMin !== hasMax) fail(id, 'stipend_min and stipend_max must both be null or both set');
  if (hasMin && hasMax && internship.stipend_min > internship.stipend_max) fail(id, 'stipend_min exceeds stipend_max');
  if (hasMin !== hasCurrency) fail(id, 'currency must be present exactly when a stipend is present');

  const posted = parseDate(internship.posted_at);
  const discovered = parseDate(internship.discovered_at);
  const verified = parseDate(internship.last_verified_at);
  for (const [field, value] of [['posted_at', posted], ['discovered_at', discovered], ['last_verified_at', verified]]) {
    if (!Number.isFinite(value)) fail(id, `${field} is not a valid date`);
  }
  if (Number.isFinite(posted) && Number.isFinite(discovered) && posted > discovered) fail(id, 'posted_at is after discovered_at');
  if (Number.isFinite(discovered) && Number.isFinite(verified) && discovered > verified) fail(id, 'last_verified_at is before discovered_at');
  if (Number.isFinite(verified) && verified > Date.now() + 60000) fail(id, 'last_verified_at is in the future');
  if (internship.deadline != null) {
    const deadline = parseDate(internship.deadline);
    if (!Number.isFinite(deadline)) fail(id, 'deadline is not a valid date');
    else if (Number.isFinite(posted) && deadline < posted) fail(id, 'deadline is before posted_at');
    else if (deadline > Date.now() + 90 * 24 * 60 * 60 * 1000) fail(id, 'deadline is unreasonably far in the future');
  }

  checkUrl(internship.apply_url, id, 'apply_url');
  if (!Array.isArray(internship.source_records) || internship.source_records.length === 0) fail(id, 'must have at least one source_record');
  if (internship.duplicate_count !== (internship.source_records || []).length) fail(id, `duplicate_count ${String(internship.duplicate_count)} does not match source_records.length ${(internship.source_records || []).length}`);
  if (typeof internship.content_hash !== 'string' || !/^(?:sha256:[0-9a-f]{64}|fnv1a64:[0-9a-f]{16})$/.test(internship.content_hash)) fail(id, `content_hash ${String(internship.content_hash)} has an invalid algorithm prefix or digest`);
  hashGroups.set(internship.content_hash, [...(hashGroups.get(internship.content_hash) || []), internship]);

  const contextKeys = new Set([...Object.keys(internship), ...(internship.source_records || []).flatMap((source) => (isPlainObject(source) ? Object.keys(source) : []))]);
  (internship.source_records || []).forEach((source, index) => {
    const label = `source_records[${index}]`;
    if (!isPlainObject(source)) {
      fail(id, `${label} must be an object`);
      return;
    }
    checkUrl(source.url, id, `${label}.url`);
    const sourceDiscovered = parseDate(source.discovered_at);
    if (!Number.isFinite(sourceDiscovered)) fail(id, `${label}.discovered_at is not a valid date`);
    else if (Number.isFinite(discovered) && sourceDiscovered > discovered) fail(id, `${label}.discovered_at is after internship discovered_at`);
    if (!isPlainObject(source.field_provenance)) {
      fail(id, `${label}.field_provenance must be an object`);
      return;
    }
    for (const [field, token] of Object.entries(source.field_provenance)) {
      if (!provenanceTokens.has(token)) fail(id, `${label}.field_provenance.${field} has invalid token ${String(token)}`);
      if (!contextKeys.has(field)) fail(id, `${label}.field_provenance.${field} does not exist on the source record or internship`);
      const value = Object.prototype.hasOwnProperty.call(source, field) ? source[field] : internship[field];
      if (value == null || value === '') fail(id, `${label}.field_provenance.${field} references a null field`);
    }
  });

  checkText(internship, id);
}

for (const [hash, records] of hashGroups) {
  if (records.length < 2) continue;
  if (records.some((record) => !(record.duplicate_count > 0))) {
    for (const record of records) fail(record.id, `duplicate content_hash ${hash} without duplicate_count > 0`);
  }
}

const companyNames = new Map();
for (const company of companies) {
  if (!isPlainObject(company)) {
    fail('companies', 'company record must be an object');
    continue;
  }
  const nameKey = String(company.name).trim().toLowerCase();
  const seen = companyNames.get(nameKey);
  if (seen) {
    fail(company.id, `duplicate company name ${JSON.stringify(company.name)} also used by ${seen}`);
    fail(seen, `duplicate company name ${JSON.stringify(company.name)} also used by ${company.id}`);
  }
  companyNames.set(nameKey, company.id);
  if (!atsSet.has(company.ats)) fail(company.id, `invalid ats ${String(company.ats)}`);
  if (!Number.isFinite(parseDate(company.last_crawled_at))) fail(company.id, 'last_crawled_at is not a valid date');
  checkUrl(company.careers_url, company.id, 'careers_url', false);
  const liveCount = internships.filter((internship) => internship.company_id === company.id && internship.status === 'live').length;
  if (company.open_roles !== liveCount) fail(company.id, `open_roles ${String(company.open_roles)} does not match ${liveCount} live internships`);
  checkText(company, company.id);
}

for (const check of linkChecks) {
  const id = check.internship_id;
  if (!internshipById.has(id)) fail(String(id), 'link_check references a missing internship');
  if (!Number.isInteger(check.http_status) || check.http_status < 0) fail(id, `invalid http_status ${String(check.http_status)}`);
  if (!isFiniteNumber(check.latency_ms) || check.latency_ms < 0) fail(id, 'latency_ms must be a non-negative number');
  const internship = internshipById.get(id);
  const checked = parseDate(check.checked_at);
  if (!Number.isFinite(checked)) fail(id, 'checked_at is not a valid date');
  if (internship) {
    const discovered = parseDate(internship.discovered_at);
    if (Number.isFinite(checked) && Number.isFinite(discovered) && checked < discovered) fail(id, 'link check happened before discovery');
    if (!Array.isArray(check.history) || check.history.length === 0) fail(id, 'history must be a non-empty array');
    else check.history.forEach((entry, index) => {
      const historyTime = isPlainObject(entry) ? parseDate(entry.checked_at) : NaN;
      if (!Number.isFinite(historyTime)) fail(id, `history[${index}].checked_at is not a valid date`);
      else if (Number.isFinite(discovered) && historyTime < discovered) fail(id, `history[${index}] happened before discovery`);
    });
  }
  if (check.redirect_to == null) {
    if (internship && internship.status === 'redirected') fail(id, 'redirected internship must have a redirect_to URL');
  } else {
    if (!internship || internship.status !== 'redirected') fail(id, 'redirect_to must be null unless status is redirected');
    checkUrl(check.redirect_to, id, 'redirect_to');
  }
  checkText(check, id);
}

for (const run of crawlRuns) {
  if (!runStatuses.has(run.status)) fail(run.id, `invalid crawl run status ${String(run.status)}`);
  if (!isFiniteNumber(run.discovered) || !isFiniteNumber(run.new)) fail(run.id, 'discovered and new must be numbers');
  else if (run.new > run.discovered) fail(run.id, `new ${run.new} exceeds discovered ${run.discovered}`);
  if (!isFiniteNumber(run.duration_s) || run.duration_s <= 0) fail(run.id, `duration_s ${String(run.duration_s)} must be positive`);
  if (!Number.isFinite(parseDate(run.started_at))) fail(run.id, 'started_at is not a valid date');
  checkText(run, run.id);
}

const discoveredWithin = (hours) => internships.filter((internship) => Date.now() - Date.parse(internship.discovered_at) <= hours * 60 * 60 * 1000).length;
const expectedNewIds = internships
  .filter((internship) => internship.status === 'live')
  .sort((a, b) => Date.parse(b.discovered_at) - Date.parse(a.discovered_at))
  .slice(0, 8)
  .map((internship) => internship.id);
const expectedVerifiedAt = internships.reduce((latest, internship) => (internship.last_verified_at > latest ? internship.last_verified_at : latest), '');
const expectedLastCrawlAt = new Date(crawlRuns.reduce((latest, run) => Math.max(latest, Date.parse(run.started_at)), 0)).toISOString();
const expectedLiveCount = internships.filter((internship) => internship.status === 'live').length;
const expectedNewCompanies7d = new Set(internships.filter((internship) => Date.now() - Date.parse(internship.discovered_at) <= 7 * 24 * 60 * 60 * 1000).map((internship) => internship.company_id)).size;
const expectedMedianVerifyMinutes = medianOf(internships.map((internship) => (Date.parse(internship.last_verified_at) - Date.parse(internship.discovered_at)) / 60000));

const scalarChecks = [
  ['totalRecords', overviewData.totalRecords, internships.length],
  ['liveCount', overviewData.liveCount, expectedLiveCount],
  ['verifiedAt', overviewData.verifiedAt, expectedVerifiedAt],
  ['lastCrawlAt', overviewData.lastCrawlAt, expectedLastCrawlAt],
  ['discovered24h', overviewData.discovered24h, discoveredWithin(24)],
  ['discovered7d', overviewData.discovered7d, discoveredWithin(24 * 7)],
  ['newCompanies7d', overviewData.newCompanies7d, expectedNewCompanies7d],
  ['medianVerifyMinutes', overviewData.medianVerifyMinutes, expectedMedianVerifyMinutes],
];
for (const [field, actual, expected] of scalarChecks) {
  if (actual !== expected) fail('overviewData', `${field} ${JSON.stringify(actual)} does not match computed value ${JSON.stringify(expected)}`);
}
if (JSON.stringify(overviewData.newIds) !== JSON.stringify(expectedNewIds)) fail('overviewData', 'newIds does not match the eight most recent live internships');
for (const id of overviewData.newIds) {
  if (!internshipById.has(id)) fail('overviewData', `newIds references missing internship ${String(id)}`);
}

if (overviewData.discovery.length !== 30) fail('overviewData', `discovery has ${overviewData.discovery.length} points, expected 30`);
for (let index = 0; index < overviewData.discovery.length; index += 1) {
  const date = dayAtOffset(index - 29);
  const expected = {
    date,
    label: labelForDate(date),
    discovered: internships.filter((internship) => internship.discovered_at.slice(0, 10) === date).length,
    published: internships.filter((internship) => internship.posted_at.slice(0, 10) === date).length,
  };
  const actual = overviewData.discovery[index];
  if (!actual || actual.date !== expected.date || actual.label !== expected.label || actual.discovered !== expected.discovered || actual.published !== expected.published) {
    fail('overviewData', `discovery[${index}] does not match the computed 30-day series`);
  }
}

const expectedAtsBreakdown = atsProviders.map((ats) => {
  const count = internships.filter((internship) => internship.ats === ats).length;
  return { ats, count, share: Math.round((count / internships.length) * 1000) / 10 };
});
if (overviewData.atsBreakdown.length !== expectedAtsBreakdown.length) fail('overviewData', 'atsBreakdown length does not match the ATS providers');
expectedAtsBreakdown.forEach((expected, index) => {
  const actual = overviewData.atsBreakdown[index];
  if (!actual || actual.ats !== expected.ats || actual.count !== expected.count || actual.share !== expected.share) {
    fail('overviewData', `atsBreakdown[${index}] does not match the computed ATS counts`);
  }
});

const expectedLinkHealth = ['live', 'redirected', 'closed', 'dead'].map((status) => {
  const count = internships.filter((internship) => internship.status === status).length;
  return { status, label: status.charAt(0).toUpperCase() + status.slice(1), count, percent: Math.round((count / internships.length) * 1000) / 10 };
});
if (overviewData.linkHealth.length !== expectedLinkHealth.length) fail('overviewData', 'linkHealth length does not match the status set');
expectedLinkHealth.forEach((expected, index) => {
  const actual = overviewData.linkHealth[index];
  if (!actual || actual.status !== expected.status || actual.label !== expected.label || actual.count !== expected.count || actual.percent !== expected.percent) {
    fail('overviewData', `linkHealth[${index}] does not match the computed status counts`);
  }
});
const linkHealthTotal = overviewData.linkHealth.reduce((total, bucket) => total + bucket.count, 0);
if (linkHealthTotal !== internships.length || linkHealthTotal !== linkChecks.length) fail('overviewData', `link-health buckets sum to ${linkHealthTotal}, expected ${internships.length}`);

const crawled = internships.filter((internship) => internship.source_records.length > 0);
const extracted = crawled.filter((internship) => internship.title && internship.location && internship.apply_url && internship.skills.length > 0);
const normalized = extracted.filter((internship) => internship.normalized_title && atsSet.has(internship.ats) && internship.content_hash);
const verified = normalized.filter((internship) => {
  const check = checkById.get(internship.id);
  return Boolean(check) && Date.parse(check.checked_at) >= Date.parse(internship.discovered_at);
});
const published = verified.filter((internship) => internship.status === 'live');
const expectedStageRows = [
  ['discover', 'Discover', internships],
  ['crawl', 'Crawl', crawled],
  ['extract', 'Extract', extracted],
  ['normalize', 'Normalize', normalized],
  ['verify', 'Verify', verified],
  ['publish', 'Publish', published],
];
const expectedStages = expectedStageRows.map(([key, name, records], index) => ({
  key,
  name,
  count: records.length,
  discarded: index === 0 ? 0 : expectedStageRows[index - 1][2].length - records.length,
}));
if (overviewData.stages.length !== expectedStages.length) fail('overviewData', 'stages length does not match the computed pipeline');
expectedStages.forEach((expected, index) => {
  const actual = overviewData.stages[index];
  if (!actual || actual.key !== expected.key || actual.name !== expected.name || actual.count !== expected.count || actual.discarded !== expected.discarded) {
    fail('overviewData', `stages[${index}] does not match the computed pipeline stages`);
  }
});
for (let index = 1; index < overviewData.stages.length; index += 1) {
  const previous = overviewData.stages[index - 1];
  const current = overviewData.stages[index];
  if (current.count > previous.count) fail('overviewData', `stage ${current.key} count increases from ${previous.count} to ${current.count}`);
  if (current.discarded !== previous.count - current.count) fail('overviewData', `stage ${current.key} discarded does not match its drop-off`);
}

const stageProjection = (stages) => stages.map(({ key, name, count, discarded }) => ({ key, name, count, discarded }));

const pipelineChecks = [
  ['discovered', internships.length],
  ['discarded', internships.length - published.length],
  ['published', published.length],
  ['lastCrawlAt', expectedLastCrawlAt],
];
for (const [field, expected] of pipelineChecks) {
  if (pipelineData[field] !== expected) fail('pipelineData', `${field} ${JSON.stringify(pipelineData[field])} does not match computed value ${JSON.stringify(expected)}`);
}
if (JSON.stringify(stageProjection(pipelineData.stages)) !== JSON.stringify(stageProjection(expectedStages))) fail('pipelineData', 'stages do not match the computed pipeline stages');

globalThis.window = { setTimeout: (callback) => setTimeout(callback, 0) };
const api = await import('../src/lib/api.js');
const [pipeline, listedCompanies] = await Promise.all([api.getPipeline(), api.listCompanies()]);
for (const [field, expected] of pipelineChecks) {
  if (pipeline[field] !== expected) fail('api.getPipeline', `${field} does not read the computed pipeline value`);
}
if (JSON.stringify(stageProjection(pipeline.stages)) !== JSON.stringify(stageProjection(expectedStages))) fail('api.getPipeline', 'stages do not read computed pipeline values');
const listedById = new Map(listedCompanies.map((company) => [company.id, company]));
for (const company of companies) {
  const listed = listedById.get(company.id);
  if (!listed) {
    fail(company.id, 'missing from api.listCompanies');
    continue;
  }
  if (listed.open_roles !== company.open_roles) fail(company.id, 'api.listCompanies open_roles is inconsistent with company data');
  if (listed.sample_roles !== company.open_roles) fail(company.id, 'api.sample_roles is inconsistent with open_roles');
}

checkText(overviewData, 'overviewData');
checkText(pipelineData, 'pipelineData');

if (failures.length) {
  for (const failure of failures) console.error(failure);
  console.error(`validation failed with ${failures.length} issue(s)`);
  process.exit(1);
}

const sourceRecordCount = internships.reduce((total, internship) => total + internship.source_records.length, 0);
console.log(`PASS counts: internships=${internships.length} companies=${companies.length} crawl_runs=${crawlRuns.length} link_checks=${linkChecks.length} source_records=${sourceRecordCount}`);
console.log(`PASS missing_null_counts: ${nullableFields.map((field) => `${field}=${missing[field]}`).join(' ')}`);
console.log('validation passed: 0 issues');
