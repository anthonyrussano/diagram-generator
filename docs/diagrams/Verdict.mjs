export const state = ({ phase, code }) => ({
  check: "Check the TLA+ model",
  report: "Report ready",
  render: "Render with Pele",
  result: "Return TLC verdict",
  done: code === 0 ? "Exit 0" : "Exit 1",
  checkerError: "Checker error (exit 2+)",
  renderError: "Render error (exit 2)",
})[phase];
export const group = ({ phase }) => {
  if (phase === "checkerError" || phase === "renderError") return "Failure";
  if (phase === "done") return "Verdict";
  return "Running";
};
export const colors = { Running: "blue", Failure: "orange", Verdict: "teal" };
export const step = (action, from, to) => ({
  Check: "TLC returns a verdict",
  CheckerError: "checker fails",
  Render: "image requested and chart exists",
  RenderError: "render fails",
  Return: to.code === 0 ? "checked rules hold" : "rule violated",
  Ready: from.phase === "render" ? "image saved" : "no image requested or no chart",
  Done: "finished",
})[action];
