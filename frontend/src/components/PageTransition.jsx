import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { useTheme } from '../context/ThemeContext';

const APPLE_EASE = [0.22, 1, 0.36, 1];

/**
 * Refined Tympanus-inspired route transition wrapper for main portal content.
 * Preserves sidebar and header mounting while animating only page content cleanly.
 */
export default function PageTransition({ routeKey, children }) {
  const { prefs, effectiveReducedMotion } = useTheme();
  const animationsOn = prefs.pageAnimations && !effectiveReducedMotion;
  const useBlur = animationsOn && prefs.motionBlur;

  if (!animationsOn) return <div key={routeKey}>{children}</div>;

  return (
    <AnimatePresence mode="wait" initial={false}>
      <motion.div
        key={routeKey}
        initial={{
          opacity: 0,
          y: 6,
          scale: 0.99,
          filter: useBlur ? 'blur(1px)' : 'blur(0px)',
        }}
        animate={{
          opacity: 1,
          y: 0,
          scale: 1,
          filter: 'blur(0px)',
          transition: { duration: 0.2, ease: APPLE_EASE },
        }}
        exit={{
          opacity: 0,
          y: -6,
          scale: 0.995,
          filter: useBlur ? 'blur(2px)' : 'blur(0px)',
          transition: { duration: 0.08, ease: APPLE_EASE },
        }}
        
      >
        {children}
      </motion.div>
    </AnimatePresence>
  );
}
