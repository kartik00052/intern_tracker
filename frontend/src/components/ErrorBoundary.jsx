import { Component } from 'react';
import EmptyState from './EmptyState.jsx';

export default class ErrorBoundary extends Component {
  state = { hasError: false };

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="page-head">
          <EmptyState
            title="The ledger hit an unexpected error"
            message="Reload to restore the sample dataset. Your saved records remain in this browser."
            action={<button type="button" className="btn" onClick={() => window.location.reload()}>Reload</button>}
          />
        </div>
      );
    }
    return this.props.children;
  }
}
