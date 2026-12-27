import { Component } from 'react';

export class AuthErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="auth-viewport">
          <div className="auth-card" role="alert">
            <h1 style={{ fontSize: '1.25rem', fontWeight: 700 }}>Something interrupted this form</h1>
            <p className="text-muted text-sm">
              Your device or browser hit an unexpected rendering error. You can safely reload this form without losing your account.
            </p>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                this.setState({ hasError: false });
                window.location.reload();
              }}
            >
              Reload Page
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
