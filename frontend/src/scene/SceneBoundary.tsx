import { Component, type ReactNode } from "react";

interface Props {
  fallback: ReactNode;
  children: ReactNode;
}

/** The 3D view needs WebGL and a separate download. If either fails, keep the plan usable. */
export class SceneBoundary extends Component<Props, { failed: boolean }> {
  override state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  override render() {
    if (!this.state.failed) return this.props.children;
    return (
      <>
        {this.props.fallback}
        <p className="scene-note" role="status">
          The 3D view could not start on this device, so this is the overhead plan.
        </p>
      </>
    );
  }
}
