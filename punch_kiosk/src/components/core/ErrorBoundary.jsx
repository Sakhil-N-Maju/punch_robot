import React from 'react';
import { Icon } from './Icon.jsx';
import { Button } from './Button.jsx';

/**
 * ErrorBoundary — prevents an unexpected React render error in a panel or
 * chat view from leaving the reception touchscreen blank. Offers visitors
 * a simple recovery action back to a clean Home state.
 */
export class ErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError() {
    return { hasError: true };
  }

  componentDidCatch(error, info) {
    // eslint-disable-next-line no-console
    console.error('[punch] UI error boundary caught:', error, info);
  }

  handleRecover = () => {
    this.setState({ hasError: false });
    if (this.props.onReset) {
      this.props.onReset();
    } else if (typeof window !== 'undefined') {
      window.location.reload();
    }
  };

  render() {
    if (this.state.hasError) {
      return (
        <div style={{
          width: 1080,
          height: 1920,
          background: 'var(--punch-bg, #FFFFFF)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'center',
          padding: '64px',
          textAlign: 'center',
          fontFamily: 'var(--punch-font-body)',
        }}>
          <div style={{
            width: 96,
            height: 96,
            borderRadius: '50%',
            background: 'var(--punch-turquoise-soft)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            marginBottom: 24,
          }}>
            <Icon name="sparkles" size={48} color="var(--punch-turquoise)" />
          </div>
          <h1 style={{
            fontFamily: 'var(--punch-font-display)',
            fontSize: 38,
            fontWeight: 800,
            color: 'var(--punch-text)',
            margin: '0 0 12px',
          }}>
            Something went wrong
          </h1>
          <p style={{
            fontSize: 19,
            color: 'var(--punch-text-secondary)',
            maxWidth: 600,
            lineHeight: 1.55,
            margin: '0 0 36px',
          }}>
            The Punch kiosk ran into an unexpected display issue. Tap below to return to the home screen.
          </p>
          <Button size="lg" icon="arrow-left" onClick={this.handleRecover}>
            Return to Home
          </Button>
        </div>
      );
    }

    return this.props.children;
  }
}
