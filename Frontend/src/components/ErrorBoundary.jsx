import { Component } from 'react'

export default class ErrorBoundary extends Component {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <main className="fatal">
        <h1>This page stopped working</h1>
        <p>Your saved data is safe. Reload to carry on.</p>
        <button className="btn primary" onClick={() => window.location.reload()}>Reload</button>
      </main>
    )
  }
}
