import { useEffect, useMemo, useRef } from 'react';
import FrontendLogger from '../utils/logger';

export default function useComponentLogger(name) {
  const logger = useMemo(() => new FrontendLogger(name), [name]);
  const mountTimeRef = useRef(performance.now());

  useEffect(() => {
    logger.componentDidMount(name);
    const raf = requestAnimationFrame(() => {
      const dur = Math.round(performance.now() - mountTimeRef.current);
      logger.performance(`${name} mounted`, dur);
    });
    return () => {
      cancelAnimationFrame(raf);
      logger.componentWillUnmount(name);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [name]);

  return logger;
}

