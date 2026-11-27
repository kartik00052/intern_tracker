import EmptyState from './EmptyState.jsx';
import { navigate } from '../lib/router.js';

export default function NotFound() {
  return (
    <div className="page-head">
      <EmptyState
        title="Record not found"
        message="That route is not part of this sample ledger. Return to the overview to continue."
        action={<button type="button" className="btn" onClick={() => navigate('/')}>Back to overview</button>}
      />
    </div>
  );
}
