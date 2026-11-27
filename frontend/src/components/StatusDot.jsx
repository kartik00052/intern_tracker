import NotStated from './NotStated.jsx';

export default function StatusDot({ status, label = true }) {
  if (!status) return <NotStated compact />;
  return (
    <span className="status-cell">
      <span className="status-dot" data-status={status} aria-hidden="true" />
      {label ? <span>{status}</span> : <span className="sr-only">{status}</span>}
    </span>
  );
}
