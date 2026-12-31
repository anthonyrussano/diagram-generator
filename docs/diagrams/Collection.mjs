const labels = {
  select: "Select sources",
  collect: "Run collectors",
  empty: "Stop before writing",
  write: "Merge graphs and export",
  failed: "Stop with partial output",
  review: "Write any blind spot reports",
  archive: "Create ZIP",
  done: "Print node and edge counts",
};

export const state = ({ phase }) => labels[phase];
export const group = ({ phase }) => {
  if (phase === "failed" || phase === "empty") return "Stopped";
  if (phase === "done") return "Complete";
  return "Running";
};
export const colors = { Running: "blue", Stopped: "orange", Complete: "teal" };
export const step = (action, from, to) => ({
  Select: to.phase === "empty" ? "no sources" : "sources selected",
  Collect: to.graph ? "at least one graph" : "no graph returned",
  Export: to.phase === "failed" ? "optional export fails" : "exports complete",
  Review: to.zip ? "ZIP requested" : "no ZIP",
  Archive: "archive saved",
  Done: "finished",
})[action];
