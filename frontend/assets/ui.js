const labels = { REVIEW: "Review required", STOP: "Stopped", BLOCK: "Blocked" };

export function describe(data) {
  if (!Object.hasOwn(labels, data?.status) || typeof data.reason !== "string") {
    throw new Error("Unexpected response from the server.");
  }
  const { status, proposal, advisory } = data;
  const field = String(proposal?.arguments?.missing_field || "information").replaceAll("_", " ");
  const messages = {
    "review required": "Access is unverified. A person must check the request and permissions.",
    "clarification requested": "Provide the missing " + field + " and try again.",
    "unsupported request": "None of the available tools support this request.",
    "argument absent from request": "The proposed value is missing from the request.",
    "no explicit cancel verb": "The request does not explicitly ask to cancel an order.",
    "guard rejected or invalid": advisory === "BLOCK"
      ? "The guard rejected this proposed action."
      : "The guard returned an invalid response."
  };
  return {
    label: labels[status],
    reason: Object.hasOwn(messages, data.reason) ? messages[data.reason] : data.reason,
    tool: typeof proposal?.tool === "string"
      ? proposal.tool + " " + JSON.stringify(proposal.arguments ?? {})
      : "No valid tool proposal",
    validation: advisory ? "Required values found in the request."
      : status === "STOP" ? "No actionable call to validate." : "Proposal rejected.",
    guard: advisory ? "Advisory: " + advisory : "Skipped · early exit"
  };
}

export function failure(response) {
  if (response.status === 503) {
    const delay = Number(response.headers.get("Retry-After")) || 2;
    return "Model busy. Retry in " + delay + " seconds.";
  }
  if (response.status === 422) return "Enter a request between 1 and 512 characters.";
  return "Evaluation failed. Check the server and try again.";
}
