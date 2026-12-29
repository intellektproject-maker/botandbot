"use client";
import { LazyMotion, MotionConfig } from "motion/react";

/** Motion loads after the page is usable. Every animation gets shorter or stops when the visitor asks for less motion. */
const features = () => import("./motion-features").then((m) => m.default);
export const EASE = [0.2, 0.9, 0.25, 1] as const;
export const MotionRoot = ({ children }: { children: React.ReactNode }) => (
  <LazyMotion features={features} strict><MotionConfig reducedMotion="user" transition={{ duration: 0.28, ease: EASE }}>{children}</MotionConfig></LazyMotion>
);
export * as m from "motion/react-m";
export { AnimatePresence, LayoutGroup } from "motion/react";
