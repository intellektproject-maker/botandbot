import { ViewTransition } from "react";

/** A template mounts again on every navigation, which is what lets one page leave and the next arrive. */
export default function Template({ children }: { children: React.ReactNode }) {
  return <ViewTransition enter="page-in" exit="page-out" default="none"><div>{children}</div></ViewTransition>;
}
