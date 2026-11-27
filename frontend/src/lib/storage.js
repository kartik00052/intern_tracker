import { now } from './clock.js';

const PREFIX = 'internship-intelligence:';

const read = (key, fallback) => {
  try {
    const raw = window.localStorage.getItem(`${PREFIX}${key}`);
    return raw == null ? fallback : JSON.parse(raw);
  } catch {
    return fallback;
  }
};

const write = (key, value) => {
  try {
    window.localStorage.setItem(`${PREFIX}${key}`, JSON.stringify(value));
    return true;
  } catch {
    return false;
  }
};

const STATUSES = ['Interested', 'Applied', 'Interview', 'Rejected', 'Offer'];
const SORTS = ['newest', 'deadline', 'stipend_desc', 'company', 'verified'];
const PAGE_SIZES = [10, 20, 30];
const POSTED_WITHIN = ['', '24', '24h', '7', '7d', '30', '30d'];

const DEFAULT_PREFS = { view: 'table', railCollapsed: false, sort: 'newest', pageSize: 10 };

const DEFAULT_FILTERS = {
  location: [],
  remote: false,
  ats: [],
  status: [],
  stipendMin: null,
  stipendMax: null,
  duration: [],
  postedWithin: '',
  skills: [],
  hasDeadline: false,
  stipendStated: false,
};

const isObject = (value) => Boolean(value) && typeof value === 'object' && !Array.isArray(value);
const stringArray = (value) => (Array.isArray(value) ? value.filter((item) => typeof item === 'string') : []);
const numberOrNull = (value) => (typeof value === 'number' && Number.isFinite(value) ? value : null);

export const savedStatuses = STATUSES;

export function getSaved() {
  const value = read('saved', {});
  if (!isObject(value)) return {};
  return Object.fromEntries(Object.entries(value)
    .filter(([id, meta]) => typeof id === 'string' && isObject(meta))
    .map(([id, meta]) => [id, {
      ...meta,
      note: typeof meta.note === 'string' ? meta.note : '',
      status: STATUSES.includes(meta.status) ? meta.status : 'Interested',
      savedAt: typeof meta.savedAt === 'string' ? meta.savedAt : new Date(now()).toISOString(),
    }]));
}

export function setSaved(id, meta = {}) {
  const saved = getSaved();
  saved[id] = {
    savedAt: new Date(now()).toISOString(),
    note: '',
    status: 'Interested',
    ...saved[id],
    ...meta,
  };
  return write('saved', saved);
}

export function removeSaved(id) {
  const saved = getSaved();
  delete saved[id];
  return write('saved', saved);
}

export function toggleSaved(id) {
  if (getSaved()[id]) {
    return removeSaved(id) ? false : null;
  }
  return setSaved(id) ? true : null;
}

export function updateSavedMeta(id, patch) {
  const saved = getSaved();
  if (!saved[id]) return false;
  saved[id] = { ...saved[id], ...patch };
  return write('saved', saved);
}

export function clearSaved() {
  return write('saved', {});
}

export function getPrefs() {
  const raw = read('prefs', {});
  const value = isObject(raw) ? raw : {};
  return {
    view: value.view === 'list' ? 'list' : DEFAULT_PREFS.view,
    railCollapsed: typeof value.railCollapsed === 'boolean' ? value.railCollapsed : DEFAULT_PREFS.railCollapsed,
    sort: SORTS.includes(value.sort) ? value.sort : DEFAULT_PREFS.sort,
    pageSize: PAGE_SIZES.includes(value.pageSize) ? value.pageSize : DEFAULT_PREFS.pageSize,
  };
}

export function setPrefs(patch) {
  const next = { ...getPrefs(), ...patch };
  write('prefs', next);
  return next;
}

export function getLastFilters() {
  const raw = read('filters', {});
  const value = isObject(raw) ? raw : {};
  return {
    location: stringArray(value.location),
    remote: value.remote === true,
    ats: stringArray(value.ats),
    status: stringArray(value.status),
    stipendMin: numberOrNull(value.stipendMin),
    stipendMax: numberOrNull(value.stipendMax),
    duration: Array.isArray(value.duration) ? value.duration.filter((item) => Number.isFinite(Number(item))).map(Number) : [],
    postedWithin: POSTED_WITHIN.includes(value.postedWithin) ? value.postedWithin : '',
    skills: stringArray(value.skills),
    hasDeadline: value.hasDeadline === true,
    stipendStated: value.stipendStated === true,
  };
}

export function setLastFilters(filters) {
  return write('filters', filters);
}
