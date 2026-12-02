import { Component, ErrorInfo, ReactNode } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';

interface Props {
  children: ReactNode;
  fallbackTitle?: string;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('ErrorBoundary caught an error:', error, errorInfo);
  }

  public render() {
    if (this.state.hasError) {
      return (
        <div className="flex-1 flex flex-col items-center justify-center p-8 text-center space-y-4 max-w-lg mx-auto my-auto bg-surface border border-danger/30 rounded-xl">
          <div className="p-3 bg-danger/10 text-danger rounded-full">
            <AlertTriangle size={32} />
          </div>
          <div className="space-y-1">
            <h2 className="text-base font-bold font-mono text-text-main">
              {this.props.fallbackTitle || 'Component Error Encountered'}
            </h2>
            <p className="text-xs text-text-muted">
              {this.state.error?.message || 'An unexpected rendering error occurred.'}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              this.setState({ hasError: false, error: null });
              window.location.reload();
            }}
            className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-accent-code text-bg font-mono text-xs font-semibold hover:opacity-90 transition-opacity"
          >
            <RefreshCw size={14} />
            <span>Reload Interface</span>
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
