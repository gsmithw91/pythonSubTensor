import React from 'react';
import FrontendLogger from '../utils/logger';

// LoggedView wraps a child view and emits mount/unmount and simple perf logs
export default function LoggedView({ name = 'View', children }) {
  const loggerRef = React.useRef(null);
  const startRef = React.useRef(performance.now());

  if (!loggerRef.current) {
    loggerRef.current = new FrontendLogger(name);
  }

  React.useEffect(() => {
    const logger = loggerRef.current;
    logger.componentDidMount(name);

    // First paint timing (very coarse)
    const paintId = requestAnimationFrame(() => {
      const dur = Math.round(performance.now() - startRef.current);
      logger.performance(`${name} first-paint`, dur);
    });

    return () => {
      cancelAnimationFrame(paintId);
      logger.componentWillUnmount(name);
    };
  }, [name]);

  return children;
}

